from abc import ABC, abstractmethod


class BaseScraper(ABC):
    def __init__(self, url: str):
        self.url = url

    @abstractmethod
    async def scrape(self) -> list[dict]:
        """Return a list of client dicts with keys: name, email, phone, extra_data."""
