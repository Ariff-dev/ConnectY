from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "ConnectY"
    debug: bool = False
    database_url: str = "postgresql+asyncpg://user:password@localhost:5432/connecty"

    # ── Navegador del scraper ────────────────────────────────────────────────
    # Por defecto headless (sin ventana). Para VER el navegador en acción al
    # mandar la petición desde Insomnia, corre la app localmente (no en Docker,
    # que no tiene pantalla) con MAPS_HEADLESS=false en tu .env.
    maps_headless: bool = True
    # Milisegundos de pausa entre acciones; sube a ~300 con MAPS_SLOW_MO=300
    # para alcanzar a ver qué hace el navegador cuando está visible.
    maps_slow_mo: int = 0

    class Config:
        env_file = ".env"


settings = Settings()
