# ConnectY — API Reference

Documentación para el equipo de frontend.  
Base URL: `http://localhost:8000/api/v1`

> Documentación interactiva (Swagger): `http://localhost:8000/docs`

---

## Flujo general

```
1. GET /scraping/sources        → obtener fuentes disponibles (google_maps, linkedin)
2. POST /scraping/scrape        → iniciar scraping con una fuente + nicho
3. GET /scraping/jobs           → listar historial de búsquedas
4. GET /scraping/jobs/{id}      → ver resultados completos de una búsqueda
```

---

## Endpoints

### 1. Obtener fuentes disponibles

Devuelve el catálogo de sitios desde los que se puede hacer scraping.
Usar para poblar el selector en el frontend.

```
GET /scraping/sources
```

**Respuesta `200`**
```json
[
  { "id": 1, "source_name": "google_maps" },
  { "id": 2, "source_name": "linkedin" }
]
```

---

### 2. Iniciar scraping

Crea un job de scraping y lo ejecuta. Devuelve el job con su estado final.

```
POST /scraping/scrape
Content-Type: application/json
```

**Body**
```json
{
  "source_id": 1,
  "niche": "restaurantes cdmx",
  "target_url": "https://www.google.com/maps/search/restaurantes+cdmx"
}
```

| Campo | Tipo | Descripción |
|---|---|---|
| `source_id` | `int` | ID de la fuente (obtenido de `/sources`) |
| `niche` | `string` | Término de búsqueda ingresado por el usuario |
| `target_url` | `string` | URL de entrada para el scraper |

**Respuesta `200`**
```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "source_id": 1,
  "niche": "restaurantes cdmx",
  "target_url": "https://www.google.com/maps/search/restaurantes+cdmx",
  "status": "done",
  "total_found": 12,
  "error_message": null,
  "started_at": "2026-06-11T18:00:00Z",
  "finished_at": "2026-06-11T18:00:45Z"
}
```

**Valores posibles de `status`**

| Valor | Significado |
|---|---|
| `pending` | En cola, aún no inició |
| `running` | Ejecutándose |
| `done` | Finalizado correctamente |
| `failed` | Falló — revisar `error_message` |

---

### 3. Historial de jobs

Lista todos los jobs ordenados del más reciente al más antiguo.

```
GET /scraping/jobs
```

**Respuesta `200`** — array de jobs (mismo schema que la respuesta de `/scrape`, sin resultados)

```json
[
  {
    "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "source_id": 1,
    "niche": "restaurantes cdmx",
    "target_url": "https://...",
    "status": "done",
    "total_found": 12,
    "error_message": null,
    "started_at": "2026-06-11T18:00:00Z",
    "finished_at": "2026-06-11T18:00:45Z"
  }
]
```

---

### 4. Resultados de un job

Devuelve el job con todos sus prospectos y contactos. Este es el endpoint
principal para mostrar los datos al usuario.

```
GET /scraping/jobs/{job_id}
```

**Respuesta `200`**
```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "source_id": 1,
  "niche": "restaurantes cdmx",
  "target_url": "https://...",
  "status": "done",
  "total_found": 2,
  "error_message": null,
  "started_at": "2026-06-11T18:00:00Z",
  "finished_at": "2026-06-11T18:00:45Z",
  "companies": [
    {
      "id": "a1b2c3d4-...",
      "job_id": "3fa85f64-...",
      "commercial_name": "Restaurante El Lago",
      "legal_name": null,
      "website": "https://ellago.mx",
      "main_email": "contacto@ellago.mx",
      "main_phone": "+52 55 1234 5678",
      "country": "México",
      "company_metadata": {
        "rating": 4.5,
        "reviews_count": 320,
        "address": "Bosque de Chapultepec, CDMX",
        "category": "Restaurante de mariscos",
        "instagram": "https://instagram.com/ellago",
        "facebook": "https://facebook.com/ellago"
      },
      "scraped_at": "2026-06-11T18:00:10Z",
      "updated_at": "2026-06-11T18:00:10Z",
      "contacts": [
        {
          "id": "x1y2z3...",
          "full_name": "Ana García",
          "job_title": "Gerente de Operaciones",
          "email": "ana@ellago.mx",
          "linkedin_url": "https://linkedin.com/in/anagarcia",
          "is_decision_maker": true,
          "contact_metadata": {
            "connections": 500,
            "location": "Ciudad de México"
          },
          "created_at": "2026-06-11T18:00:11Z"
        }
      ]
    }
  ]
}
```

**Respuesta `404`** — si el `job_id` no existe
```json
{ "detail": "Job no encontrado" }
```

---

## Modelos de datos

### Company

| Campo | Tipo | Nullable | Descripción |
|---|---|---|---|
| `id` | `UUID` | No | Identificador único |
| `job_id` | `UUID` | No | Job que originó este prospecto |
| `commercial_name` | `string` | No | Nombre con el que aparece en la fuente |
| `legal_name` | `string` | Sí | Razón social (si está disponible) |
| `website` | `string` | Sí | Sitio web propio |
| `main_email` | `string` | Sí | Email principal |
| `main_phone` | `string` | Sí | Teléfono principal |
| `country` | `string` | No | País (default: `México`) |
| `company_metadata` | `object` | No | Datos variables por fuente (redes, rating, etc.) |
| `scraped_at` | `datetime` | No | Fecha de extracción |
| `updated_at` | `datetime` | No | Última actualización |
| `contacts` | `array` | No | Personas de contacto asociadas |

### CompanyContact

| Campo | Tipo | Nullable | Descripción |
|---|---|---|---|
| `id` | `UUID` | No | Identificador único |
| `full_name` | `string` | No | Nombre completo |
| `job_title` | `string` | Sí | Cargo en la empresa |
| `email` | `string` | Sí | Email del contacto |
| `linkedin_url` | `string` | Sí | URL del perfil de LinkedIn |
| `is_decision_maker` | `boolean` | No | `true` si es tomador de decisiones |
| `contact_metadata` | `object` | No | Datos extra del perfil |
| `created_at` | `datetime` | No | Fecha de creación |

### company_metadata — campos comunes por fuente

> Todos opcionales. El frontend debe manejar que cualquiera puede estar ausente.

**Google Maps**
```json
{
  "rating": 4.5,
  "reviews_count": 120,
  "address": "Av. Reforma 123, CDMX",
  "category": "Restaurante",
  "instagram": "https://instagram.com/...",
  "facebook": "https://facebook.com/..."
}
```

**LinkedIn**
```json
{
  "industry": "Tecnología",
  "company_size": "51-200 empleados",
  "headquarters": "Ciudad de México",
  "founded": 2015
}
```

---

## Notas de integración

- Todos los `id` son **UUID v4** en formato string.
- Los `datetime` vienen en formato **ISO 8601 UTC** (`2026-06-11T18:00:00Z`).
- `company_metadata` y `contact_metadata` son objetos JSON libres — su estructura varía por fuente. Verificar existencia de claves antes de acceder.
- Un job con `status: failed` igual puede tener `companies` guardadas (las que se procesaron antes del error).
