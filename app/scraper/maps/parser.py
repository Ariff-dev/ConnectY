"""
parse_detail — extrae los datos de un negocio desde el panel de detalle
de Google Maps (el panel que se abre al hacer click en un resultado).

IMPORTANTE — selectores robustos:
    Este parser NO usa clases CSS (hfpxzc, fontHeadlineLarge, F7nice, DkEaL...)
    porque Google las autogenera y las rota, lo que rompía el scraper y dejaba
    "0 extraídos". En su lugar se ancla a atributos semánticos estables:
        - data-item-id : Google lo asigna por significado (phone:tel, address,
                         authority, oloc). El de teléfono incluso trae el número.
        - aria-label   : texto accesible que además contiene el dato.
        - role         : roles ARIA (main, img).
        - jsaction     : nombre de la acción (category...).
    Los selectores fueron descubiertos y validados con selector_probe.py.

Todos los campos son opcionales: si el selector no existe, el campo queda None
en lugar de lanzar error.

El dict resultante es compatible con CompanyCreate:
    {
        "commercial_name": str,
        "main_phone": str | None,
        "website": str | None,
        "company_metadata": {
            "address": str | None,
            "rating": float | None,
            "reviews_count": int | None,
            "category": str | None,
            "plus_code": str | None,
        }
    }
"""

import re

from playwright.async_api import Page

# El contenedor del detalle: role="main" con aria-label == nombre del negocio.
# Es el ancla más estable de toda la página.
DETAIL_PANEL = 'div[role="main"]'


async def parse_detail(page: Page) -> dict | None:
    """
    Lee el panel de detalle activo en la página.
    Retorna None si no puede leer el nombre (resultado inválido).
    """

    async def inner_text(selector: str) -> str | None:
        el = await page.query_selector(selector)
        if el:
            text = (await el.inner_text()).strip()
            return text or None
        return None

    async def attr(selector: str, attribute: str) -> str | None:
        el = await page.query_selector(selector)
        if el:
            val = await el.get_attribute(attribute)
            return (val or "").strip() or None
        return None

    # Nombre del negocio — campo obligatorio. Único h1 del panel.
    name = await inner_text(f"{DETAIL_PANEL} h1")
    if not name:
        return None

    # Teléfono: el data-item-id YA trae el número -> "phone:tel:+525579777775".
    phone_raw = await attr('button[data-item-id^="phone:tel:"]', "data-item-id")
    phone = phone_raw.split("phone:tel:")[-1].strip() if phone_raw else None

    # Sitio web: data-item-id="authority" es el link oficial del negocio.
    website = await attr('a[data-item-id="authority"]', "href")

    # Dirección: data-item-id="address"; el dato va en aria-label ("Dirección: ...").
    address = _strip_prefix(await attr('button[data-item-id="address"]', "aria-label"))

    # Categoría: botón con jsaction de categoría ("Restaurante mexicano").
    category = await inner_text('button[jsaction*="category"]')

    # Rating: span role="img" con aria-label "4.8 estrellas".
    rating = _first_number(
        await attr(f'{DETAIL_PANEL} [role="img"][aria-label*="estrella"]', "aria-label")
    )

    # Reseñas: otro span role="img" con aria-label "1,299 opiniones".
    reviews_count = _first_number(
        await attr(f'{DETAIL_PANEL} [role="img"][aria-label*="opinion" i]', "aria-label"),
        as_int=True,
    )

    # Plus code: data-item-id="oloc" ("Plus Code: 8V8G+85 ...").
    plus_code = _strip_prefix(await attr('button[data-item-id="oloc"]', "aria-label"))

    return {
        "commercial_name": name,
        "main_phone": phone,
        "website": website,
        "company_metadata": {
            "address": address,
            "rating": rating,
            "reviews_count": reviews_count,
            "category": category,
            "plus_code": plus_code,
        },
    }


def _strip_prefix(raw: str | None) -> str | None:
    """Quita el prefijo de la etiqueta: 'Dirección: Calle 8...' -> 'Calle 8...'."""
    if not raw:
        return None
    return re.sub(r"^[^:]+:\s*", "", raw).strip() or None


def _first_number(label: str | None, as_int: bool = False):
    """Primer número del aria-label. '4.8 estrellas'->4.8 ; '1,299 opiniones'->1299."""
    if not label:
        return None
    m = re.search(r"[\d.,]+", label)
    if not m:
        return None
    try:
        if as_int:
            return int(re.sub(r"[.,]", "", m.group()))
        return float(m.group().replace(",", "."))
    except ValueError:
        return None
