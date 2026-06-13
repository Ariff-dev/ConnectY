"""
MapsScraper — scraper de Google Maps sin límite de resultados.

Flujo:
    1. Navegar a la URL de búsqueda
    2. Aceptar cookies si aparece el diálogo
    3. Esperar el panel de resultados (div[role="feed"])
    4. Hacer scroll en el panel hasta que no carguen más resultados
    5. Recopilar los links de cada resultado
    6. Navegar al detalle de cada uno y extraer datos
    7. Retornar lista de dicts compatible con CompanyCreate
"""

import asyncio
import logging

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from app.scraper.base import BaseScraper
from app.scraper.browser import BrowserManager
from app.scraper.maps.builder import LocationQuery
from app.scraper.maps.parser import parse_detail

logger = logging.getLogger(__name__)

# Selectores robustos (no dependen de clases CSS autogeneradas por Google).
FEED_SELECTOR = 'div[role="feed"]'
# Tarjeta del feed: ancla por href a una ficha de lugar, no por clase.
CARD_SELECTOR = f'{FEED_SELECTOR} a[href*="/maps/place/"]'
# Fin de lista: cualquier nodo cuyo aria-label/texto indique el final.
END_OF_LIST_SELECTOR = f"{FEED_SELECTOR} span"
END_OF_LIST_TEXT = "llegaste al final"
# Panel de detalle: role="main" + su h1 (único título del panel).
DETAIL_PANEL_SELECTOR = 'div[role="main"] h1'


class MapsScraper(BaseScraper):

    def __init__(self, query: LocationQuery):
        super().__init__(url=query.as_url())
        self.query = query

    async def scrape(self) -> list[dict]:
        page = await BrowserManager.new_page()
        results = []

        try:
            logger.info("Navegando a: %s", self.url)
            await page.goto(self.url, wait_until="domcontentloaded", timeout=30_000)

            await self._accept_cookies(page)

            logger.info("Esperando panel de resultados...")
            await page.wait_for_selector(FEED_SELECTOR, timeout=15_000)

            logger.info("Scrolleando para cargar todos los resultados...")
            await self._scroll_until_end(page)

            # Recopilar todos los hrefs antes de navegar (dedup preservando orden:
            # cada tarjeta puede tener más de un <a> al mismo lugar)
            cards = await page.query_selector_all(CARD_SELECTOR)
            seen: set[str] = set()
            hrefs: list[str] = []
            for c in cards:
                h = await c.get_attribute("href")
                if h and h not in seen:
                    seen.add(h)
                    hrefs.append(h)
            logger.info("Tarjetas encontradas en el panel: %d", len(hrefs))

            if not hrefs:
                logger.warning("No se encontraron tarjetas con selector '%s'. Revisar selector.", CARD_SELECTOR)

            # Extraer detalle de cada resultado
            for i, href in enumerate(hrefs, 1):
                logger.info("Extrayendo %d/%d: %s", i, len(hrefs), href[:80])
                data = await self._extract_place(page, href)
                if data:
                    logger.info("  → %s", data.get("commercial_name", "sin nombre"))
                    results.append(data)
                else:
                    logger.warning("  → sin datos (timeout o selector no encontrado)")

        except Exception as exc:
            logger.error("Error en scrape(): %s", exc, exc_info=True)
            raise

        finally:
            await page.close()

        logger.info("Scraping finalizado. Total extraídos: %d", len(results))
        return results

    async def _accept_cookies(self, page: Page) -> None:
        """Cierra el diálogo de cookies de Google si aparece."""
        try:
            btn = await page.wait_for_selector(
                'button[aria-label*="Accept"], button[aria-label*="Aceptar"]',
                timeout=4_000,
            )
            if btn:
                await btn.click()
                await asyncio.sleep(0.5)
                logger.info("Diálogo de cookies cerrado")
        except PlaywrightTimeout:
            pass

    async def _scroll_until_end(self, page: Page) -> None:
        """
        Scrollea el panel de resultados hasta que Google indique fin de lista
        o tres intentos consecutivos no produzcan nuevos resultados.
        """
        no_change_streak = 0
        previous_count = 0
        scroll_round = 0

        while True:
            feed = await page.query_selector(FEED_SELECTOR)
            if not feed:
                break

            await page.evaluate("(el) => el.scrollTop = el.scrollHeight", feed)
            await asyncio.sleep(1.5)
            scroll_round += 1

            # Verificar mensaje de fin de lista
            end_spans = await page.query_selector_all(END_OF_LIST_SELECTOR)
            for span in end_spans:
                text = (await span.inner_text()).lower()
                if END_OF_LIST_TEXT in text or "you've reached the end" in text:
                    logger.info("Fin de lista detectado tras %d scrolls", scroll_round)
                    return

            cards = await page.query_selector_all(CARD_SELECTOR)
            current_count = len(cards)
            logger.info("Scroll %d — tarjetas cargadas: %d", scroll_round, current_count)

            if current_count == previous_count:
                no_change_streak += 1
                if no_change_streak >= 3:
                    logger.info("Sin nuevos resultados tras 3 intentos — fin de scroll")
                    return
            else:
                no_change_streak = 0

            previous_count = current_count

    async def _extract_place(self, page: Page, href: str) -> dict | None:
        """Navega al detalle del lugar y extrae sus datos."""
        try:
            await page.goto(href, wait_until="domcontentloaded", timeout=20_000)
            await page.wait_for_selector(DETAIL_PANEL_SELECTOR, timeout=10_000)
            return await parse_detail(page)
        except PlaywrightTimeout:
            logger.warning("Timeout al cargar: %s", href[:80])
            return None
