"""
Custom exceptions for the Shop API.

This module defines custom exception classes that provide structured
error handling throughout the application.
"""

from typing import Any, Dict, Optional
from fastapi import HTTPException, status


class ShopAPIException(Exception):
    """
    Base exception class for Shop API.
    
    All custom exceptions should inherit from this class to ensure
    consistent error handling and logging.
    """
    
    def __init__(
        self,
        message: str,
        code: str,
        details: Optional[Any] = None,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    ):
        self.message = message
        self.code = code
        self.details = details
        self.status_code = status_code
        super().__init__(self.message)


class ValidationError(ShopAPIException):
    """Exception raised for validation errors."""
    
    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            details=details,
            status_code=status.HTTP_400_BAD_REQUEST
        )


class AuthenticationError(ShopAPIException):
    """Exception raised for authentication errors."""
    
    def __init__(self, message: str = "Authentication failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="AUTHENTICATION_ERROR",
            details=details,
            status_code=status.HTTP_401_UNAUTHORIZED
        )


class AuthorizationError(ShopAPIException):
    """Exception raised for authorization errors."""
    
    def __init__(self, message: str = "Access denied", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="AUTHORIZATION_ERROR",
            details=details,
            status_code=status.HTTP_403_FORBIDDEN
        )


class NotFoundError(ShopAPIException):
    """Exception raised when a resource is not found."""
    
    def __init__(self, resource: str, identifier: str, details: Optional[Any] = None):
        message = f"{resource} with identifier '{identifier}' not found"
        super().__init__(
            message=message,
            code="RESOURCE_NOT_FOUND",
            details=details,
            status_code=status.HTTP_404_NOT_FOUND
        )


class ConflictError(ShopAPIException):
    """Exception raised for resource conflicts."""
    
    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="RESOURCE_CONFLICT",
            details=details,
            status_code=status.HTTP_409_CONFLICT
        )


class BusinessLogicError(ShopAPIException):
    """Exception raised for business logic violations."""
    
    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="BUSINESS_LOGIC_ERROR",
            details=details,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY
        )


class InsufficientStockError(BusinessLogicError):
    """Exception raised when there is insufficient stock for an operation."""
    
    def __init__(self, product_name: str, requested: int, available: int):
        message = f"Insufficient stock for '{product_name}'. Requested: {requested}, Available: {available}"
        details = {
            "product_name": product_name,
            "requested_quantity": requested,
            "available_quantity": available
        }
        super().__init__(message=message, details=details)
        self.code = "INSUFFICIENT_STOCK"


class InvalidTransactionStateError(BusinessLogicError):
    """Exception raised when a transaction is in an invalid state for an operation."""
    
    def __init__(self, transaction_id: str, current_state: str, required_state: str):
        message = f"Transaction {transaction_id} is in state '{current_state}', but '{required_state}' is required"
        details = {
            "transaction_id": transaction_id,
            "current_state": current_state,
            "required_state": required_state
        }
        super().__init__(message=message, details=details)
        self.code = "INVALID_TRANSACTION_STATE"


class ProductNotFoundError(NotFoundError):
    """Exception raised when a product is not found."""
    
    def __init__(self, identifier: str, identifier_type: str = "ID"):
        super().__init__(
            resource="Product",
            identifier=identifier,
            details={"identifier_type": identifier_type}
        )
        self.code = "PRODUCT_NOT_FOUND"


class EmployeeNotFoundError(NotFoundError):
    """Exception raised when an employee is not found."""
    
    def __init__(self, identifier: str, identifier_type: str = "ID"):
        super().__init__(
            resource="Employee",
            identifier=identifier,
            details={"identifier_type": identifier_type}
        )
        self.code = "EMPLOYEE_NOT_FOUND"


class TransactionNotFoundError(NotFoundError):
    """Exception raised when a transaction is not found."""
    
    def __init__(self, transaction_id: str):
        super().__init__(
            resource="Transaction",
            identifier=transaction_id
        )
        self.code = "TRANSACTION_NOT_FOUND"


class DuplicateBarcodeError(ConflictError):
    """Exception raised when attempting to create a product with a duplicate barcode."""
    
    def __init__(self, barcode: str):
        message = f"Product with barcode '{barcode}' already exists"
        details = {"barcode": barcode}
        super().__init__(message=message, details=details)
        self.code = "DUPLICATE_BARCODE"


class DuplicateUsernameError(ConflictError):
    """Exception raised when attempting to create an employee with a duplicate username."""
    
    def __init__(self, username: str):
        message = f"Employee with username '{username}' already exists"
        details = {"username": username}
        super().__init__(message=message, details=details)
        self.code = "DUPLICATE_USERNAME"


class DuplicateEmailError(ConflictError):
    """Exception raised when attempting to create an employee with a duplicate email."""
    
    def __init__(self, email: str):
        message = f"Employee with email '{email}' already exists"
        details = {"email": email}
        super().__init__(message=message, details=details)
        self.code = "DUPLICATE_EMAIL"


class DatabaseError(ShopAPIException):
    """Exception raised for database-related errors."""
    
    def __init__(self, message: str = "Database operation failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="DATABASE_ERROR",
            details=details,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


class ExternalServiceError(ShopAPIException):
    """Exception raised for external service errors."""
    
    def __init__(self, service: str, message: str, details: Optional[Any] = None):
        full_message = f"External service '{service}' error: {message}"
        super().__init__(
            message=full_message,
            code="EXTERNAL_SERVICE_ERROR",
            details=details,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE
        )


class RateLimitExceededError(ShopAPIException):
    """Exception raised when rate limit is exceeded."""
    
    def __init__(self, limit: int, window: str = "minute"):
        message = f"Rate limit exceeded. Maximum {limit} requests per {window}"
        details = {"limit": limit, "window": window}
        super().__init__(
            message=message,
            code="RATE_LIMIT_EXCEEDED",
            details=details,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS
        )