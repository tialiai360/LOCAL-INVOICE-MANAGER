from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from playwright.async_api import BrowserContext, async_playwright

from .core import CONFIG_DIR

PORTAL_URL = "https://hoadondientu.gdt.gov.vn/"
INVOICE_QUERY_CATEGORIES = (
    "Đã cấp mã hóa đơn",
    "Tổng cục Thuế đã nhận không mã",
    "Tổng cục Thuế đã nhận hóa đơn có mã khởi tạo từ máy tính tiền",
)
PORTAL_MIN_ACTION_INTERVAL_SECONDS = 2.0
_context: BrowserContext | None = None
_playwright: Any = None
_lock = asyncio.Lock()


async def _dismiss_blocking_notice(page) -> bool:
    """Send Escape to the active page and verify that the tax notice disappeared."""
    pattern = re.compile(r"CỤC THUẾ THÔNG BÁO|Giả mạo ứng dụng ngành Thuế", re.IGNORECASE)
    notice = page.get_by_text(pattern).first

    # Do not depend on a specific modal DOM or close icon. The user confirmed
    # Escape closes this exact first-load notice on the live portal.
    await page.bring_to_front()
    for _ in range(4):
        try:
            await page.keyboard.press("Escape")
        except Exception:
            pass
        try:
            await notice.wait_for(state="hidden", timeout=1800)
            return True
        except Exception:
            await page.wait_for_timeout(400)
    return False


async def _show_login_form(page) -> bool:
    """Dismiss the first-load notice and open login using the visible page label."""
    await page.bring_to_front()
    try:
        await page.wait_for_load_state("domcontentloaded", timeout=15000)
    except Exception:
        pass
    await page.wait_for_timeout(1200)

    password = page.locator('input[type="password"]:visible').first
    if await password.count():
        return True

    await _dismiss_blocking_notice(page)
    await page.wait_for_timeout(300)

    # The navigation item may be rendered as a div/span rather than a semantic
    # link or button. Use the visible exact text as a fallback.
    candidates = [
        page.get_by_role("link", name=re.compile(r"^\s*Đăng nhập\s*$", re.IGNORECASE)),
        page.get_by_role("button", name=re.compile(r"^\s*Đăng nhập\s*$", re.IGNORECASE)),
        page.get_by_text(re.compile(r"^\s*Đăng nhập\s*$", re.IGNORECASE), exact=False),
    ]
    for locator in candidates:
        try:
            count = await locator.count()
            for index in range(min(count, 5)):
                target = locator.nth(index)
                if await target.is_visible():
                    await target.click(timeout=4000)
                    break
            else:
                continue
            break
        except Exception:
            continue

    try:
        await password.wait_for(state="visible", timeout=12000)
        return True
    except Exception:
        # Return false explicitly; caller/UI must not report login as ready.
        return False


def split_date_range(date_from: str, date_to: str, max_months: int = 3) -> list[tuple[str, str]]:
    """Split an inclusive ISO date range into calendar-month-safe chunks.

    This is a local planning helper only. It does not contact the tax portal.
    """
    from datetime import date
    if max_months < 1:
        raise ValueError("max_months phải lớn hơn 0")
    try:
        start = date.fromisoformat(date_from)
        end = date.fromisoformat(date_to)
    except (TypeError, ValueError) as exc:
        raise ValueError("Ngày phải có định dạng YYYY-MM-DD") from exc
    if start > end:
        raise ValueError("Ngày bắt đầu không được lớn hơn ngày kết thúc")

    def add_months(value: date, months: int) -> date:
        month_index = value.year * 12 + value.month - 1 + months
        year, month0 = divmod(month_index, 12)
        month = month0 + 1
        import calendar
        day = min(value.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)

    chunks = []
    cursor = start
    while cursor <= end:
        exclusive_limit = add_months(cursor, max_months)
        chunk_end = min(end, date.fromordinal(exclusive_limit.toordinal() - 1))
        chunks.append((cursor.isoformat(), chunk_end.isoformat()))
        cursor = date.fromordinal(chunk_end.toordinal() + 1)
    return chunks


def portal_query_plan(date_from: str, date_to: str, max_months: int = 3) -> list[dict]:
    """Build a deterministic local query plan; no portal interaction occurs here."""
    return [
        {
            "date_from": start,
            "date_to": end,
            "categories": list(INVOICE_QUERY_CATEGORIES),
            "invoice_views": ["regular_e_invoice", "pos_generated_invoice"],
            "sequential": True,
        }
        for start, end in split_date_range(date_from, date_to, max_months=max_months)
    ]


def classify_invoice_view_labels(labels: list[str]) -> dict:
    """Classify visible portal tab labels without triggering any portal action."""
    regular = next((x for x in labels if "hóa đơn điện tử" in " ".join(str(x).casefold().split())), None)
    pos = next((x for x in labels if "máy tính tiền" in " ".join(str(x).casefold().split())), None)
    return {
        "regular_e_invoice_tab": regular,
        "pos_invoice_tab": pos,
        "unrecognized": [x for x in labels if x not in (regular, pos)],
    }


async def _dispose_browser() -> None:
    """Release stale Playwright handles before relaunching the persistent profile."""
    global _context, _playwright
    if _context is not None:
        try:
            await _context.close()
        except Exception:
            pass
        _context = None
    if _playwright is not None:
        try:
            await _playwright.stop()
        except Exception:
            pass
        _playwright = None


async def open_portal() -> dict:
    """Open one persistent portal window and bring its login form into view."""
    global _context, _playwright
    async with _lock:
        if _context is not None:
            try:
                pages = _context.pages
                if pages:
                    page = pages[0]
                    if page.is_closed():
                        raise RuntimeError("Portal page was closed")
                    if "hoadondientu.gdt.gov.vn" not in page.url:
                        await page.goto(PORTAL_URL, wait_until="domcontentloaded", timeout=60000)
                    login_ready = await _show_login_form(page)
                    return {
                        "open": True,
                        "url": page.url,
                        "reused": True,
                        "login_form": login_ready,
                        "message": "Biểu mẫu đăng nhập đã sẵn sàng." if login_ready else "Phiên cổng đang mở; vui lòng kiểm tra cửa sổ trình duyệt."
                    }
                # Browser was closed by the user; release the old profile lock.
                await _dispose_browser()
            except Exception:
                await _dispose_browser()

        profile = CONFIG_DIR / "browser_profile"
        profile.mkdir(parents=True, exist_ok=True)
        _playwright = await async_playwright().start()
        try:
            _context = await _playwright.chromium.launch_persistent_context(
                user_data_dir=str(profile),
                headless=False,
                accept_downloads=True,
                viewport={"width": 1440, "height": 920},
                args=["--start-maximized"],
            )
            page = _context.pages[0] if _context.pages else await _context.new_page()
            await page.goto(PORTAL_URL, wait_until="domcontentloaded", timeout=60000)
            login_ready = await _show_login_form(page)
            return {
                "open": True,
                "url": page.url,
                "reused": False,
                "login_form": login_ready,
                "message": "Biểu mẫu đăng nhập đã sẵn sàng." if login_ready else "Đã mở cổng Thuế nhưng chưa xác nhận được biểu mẫu đăng nhập."
            }
        except Exception:
            await _dispose_browser()
            raise

async def portal_status() -> dict:
    if _context is None:
        return {"open": False, "url": None, "pages": 0}
    try:
        pages = _context.pages
        return {
            "open": bool(pages),
            "url": pages[0].url if pages else None,
            "pages": len(pages),
        }
    except Exception:
        return {"open": False, "url": None, "pages": 0}


async def close_portal() -> dict:
    global _context, _playwright
    async with _lock:
        if _context is not None:
            await _context.close()
            _context = None
        if _playwright is not None:
            await _playwright.stop()
            _playwright = None
    return {"open": False, "profile_preserved": True}


async def inspect_portal_page() -> dict:
    """Inspect visible page controls and table structure without reading user data."""
    if _context is None:
        return {"open": False, "message": "Chưa mở trình duyệt cổng Thuế."}
    pages = _context.pages
    if not pages:
        return {"open": False, "message": "Không còn tab cổng Thuế đang mở."}
    page = pages[0]
    structure = await page.evaluate("""() => {
      const visible = el => {
        const r = el.getBoundingClientRect();
        const s = getComputedStyle(el);
        return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
      };
      const cleanText = el => (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || '').trim().replace(/\\s+/g, ' ').slice(0, 180);
      const labelFor = el => {
        const labels = Array.from(el.labels || []).map(x => cleanText(x)).filter(Boolean);
        if (labels.length) return labels.join(' | ');
        const parent = el.closest('label');
        return parent ? cleanText(parent) : '';
      };
      const inputs = Array.from(document.querySelectorAll('input,select,textarea')).filter(visible).slice(0,100).map((el, index) => ({
        index,
        tag: el.tagName.toLowerCase(),
        type: el.getAttribute('type') || '',
        id: el.id || '',
        name: el.getAttribute('name') || '',
        placeholder: el.getAttribute('placeholder') || '',
        ariaLabel: el.getAttribute('aria-label') || '',
        label: labelFor(el),
        role: el.getAttribute('role') || '',
        options: el.tagName === 'SELECT' ? Array.from(el.options).slice(0,50).map(o => ({text:(o.textContent || '').trim().slice(0,100), value:o.value})) : undefined
      }));
      const buttons = Array.from(document.querySelectorAll('button,[role=button],input[type=button],input[type=submit]')).filter(visible).slice(0,150).map((el,index) => ({
        index, text: cleanText(el), title: el.getAttribute('title') || '',
        ariaLabel: el.getAttribute('aria-label') || '',
        type: el.getAttribute('type') || '',
        disabled: !!el.disabled
      })).filter(x => x.text || x.title || x.ariaLabel);
      const tables = Array.from(document.querySelectorAll('table,[role=grid]')).filter(visible).slice(0,20).map((el,index) => ({
        index,
        headers: Array.from(el.querySelectorAll('thead th,[role=columnheader]')).slice(0,60).map(x => cleanText(x)).filter(Boolean),
        rowCount: el.querySelectorAll('tbody tr,[role=row]').length
      }));
      const links = Array.from(document.querySelectorAll('a[href]')).filter(visible).slice(0,100).map(el => {
        const u = new URL(el.href, location.href);
        return {text: cleanText(el), path: u.pathname};
      }).filter(x => x.text || x.path);
      const pagination = Array.from(document.querySelectorAll('[class*=page i],[class*=pagination i],[aria-label*=page i],[aria-label*=trang i]')).filter(visible).slice(0,40).map(cleanText).filter(Boolean);
      const tabs = Array.from(document.querySelectorAll('[role=tab],[role=tablist] button,[role=tablist] a,[aria-selected]')).filter(visible).slice(0,80).map(el => ({
        role:el.getAttribute('role') || '', text:cleanText(el),
        selected:el.getAttribute('aria-selected'), disabled:!!el.disabled
      })).filter(x => x.text);
      const headings = Array.from(document.querySelectorAll('h1,h2,h3,h4,[role=heading]')).filter(visible).slice(0,80).map(el => ({
        level:el.tagName.toLowerCase(), text:cleanText(el)
      })).filter(x => x.text);
      const dialogs = Array.from(document.querySelectorAll('[role=dialog],[aria-modal=true]')).filter(visible).slice(0,20).map(el => ({
        text:cleanText(el).slice(0,300), label:el.getAttribute('aria-label') || ''
      }));
      const clickable = Array.from(document.querySelectorAll('[role=button],[role=menuitem],[role=tab],summary')).filter(visible).slice(0,120).map(el => ({
        role:el.getAttribute('role') || el.tagName.toLowerCase(), text:cleanText(el),
        ariaLabel:el.getAttribute('aria-label') || '', title:el.getAttribute('title') || ''
      })).filter(x => x.text || x.ariaLabel || x.title);
      const bodyText = (document.body?.innerText || '').replace(/\\s+/g, ' ').slice(0, 4000);
      const passwordVisible = Array.from(document.querySelectorAll('input[type=password]')).some(visible);
      const authMarkers = ['Đăng xuất', 'Tra cứu hóa đơn', 'Thông tin người nộp thuế', 'Tài khoản'];
      const foundAuthMarkers = authMarkers.filter(x => bodyText.toLocaleLowerCase('vi').includes(x.toLocaleLowerCase('vi')));
      const loginVisible = bodyText.toLocaleLowerCase('vi').includes('đăng nhập') || passwordVisible;
      const authState = passwordVisible ? 'LOGIN_FORM' : (foundAuthMarkers.length ? 'LIKELY_AUTHENTICATED' : (loginVisible ? 'LOGIN_PAGE' : 'UNKNOWN'));
      return {title:document.title, url:location.origin + location.pathname, authState, foundAuthMarkers, inputs, buttons, tables, links, pagination, tabs, headings, dialogs, clickable};
    }""")
    return {"open": True, "structure": structure}


async def navigate_to_incoming_invoices() -> dict:
    """Navigate through the portal's visible menu only; do not submit a search."""
    if _context is None or not _context.pages:
        return {"ok": False, "reason": "NO_BROWSER", "message": "Chưa mở phiên trình duyệt cổng Thuế."}
    page = _context.pages[0]
    if page.is_closed() or "hoadondientu.gdt.gov.vn" not in page.url:
        return {"ok": False, "reason": "PORTAL_NOT_ACTIVE", "message": "Tab cổng Thuế không còn hoạt động."}

    async def click_exact_visible(label: str) -> bool:
        locator = page.get_by_text(label, exact=True)
        count = await locator.count()
        for index in range(min(count, 10)):
            item = locator.nth(index)
            try:
                if await item.is_visible() and await item.is_enabled():
                    await item.click(timeout=5000)
                    return True
            except Exception:
                continue
        return False

    body = (await page.locator("body").inner_text()).casefold()
    if "tra cứu hóa đơn" in body and ("hóa đơn đầu vào" in body or "hóa đơn mua vào" in body):
        return {"ok": True, "already_there": True, "url": page.url, "message": "Đang ở khu vực tra cứu hóa đơn mua vào."}

    menu_opened = await click_exact_visible("Tra cứu")
    if menu_opened:
        await page.wait_for_timeout(500)
    invoice_opened = await click_exact_visible("Tra cứu hóa đơn")
    if not invoice_opened:
        return {
            "ok": False,
            "reason": "MENU_NOT_FOUND",
            "menu_opened": menu_opened,
            "url": page.url,
            "message": "Không xác định được mục Tra cứu hóa đơn trên giao diện hiện tại; không thực hiện thao tác khác.",
        }
    try:
        await page.wait_for_load_state("domcontentloaded", timeout=10000)
    except Exception:
        pass
    await page.wait_for_timeout(700)
    return {
        "ok": True,
        "already_there": False,
        "url": page.url,
        "message": "Đã mở mục Tra cứu hóa đơn qua menu hiển thị. Chưa thực hiện tìm kiếm.",
    }


async def preview_portal_results() -> dict:
    """Read visible invoice-table text locally for adapter discovery; never read form values."""
    if _context is None or not _context.pages:
        return {"open": False, "message": "Chưa mở trình duyệt cổng Thuế."}
    page = _context.pages[0]
    result = await page.evaluate("""() => {
      const visible = el => {
        const r = el.getBoundingClientRect(), s = getComputedStyle(el);
        return r.width > 0 && r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden';
      };
      const text = el => (el.innerText || el.textContent || '').trim().replace(/\\s+/g,' ').slice(0,500);
      const tables = Array.from(document.querySelectorAll('table,[role=grid]')).filter(visible).slice(0,15).map((table,index) => {
        const headers = Array.from(table.querySelectorAll('thead th,[role=columnheader]')).map(text).filter(Boolean);
        const rows = Array.from(table.querySelectorAll('tbody tr,[role=row]')).filter(visible).slice(0,8).map(row =>
          Array.from(row.querySelectorAll('td,[role=gridcell]')).map(text).filter((v,i,a) => i < 40)
        );
        return {index, headers, rowCount: table.querySelectorAll('tbody tr,[role=row]').length, sampleRows: rows};
      });
      const pageControls = Array.from(document.querySelectorAll('button,[role=button],a')).filter(visible).map(el => ({
        text:text(el), ariaLabel:el.getAttribute('aria-label') || '', title:el.getAttribute('title') || '',
        disabled:!!el.disabled
      })).filter(x => /next|previous|prev|sau|trước|tiếp|đầu|cuối|[0-9]/i.test(x.text+' '+x.ariaLabel+' '+x.title)).slice(0,60);
      return {title:document.title, url:location.origin+location.pathname, tables, pageControls};
    }""")
    return {"open": True, "preview": result, "note": "Chỉ đọc tối đa 8 dòng mẫu đang hiển thị trong bảng; không thao tác tra cứu, không đọc mật khẩu/OTP/cookie."}


async def fill_incoming_search(page, date_from: str, date_to: str) -> dict:
    """Điền ngày và bấm Tìm kiếm, chỉ trong form mua vào (form có #nbmst)."""
    from datetime import date
    if len(split_date_range(date_from, date_to)) != 1:
        raise ValueError("Mỗi lượt tra cứu tối đa 3 tháng")

    def fail(reason: str, message: str) -> dict:
        return {"ok": False, "reason": reason, "message": message}

    seller = page.locator("#nbmst:visible")
    if not await seller.count():
        tab = page.get_by_text(re.compile("hóa đơn điện tử mua vào", re.IGNORECASE)).first
        if await tab.count() and await tab.is_visible():
            await tab.click()
            await page.wait_for_timeout(500)
    if await seller.count() != 1:
        return fail("FORM_NOT_FOUND", "Không xác định được form mua vào; hãy mở tab tra cứu hóa đơn mua vào.")

    # IDs trùng giữa hai tab, nên mọi thao tác phải nằm trong form chứa #nbmst.
    form = seller.locator("xpath=ancestor::*[.//input[@placeholder='Chọn thời điểm'] and .//button[contains(., 'Tìm kiếm')]][1]")
    dates = form.locator('input[placeholder="Chọn thời điểm"]:visible')
    if await form.locator("#nmmst").count() or await dates.count() != 2:
        return fail("FORM_AMBIGUOUS", "Cấu trúc form khác dự kiến; chưa bấm tìm kiếm.")

    for index, iso in enumerate((date_from, date_to)):
        wanted = date.fromisoformat(iso).strftime("%d/%m/%Y")
        field = dates.nth(index)
        await field.click()
        popup = page.locator(".ant-calendar-input:visible, .ant-calendar-picker-container input:visible")
        await page.wait_for_timeout(300)
        target = popup.last if await popup.count() else field
        try:
            await target.fill(wanted, timeout=4000)
            await target.press("Enter")
        except Exception:
            return fail("DATE_NOT_EDITABLE", "Không nhập được ngày; chưa bấm tìm kiếm.")
        await page.wait_for_timeout(300)
        if await field.input_value() != wanted:
            return fail("DATE_NOT_APPLIED", f"Cổng chưa nhận ngày {wanted}; chưa bấm tìm kiếm.")

    await form.get_by_role("button", name=re.compile(r"^\\s*Tìm kiếm\\s*$")).click()
    await page.wait_for_timeout(PORTAL_MIN_ACTION_INTERVAL_SECONDS * 1000)
    return {"ok": True, "message": "Đã bấm Tìm kiếm ở form mua vào. Hãy kiểm tra kết quả trên cổng."}


async def search_incoming_invoices(date_from: str, date_to: str) -> dict:
    if _context is None or not _context.pages:
        return {"ok": False, "reason": "NO_BROWSER", "message": "Chưa mở phiên trình duyệt cổng Thuế."}
    page = _context.pages[0]
    if "hoadondientu.gdt.gov.vn/tra-cuu/" not in page.url:
        return {"ok": False, "reason": "NOT_SEARCH_PAGE", "message": "Hãy mở trang Tra cứu hóa đơn trước."}
    async with _lock:
        return await fill_incoming_search(page, date_from, date_to)
