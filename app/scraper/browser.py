from playwright.async_api import Browser, Playwright, async_playwright

from app.config import settings

# Locale fijo: Google rinde los aria-label en español de México, de los que
# dependen los selectores robustos del parser (estrellas/opiniones/dirección).
LOCALE = "es-MX"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class BrowserManager:
    _playwright: Playwright | None = None
    _browser: Browser | None = None

    @classmethod
    async def start(cls):
        cls._playwright = await async_playwright().start()
        cls._browser = await cls._playwright.chromium.launch(
            headless=settings.maps_headless,
            slow_mo=settings.maps_slow_mo,
        )

    @classmethod
    async def stop(cls):
        if cls._browser:
            await cls._browser.close()
        if cls._playwright:
            await cls._playwright.stop()

    @classmethod
    async def new_page(cls):
        if not cls._browser:
            raise RuntimeError("Browser not initialized. Call BrowserManager.start() first.")
        context = await cls._browser.new_context(locale=LOCALE, user_agent=USER_AGENT)
        return await context.new_page()
