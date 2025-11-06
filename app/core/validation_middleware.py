"""
Validation middleware for integrating business logic validation into services.

This module provides decorators and middleware functions that automatically
apply business logic validation to service methods.
"""

from functools import wraps
from typing import Callable, Any, Dict, Optional, List
from uuid import UUID
from decimal import Decimal
from sqlalchemy.orm import Session

from app.core.validators import (
    StockValidator,
    TransactionValidator,
    EmployeePermissionValidator,
    BusinessRuleValidator
)
from app.core.exceptions import ValidationError, BusinessLogicError
from app.models.employee import Permission, Role


def validate_stock_availability(
    product_id_param: str = "product_id",
    quantity_param: str = "quantity",
    exclude_transaction_param: Optional[str] = None
):
    """
    Decorator to validate stock availability before executing a method.
    
    Args:
        product_id_param: Name of the parameter containing product ID
        quantity_param: Name of the parameter containing quantity
        exclude_transaction_param: Name of parameter containing transaction ID to exclude
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # Get database session from service instance
            if not hasattr(self, 'db'):
                raise ValidationError("Service must have 'db' attribute for validation")
            
            # Extract parameters
            product_id = kwargs.get(product_id_param)
            quantity = kwargs.get(quantity_param)
            exclude_transaction_id = None
            
            if exclude_transaction_param:
                exclude_transaction_id = kwargs.get(exclude_transaction_param)
            
            if product_id and quantity:
                validator = StockValidator(self.db)
                validator.validate_stock_availability(
                    product_id=UUID(product_id) if isinstance(product_id, str) else product_id,
                    requested_quantity=quantity,
                    exclude_transaction_id=exclude_transaction_id
                )
            
            return func(self, *args, **kwargs)
        return wrapper
    return decorator


def validate_transaction_state(
    transaction_id_param: str = "transaction_id",
    required_state: Optional[str] = None,
    must_be_modifiable: bool = False
):
    """
    Decorator to validate transaction state before executing a method.
    
    Args:
        transaction_id_param: Name of the parameter containing transaction ID
        required_state: Required transaction state
        must_be_modifiable: Whether transaction must be modifiable
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # Get database session from service instance
            if not hasattr(self, 'db'):
                raise ValidationError("Service must have 'db' attribute for validation")
            
            # Extract transaction ID
            transaction_id = kwargs.get(transaction_id_param)
            
            if transaction_id:
                validator = TransactionValidator(self.db)
                
                if must_be_modifiable:
                    validator.validate_transaction_modifiable(
                        transaction_id=UUID(transaction_id) if isinstance(transaction_id, str) else transaction_id,
                        operation=func.__name__
                    )
                elif required_state:
                    from app.models.transaction import TransactionStatus
                    validator.validate_transaction_state(
                        transaction_id=UUID(transaction_id) if isinstance(transaction_id, str) else transaction_id,
                        required_state=TransactionStatus(required_state),
                        operation=func.__name__
                    )
            
            return func(self, *args, **kwargs)
        return wrapper
    return decorator


def validate_employee_permission(
    employee_id_param: str = "employee_id",
    required_permission: Optional[Permission] = None,
    required_roles: Optional[List[Role]] = None,
    resource: Optional[str] = None
):
    """
    Decorator to validate employee permissions before executing a method.
    
    Args:
        employee_id_param: Name of the parameter containing employee ID
        required_permission: Required permission
        required_roles: Required roles (alternative to permission)
        resource: Resource being accessed
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # Get database session from service instance
            if not hasattr(self, 'db'):
                raise ValidationError("Service must have 'db' attribute for validation")
            
            # Extract employee ID
            employee_id = kwargs.get(employee_id_param)
            
            if employee_id:
                validator = EmployeePermissionValidator(self.db)
                
                if required_permission:
                    validator.validate_employee_permission(
                        employee_id=UUID(employee_id) if isinstance(employee_id, str) else employee_id,
                        required_permission=required_permission,
                        resource=resource,
                        action=func.__name__
                    )
                elif required_roles:
                    validator.validate_employee_role_access(
                        employee_id=UUID(employee_id) if isinstance(employee_id, str) else employee_id,
                        required_roles=required_roles,
                        resource=resource
                    )
            
            return func(self, *args, **kwargs)
        return wrapper
    return decorator


def validate_business_rules(
    validation_type: str,
    **validation_params
):
    """
    Decorator to apply comprehensive business rule validation.
    
    Args:
        validation_type: Type of validation to perform
        **validation_params: Additional validation parameters
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # Get database session from service instance
            if not hasattr(self, 'db'):
                raise ValidationError("Service must have 'db' attribute for validation")
            
            validator = BusinessRuleValidator(self.db)
            
            if validation_type == "transaction_creation":
                employee_id = kwargs.get("employee_id") or validation_params.get("employee_id")
                initial_items = kwargs.get("initial_items") or validation_params.get("initial_items")
                
                if employee_id:
                    validator.validate_transaction_creation(
                        employee_id=UUID(employee_id) if isinstance(employee_id, str) else employee_id,
                        initial_items=initial_items
                    )
            
            elif validation_type == "transaction_completion":
                transaction_id = kwargs.get("transaction_id") or validation_params.get("transaction_id")
                employee_id = kwargs.get("employee_id") or validation_params.get("employee_id")
                payment_amount = kwargs.get("payment_amount") or validation_params.get("payment_amount")
                
                if transaction_id and employee_id:
                    validator.validate_transaction_completion(
                        transaction_id=UUID(transaction_id) if isinstance(transaction_id, str) else transaction_id,
                        employee_id=UUID(employee_id) if isinstance(employee_id, str) else employee_id,
                        payment_amount=payment_amount
                    )
            
            elif validation_type == "product_management":
                employee_id = kwargs.get("employee_id") or validation_params.get("employee_id")
                operation = validation_params.get("operation", func.__name__.upper())
                product_data = kwargs.get("product_data") or validation_params.get("product_data")
                
                if employee_id:
                    validator.validate_product_management_operation(
                        employee_id=UUID(employee_id) if isinstance(employee_id, str) else employee_id,
                        operation=operation,
                        product_data=product_data
                    )
            
            return func(self, *args, **kwargs)
        return wrapper
    return decorator


class ValidationContext:
    """
    Context manager for validation operations that provides access to all validators.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.stock_validator = StockValidator(db)
        self.transaction_validator = TransactionValidator(db)
        self.permission_validator = EmployeePermissionValidator(db)
        self.business_validator = BusinessRuleValidator(db)
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        # Clean up if needed
        pass
    
    def validate_bulk_operation(
        self,
        operation_type: str,
        items: List[Dict[str, Any]],
        employee_id: Optional[UUID] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Validate a bulk operation with multiple items.
        
        Args:
            operation_type: Type of operation (stock_check, transaction_items, etc.)
            items: List of items to validate
            employee_id: Employee performing the operation
            **kwargs: Additional validation parameters
            
        Returns:
            Dict with validation results
        """
        if operation_type == "stock_availability":
            return self.stock_validator.validate_bulk_stock_availability(
                items=items,
                exclude_transaction_id=kwargs.get("exclude_transaction_id")
            )
        
        elif operation_type == "transaction_items":
            # Validate each item can be added to transaction
            transaction_id = kwargs.get("transaction_id")
            results = []
            
            for item in items:
                try:
                    if employee_id:
                        self.business_validator.validate_transaction_item_addition(
                            transaction_id=transaction_id,
                            employee_id=employee_id,
                            product_id=UUID(item["product_id"]),
                            quantity=item["quantity"]
                        )
                    results.append({
                        "item": item,
                        "is_valid": True,
                        "error": None
                    })
                except Exception as e:
                    results.append({
                        "item": item,
                        "is_valid": False,
                        "error": {
                            "code": getattr(e, 'code', 'VALIDATION_ERROR'),
                            "message": str(e)
                        }
                    })
            
            return {
                "operation_type": operation_type,
                "total_items": len(items),
                "valid_items": len([r for r in results if r["is_valid"]]),
                "results": results
            }
        
        else:
            raise ValidationError(f"Unknown bulk operation type: {operation_type}")


def create_validation_context(db: Session) -> ValidationContext:
    """
    Factory function to create a validation context.
    
    Args:
        db: Database session
        
    Returns:
        ValidationContext: Configured validation context
    """
    return ValidationContext(db)


# Utility functions for common validation patterns

def validate_currency_amount(amount: Any, field_name: str = "amount") -> Decimal:
    """
    Validate and convert a currency amount.
    
    Args:
        amount: Amount to validate
        field_name: Name of the field for error messages
        
    Returns:
        Decimal: Validated amount
        
    Raises:
        ValidationError: If amount is invalid
    """
    try:
        decimal_amount = Decimal(str(amount))
    except (ValueError, TypeError):
        raise ValidationError(
            f"Invalid {field_name}: must be a valid number",
            details={"field": field_name, "value": amount}
        )
    
    if decimal_amount < 0:
        raise ValidationError(
            f"Invalid {field_name}: cannot be negative",
            details={"field": field_name, "value": float(decimal_amount)}
        )
    
    # Check decimal places (currency should have max 2 decimal places)
    if decimal_amount.as_tuple().exponent < -2:
        raise ValidationError(
            f"Invalid {field_name}: cannot have more than 2 decimal places",
            details={"field": field_name, "value": float(decimal_amount)}
        )
    
    return decimal_amount


def validate_positive_integer(value: Any, field_name: str = "value") -> int:
    """
    Validate and convert a positive integer.
    
    Args:
        value: Value to validate
        field_name: Name of the field for error messages
        
    Returns:
        int: Validated integer
        
    Raises:
        ValidationError: If value is invalid
    """
    try:
        int_value = int(value)
    except (ValueError, TypeError):
        raise ValidationError(
            f"Invalid {field_name}: must be a valid integer",
            details={"field": field_name, "value": value}
        )
    
    if int_value <= 0:
        raise ValidationError(
            f"Invalid {field_name}: must be positive",
            details={"field": field_name, "value": int_value}
        )
    
    return int_value


def validate_uuid(value: Any, field_name: str = "id") -> UUID:
    """
    Validate and convert a UUID.
    
    Args:
        value: Value to validate
        field_name: Name of the field for error messages
        
    Returns:
        UUID: Validated UUID
        
    Raises:
        ValidationError: If value is invalid
    """
    if isinstance(value, UUID):
        return value
    
    try:
        return UUID(str(value))
    except (ValueError, TypeError):
        raise ValidationError(
            f"Invalid {field_name}: must be a valid UUID",
            details={"field": field_name, "value": str(value)}
        )