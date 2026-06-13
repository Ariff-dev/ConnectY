# ConnectY

API de generación de prospectos (B2B lead-gen) que **scrapea Google Maps** y
guarda cada negocio encontrado como un cliente potencial en PostgreSQL.

El usuario lanza una búsqueda (nicho + ubicación), el scraper recorre todos los
resultados de Maps sin límite y persiste cada ficha con sus datos de contacto y
metadatos. La arquitectura está lista para sumar más fuentes (LinkedIn, etc.).

---

## Stack

| Capa        | Tecnología                                  |
|-------------|---------------------------------------------|
| API         | FastAPI (async)                             |
| Scraping    | Playwright (Chromium)                       |
| Base datos  | PostgreSQL 16 + SQLAlchemy 2 (async/asyncpg)|
| Migraciones | Alembic                                     |
| Tests       | pytest + pytest-asyncio                     |
| Entorno     | Docker Compose                              |

---

## Arranque rápido (Docker)

```bash
cp .env.example .env          # ajusta credenciales si hace falta
docker compose up -d --build  # levanta app (:8000) + postgres (:5432)
```

- API: `http://localhost:8000/api/v1`
- Swagger interactivo: `http://localhost:8000/docs`

El servicio `app` monta `./app`, `./tests` y `./pytest.ini` como volúmenes y
corre uvicorn con `--reload`: **los cambios de código se reflejan sin rebuild**.
Para producción se quitan `volumes`/`command` del `docker-compose.yml` y se usa
el código horneado en la imagen.

### Migraciones

```bash
docker compose exec app alembic upgrade head      # aplicar
docker compose exec app alembic revision --autogenerate -m "mensaje"
```

---

## Uso de la API

Flujo típico (detalle completo en [`docs/api.md`](docs/api.md)):

```bash
# 1. Fuentes disponibles
curl http://localhost:8000/api/v1/scraping/sources

# 2. Lanzar un scraping (responde 202 al instante; corre en background)
curl -X POST http://localhost:8000/api/v1/scraping/scrape \
  -H "Content-Type: application/json" \
  -d '{"source_id":1,"keyword":"restaurantes","city":"Coapa","state":"CDMX"}'

# 3. Consultar progreso y resultados
curl http://localhost:8000/api/v1/scraping/jobs/{job_id}
```

| Método | Ruta                         | Descripción                              |
|--------|------------------------------|------------------------------------------|
| GET    | `/scraping/sources`          | Catálogo de fuentes                      |
| POST   | `/scraping/scrape`           | Inicia un job (background), responde 202 |
| GET    | `/scraping/jobs`             | Historial de jobs                        |
| GET    | `/scraping/jobs/{id}`        | Job + prospectos + contactos             |
| GET    | `/health`                    | Healthcheck                              |

---

## Arquitectura

```
app/
├── main.py                 # FastAPI + lifespan (arranca/cierra el navegador)
├── config.py               # Settings (env vars): DB y toggles del navegador
├── database.py             # Engine async, sessionmaker, Base
├── api/v1/
│   ├── router.py           # Agrega los routers de la v1
│   └── endpoints/          # health.py, scraping.py
├── models/                 # Tablas SQLAlchemy (ver "Base de datos")
├── schemas/                # Pydantic (Create / Response)
├── repositories/           # Acceso a datos (CRUD por entidad)
├── services/
│   └── scraping_service.py # Orquesta: crea job → corre scraper → persiste
└── scraper/
    ├── browser.py          # BrowserManager (Playwright singleton)
    ├── base.py             # BaseScraper (interfaz abstracta)
    ├── maps/               # Scraper de Google Maps (ver abajo)
    └── niches/generic.py   # Scraper genérico de respaldo
```

### El scraper de Google Maps (`app/scraper/maps/`)

| Archivo             | Rol                                                            |
|---------------------|----------------------------------------------------------------|
| `builder.py`        | Construye la query y la URL de búsqueda desde nicho+ubicación   |
| `scraper.py`        | Navega, hace scroll del feed, recopila fichas y extrae cada una |
| `parser.py`         | Extrae los datos de cada panel de detalle                       |
| `selector_probe.py` | Herramienta de diagnóstico de selectores (ver abajo)            |

**Selectores robustos.** El scraper **no usa clases CSS** (Google las
autogenera y rota, lo que rompía la extracción). Se ancla a atributos
semánticos estables:

| Dato            | Ancla                                              |
|-----------------|----------------------------------------------------|
| nombre          | `div[role="main"] h1`                              |
| teléfono        | `button[data-item-id^="phone:tel:"]` (trae el nº)  |
| sitio web       | `a[data-item-id="authority"]`                      |
| dirección       | `button[data-item-id="address"]` → `aria-label`    |
| categoría       | `button[jsaction*="category"]`                     |
| rating / reseñas| `[role="img"][aria-label*="estrella"/"opinion"]`   |
| plus code       | `button[data-item-id="oloc"]`                      |

Si Google rediseña el panel y algo deja de extraerse, corre el probe para
redescubrir los selectores sobre HTML real:

```bash
docker compose exec app python -m app.scraper.maps.selector_probe \
  "restaurantes coapa cdmx" --max 3
# Vuelca HTML a app/scraper/maps/_debug/ y reporta qué selector matchea cada campo.
# Local con ventana visible:  ... --headed
```

### Ver el navegador en acción

Por defecto el scraping es headless. Para ver la ventana, corre la app
**localmente** (Docker no tiene pantalla) con estas variables en `.env`:

```env
MAPS_HEADLESS=false
MAPS_SLOW_MO=300   # opcional: ralentiza para alcanzar a ver
```

```bash
MAPS_HEADLESS=false uvicorn app.main:app --reload
```

---

## Base de datos

```
scraping_sources ──< scraping_jobs ──< companies ──< company_contacts
```

| Tabla              | Qué guarda                                                        |
|--------------------|-------------------------------------------------------------------|
| `scraping_sources` | Catálogo de fuentes (`google_maps`, `linkedin`). Semilla fija.    |
| `scraping_jobs`    | Cada ejecución: estado (`pending/running/done/failed`), `total_found`, `search_params`. |
| `companies`        | **Cada cliente/prospecto.** Una ficha de Maps = una fila.         |
| `company_contacts` | Personas dentro de una empresa (para LinkedIn: decisores, etc.).  |

`companies` combina columnas estructuradas (`commercial_name`, `website`,
`main_phone`, `main_email`, `country`) con un JSONB flexible `company_metadata`
para datos variables por fuente:

```json
{
  "address": "Canal de Miramontes 2796, Coyoacán, CDMX",
  "rating": 4.8,
  "reviews_count": 1299,
  "category": "Restaurante",
  "plus_code": "8V8G+85 Ciudad de México"
}
```

Índices: único parcial en `main_email` (solo cuando no es NULL), GIN sobre
`company_metadata` y B-tree sobre `commercial_name`.

> **Limitación conocida — duplicados.** La única dedup es por `main_email`, pero
> Google Maps no expone email, así que repetir una búsqueda inserta empresas
> duplicadas. Pendiente: deduplicar por `main_phone` (índice único parcial +
> upsert en `create_with_contacts`).

> **Scaffolding legacy.** `models/client.py`, `repositories/client_repository.py`
> y `schemas/client.py` son de una iteración previa (`Client`/`clients`), sin
> migración ni uso actual. Conservados como referencia; el modelo vigente es
> `Company`.

---

## Tests

```bash
docker compose exec app pytest -q          # toda la suite
docker compose exec app pytest tests/test_scraper/test_parser.py -q
```

Cobertura actual: parser de Maps contra HTML real (`page.set_content`), helpers
de limpieza/parseo y el manejo de fechas del repositorio. `pytest.ini` fija
`asyncio_mode = auto`.

---

## Variables de entorno

| Variable        | Default                          | Descripción                               |
|-----------------|----------------------------------|-------------------------------------------|
| `APP_NAME`      | `ConnectY`                       | Nombre de la app                          |
| `DEBUG`         | `false`                          | Activa el echo SQL de SQLAlchemy          |
| `DATABASE_URL`  | `postgresql+asyncpg://...`       | Conexión a Postgres (asyncpg)             |
| `MAPS_HEADLESS` | `true`                           | `false` muestra el navegador (solo local) |
| `MAPS_SLOW_MO`  | `0`                              | ms de pausa entre acciones del navegador  |
