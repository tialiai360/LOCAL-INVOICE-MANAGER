from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from playwright.async_api import BrowserContext, async_playwright

from .core import CONFIG_DIR

PORTAL_URL = "https://hoadondientu.gdt.gov.vn/"
_context: BrowserContext | None = None
_playwright: Any = None
_lock = asyncio.Lock()


async def open_portal() -> dict:
    """Open a visible, persistent browser. Login and CAPTCHA remain user-controlled."""
    global _context, _playwright
    async with _lock:
        if _context is not None:
            try:
                pages = _context.pages
                if pages:
                    return {"open": True, "url": pages[0].url, "reused": True}
            except Exception:
                _context = None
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
            return {"open": True, "url": page.url, "reused": False}
        except Exception:
            if _context is not None:
                await _context.close()
                _context = None
            if _playwright is not None:
                await _playwright.stop()
                _playwright = None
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
