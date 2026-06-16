"""Application entry point: assembles middleware, routers and startup hooks."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import api_router
from app.core.config import settings
from app.core.database import init_db
from app.core.middleware import SecurityHeadersMiddleware
from app.core.rate_limit import limiter
from app.web.routes import RedirectToLogin
from app.web.routes import router as web_router

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
log = logging.getLogger("clinic")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables on startup so a fresh checkout "just works".
    init_db()
    log.info("%s v%s started (env=%s)", settings.clinic_name, __version__, settings.environment)
    if settings.secret_key == "dev-insecure-change-me" and settings.is_production:
        log.warning("SECURITY: SECRET_KEY is default in production — set a strong key!")
    yield


app = FastAPI(
    title=f"{settings.clinic_name} — PMS API",
    version=__version__,
    description="Modular, secure dental clinic management & patient engagement API.",
    lifespan=lifespan,
    # Hide interactive docs in production to reduce surface area.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
)

# ---- Rate limiting ----
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def _rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": "Too many requests. Slow down."})


app.add_middleware(SlowAPIMiddleware)

# ---- Security headers (outermost so every response is covered) ----
app.add_middleware(SecurityHeadersMiddleware)

# ---- CORS (only if explicitly configured for a separate frontend) ----
if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


# ---- Web pages redirect to /login when unauthenticated ----
@app.exception_handler(RedirectToLogin)
async def _redirect_login(request: Request, exc: RedirectToLogin):
    return RedirectResponse("/login", status_code=303)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "version": __version__}


# ---- Routers ----
app.include_router(api_router)   # JSON API at /api/*
app.include_router(web_router)   # Server-rendered UI
