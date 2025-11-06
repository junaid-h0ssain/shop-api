"""
Health check and monitoring service for the Shop API.
"""

import time
import psutil
import redis
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.database import engine
from app.core.logging import logger


class HealthStatus:
    """Health status constants."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class HealthCheckService:
    """
    Service for performing comprehensive health checks on system components.
    """
    
    def __init__(self):
        self.redis_client = None
        self._initialize_redis()
    
    def _initialize_redis(self):
        """Initialize Redis connection for health checks."""
        try:
            self.redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        except Exception as e:
            logger.warning(f"Failed to initialize Redis client: {e}")
            self.redis_client = None
    
    async def get_overall_health(self) -> Dict[str, Any]:
        """
        Get comprehensive health status of all system components.
        
        Returns:
            Dictionary containing overall health status and component details
        """
        start_time = time.time()
        
        # Check all components
        database_health = await self.check_database_health()
        redis_health = await self.check_redis_health()
        system_health = await self.check_system_health()
        application_health = await self.check_application_health()
        
        # Determine overall status
        component_statuses = [
            database_health["status"],
            redis_health["status"],
            system_health["status"],
            application_health["status"]
        ]
        
        if all(status == HealthStatus.HEALTHY for status in component_statuses):
            overall_status = HealthStatus.HEALTHY
        elif any(status == HealthStatus.UNHEALTHY for status in component_statuses):
            overall_status = HealthStatus.UNHEALTHY
        else:
            overall_status = HealthStatus.DEGRADED
        
        check_duration = time.time() - start_time
        
        return {
            "status": overall_status,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "version": settings.APP_VERSION,
            "environment": "production" if not settings.DEBUG else "development",
            "check_duration_ms": round(check_duration * 1000, 2),
            "components": {
                "database": database_health,
                "redis": redis_health,
                "system": system_health,
                "application": application_health
            }
        }
    
    async def check_database_health(self) -> Dict[str, Any]:
        """
        Check database connectivity and performance.
        
        Returns:
            Dictionary containing database health information
        """
        start_time = time.time()
        
        try:
            with engine.connect() as connection:
                # Test basic connectivity
                connection.execute(text("SELECT 1"))
                
                # Test query performance
                query_start = time.time()
                result = connection.execute(text("SELECT COUNT(*) FROM information_schema.tables"))
                table_count = result.scalar()
                query_duration = time.time() - query_start
                
                # Get connection pool info
                pool_info = {
                    "size": getattr(engine.pool, 'size', lambda: None)(),
                    "checked_out": getattr(engine.pool, 'checkedout', lambda: None)(),
                    "overflow": getattr(engine.pool, 'overflow', lambda: None)(),
                    "checked_in": getattr(engine.pool, 'checkedin', lambda: None)()
                }
                
                # Get database version
                version_result = connection.execute(text("SELECT version()"))
                db_version = version_result.scalar()
                
                check_duration = time.time() - start_time
                
                # Determine status based on performance
                if query_duration > 1.0:  # Query took more than 1 second
                    status = HealthStatus.DEGRADED
                elif check_duration > 2.0:  # Overall check took more than 2 seconds
                    status = HealthStatus.DEGRADED
                else:
                    status = HealthStatus.HEALTHY
                
                return {
                    "status": status,
                    "response_time_ms": round(check_duration * 1000, 2),
                    "query_time_ms": round(query_duration * 1000, 2),
                    "table_count": table_count,
                    "version": db_version.split()[0] if db_version else "unknown",
                    "pool_info": pool_info,
                    "url": str(engine.url).replace(str(engine.url.password) if engine.url.password else "", "***")
                }
                
        except SQLAlchemyError as e:
            logger.error(f"Database health check failed: {e}")
            return {
                "status": HealthStatus.UNHEALTHY,
                "error": str(e),
                "response_time_ms": round((time.time() - start_time) * 1000, 2)
            }
    
    async def check_redis_health(self) -> Dict[str, Any]:
        """
        Check Redis connectivity and performance.
        
        Returns:
            Dictionary containing Redis health information
        """
        start_time = time.time()
        
        if not self.redis_client:
            return {
                "status": HealthStatus.UNHEALTHY,
                "error": "Redis client not initialized",
                "response_time_ms": 0
            }
        
        try:
            # Test basic connectivity
            ping_start = time.time()
            self.redis_client.ping()
            ping_duration = time.time() - ping_start
            
            # Test read/write operations
            test_key = "health_check_test"
            test_value = str(int(time.time()))
            
            write_start = time.time()
            self.redis_client.set(test_key, test_value, ex=60)  # Expire in 60 seconds
            write_duration = time.time() - write_start
            
            read_start = time.time()
            retrieved_value = self.redis_client.get(test_key)
            read_duration = time.time() - read_start
            
            # Clean up test key
            self.redis_client.delete(test_key)
            
            # Get Redis info
            info = self.redis_client.info()
            
            check_duration = time.time() - start_time
            
            # Determine status based on performance
            if ping_duration > 0.1 or write_duration > 0.1 or read_duration > 0.1:
                status = HealthStatus.DEGRADED
            elif retrieved_value != test_value:
                status = HealthStatus.DEGRADED
            else:
                status = HealthStatus.HEALTHY
            
            return {
                "status": status,
                "response_time_ms": round(check_duration * 1000, 2),
                "ping_time_ms": round(ping_duration * 1000, 2),
                "write_time_ms": round(write_duration * 1000, 2),
                "read_time_ms": round(read_duration * 1000, 2),
                "version": info.get("redis_version", "unknown"),
                "connected_clients": info.get("connected_clients", 0),
                "used_memory": info.get("used_memory_human", "unknown"),
                "uptime_seconds": info.get("uptime_in_seconds", 0)
            }
            
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            return {
                "status": HealthStatus.UNHEALTHY,
                "error": str(e),
                "response_time_ms": round((time.time() - start_time) * 1000, 2)
            }
    
    async def check_system_health(self) -> Dict[str, Any]:
        """
        Check system resource usage and performance.
        
        Returns:
            Dictionary containing system health information
        """
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=0.1)
            cpu_count = psutil.cpu_count()
            
            # Memory usage
            memory = psutil.virtual_memory()
            
            # Disk usage
            disk = psutil.disk_usage('/')
            
            # Network I/O
            network = psutil.net_io_counters()
            
            # Process information
            process = psutil.Process()
            process_memory = process.memory_info()
            
            # Determine status based on resource usage
            if cpu_percent > 90 or memory.percent > 90 or disk.percent > 90:
                status = HealthStatus.UNHEALTHY
            elif cpu_percent > 70 or memory.percent > 70 or disk.percent > 80:
                status = HealthStatus.DEGRADED
            else:
                status = HealthStatus.HEALTHY
            
            return {
                "status": status,
                "cpu": {
                    "usage_percent": cpu_percent,
                    "count": cpu_count
                },
                "memory": {
                    "total_gb": round(memory.total / (1024**3), 2),
                    "available_gb": round(memory.available / (1024**3), 2),
                    "used_percent": memory.percent,
                    "process_mb": round(process_memory.rss / (1024**2), 2)
                },
                "disk": {
                    "total_gb": round(disk.total / (1024**3), 2),
                    "free_gb": round(disk.free / (1024**3), 2),
                    "used_percent": round((disk.used / disk.total) * 100, 2)
                },
                "network": {
                    "bytes_sent": network.bytes_sent,
                    "bytes_recv": network.bytes_recv,
                    "packets_sent": network.packets_sent,
                    "packets_recv": network.packets_recv
                }
            }
            
        except Exception as e:
            logger.error(f"System health check failed: {e}")
            return {
                "status": HealthStatus.UNHEALTHY,
                "error": str(e)
            }
    
    async def check_application_health(self) -> Dict[str, Any]:
        """
        Check application-specific health metrics.
        
        Returns:
            Dictionary containing application health information
        """
        try:
            # Application uptime (approximate)
            uptime_seconds = time.time() - getattr(self, '_start_time', time.time())
            
            # Check if critical tables exist
            critical_tables = ["products", "employees", "transactions", "transaction_items"]
            missing_tables = []
            
            try:
                with engine.connect() as connection:
                    for table in critical_tables:
                        result = connection.execute(text(
                            "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = :table_name)"
                        ), {"table_name": table})
                        if not result.scalar():
                            missing_tables.append(table)
            except Exception as e:
                logger.error(f"Failed to check tables: {e}")
                missing_tables = critical_tables  # Assume all missing if check fails
            
            # Determine status
            if missing_tables:
                status = HealthStatus.UNHEALTHY
            else:
                status = HealthStatus.HEALTHY
            
            return {
                "status": status,
                "uptime_seconds": round(uptime_seconds, 2),
                "uptime_human": str(timedelta(seconds=int(uptime_seconds))),
                "critical_tables": {
                    "required": critical_tables,
                    "missing": missing_tables,
                    "all_present": len(missing_tables) == 0
                },
                "configuration": {
                    "debug_mode": settings.DEBUG,
                    "log_level": settings.LOG_LEVEL,
                    "api_version": settings.API_V1_STR
                }
            }
            
        except Exception as e:
            logger.error(f"Application health check failed: {e}")
            return {
                "status": HealthStatus.UNHEALTHY,
                "error": str(e)
            }
    
    def set_start_time(self):
        """Set the application start time for uptime calculation."""
        self._start_time = time.time()


class MetricsCollector:
    """
    Service for collecting and storing basic application metrics.
    """
    
    def __init__(self):
        self.redis_client = None
        self._initialize_redis()
        self.metrics_prefix = "shop_api:metrics:"
    
    def _initialize_redis(self):
        """Initialize Redis connection for metrics storage."""
        try:
            self.redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        except Exception as e:
            logger.warning(f"Failed to initialize Redis for metrics: {e}")
            self.redis_client = None
    
    def increment_counter(self, metric_name: str, value: int = 1, tags: Optional[Dict[str, str]] = None):
        """
        Increment a counter metric.
        
        Args:
            metric_name: Name of the metric
            value: Value to increment by (default: 1)
            tags: Optional tags for the metric
        """
        if not self.redis_client:
            return
        
        try:
            key = f"{self.metrics_prefix}counter:{metric_name}"
            if tags:
                tag_str = ":".join(f"{k}={v}" for k, v in sorted(tags.items()))
                key += f":{tag_str}"
            
            self.redis_client.incrby(key, value)
            # Set expiration to 24 hours
            self.redis_client.expire(key, 86400)
            
        except Exception as e:
            logger.error(f"Failed to increment counter {metric_name}: {e}")
    
    def record_timing(self, metric_name: str, duration_ms: float, tags: Optional[Dict[str, str]] = None):
        """
        Record a timing metric.
        
        Args:
            metric_name: Name of the metric
            duration_ms: Duration in milliseconds
            tags: Optional tags for the metric
        """
        if not self.redis_client:
            return
        
        try:
            key = f"{self.metrics_prefix}timing:{metric_name}"
            if tags:
                tag_str = ":".join(f"{k}={v}" for k, v in sorted(tags.items()))
                key += f":{tag_str}"
            
            # Store as a list of recent timings (keep last 100)
            self.redis_client.lpush(key, duration_ms)
            self.redis_client.ltrim(key, 0, 99)  # Keep only last 100 values
            self.redis_client.expire(key, 3600)  # Expire in 1 hour
            
        except Exception as e:
            logger.error(f"Failed to record timing {metric_name}: {e}")
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """
        Get a summary of collected metrics.
        
        Returns:
            Dictionary containing metrics summary
        """
        if not self.redis_client:
            return {"error": "Redis not available for metrics"}
        
        try:
            summary = {
                "counters": {},
                "timings": {},
                "timestamp": datetime.utcnow().isoformat() + "Z"
            }
            
            # Get all metric keys
            counter_keys = self.redis_client.keys(f"{self.metrics_prefix}counter:*")
            timing_keys = self.redis_client.keys(f"{self.metrics_prefix}timing:*")
            
            # Process counters
            for key in counter_keys:
                metric_name = key.replace(f"{self.metrics_prefix}counter:", "")
                value = self.redis_client.get(key)
                summary["counters"][metric_name] = int(value) if value else 0
            
            # Process timings
            for key in timing_keys:
                metric_name = key.replace(f"{self.metrics_prefix}timing:", "")
                values = self.redis_client.lrange(key, 0, -1)
                if values:
                    float_values = [float(v) for v in values]
                    summary["timings"][metric_name] = {
                        "count": len(float_values),
                        "avg_ms": round(sum(float_values) / len(float_values), 2),
                        "min_ms": round(min(float_values), 2),
                        "max_ms": round(max(float_values), 2)
                    }
            
            return summary
            
        except Exception as e:
            logger.error(f"Failed to get metrics summary: {e}")
            return {"error": str(e)}


# Global instances
health_service = HealthCheckService()
metrics_collector = MetricsCollector()