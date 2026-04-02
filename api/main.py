"""Aplicación FastAPI principal para el sistema de gestión de leads."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import leads, webhooks, pipeline
from core.database import engine, Base
from utils.logger import configurar_logging
from utils.config import settings

configurar_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Iniciando aplicación Lead Automation | env=%s", settings.APP_ENV)
    Base.metadata.create_all(bind=engine)
    yield
    logger.info("Aplicación detenida")


app = FastAPI(
    title="Lead Automation API",
    description="Sistema de gestión, enriquecimiento y clasificación inteligente de leads",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(leads.router)
app.include_router(webhooks.router)
app.include_router(pipeline.router)


@app.get("/health", tags=["health"])
def health_check() -> dict:
    return {"status": "ok", "env": settings.APP_ENV}
