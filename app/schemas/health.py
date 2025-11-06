"""
Pydantic schemas for health check and monitoring endpoints.
"""

from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from datetime import datetime


class ComponentHealthResponse(BaseModel):
    """Schema for individual component health response."""
    component: str = Field(..., description="Name of the component")
    status: str = Field(..., description="Health status (healthy, degraded, unhealthy)")
    details: Dict[str, Any] = Field(..., description="Detailed health information")
    timestamp: str = Field(..., description="Timestamp of the health check")


class DatabaseHealthDetails(BaseModel):
    """Schema for database health details."""
    status: str
    response_time_ms: float
    query_time_ms: Optional[float] = None
    table_count: Optional[int] = None
    version: Optional[str] = None
    pool_info: Optional[Dict[str, Any]] = None
    url: Optional[str] = None
    error: Optional[str] = None


class RedisHealthDetails(BaseModel):
    """Schema for Redis health details."""
    status: str
    response_time_ms: float
    ping_time_ms: Optional[float] = None
    write_time_ms: Optional[float] = None
    read_time_ms: Optional[float] = None
    version: Optional[str] = None
    connected_clients: Optional[int] = None
    used_memory: Optional[str] = None
    uptime_seconds: Optional[int] = None
    error: Optional[str] = None


class SystemHealthDetails(BaseModel):
    """Schema for system health details."""
    status: str
    cpu: Optional[Dict[str, Any]] = None
    memory: Optional[Dict[str, Any]] = None
    disk: Optional[Dict[str, Any]] = None
    network: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class ApplicationHealthDetails(BaseModel):
    """Schema for application health details."""
    status: str
    uptime_seconds: Optional[float] = None
    uptime_human: Optional[str] = None
    critical_tables: Optional[Dict[str, Any]] = None
    configuration: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class ComponentsHealth(BaseModel):
    """Schema for all component health statuses."""
    database: DatabaseHealthDetails
    redis: RedisHealthDetails
    system: SystemHealthDetails
    application: ApplicationHealthDetails


class HealthResponse(BaseModel):
    """Schema for comprehensive health check response."""
    status: str = Field(..., description="Overall health status")
    timestamp: str = Field(..., description="Timestamp of the health check")
    version: str = Field(..., description="Application version")
    environment: str = Field(..., description="Environment (production/development)")
    check_duration_ms: float = Field(..., description="Duration of health check in milliseconds")
    components: ComponentsHealth = Field(..., description="Health status of all components")


class ReadinessResponse(BaseModel):
    """Schema for readiness probe response."""
    ready: bool = Field(..., description="Whether the application is ready to serve traffic")
    timestamp: str = Field(..., description="Timestamp of the readiness check")
    checks: Dict[str, str] = Field(..., description="Status of critical components")


class LivenessResponse(BaseModel):
    """Schema for liveness probe response."""
    status: str = Field(..., description="Liveness status")
    timestamp: str = Field(..., description="Timestamp of the liveness check")


class MetricsSummary(BaseModel):
    """Schema for metrics summary."""
    counters: Dict[str, int] = Field(default_factory=dict, description="Counter metrics")
    timings: Dict[str, Dict[str, float]] = Field(default_factory=dict, description="Timing metrics")
    timestamp: str = Field(..., description="Timestamp of metrics collection")
    error: Optional[str] = Field(None, description="Error message if metrics collection failed")


class MetricsResponse(BaseModel):
    """Schema for metrics endpoint response."""
    metrics: MetricsSummary = Field(..., description="Collected metrics data")
    timestamp: str = Field(..., description="Timestamp of the response")


class MetricsResetResponse(BaseModel):
    """Schema for metrics reset response."""
    message: str = Field(..., description="Reset confirmation message")
    keys_deleted: int = Field(..., description="Number of metric keys deleted")
    timestamp: str = Field(..., description="Timestamp of the reset operation")


# Health status constants for validation
class HealthStatus:
    """Health status constants."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    
    @classmethod
    def all_statuses(cls) -> List[str]:
        """Get all valid health statuses."""
        return [cls.HEALTHY, cls.DEGRADED, cls.UNHEALTHY]


# Example responses for documentation
class HealthResponseExamples:
    """Example responses for API documentation."""
    
    HEALTHY_RESPONSE = {
        "status": "healthy",
        "timestamp": "2024-01-15T10:30:00Z",
        "version": "0.1.0",
        "environment": "production",
        "check_duration_ms": 45.67,
        "components": {
            "database": {
                "status": "healthy",
                "response_time_ms": 12.34,
                "query_time_ms": 5.67,
                "table_count": 8,
                "version": "PostgreSQL 15.0",
                "pool_info": {
                    "size": 10,
                    "checked_out": 2,
                    "overflow": 0,
                    "checked_in": 8
                },
                "url": "postgresql://user:***@localhost:5432/shop_api"
            },
            "redis": {
                "status": "healthy",
                "response_time_ms": 8.91,
                "ping_time_ms": 2.34,
                "write_time_ms": 3.45,
                "read_time_ms": 2.12,
                "version": "7.0.0",
                "connected_clients": 5,
                "used_memory": "2.5M",
                "uptime_seconds": 86400
            },
            "system": {
                "status": "healthy",
                "cpu": {
                    "usage_percent": 25.5,
                    "count": 8
                },
                "memory": {
                    "total_gb": 16.0,
                    "available_gb": 12.5,
                    "used_percent": 22.0,
                    "process_mb": 128.5
                },
                "disk": {
                    "total_gb": 500.0,
                    "free_gb": 350.0,
                    "used_percent": 30.0
                },
                "network": {
                    "bytes_sent": 1048576,
                    "bytes_recv": 2097152,
                    "packets_sent": 1000,
                    "packets_recv": 1500
                }
            },
            "application": {
                "status": "healthy",
                "uptime_seconds": 3600.0,
                "uptime_human": "1:00:00",
                "critical_tables": {
                    "required": ["products", "employees", "transactions", "transaction_items"],
                    "missing": [],
                    "all_present": True
                },
                "configuration": {
                    "debug_mode": False,
                    "log_level": "INFO",
                    "api_version": "/api/v1"
                }
            }
        }
    }
    
    DEGRADED_RESPONSE = {
        "status": "degraded",
        "timestamp": "2024-01-15T10:30:00Z",
        "version": "0.1.0",
        "environment": "production",
        "check_duration_ms": 1250.0,
        "components": {
            "database": {
                "status": "degraded",
                "response_time_ms": 1200.0,
                "query_time_ms": 800.0,
                "table_count": 8,
                "version": "PostgreSQL 15.0"
            },
            "redis": {
                "status": "healthy",
                "response_time_ms": 15.0
            },
            "system": {
                "status": "degraded",
                "cpu": {
                    "usage_percent": 85.0,
                    "count": 8
                }
            },
            "application": {
                "status": "healthy",
                "uptime_seconds": 7200.0
            }
        }
    }
    
    UNHEALTHY_RESPONSE = {
        "status": "unhealthy",
        "timestamp": "2024-01-15T10:30:00Z",
        "version": "0.1.0",
        "environment": "production",
        "check_duration_ms": 5000.0,
        "components": {
            "database": {
                "status": "unhealthy",
                "error": "Connection timeout",
                "response_time_ms": 5000.0
            },
            "redis": {
                "status": "unhealthy",
                "error": "Connection refused"
            },
            "system": {
                "status": "healthy"
            },
            "application": {
                "status": "unhealthy",
                "critical_tables": {
                    "required": ["products", "employees", "transactions", "transaction_items"],
                    "missing": ["products", "employees"],
                    "all_present": False
                }
            }
        }
    }