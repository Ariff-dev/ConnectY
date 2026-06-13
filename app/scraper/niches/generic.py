from app.scraper.base import BaseScraper
from app.scraper.browser import BrowserManager


class GenericScraper(BaseScraper):
    async def scrape(self) -> list[dict]:
        page = await BrowserManager.new_page()
        await page.goto(self.url)
        title = await page.title()
        await page.close()
        return [{"name": title, "email": None, "phone": None, "extra_data": None}]
