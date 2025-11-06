"""
Health check and monitoring API endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any

from app.services.health import health_service, metrics_collector
from app.core.logging import logger
from app.schemas.health import (
    HealthResponse,
    ComponentHealthResponse,
    MetricsResponse,
    ReadinessResponse
)

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["Health"])
async def get_health_status():
    """
    Get comprehensive health status of all system components.
    
    This endpoint provides detailed health information about:
    - Database connectivity and performance
    - Redis connectivity and performance  
    - System resource usage
    - Application-specific health metrics
    
    Returns:
        Comprehensive health status with component details
    """
    try:
        health_data = await health_service.get_overall_health()
        logger.info("Health check completed", extra={
            "status": health_data["status"],
            "duration_ms": health_data["check_duration_ms"]
        })
        return health_data
    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Health check failed"
        )


@router.get("/health/live", tags=["Health"])
async def liveness_probe():
    """
    Kubernetes/Docker liveness probe endpoint.
    
    This is a lightweight endpoint that indicates if the application
    is running and can handle requests. It performs minimal checks.
    
    Returns:
        Simple status indicating the application is alive
    """
    return {
        "status": "alive",
        "timestamp": health_service.get_overall_health.__globals__["datetime"].utcnow().isoformat() + "Z"
    }


@router.get("/health/ready", response_model=ReadinessResponse, tags=["Health"])
async def readiness_probe():
    """
    Kubernetes/Docker readiness probe endpoint.
    
    This endpoint indicates if the application is ready to serve traffic.
    It checks critical dependencies like database connectivity.
    
    Returns:
        Readiness status with critical component checks
    """
    try:
        # Check only critical components for readiness
        database_health = await health_service.check_database_health()
        application_health = await health_service.check_application_health()
        
        # Application is ready if database and application are healthy
        is_ready = (
            database_health["status"] in ["healthy", "degraded"] and
            application_health["status"] in ["healthy", "degraded"]
        )
        
        status_code = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
        
        response_data = {
            "ready": is_ready,
            "timestamp": health_service.get_overall_health.__globals__["datetime"].utcnow().isoformat() + "Z",
            "checks": {
                "database": database_health["status"],
                "application": application_health["status"]
            }
        }
        
        if not is_ready:
            logger.warning("Readiness check failed", extra=response_data)
            raise HTTPException(status_code=status_code, detail=response_data)
        
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Readiness check failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Readiness check failed"
        )


@router.get("/health/database", response_model=ComponentHealthResponse, tags=["Health"])
async def get_database_health():
    """
    Get detailed database health information.
    
    Returns:
        Detailed database connectivity and performance metrics
    """
    try:
        health_data = await health_service.check_database_health()
        return {
            "component": "database",
            "status": health_data["status"],
            "details": health_data,
            "timestamp": health_service.get_overall_health.__globals__["datetime"].utcnow().isoformat() + "Z"
        }
    except Exception as e:
        logger.error(f"Database health check failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database health check failed"
        )


@router.get("/health/redis", response_model=ComponentHealthResponse, tags=["Health"])
async def get_redis_health():
    """
    Get detailed Redis health information.
    
    Returns:
        Detailed Redis connectivity and performance metrics
    """
    try:
        health_data = await health_service.check_redis_health()
        return {
            "component": "redis",
            "status": health_data["status"],
            "details": health_data,
            "timestamp": health_service.get_overall_health.__globals__["datetime"].utcnow().isoformat() + "Z"
        }
    except Exception as e:
        logger.error(f"Redis health check failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Redis health check failed"
        )


@router.get("/health/system", response_model=ComponentHealthResponse, tags=["Health"])
async def get_system_health():
    """
    Get detailed system resource health information.
    
    Returns:
        System resource usage and performance metrics
    """
    try:
        health_data = await health_service.check_system_health()
        return {
            "component": "system",
            "status": health_data["status"],
            "details": health_data,
            "timestamp": health_service.get_overall_health.__globals__["datetime"].utcnow().isoformat() + "Z"
        }
    except Exception as e:
        logger.error(f"System health check failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="System health check failed"
        )


@router.get("/metrics", response_model=MetricsResponse, tags=["Monitoring"])
async def get_metrics():
    """
    Get application metrics and performance data.
    
    Returns:
        Application metrics including counters and timing data
    """
    try:
        metrics_data = metrics_collector.get_metrics_summary()
        return {
            "metrics": metrics_data,
            "timestamp": health_service.get_overall_health.__globals__["datetime"].utcnow().isoformat() + "Z"
        }
    except Exception as e:
        logger.error(f"Metrics collection failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Metrics collection failed"
        )


@router.post("/metrics/reset", tags=["Monitoring"])
async def reset_metrics():
    """
    Reset all collected metrics.
    
    This endpoint clears all stored metrics data.
    Use with caution in production environments.
    
    Returns:
        Confirmation of metrics reset
    """
    try:
        if metrics_collector.redis_client:
            # Delete all metric keys
            counter_keys = metrics_collector.redis_client.keys(f"{metrics_collector.metrics_prefix}counter:*")
            timing_keys = metrics_collector.redis_client.keys(f"{metrics_collector.metrics_prefix}timing:*")
            
            all_keys = counter_keys + timing_keys
            if all_keys:
                metrics_collector.redis_client.delete(*all_keys)
            
            logger.info(f"Reset {len(all_keys)} metric keys")
            
            return {
                "message": "Metrics reset successfully",
                "keys_deleted": len(all_keys),
                "timestamp": health_service.get_overall_health.__globals__["datetime"].utcnow().isoformat() + "Z"
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Redis not available for metrics reset"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Metrics reset failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Metrics reset failed"
        )