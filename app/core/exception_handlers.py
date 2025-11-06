"""
Global exception handlers for the Shop API.

This module provides centralized exception handling for all API endpoints,
ensuring consistent error responses and proper logging of errors.
"""

import time
import traceback
from typing import Union
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from pydantic import ValidationError as PydanticValidationError

from app.core.exceptions import (
    ShopAPIException,
    ValidationError,
    AuthenticationError,
    AuthorizationError,
    NotFoundError,
    ConflictError,
    BusinessLogicError,
    DatabaseError,
    ExternalServiceError,
    RateLimitExceededError
)
from app.schemas.error import (
    ApiErrorResponse,
    ErrorDetails,
    ValidationErrorResponse,
    ValidationErrorDetail,
    BusinessLogicErrorResponse,
    AuthenticationErrorResponse,
    AuthorizationErrorResponse
)
from app.core.logging import logger


def get_request_id(request: Request) -> str:
    """Get request ID from request state or generate a new one."""
    return getattr(request.state, "request_id", "unknown")


async def shop_api_exception_handler(request: Request, exc: ShopAPIException) -> JSONResponse:
    """
    Handle custom Shop API exceptions.
    
    Args:
        request: The HTTP request that caused the exception
        exc: The Shop API exception that was raised
        
    Returns:
        JSONResponse: Formatted error response
    """
    request_id = get_request_id(request)
    
    # Log the error
    logger.error(
        f"Shop API Exception: {exc.code} - {exc.message}",
        extra={
            "request_id": request_id,
            "error_code": exc.code,
            "error_message": exc.message,
            "error_details": exc.details,
            "status_code": exc.status_code,
            "path": request.url.path,
            "method": request.method,
            "employee_id": getattr(request.state, "employee_id", None)
        },
        exc_info=True
    )
    
    # Create error response based on exception type
    if isinstance(exc, (AuthenticationError, AuthorizationError)):
        if isinstance(exc, AuthenticationError):
            error_response = AuthenticationErrorResponse(
                error=ErrorDetails(
                    code=exc.code,
                    message=exc.message,
                    details=exc.details,
                    timestamp=time.time(),
                    request_id=request_id
                ),
                auth_url="/api/v1/auth/login"
            )
        else:  # AuthorizationError
            user_permissions = getattr(request.state, "permissions", [])
            error_response = AuthorizationErrorResponse(
                error=ErrorDetails(
                    code=exc.code,
                    message=exc.message,
                    details=exc.details,
                    timestamp=time.time(),
                    request_id=request_id
                ),
                user_permissions=user_permissions
            )
    
    elif isinstance(exc, BusinessLogicError):
        # Add suggested actions for common business logic errors
        suggested_actions = []
        if "insufficient stock" in exc.message.lower():
            suggested_actions = [
                "Reduce requested quantity",
                "Check current stock levels",
                "Contact inventory manager"
            ]
        elif "invalid transaction state" in exc.message.lower():
            suggested_actions = [
                "Check transaction status",
                "Start a new transaction if needed",
                "Contact system administrator"
            ]
        
        error_response = BusinessLogicErrorResponse(
            error=ErrorDetails(
                code=exc.code,
                message=exc.message,
                details=exc.details,
                timestamp=time.time(),
                request_id=request_id
            ),
            suggested_actions=suggested_actions if suggested_actions else None
        )
    
    else:
        # Standard error response for other custom exceptions
        error_response = ApiErrorResponse(
            error=ErrorDetails(
                code=exc.code,
                message=exc.message,
                details=exc.details,
                timestamp=time.time(),
                request_id=request_id
            )
        )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump(),
        headers={"X-Request-ID": request_id}
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """
    Handle FastAPI HTTP exceptions.
    
    Args:
        request: The HTTP request that caused the exception
        exc: The HTTP exception that was raised
        
    Returns:
        JSONResponse: Formatted error response
    """
    request_id = get_request_id(request)
    
    # Map HTTP status codes to error codes
    error_code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
        422: "UNPROCESSABLE_ENTITY",
        429: "TOO_MANY_REQUESTS",
        500: "INTERNAL_SERVER_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE",
        504: "GATEWAY_TIMEOUT"
    }
    
    error_code = error_code_map.get(exc.status_code, "HTTP_ERROR")
    
    # Log the error
    logger.warning(
        f"HTTP Exception: {exc.status_code} - {exc.detail}",
        extra={
            "request_id": request_id,
            "status_code": exc.status_code,
            "detail": exc.detail,
            "path": request.url.path,
            "method": request.method,
            "employee_id": getattr(request.state, "employee_id", None)
        }
    )
    
    error_response = ApiErrorResponse(
        error=ErrorDetails(
            code=error_code,
            message=str(exc.detail),
            timestamp=time.time(),
            request_id=request_id
        )
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump(),
        headers={"X-Request-ID": request_id}
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Handle FastAPI request validation errors.
    
    Args:
        request: The HTTP request that caused the exception
        exc: The validation exception that was raised
        
    Returns:
        JSONResponse: Formatted validation error response
    """
    request_id = get_request_id(request)
    
    # Extract validation errors
    validation_errors = []
    for error in exc.errors():
        field_path = " -> ".join(str(loc) for loc in error["loc"])
        validation_errors.append(
            ValidationErrorDetail(
                field=field_path,
                value=error.get("input", "N/A"),
                constraint=error["type"],
                message=error["msg"]
            )
        )
    
    # Log the validation error
    logger.warning(
        f"Validation Error: {len(validation_errors)} field(s) failed validation",
        extra={
            "request_id": request_id,
            "validation_errors": [
                {
                    "field": err.field,
                    "constraint": err.constraint,
                    "message": err.message
                }
                for err in validation_errors
            ],
            "path": request.url.path,
            "method": request.method,
            "employee_id": getattr(request.state, "employee_id", None)
        }
    )
    
    error_response = ValidationErrorResponse(
        error=ErrorDetails(
            code="VALIDATION_ERROR",
            message="Request validation failed",
            details={
                "total_errors": len(validation_errors),
                "failed_fields": [err.field for err in validation_errors]
            },
            timestamp=time.time(),
            request_id=request_id
        ),
        validation_errors=validation_errors
    )
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_response.model_dump(),
        headers={"X-Request-ID": request_id}
    )


async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """
    Handle SQLAlchemy database errors.
    
    Args:
        request: The HTTP request that caused the exception
        exc: The SQLAlchemy exception that was raised
        
    Returns:
        JSONResponse: Formatted database error response
    """
    request_id = get_request_id(request)
    
    # Handle specific SQLAlchemy errors
    if isinstance(exc, IntegrityError):
        # Extract constraint information from the error
        error_message = str(exc.orig)
        
        # Common integrity constraint violations
        if "unique constraint" in error_message.lower():
            if "barcode" in error_message.lower():
                error_code = "DUPLICATE_BARCODE"
                message = "A product with this barcode already exists"
            elif "username" in error_message.lower():
                error_code = "DUPLICATE_USERNAME"
                message = "A user with this username already exists"
            elif "email" in error_message.lower():
                error_code = "DUPLICATE_EMAIL"
                message = "A user with this email already exists"
            else:
                error_code = "DUPLICATE_RESOURCE"
                message = "A resource with these details already exists"
        elif "foreign key constraint" in error_message.lower():
            error_code = "INVALID_REFERENCE"
            message = "Referenced resource does not exist"
        elif "not null constraint" in error_message.lower():
            error_code = "MISSING_REQUIRED_FIELD"
            message = "Required field is missing"
        else:
            error_code = "CONSTRAINT_VIOLATION"
            message = "Database constraint violation"
        
        status_code = status.HTTP_409_CONFLICT
    else:
        error_code = "DATABASE_ERROR"
        message = "Database operation failed"
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    
    # Log the database error
    logger.error(
        f"Database Error: {error_code} - {message}",
        extra={
            "request_id": request_id,
            "error_code": error_code,
            "original_error": str(exc),
            "path": request.url.path,
            "method": request.method,
            "employee_id": getattr(request.state, "employee_id", None)
        },
        exc_info=True
    )
    
    error_response = ApiErrorResponse(
        error=ErrorDetails(
            code=error_code,
            message=message,
            details={"database_error": str(exc.orig) if hasattr(exc, 'orig') else str(exc)},
            timestamp=time.time(),
            request_id=request_id
        )
    )
    
    return JSONResponse(
        status_code=status_code,
        content=error_response.model_dump(),
        headers={"X-Request-ID": request_id}
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Handle unexpected exceptions.
    
    Args:
        request: The HTTP request that caused the exception
        exc: The unexpected exception that was raised
        
    Returns:
        JSONResponse: Formatted generic error response
    """
    request_id = get_request_id(request)
    
    # Log the unexpected error with full traceback
    logger.error(
        f"Unexpected Error: {type(exc).__name__} - {str(exc)}",
        extra={
            "request_id": request_id,
            "exception_type": type(exc).__name__,
            "exception_message": str(exc),
            "traceback": traceback.format_exc(),
            "path": request.url.path,
            "method": request.method,
            "employee_id": getattr(request.state, "employee_id", None)
        },
        exc_info=True
    )
    
    # Don't expose internal error details in production
    error_response = ApiErrorResponse(
        error=ErrorDetails(
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected error occurred. Please try again later.",
            details={"error_type": type(exc).__name__} if hasattr(request.state, "debug") else None,
            timestamp=time.time(),
            request_id=request_id
        )
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response.model_dump(),
        headers={"X-Request-ID": request_id}
    )


def register_exception_handlers(app):
    """
    Register all exception handlers with the FastAPI application.
    
    Args:
        app: FastAPI application instance
    """
    # Custom Shop API exceptions
    app.add_exception_handler(ShopAPIException, shop_api_exception_handler)
    
    # FastAPI HTTP exceptions
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    
    # Request validation errors
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    
    # Database errors
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_exception_handler)
    
    # Generic exception handler (catch-all)
    app.add_exception_handler(Exception, generic_exception_handler)