"""
Test del helper de fecha del repositorio de jobs.

La columna finished_at es TIMESTAMP WITHOUT TIME ZONE; asyncpg no puede
codificar un datetime tz-aware ahí (era el error
'can't subtract offset-naive and offset-aware datetimes'). _utc_naive debe
entregar UTC pero SIN tzinfo.
"""

from datetime import datetime, timezone

from app.repositories.scraping_job_repository import _utc_naive


def test_utc_naive_sin_tzinfo():
    ts = _utc_naive()
    assert ts.tzinfo is None  # imprescindible para la columna naive


def test_utc_naive_es_utc():
    # Debe coincidir (al segundo) con el UTC actual, no con la hora local
    ahora_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    assert abs((ahora_utc - _utc_naive()).total_seconds()) < 5
