"""
Tests del parser de Google Maps.

Estrategia: en lugar de depender de la red, cargamos en una página real de
Playwright (page.set_content) fragmentos HTML que reproducen los atributos
ESTABLES del panel de detalle (data-item-id, aria-label, role, jsaction).
Así se valida que parse_detail extrae los datos con los selectores robustos,
sin tocar Google ni clases CSS.
"""

import pytest

from app.scraper.browser import BrowserManager
from app.scraper.maps.parser import _first_number, _strip_prefix, parse_detail


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
async def page():
    await BrowserManager.start()
    p = await BrowserManager.new_page()
    yield p
    await p.close()
    await BrowserManager.stop()


# HTML mínimo que imita el panel de detalle con TODOS los campos presentes.
FULL_PANEL = """
<div role="main" aria-label="Sal e Brasa Coapa">
  <h1>Sal e Brasa Coapa</h1>
  <div>
    <span aria-hidden="true">4.8</span>
    <span role="img" aria-label="4.8 estrellas"></span>
    <span role="img" aria-label="1,299 opiniones">(1,299)</span>
  </div>
  <button jsaction="pane.rating.category">Restaurante</button>
  <button data-item-id="phone:tel:+525598946605"
          aria-label="Teléfono: +52 55 9894 6605"></button>
  <a data-item-id="authority" href="https://salebrasamexico.com/">salebrasamexico.com</a>
  <button data-item-id="address"
          aria-label="Dirección: Canal de Miramontes 2796, Coapa, Coyoacán, CDMX"></button>
  <button data-item-id="oloc"
          aria-label="Plus Code: 8V8G+85 Ciudad de México, Cd. de México"></button>
</div>
"""


# ── parse_detail: caso completo ───────────────────────────────────────────────

async def test_parse_detail_full(page):
    await page.set_content(FULL_PANEL)
    data = await parse_detail(page)

    assert data is not None
    assert data["commercial_name"] == "Sal e Brasa Coapa"
    # El teléfono sale del data-item-id, no de la clase ni de texto frágil
    assert data["main_phone"] == "+525598946605"
    assert data["website"] == "https://salebrasamexico.com/"

    meta = data["company_metadata"]
    assert meta["address"] == "Canal de Miramontes 2796, Coapa, Coyoacán, CDMX"
    assert meta["rating"] == 4.8
    assert meta["reviews_count"] == 1299
    assert meta["category"] == "Restaurante"
    assert meta["plus_code"] == "8V8G+85 Ciudad de México, Cd. de México"


# ── parse_detail: sin nombre -> None ──────────────────────────────────────────

async def test_parse_detail_sin_nombre_retorna_none(page):
    await page.set_content('<div role="main"><p>sin titulo</p></div>')
    assert await parse_detail(page) is None


# ── parse_detail: solo nombre, campos opcionales ausentes ─────────────────────

async def test_parse_detail_campos_opcionales_none(page):
    await page.set_content('<div role="main"><h1>Negocio Sin Datos</h1></div>')
    data = await parse_detail(page)

    assert data["commercial_name"] == "Negocio Sin Datos"
    assert data["main_phone"] is None
    assert data["website"] is None
    meta = data["company_metadata"]
    assert meta["address"] is None
    assert meta["rating"] is None
    assert meta["reviews_count"] is None
    assert meta["category"] is None
    assert meta["plus_code"] is None


# ── parse_detail: negocio sin web (caso real frecuente) ───────────────────────

async def test_parse_detail_sin_web(page):
    html = """
    <div role="main" aria-label="Taquería X">
      <h1>Taquería X</h1>
      <span role="img" aria-label="4.5 estrellas"></span>
      <span role="img" aria-label="320 opiniones"></span>
      <button data-item-id="phone:tel:+525511112222"></button>
    </div>
    """
    await page.set_content(html)
    data = await parse_detail(page)

    assert data["website"] is None
    assert data["main_phone"] == "+525511112222"
    assert data["company_metadata"]["rating"] == 4.5
    assert data["company_metadata"]["reviews_count"] == 320


# ── Helpers puros ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw,esperado", [
    ("Dirección: Calle 8 4314, Azcapotzalco", "Calle 8 4314, Azcapotzalco"),
    ("Plus Code: 8V8G+85 Ciudad de México", "8V8G+85 Ciudad de México"),
    (None, None),
    ("", None),
    ("sin prefijo de etiqueta", "sin prefijo de etiqueta"),
])
def test_strip_prefix(raw, esperado):
    assert _strip_prefix(raw) == esperado


@pytest.mark.parametrize("label,as_int,esperado", [
    ("4.8 estrellas", False, 4.8),
    ("1,299 opiniones", True, 1299),
    ("5 opiniones", True, 5),
    ("4,5 estrellas", False, 4.5),   # coma decimal (locale es)
    (None, False, None),
    ("sin numeros", True, None),
])
def test_first_number(label, as_int, esperado):
    assert _first_number(label, as_int=as_int) == esperado
