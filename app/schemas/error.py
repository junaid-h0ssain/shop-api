"""
Error response schemas for the Shop API.

This module defines Pydantic models for structured error responses
that provide consistent error formatting across all API endpoints.
"""

from datetime import datetime, timezone
from typing import Any, Optional
from pydantic import BaseModel, Field
from uuid import UUID


class ErrorDetails(BaseModel):
    """
    Detailed error information.
    
    This model provides structured error details including error codes,
    messages, and additional context for debugging and user feedback.
    """
    
    code: str = Field(
        ...,
        description="Machine-readable error code for programmatic handling",
        example="VALIDATION_ERROR"
    )
    
    message: str = Field(
        ...,
        description="Human-readable error message",
        example="The provided data is invalid"
    )
    
    details: Optional[Any] = Field(
        None,
        description="Additional error context and debugging information",
        example={"field": "email", "reason": "Invalid email format"}
    )
    
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When the error occurred (UTC)",
        example="2023-12-07T10:30:00Z"
    )
    
    request_id: Optional[str] = Field(
        None,
        description="Unique request identifier for tracing",
        example="550e8400-e29b-41d4-a716-446655440000"
    )


class ApiErrorResponse(BaseModel):
    """
    Standard API error response format.
    
    This model ensures all error responses follow a consistent structure
    for better client-side error handling and debugging.
    """
    
    error: ErrorDetails = Field(
        ...,
        description="Error details and context"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": {
                    "code": "PRODUCT_NOT_FOUND",
                    "message": "Product with identifier 'ABC123' not found",
                    "details": {
                        "identifier_type": "barcode",
                        "searched_value": "ABC123"
                    },
                    "timestamp": "2023-12-07T10:30:00Z",
                    "request_id": "550e8400-e29b-41d4-a716-446655440000"
                }
            }
        }


class ValidationErrorDetail(BaseModel):
    """
    Detailed validation error information.
    
    This model provides specific information about validation failures
    including field names, values, and constraint violations.
    """
    
    field: str = Field(
        ...,
        description="Name of the field that failed validation",
        example="email"
    )
    
    value: Any = Field(
        ...,
        description="The invalid value that was provided",
        example="invalid-email"
    )
    
    constraint: str = Field(
        ...,
        description="The validation constraint that was violated",
        example="email_format"
    )
    
    message: str = Field(
        ...,
        description="Human-readable validation error message",
        example="Invalid email format"
    )


class ValidationErrorResponse(BaseModel):
    """
    Response format for validation errors.
    
    This model provides detailed information about multiple validation
    failures that can occur when processing request data.
    """
    
    error: ErrorDetails = Field(
        ...,
        description="General error information"
    )
    
    validation_errors: list[ValidationErrorDetail] = Field(
        ...,
        description="Detailed validation error information for each field"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed",
                    "details": {
                        "total_errors": 2,
                        "failed_fields": ["email", "price"]
                    },
                    "timestamp": "2023-12-07T10:30:00Z",
                    "request_id": "550e8400-e29b-41d4-a716-446655440000"
                },
                "validation_errors": [
                    {
                        "field": "email",
                        "value": "invalid-email",
                        "constraint": "email_format",
                        "message": "Invalid email format"
                    },
                    {
                        "field": "price",
                        "value": -10.50,
                        "constraint": "positive_number",
                        "message": "Price must be greater than zero"
                    }
                ]
            }
        }


class BusinessLogicErrorResponse(BaseModel):
    """
    Response format for business logic errors.
    
    This model provides information about business rule violations
    and operational constraints that prevent request completion.
    """
    
    error: ErrorDetails = Field(
        ...,
        description="Business logic error information"
    )
    
    suggested_actions: Optional[list[str]] = Field(
        None,
        description="Suggested actions to resolve the error",
        example=[
            "Check current stock levels",
            "Reduce requested quantity",
            "Contact inventory manager"
        ]
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": {
                    "code": "INSUFFICIENT_STOCK",
                    "message": "Insufficient stock for 'Premium Coffee'. Requested: 10, Available: 3",
                    "details": {
                        "product_name": "Premium Coffee",
                        "requested_quantity": 10,
                        "available_quantity": 3,
                        "product_id": "550e8400-e29b-41d4-a716-446655440000"
                    },
                    "timestamp": "2023-12-07T10:30:00Z",
                    "request_id": "550e8400-e29b-41d4-a716-446655440000"
                },
                "suggested_actions": [
                    "Reduce quantity to 3 or less",
                    "Check if more stock is expected",
                    "Consider alternative products"
                ]
            }
        }


class AuthenticationErrorResponse(BaseModel):
    """
    Response format for authentication errors.
    
    This model provides information about authentication failures
    and guidance for proper authentication.
    """
    
    error: ErrorDetails = Field(
        ...,
        description="Authentication error information"
    )
    
    auth_url: Optional[str] = Field(
        None,
        description="URL for authentication endpoint",
        example="/api/v1/auth/login"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": {
                    "code": "AUTHENTICATION_ERROR",
                    "message": "Invalid credentials provided",
                    "details": {
                        "username": "john_doe",
                        "reason": "password_mismatch"
                    },
                    "timestamp": "2023-12-07T10:30:00Z",
                    "request_id": "550e8400-e29b-41d4-a716-446655440000"
                },
                "auth_url": "/api/v1/auth/login"
            }
        }


class AuthorizationErrorResponse(BaseModel):
    """
    Response format for authorization errors.
    
    This model provides information about permission failures
    and required access levels.
    """
    
    error: ErrorDetails = Field(
        ...,
        description="Authorization error information"
    )
    
    required_permissions: Optional[list[str]] = Field(
        None,
        description="Permissions required to access this resource",
        example=["READ_PRODUCTS", "WRITE_PRODUCTS"]
    )
    
    user_permissions: Optional[list[str]] = Field(
        None,
        description="Current user permissions",
        example=["READ_PRODUCTS"]
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": {
                    "code": "AUTHORIZATION_ERROR",
                    "message": "Insufficient permissions to access this resource",
                    "details": {
                        "resource": "/api/v1/products",
                        "action": "CREATE",
                        "user_role": "CASHIER"
                    },
                    "timestamp": "2023-12-07T10:30:00Z",
                    "request_id": "550e8400-e29b-41d4-a716-446655440000"
                },
                "required_permissions": ["WRITE_PRODUCTS"],
                "user_permissions": ["READ_PRODUCTS", "PROCESS_TRANSACTIONS"]
            }
        }