import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from .config import settings
from .database import Base, SessionLocal, engine
from .middleware.rate_limit import RateLimitMiddleware
from .redis_client import ping_redis
from .routers import (
    admin,
    auth,
    blog,
    chatbot,
    messages,
    plans,
    subscriptions,
    users,
)
from .seed import run_seed
from .tasks.scheduler import start_scheduler, stop_scheduler

logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
logger = logging.getLogger("musclebros")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables (idempotent) and seed
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with SessionLocal() as db:
        await run_seed(db)

    redis_ok = await ping_redis()
    logger.info("Redis connected: %s", redis_ok)

    start_scheduler()
    logger.info("Muscle Bros API ready (env=%s)", settings.ENVIRONMENT)
    yield
    stop_scheduler()


app = FastAPI(
    title="Muscle Bros API",
    description="Backend for the Muscle Bros youth empowerment charity platform.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# gzip compression
app.add_middleware(GZipMiddleware, minimum_size=500)

# Redis-backed rate limiting
app.add_middleware(RateLimitMiddleware)

# Routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(plans.router)
app.include_router(subscriptions.router)
app.include_router(messages.router)
app.include_router(chatbot.router)
app.include_router(blog.router)
app.include_router(admin.router)


@app.get("/", tags=["health"])
async def root():
    return {"service": "Muscle Bros API", "status": "ok", "version": "1.0.0"}


@app.get("/health", tags=["health"])
async def health():
    return {
        "status": "healthy",
        "redis": await ping_redis(),
        "smtp_configured": settings.smtp_configured,
        "groq_configured": settings.groq_configured,
    }
