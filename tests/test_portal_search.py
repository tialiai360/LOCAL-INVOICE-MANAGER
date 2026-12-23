import asyncio
import os

import pytest
from playwright.async_api import async_playwright

from app import portal

FORM = """<div class="pane"><input id="{mst}">
<input placeholder="Chọn thời điểm"><input placeholder="Chọn thời điểm">
<button onclick="window.clicked='{mst}'">Tìm kiếm</button></div>"""


def test_search_only_touches_incoming_form():
    async def run():
        async with async_playwright() as p:
            try:
                browser = await p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"), args=["--no-sandbox"])
            except Exception:
                pytest.skip("Chưa cài Chromium")
            page = await browser.new_page()
            await page.set_content(FORM.format(mst="nmmst") + FORM.format(mst="nbmst"))
            result = await portal.fill_incoming_search(page, "2026-12-01", "2026-12-22")
            values = await page.locator("input[placeholder]").evaluate_all("els => els.map(e => e.value)")
            clicked = await page.evaluate("window.clicked")
            await browser.close()
            return result, values, clicked

    result, values, clicked = asyncio.run(run())
    assert result["ok"], result
    assert values == ["", "", "01/12/2026", "22/12/2026"]
    assert clicked == "nbmst"
