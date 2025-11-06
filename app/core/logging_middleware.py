"""
Request/Response logging middleware for comprehensive request tracking.
"""

import time
import uuid
import json
from typing import Callable, Optional
from fastapi import Request, Response
from fastapi.routing import APIRoute
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response as StarletteResponse
from app.core.logging import logger


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for logging HTTP requests and responses with structured data.
    """
    
    def __init__(self, app, exclude_paths: Optional[list] = None):
        super().__init__(app)
        self.exclude_paths = exclude_paths or ["/health", "/docs", "/redoc", "/openapi.json"]
    
    async def dispatch(self, request: Request, call_next: Callable) -> StarletteResponse:
        # Skip logging for excluded paths
        if any(request.url.path.startswith(path) for path in self.exclude_paths):
            return await call_next(request)
        
        # Generate request ID
        request_id = str(uuid.uuid4())
        start_time = time.time()
        
        # Add request ID to request state
        request.state.request_id = request_id
        
        # Extract client information
        client_ip = self._get_client_ip(request)
        user_agent = request.headers.get("user-agent", "")
        
        # Log request start
        request_data = {
            "request_id": request_id,
            "method": request.method,
            "url": str(request.url),
            "path": request.url.path,
            "query_params": dict(request.query_params),
            "client_ip": client_ip,
            "user_agent": user_agent,
            "headers": dict(request.headers),
        }
        
        # Read and log request body for non-GET requests (be careful with sensitive data)
        if request.method in ["POST", "PUT", "PATCH"]:
            try:
                body = await request.body()
                if body:
                    # Only log body if it's not too large and doesn't contain sensitive data
                    if len(body) < 10000:  # 10KB limit
                        try:
                            body_json = json.loads(body.decode())
                            # Remove sensitive fields
                            sanitized_body = self._sanitize_request_body(body_json)
                            request_data["body"] = sanitized_body
                        except (json.JSONDecodeError, UnicodeDecodeError):
                            request_data["body"] = "<binary_or_invalid_json>"
                    else:
                        request_data["body"] = "<body_too_large>"
                
                # Recreate request with body for downstream processing
                async def receive():
                    return {"type": "http.request", "body": body}
                
                request._receive = receive
            except Exception as e:
                logger.warning(f"Failed to read request body: {e}", extra={"request_id": request_id})
        
        logger.info("HTTP request started", extra={
            "request_id": request_id,
            "extra_fields": request_data
        })
        
        # Process request
        try:
            response = await call_next(request)
            
            # Calculate processing time
            process_time = time.time() - start_time
            
            # Log response
            response_data = {
                "request_id": request_id,
                "status_code": response.status_code,
                "duration_ms": round(process_time * 1000, 2),
                "response_headers": dict(response.headers),
            }
            
            # Add request ID to response headers
            response.headers["X-Request-ID"] = request_id
            
            # Collect metrics
            try:
                from app.services.health import metrics_collector
                
                # Record request metrics
                metrics_collector.increment_counter("http.requests.total", 1, {
                    "method": request.method,
                    "status": str(response.status_code),
                    "endpoint": request.url.path
                })
                
                metrics_collector.record_timing("http.request.duration", process_time * 1000, {
                    "method": request.method,
                    "endpoint": request.url.path
                })
                
                # Record status code specific metrics
                if response.status_code >= 500:
                    metrics_collector.increment_counter("http.requests.errors", 1, {
                        "type": "server_error",
                        "status": str(response.status_code)
                    })
                elif response.status_code >= 400:
                    metrics_collector.increment_counter("http.requests.errors", 1, {
                        "type": "client_error", 
                        "status": str(response.status_code)
                    })
                    
            except Exception as metrics_error:
                logger.warning(f"Failed to collect metrics: {metrics_error}")
            
            # Log based on status code
            if response.status_code >= 500:
                logger.error("HTTP request completed with server error", extra={
                    "request_id": request_id,
                    "status_code": response.status_code,
                    "duration": process_time,
                    "extra_fields": response_data
                })
            elif response.status_code >= 400:
                logger.warning("HTTP request completed with client error", extra={
                    "request_id": request_id,
                    "status_code": response.status_code,
                    "duration": process_time,
                    "extra_fields": response_data
                })
            else:
                logger.info("HTTP request completed successfully", extra={
                    "request_id": request_id,
                    "status_code": response.status_code,
                    "duration": process_time,
                    "extra_fields": response_data
                })
            
            return response
            
        except Exception as e:
            # Calculate processing time for failed requests
            process_time = time.time() - start_time
            
            logger.error(f"HTTP request failed with exception: {str(e)}", extra={
                "request_id": request_id,
                "duration": process_time,
                "exception": str(e),
                "extra_fields": {
                    "request_id": request_id,
                    "duration_ms": round(process_time * 1000, 2),
                    "error": str(e)
                }
            }, exc_info=True)
            
            # Re-raise the exception
            raise
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request."""
        # Check for forwarded headers first (for reverse proxy setups)
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip
        
        # Fall back to direct client IP
        if request.client:
            return request.client.host
        
        return "unknown"
    
    def _sanitize_request_body(self, body: dict) -> dict:
        """Remove sensitive information from request body for logging."""
        sensitive_fields = {
            "password", "token", "secret", "key", "auth", "authorization",
            "passwd", "pwd", "pass", "credential", "credentials"
        }
        
        def sanitize_dict(data):
            if isinstance(data, dict):
                sanitized = {}
                for key, value in data.items():
                    if any(sensitive in key.lower() for sensitive in sensitive_fields):
                        sanitized[key] = "***REDACTED***"
                    elif isinstance(value, (dict, list)):
                        sanitized[key] = sanitize_dict(value)
                    else:
                        sanitized[key] = value
                return sanitized
            elif isinstance(data, list):
                return [sanitize_dict(item) for item in data]
            else:
                return data
        
        return sanitize_dict(body)


class APIRouteLogging(APIRoute):
    """
    Custom APIRoute class that adds endpoint-specific logging.
    """
    
    def get_route_handler(self) -> Callable:
        original_route_handler = super().get_route_handler()
        
        async def custom_route_handler(request: Request) -> Response:
            # Add endpoint information to request state
            request.state.endpoint = self.path
            request.state.operation = self.methods
            
            # Log endpoint access
            logger.debug(f"Accessing endpoint: {self.path}", extra={
                "request_id": getattr(request.state, "request_id", None),
                "endpoint": self.path,
                "methods": list(self.methods)
            })
            
            return await original_route_handler(request)
        
        return custom_route_handler