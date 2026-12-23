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
    """Return UI structure only; never collect input values, cookies, or invoice contents."""
    if _context is None:
        return {"open": False, "message": "Chưa mở trình duyệt cổng Thuế."}
    pages = _context.pages
    if not pages:
        return {"open": False, "message": "Không còn tab cổng Thuế đang mở."}
    page = pages[0]
    structure = await page.evaluate("""() => ({
      title: document.title,
      url: location.href,
      inputs: Array.from(document.querySelectorAll('input,select,textarea')).slice(0,80).map(el => ({
        tag: el.tagName.toLowerCase(),
        type: el.getAttribute('type') || '',
        name: el.getAttribute('name') || '',
        id: el.id || '',
        placeholder: el.getAttribute('placeholder') || '',
        ariaLabel: el.getAttribute('aria-label') || ''
      })),
      buttons: Array.from(document.querySelectorAll('button,[role=button]')).slice(0,100).map(el =>
        (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0,120)
      ).filter(Boolean),
      links: Array.from(document.querySelectorAll('a[href]')).slice(0,100).map(el => ({
        text: (el.innerText || '').trim().slice(0,100),
        href: el.getAttribute('href') || ''
      }))
    })""")
    return {"open": True, "structure": structure}
