"""
Middleware for authentication and request processing.

This module provides middleware for handling authentication,
logging, and other cross-cutting concerns.
"""

import time
import uuid
from typing import Callable, Optional
from fastapi import Request, Response, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
import logging

from app.core.auth import verify_token, AuthenticationError
from app.schemas.employee import TokenData


logger = logging.getLogger(__name__)


class AuthenticationMiddleware(BaseHTTPMiddleware):
    """
    Middleware for handling JWT authentication on protected routes.
    
    This middleware automatically validates JWT tokens for routes that require
    authentication and adds user context to the request.
    """
    
    def __init__(
        self,
        app: ASGIApp,
        protected_paths: Optional[list[str]] = None,
        excluded_paths: Optional[list[str]] = None
    ):
        """
        Initialize the authentication middleware.
        
        Args:
            app: ASGI application
            protected_paths: List of path prefixes that require authentication
            excluded_paths: List of path prefixes to exclude from authentication
        """
        super().__init__(app)
        self.protected_paths = protected_paths or ["/api/"]
        self.excluded_paths = excluded_paths or [
            "/api/auth/login",
            "/api/health",
            "/docs",
            "/redoc",
            "/openapi.json"
        ]
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process the request and handle authentication.
        
        Args:
            request: Incoming HTTP request
            call_next: Next middleware or route handler
            
        Returns:
            Response: HTTP response
        """
        # Check if path requires authentication
        path = request.url.path
        
        # Skip authentication for excluded paths
        if any(path.startswith(excluded) for excluded in self.excluded_paths):
            return await call_next(request)
        
        # Check if path is protected
        is_protected = any(path.startswith(protected) for protected in self.protected_paths)
        
        if is_protected:
            # Extract token from Authorization header
            auth_header = request.headers.get("Authorization")
            
            if not auth_header or not auth_header.startswith("Bearer "):
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={
                        "error": {
                            "code": "MISSING_TOKEN",
                            "message": "Authorization token is required",
                            "timestamp": time.time()
                        }
                    },
                    headers={"WWW-Authenticate": "Bearer"}
                )
            
            token = auth_header.split(" ")[1]
            
            try:
                # Validate token
                token_data = verify_token(token)
                
                # Add user context to request state
                request.state.user = token_data
                request.state.employee_id = token_data.employee_id
                request.state.username = token_data.username
                request.state.role = token_data.role
                request.state.permissions = token_data.permissions
                
            except AuthenticationError as e:
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={
                        "error": {
                            "code": "INVALID_TOKEN",
                            "message": str(e),
                            "timestamp": time.time()
                        }
                    },
                    headers={"WWW-Authenticate": "Bearer"}
                )
        
        # Continue to next middleware or route handler
        response = await call_next(request)
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for logging HTTP requests and responses.
    """
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Log request and response information.
        
        Args:
            request: Incoming HTTP request
            call_next: Next middleware or route handler
            
        Returns:
            Response: HTTP response
        """
        # Generate request ID
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        # Log request
        start_time = time.time()
        
        logger.info(
            f"Request started",
            extra={
                "request_id": request_id,
                "method": request.method,
                "url": str(request.url),
                "client_ip": request.client.host if request.client else None,
                "user_agent": request.headers.get("user-agent"),
                "employee_id": getattr(request.state, "employee_id", None),
                "username": getattr(request.state, "username", None)
            }
        )
        
        # Process request
        try:
            response = await call_next(request)
            
            # Calculate processing time
            process_time = time.time() - start_time
            
            # Log response
            logger.info(
                f"Request completed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "url": str(request.url),
                    "status_code": response.status_code,
                    "process_time": round(process_time, 4),
                    "employee_id": getattr(request.state, "employee_id", None),
                    "username": getattr(request.state, "username", None)
                }
            )
            
            # Add request ID to response headers
            response.headers["X-Request-ID"] = request_id
            
            return response
            
        except Exception as e:
            # Calculate processing time
            process_time = time.time() - start_time
            
            # Log error
            logger.error(
                f"Request failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "url": str(request.url),
                    "error": str(e),
                    "process_time": round(process_time, 4),
                    "employee_id": getattr(request.state, "employee_id", None),
                    "username": getattr(request.state, "username", None)
                },
                exc_info=True
            )
            
            # Re-raise the exception
            raise


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware for adding security headers to responses.
    """
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Add security headers to the response.
        
        Args:
            request: Incoming HTTP request
            call_next: Next middleware or route handler
            
        Returns:
            Response: HTTP response with security headers
        """
        response = await call_next(request)
        
        # Add security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'"
        
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Simple rate limiting middleware.
    
    Note: This is a basic implementation. For production use,
    consider using Redis-based rate limiting with more sophisticated algorithms.
    """
    
    def __init__(self, app: ASGIApp, requests_per_minute: int = 60):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.request_counts = {}  # In production, use Redis
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Check rate limits and process request.
        
        Args:
            request: Incoming HTTP request
            call_next: Next middleware or route handler
            
        Returns:
            Response: HTTP response or rate limit error
        """
        # Get client identifier
        client_ip = request.client.host if request.client else "unknown"
        employee_id = getattr(request.state, "employee_id", None)
        
        # Use employee ID if available, otherwise use IP
        client_id = str(employee_id) if employee_id else client_ip
        
        # Check rate limit (simplified implementation)
        current_time = int(time.time() / 60)  # Current minute
        key = f"{client_id}:{current_time}"
        
        # Clean old entries (keep only current minute)
        keys_to_remove = [k for k in self.request_counts.keys() if not k.endswith(f":{current_time}")]
        for k in keys_to_remove:
            del self.request_counts[k]
        
        # Check current count
        current_count = self.request_counts.get(key, 0)
        
        if current_count >= self.requests_per_minute:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": f"Rate limit exceeded. Maximum {self.requests_per_minute} requests per minute.",
                        "timestamp": time.time()
                    }
                },
                headers={
                    "Retry-After": "60",
                    "X-RateLimit-Limit": str(self.requests_per_minute),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str((current_time + 1) * 60)
                }
            )
        
        # Increment counter
        self.request_counts[key] = current_count + 1
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers
        remaining = self.requests_per_minute - self.request_counts[key]
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str((current_time + 1) * 60)
        
        return response


def get_request_user(request: Request) -> Optional[TokenData]:
    """
    Get the current user from request state.
    
    Args:
        request: HTTP request with user state
        
    Returns:
        TokenData or None: Current user token data if available
    """
    return getattr(request.state, "user", None)


def get_request_employee_id(request: Request) -> Optional[str]:
    """
    Get the current employee ID from request state.
    
    Args:
        request: HTTP request with user state
        
    Returns:
        str or None: Current employee ID if available
    """
    return getattr(request.state, "employee_id", None)


def get_request_id(request: Request) -> Optional[str]:
    """
    Get the request ID from request state.
    
    Args:
        request: HTTP request with request ID
        
    Returns:
        str or None: Request ID if available
    """
    return getattr(request.state, "request_id", None)