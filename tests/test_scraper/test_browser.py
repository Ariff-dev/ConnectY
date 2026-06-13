import pytest

from app.scraper.browser import BrowserManager


@pytest.mark.asyncio
async def test_browser_lifecycle():
    await BrowserManager.start()
    page = await BrowserManager.new_page()
    assert page is not None
    await page.close()
    await BrowserManager.stop()
