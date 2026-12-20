"""FastAPI application entry point for Rankwise (100% deterministic runtime)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.compare import router as compare_router
from app.api.v1.craving import router as craving_router
from app.api.v1.products import router as products_router
from app.config import get_settings
from app.database import async_session_factory, check_db_health, get_db, init_db
from app.services.catalog_maintenance import recategorize_and_refresh
from app.services.scoring_engine import SCORING_VERSION

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Ensure database schema, indexes, and category hygiene are ready on startup."""
    await init_db()
    if settings.app_env != "test":
        async with async_session_factory() as session:
            await recategorize_and_refresh(session)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Rankwise Food Intelligence API — 100% deterministic nutrition normalization, "
        "8-category scoring, e-commerce fuzzy craving search, and verified FSSAI/ICMR-NIN/WHO insights."
    ),
    lifespan=lifespan,
)

_allow_wildcard_cors = "*" in settings.allowed_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _allow_wildcard_cors else settings.allowed_origins,
    allow_origin_regex=(
        None if _allow_wildcard_cors else r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
    ),
    allow_credentials=not _allow_wildcard_cors,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(products_router, prefix=settings.api_v1_prefix)
app.include_router(compare_router, prefix=settings.api_v1_prefix)
app.include_router(craving_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["health"])
async def health_check(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Verify API liveness and database connectivity (Render & UptimeRobot target)."""
    try:
        db_info = await check_db_health(db)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database health check failed: {exc}",
        ) from exc

    return {
        "status": "ok",
        "app_name": settings.app_name,
        "app_version": settings.app_version,
        "environment": settings.app_env,
        "engine_mode": "deterministic",
        "scoring_version": SCORING_VERSION,
        **db_info,
    }
