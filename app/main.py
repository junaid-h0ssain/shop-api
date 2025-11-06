from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import time
import uuid
from app.core.config import settings
from app.core.logging import logger
from app.core.logging_middleware import RequestLoggingMiddleware
from app.core.database import create_tables
from app.core.database_utils import check_database_connection
from app.core.exception_handlers import register_exception_handlers
from app.services.health import health_service, metrics_collector
from app.api.v1.api import api_router


def create_application() -> FastAPI:
    """
    Create and configure FastAPI application.
    """
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="A comprehensive Shop API system for inventory management, employee management, and billing",
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc"
    )
    
    # Set up CORS
    if settings.BACKEND_CORS_ORIGINS:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    
    # Add comprehensive request logging middleware
    app.add_middleware(
        RequestLoggingMiddleware,
        exclude_paths=["/health", "/docs", "/redoc", "/openapi.json", "/"]
    )
    
    # Register exception handlers
    register_exception_handlers(app)
    
    # Include API routes
    app.include_router(api_router, prefix=settings.API_V1_STR)
    
    return app


# Create FastAPI app instance
app = create_application()


@app.on_event("startup")
async def startup_event():
    """
    Application startup event handler.
    """
    logger.info("Starting Shop API application")
    
    # Set health service start time for uptime calculation
    health_service.set_start_time()
    
    # Check database connection
    if not check_database_connection():
        logger.error("Failed to connect to database")
        raise RuntimeError("Database connection failed")
    
    # Create database tables
    create_tables()
    logger.info("Database tables created/verified")
    
    # Log startup metrics
    metrics_collector.increment_counter("app.startup", 1)


@app.on_event("shutdown")
async def shutdown_event():
    """
    Application shutdown event handler.
    """
    logger.info("Shutting down Shop API application")


@app.get("/")
async def root():
    """
    Root endpoint for health check.
    """
    return {
        "message": "Shop API is running",
        "version": settings.APP_VERSION,
        "docs_url": "/docs"
    }


@app.get("/health")
async def health_check():
    """
    Basic health check endpoint.
    For comprehensive health checks, use /api/v1/health/health
    """
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "version": settings.APP_VERSION,
        "message": "Use /api/v1/health/health for detailed health information"
    }