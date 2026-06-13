"""
selector_probe — herramienta de diagnóstico para descubrir selectores ROBUSTOS
del panel de detalle de Google Maps.

Motivación
----------
El scraper rompía porque `scraper.py` / `parser.py` dependen de clases CSS
autogeneradas por Google (hfpxzc, fontHeadlineLarge, F7nice, DkEaL). Google
ofusca y rota esas clases periódicamente, así que los selectores mueren solos
y todas las extracciones dan timeout (-> "0 extraídos").

Este script NO depende del resto de la app: levanta su propio Playwright,
navega una búsqueda real, abre el detalle de N negocios y para cada uno:

    1. Vuelca el HTML del panel de detalle a  _debug/place_{n}.html
    2. Corre una batería de "probes": cada campo tiene una lista de selectores
       candidatos (ROBUSTOS primero, basados en role/aria-label/data-item-id/
       jsaction; legacy con clase CSS al final solo como comparación).
    3. Reporta qué candidato matcheó primero y qué valor devolvió.
    4. Arma el registro final (commercial_name, phone, website, address...)
       usando solo los selectores robustos, para demostrar que se extrae todo.

Salida:  _debug/report.json  + un resumen legible en consola.

Uso
---
    # dentro del contenedor (recomendado, ya tiene chromium instalado):
    docker compose exec app python -m app.scraper.maps.selector_probe \
        "restaurantes coapa cdmx" --max 3

    # local:
    python -m app.scraper.maps.selector_probe "dentistas guadalajara" --max 5 --headed

El primer argumento es la query de búsqueda (texto libre, como lo escribirías
en Google Maps). Por defecto headless; usa --headed para ver el navegador.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote_plus

from playwright.async_api import (
    ElementHandle,
    Page,
    TimeoutError as PlaywrightTimeout,
    async_playwright,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("selector_probe")

DEBUG_DIR = Path(__file__).parent / "_debug"

# Locale fijo para que Google rinda etiquetas consistentes (afecta los aria-label)
LOCALE = "es-MX"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# El contenedor del detalle: role="main" con aria-label == nombre del negocio.
# Es el ancla más estable de toda la página.
DETAIL_PANEL = 'div[role="main"]'

# Link a una ficha de negocio en el feed: ancla por href, NO por clase.
PLACE_LINK = 'div[role="feed"] a[href*="/maps/place/"]'


@dataclass
class Probe:
    """
    Un campo a extraer y sus selectores candidatos en orden de preferencia.

    how: "text"  -> usa el innerText del elemento
         "attr"  -> usa el atributo indicado en `attr`
    El primer candidato que matchee y devuelva un valor no vacío gana.
    Los candidatos marcados legacy=True son los viejos (clase CSS) y solo se
    incluyen para evidenciar en el reporte que ya no matchean.
    """

    name: str
    candidates: list[tuple[str, str, str | None, bool]] = field(default_factory=list)
    # cada candidato: (selector, how, attr, is_legacy)

    def robust(self, selector: str, how: str = "text", attr: str | None = None) -> "Probe":
        self.candidates.append((selector, how, attr, False))
        return self

    def legacy(self, selector: str, how: str = "text", attr: str | None = None) -> "Probe":
        self.candidates.append((selector, how, attr, True))
        return self


def build_probes() -> list[Probe]:
    """
    Define los campos del negocio y sus selectores robustos.

    Claves de robustez usadas:
      - data-item-id : atributo semántico que Google asigna a cada fila de
                       información (phone:tel:..., address, authority, oloc...).
                       NO cambia con el rediseño visual.
      - aria-label   : texto accesible, estable y además ya contiene el dato
                       (ej. el teléfono completo).
      - role         : roles ARIA (main, img) — semántica, no estética.
      - jsaction     : binding de eventos de Google; nombra la acción
                       (category, openhours, reviewChart...) y es muy estable.
    """
    return [
        # Nombre: único h1 del panel; respaldo = aria-label del contenedor.
        Probe("commercial_name")
            .robust(f"{DETAIL_PANEL} h1", "text")
            .robust(DETAIL_PANEL, "attr", "aria-label")
            .legacy("h1.fontHeadlineLarge", "text"),

        # Teléfono: el data-item-id YA trae el número -> "phone:tel:+523312345678".
        # Es la fuente más fiable; el aria-label es respaldo.
        Probe("main_phone")
            .robust('button[data-item-id^="phone:tel:"]', "attr", "data-item-id")
            .robust('button[data-item-id^="phone:tel:"]', "attr", "aria-label")
            .robust('a[data-item-id^="phone:tel:"]', "attr", "data-item-id"),

        # Sitio web: data-item-id="authority" es el link oficial del negocio.
        Probe("website")
            .robust('a[data-item-id="authority"]', "attr", "href")
            .robust('a[aria-label*="sitio web"]', "attr", "href")
            .robust('a[aria-label*="website" i]', "attr", "href"),

        # Dirección: data-item-id="address"; el dato va en aria-label.
        Probe("address")
            .robust('button[data-item-id="address"]', "attr", "aria-label")
            .robust('[data-item-id="address"]', "attr", "aria-label"),

        # Categoría del negocio: botón con jsaction de categoría.
        Probe("category")
            .robust('button[jsaction*="category"]', "text")
            .legacy("button.DkEaL", "text"),

        # Rating: span con role="img" cuyo aria-label es "4.8 estrellas".
        Probe("rating_label")
            .robust(f'{DETAIL_PANEL} [role="img"][aria-label*="estrella"]', "attr", "aria-label")
            .robust(f'{DETAIL_PANEL} [role="img"][aria-label*="star" i]', "attr", "aria-label")
            .legacy("div.F7nice span[aria-hidden='true']", "text"),

        # Reseñas: OTRO role="img" hermano, aria-label "1,299 opiniones"
        # (es-MX usa "opiniones"; otros locales "reseñas"/"reviews").
        Probe("reviews_label")
            .robust(f'{DETAIL_PANEL} [role="img"][aria-label*="opinion" i]', "attr", "aria-label")
            .robust(f'{DETAIL_PANEL} [role="img"][aria-label*="reseñ" i]', "attr", "aria-label")
            .robust(f'{DETAIL_PANEL} [role="img"][aria-label*="review" i]', "attr", "aria-label"),

        # Plus code (ubicación codificada) — opcional pero útil.
        Probe("plus_code")
            .robust('button[data-item-id="oloc"]', "attr", "aria-label"),

        # Horario — opcional. Se ancla al estado abierto/cerrado para NO
        # confundirlo con el widget de "horarios de mayor concurrencia".
        Probe("hours")
            .robust('[jsaction*="openhours"]', "attr", "aria-label")
            .robust('[aria-label*="Abierto" i]', "attr", "aria-label")
            .robust('[aria-label*="Cerrado" i]', "attr", "aria-label"),
    ]


async def _value_of(el: ElementHandle, how: str, attr: str | None) -> str | None:
    if how == "text":
        txt = (await el.inner_text()).strip()
        return txt or None
    if how == "attr" and attr:
        val = await el.get_attribute(attr)
        return (val or "").strip() or None
    return None


async def run_probe(page: Page, probe: Probe) -> dict:
    """Evalúa todos los candidatos de un probe y devuelve el detalle del match."""
    result = {"field": probe.name, "value": None, "matched": None, "tried": []}
    for selector, how, attr, is_legacy in probe.candidates:
        entry = {"selector": selector, "how": how, "attr": attr, "legacy": is_legacy,
                 "found": False, "value": None}
        try:
            el = await page.query_selector(selector)
            if el:
                entry["found"] = True
                entry["value"] = await _value_of(el, how, attr)
        except Exception as exc:  # selector inválido, etc.
            entry["error"] = str(exc)
        result["tried"].append(entry)

        if result["value"] is None and entry["value"]:
            result["value"] = entry["value"]
            result["matched"] = {"selector": selector, "legacy": is_legacy}
    return result


def clean_phone(raw: str | None) -> str | None:
    """De 'phone:tel:+523312345678' o 'Teléfono: +52 33...' al número limpio."""
    if not raw:
        return None
    raw = raw.split("phone:tel:")[-1]
    raw = re.sub(r"^[^:]+:\s*", "", raw)  # quita prefijo "Teléfono:" / "Phone:"
    return raw.strip() or None


def parse_first_number(label: str | None, as_int: bool = False):
    """Extrae el primer número de un aria-label. '4.8 estrellas'->4.8 ; '1,299 opiniones'->1299."""
    if not label:
        return None
    m = re.search(r"[\d.,]+", label)
    if not m:
        return None
    try:
        return int(re.sub(r"[.,]", "", m.group())) if as_int else float(m.group().replace(",", "."))
    except ValueError:
        return None


def strip_label_prefix(raw: str | None) -> str | None:
    """Quita el prefijo de etiqueta: 'Dirección: Calle 8...' -> 'Calle 8...'."""
    if not raw:
        return None
    return re.sub(r"^[^:]+:\s*", "", raw).strip() or None


def build_record(probe_results: dict[str, dict]) -> dict:
    """Arma el dict final compatible con CompanyCreate usando los valores robustos."""
    return {
        "commercial_name": probe_results["commercial_name"]["value"],
        "main_phone": clean_phone(probe_results["main_phone"]["value"]),
        "website": probe_results["website"]["value"],
        "company_metadata": {
            "address": strip_label_prefix(probe_results["address"]["value"]),
            "rating": parse_first_number(probe_results["rating_label"]["value"]),
            "reviews_count": parse_first_number(probe_results["reviews_label"]["value"], as_int=True),
            "category": probe_results["category"]["value"],
            "plus_code": strip_label_prefix(probe_results["plus_code"]["value"]),
            "hours": probe_results["hours"]["value"],
        },
    }


async def accept_cookies(page: Page) -> None:
    try:
        btn = await page.wait_for_selector(
            'button[aria-label*="Accept"], button[aria-label*="Aceptar"], '
            'form[action*="consent"] button',
            timeout=4_000,
        )
        if btn:
            await btn.click()
            await asyncio.sleep(0.6)
            logger.info("Cookies aceptadas")
    except PlaywrightTimeout:
        pass


async def collect_place_hrefs(page: Page, scrolls: int) -> list[str]:
    await page.wait_for_selector('div[role="feed"]', timeout=15_000)
    feed = await page.query_selector('div[role="feed"]')
    for _ in range(scrolls):
        await page.evaluate("(el) => el.scrollTop = el.scrollHeight", feed)
        await asyncio.sleep(1.5)
    cards = await page.query_selector_all(PLACE_LINK)
    hrefs = [h for h in [await c.get_attribute("href") for c in cards] if h]
    # dedup preservando orden
    seen, out = set(), []
    for h in hrefs:
        if h not in seen:
            seen.add(h)
            out.append(h)
    return out


async def probe_place(page: Page, href: str, index: int, probes: list[Probe]) -> dict:
    await page.goto(href, wait_until="domcontentloaded", timeout=25_000)
    await page.wait_for_selector(f"{DETAIL_PANEL} h1", timeout=12_000)
    await asyncio.sleep(1.0)  # deja que terminen de pintar los botones de info

    # Volcado del HTML del panel para inspección manual
    panel = await page.query_selector(DETAIL_PANEL)
    html = await panel.evaluate("(el) => el.outerHTML") if panel else await page.content()
    dump_path = DEBUG_DIR / f"place_{index}.html"
    dump_path.write_text(html, encoding="utf-8")

    results = {}
    for probe in probes:
        results[probe.name] = await run_probe(page, probe)

    record = build_record(results)
    return {"href": href, "html_dump": str(dump_path), "probes": results, "record": record}


def print_summary(report: list[dict]) -> None:
    print("\n" + "=" * 78)
    print("RESUMEN DE SELECTORES")
    print("=" * 78)
    for i, place in enumerate(report, 1):
        rec = place["record"]
        print(f"\n[{i}] {rec.get('commercial_name') or '??? (NO SE LEYÓ EL NOMBRE)'}")
        print(f"    html: {place['html_dump']}")
        for field_name, pr in place["probes"].items():
            matched = pr["matched"]
            if matched:
                tag = "LEGACY!" if matched["legacy"] else "robusto"
                val = (pr["value"] or "")[:60]
                print(f"    ✓ {field_name:<22} [{tag}] {matched['selector']}")
                print(f"        → {val}")
            else:
                print(f"    ✗ {field_name:<22} (ningún candidato matcheó)")
    print("\n" + "=" * 78)
    print("Registro final del primer negocio (formato CompanyCreate):")
    if report:
        print(json.dumps(report[0]["record"], indent=2, ensure_ascii=False))
    print("=" * 78)


async def main() -> None:
    ap = argparse.ArgumentParser(description="Descubre selectores robustos de Google Maps")
    ap.add_argument("query", help='Búsqueda, ej: "restaurantes coapa cdmx"')
    ap.add_argument("--max", type=int, default=3, help="Cuántos negocios inspeccionar")
    ap.add_argument("--scrolls", type=int, default=2, help="Rondas de scroll en el feed")
    ap.add_argument("--headed", action="store_true", help="Mostrar el navegador")
    args = ap.parse_args()

    DEBUG_DIR.mkdir(exist_ok=True)
    url = f"https://www.google.com/maps/search/{quote_plus(args.query)}"
    probes = build_probes()
    report = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=not args.headed)
        context = await browser.new_context(locale=LOCALE, user_agent=USER_AGENT)
        page = await context.new_page()

        logger.info("Navegando: %s", url)
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        await accept_cookies(page)

        hrefs = await collect_place_hrefs(page, args.scrolls)
        logger.info("Negocios en el feed: %d (inspeccionaré %d)", len(hrefs), min(len(hrefs), args.max))

        for i, href in enumerate(hrefs[: args.max], 1):
            logger.info("Inspeccionando %d/%d", i, min(len(hrefs), args.max))
            try:
                report.append(await probe_place(page, href, i, probes))
            except PlaywrightTimeout:
                logger.warning("Timeout en %s", href[:80])
            except Exception as exc:
                logger.error("Error en %s: %s", href[:80], exc)

        await browser.close()

    (DEBUG_DIR / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info("Reporte completo en %s", DEBUG_DIR / "report.json")
    print_summary(report)


if __name__ == "__main__":
    asyncio.run(main())
