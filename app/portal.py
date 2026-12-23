from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from playwright.async_api import BrowserContext, async_playwright

from .core import CONFIG_DIR

PORTAL_URL = "https://hoadondientu.gdt.gov.vn/"
_context: BrowserContext | None = None
_playwright: Any = None
_lock = asyncio.Lock()


async def _dismiss_blocking_notice(page) -> bool:
    """Close the first-load anti-fraud announcement using its own close control."""
    pattern = re.compile(r"CỤC THUẾ THÔNG BÁO|Giả mạo ứng dụng ngành Thuế", re.IGNORECASE)
    notice = page.get_by_text(pattern).first
    try:
        await notice.wait_for(state="visible", timeout=8000)
    except Exception:
        return False

    # The portal's announcement is not guaranteed to use an ARIA dialog.
    # Find the visible notice text, walk up its overlay ancestors, then click
    # only a close control contained by that overlay.
    for _ in range(3):
        try:
            closed = await page.evaluate("""() => {
              const visible = el => {
                const r = el.getBoundingClientRect(), s = getComputedStyle(el);
                return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                  s.visibility !== 'hidden' && Number(s.opacity || 1) > 0;
              };
              const norm = s => (s || '').replace(/\\s+/g, ' ').trim();
              const leaf = [...document.querySelectorAll('body *')].find(el =>
                visible(el) && el.children.length === 0 &&
                /CỤC THUẾ THÔNG BÁO|Giả mạo ứng dụng ngành Thuế/i.test(norm(el.textContent))
              );
              if (!leaf) return false;
              let node = leaf;
              for (let depth = 0; node && depth < 12; depth++, node = node.parentElement) {
                const r = node.getBoundingClientRect();
                if (r.width < 350 || r.height < 150) continue;
                const controls = [...node.querySelectorAll('button,a,[role=button],[aria-label],[title],[class*=close i]')];
                const close = controls.find(el => {
                  if (!visible(el)) return false;
                  const label = norm((el.getAttribute('aria-label') || '') + ' ' +
                    (el.getAttribute('title') || '') + ' ' + (el.className || '') + ' ' +
                    el.textContent);
                  const cr = el.getBoundingClientRect();
                  const nearTopRight = cr.right > r.right - 100 && cr.top < r.top + 100;
                  return /close|đóng|modal-close|dialog-close/i.test(label) ||
                    (/^(×|✕|x)$/i.test(norm(el.textContent)) && nearTopRight) ||
                    (nearTopRight && /close/i.test(String(el.className || '')));
                });
                if (close) {
                  close.click();
                  return true;
                }
              }
              return false;
            }""")
            if closed:
                await notice.wait_for(state="hidden", timeout=5000)
                return True
        except Exception:
            pass
        await page.wait_for_timeout(500)
    return False


async def _show_login_form(page) -> bool:
    """Open and confirm the visible login modal; never fill credentials or CAPTCHA."""
    password = page.locator('input[type="password"]:visible').first
    if await password.count():
        return True

    # Dismiss the blocking first-load anti-fraud notice before clicking login.
    await _dismiss_blocking_notice(page)

    # Prefer the actual navigation link/button. The previous text regex had
    # an over-escaped whitespace pattern and could never match the label.
    candidates = [
        page.get_by_role("link", name="Đăng nhập", exact=True),
        page.get_by_role("button", name="Đăng nhập", exact=True),
        page.locator("a,button,[role=button]").filter(
            has_text=re.compile(r"^\s*Đăng nhập\s*$", re.IGNORECASE)
        ),
    ]
    for locator in candidates:
        try:
            target = locator.first
            if await target.count() and await target.is_visible():
                await target.click(timeout=5000)
                break
        except Exception:
            continue

    try:
        await password.wait_for(state="visible", timeout=10000)
        return True
    except Exception:
        return False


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
      return {title:document.title, url:location.origin + location.pathname, inputs, buttons, tables, links, pagination};
    }""")
    return {"open": True, "structure": structure}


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
