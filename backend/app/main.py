import time
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import AsyncSessionFactory, Base, engine
from app.core.exceptions import NexusException
from app.core.logging import correlation_id_ctx, logger, setup_logging
from app.core.redis import redis_wrapper
from app.core.telemetry import init_telemetry
from app.api.v1.router import api_router
from app.services.rag.rag_service import rag_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    setup_logging(settings.LOG_LEVEL)
    logger.info("Initializing Nexus AI Platform...", env=settings.ENVIRONMENT)
    init_telemetry("nexus-ai")

    # Initialize SQLite/Postgres tables if not existing
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schemas verified.")

    async with AsyncSessionFactory() as db:
        if settings.ENVIRONMENT != "production":
            from sqlalchemy import select
            from app.models.tenant import Tenant
            from app.services.rag.demo_seed import ensure_demo_knowledge_seeded

            demo_tenant = (
                await db.execute(select(Tenant).where(Tenant.slug == "store-alpha"))
            ).scalar_one_or_none()
            if demo_tenant is None:
                any_tenant = (await db.execute(select(Tenant).limit(1))).scalar_one_or_none()
                if any_tenant is None:
                    demo_tenant = Tenant(
                        name="Velocita Bikes",
                        slug="store-alpha",
                        primary_domain="velocita-bikes.myshopify.com",
                        plan="growth",
                        status="active",
                        settings={"bot_tone": "friendly_professional"},
                    )
                    db.add(demo_tenant)
                    await db.commit()
                    await db.refresh(demo_tenant)
            if demo_tenant is not None:
                await ensure_demo_knowledge_seeded(demo_tenant, db)
        await rag_service.rehydrate_bm25_from_db(db)

    yield

    # Shutdown
    logger.info("Shutting down Nexus AI Platform...")
    client = await redis_wrapper.get_client()
    if hasattr(client, "close"):
        await client.close()
    await engine.dispose()
    logger.info("All connections cleanly closed.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="Enterprise Multi-Tenant AI Customer Support SaaS for Shopify Stores",
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def correlation_id_and_timing_middleware(request: Request, call_next):
    cid = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    correlation_id_ctx.set(cid)

    start_time = time.perf_counter()
    response = await call_next(request)
    duration_ms = int((time.perf_counter() - start_time) * 1000)

    response.headers["X-Correlation-ID"] = cid
    response.headers["X-Response-Time-Ms"] = str(duration_ms)
    return response


@app.exception_handler(NexusException)
async def nexus_exception_handler(request: Request, exc: NexusException):
    cid = correlation_id_ctx.get()
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.detail,
            "error_code": exc.error_code,
            "correlation_id": cid,
            "extra": exc.extra,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    cid = correlation_id_ctx.get()
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "message": "An unexpected error occurred. Please try again.",
            "error_code": "INTERNAL_SERVER_ERROR",
            "correlation_id": cid,
        },
    )


@app.get("/health", tags=["Health"])
@app.get("/api/v1/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT,
        "timestamp": int(time.time()),
    }


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
