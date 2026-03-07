"""FastAPI alkalmazás factory — KözpénzGráf backend belépési pont."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.config import settings


def create_app() -> FastAPI:
    """FastAPI alkalmazás létrehozása és konfigurálása."""
    app = FastAPI(
        title="KözpénzGráf API",
        description=(
            "Gráf-alapú közpénz-átláthatósági platform API. "
            "Közbeszerzési adatok, cégkapcsolatok és pénzáramlások vizualizálásához."
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS konfiguráció — frontend fejlesztői szerver eléréshez
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.app_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # API router regisztrálása
    app.include_router(api_router, prefix="/api/v1")

    return app


app = create_app()


@app.get("/api/v1/health", tags=["system"])
async def health_check() -> dict[str, str]:
    """Alkalmazás állapot ellenőrzés.

    Returns:
        Állapot üzenet és verzió információ.
    """
    return {"status": "ok", "version": "0.1.0", "service": "kozpenzgraf-backend"}
