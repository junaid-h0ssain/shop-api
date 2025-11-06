"""
Business logic validation for the Shop API.

This module provides comprehensive validation functions for business rules
and constraints according to requirements 2.5, 4.1, 4.2, 3.3.
"""

from typing import Optional, List, Dict, Any, Tuple
from decimal import Decimal
from datetime import datetime, timezone
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import func, and_

from app.core.exceptions import (
    ValidationError,
    BusinessLogicError,
    InsufficientStockError,
    InvalidTransactionStateError,
    AuthorizationError,
    ProductNotFoundError,
    EmployeeNotFoundError,
    TransactionNotFoundError
)
from app.models.product import Product
from app.models.employee import Employee, Permission, Role
from app.models.transaction import Transaction, TransactionStatus, TransactionItem


class StockValidator:
    """
    Validator for stock availability and inventory constraints.
    
    Implements validation according to requirement 2.5 (stock availability validation).
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def validate_stock_availability(
        self, 
        product_id: UUID, 
        requested_quantity: int,
        exclude_transaction_id: Optional[UUID] = None
    ) -> Dict[str, Any]:
        """
        Validate that sufficient stock is available for a request.
        
        Args:
            product_id: Product UUID
            requested_quantity: Quantity being requested
            exclude_transaction_id: Transaction ID to exclude from pending calculations
            
        Returns:
            Dict with validation result and details
            
        Raises:
            ProductNotFoundError: If product doesn't exist
            InsufficientStockError: If insufficient stock available
        """
        # Get product
        product = self.db.query(Product).filter(Product.id == product_id).first()
        
        if not product:
            raise ProductNotFoundError(str(product_id))
        
        if not product.is_active:
            raise BusinessLogicError(
                f"Product '{product.name}' is not active and cannot be sold",
                details={"product_id": str(product_id), "product_name": product.name}
            )
        
        # Calculate reserved stock from pending transactions
        reserved_query = self.db.query(
            func.sum(TransactionItem.quantity)
        ).join(Transaction).filter(
            and_(
                TransactionItem.product_id == product_id,
                Transaction.status == TransactionStatus.PENDING.value
            )
        )
        
        # Exclude specific transaction if provided (for updates)
        if exclude_transaction_id:
            reserved_query = reserved_query.filter(
                Transaction.id != exclude_transaction_id
            )
        
        reserved_stock = reserved_query.scalar() or 0
        available_stock = product.stock_quantity - reserved_stock
        
        # Validate availability
        if requested_quantity > available_stock:
            raise InsufficientStockError(
                product_name=product.name,
                requested=requested_quantity,
                available=available_stock
            )
        
        return {
            "product_id": str(product_id),
            "product_name": product.name,
            "current_stock": product.stock_quantity,
            "reserved_stock": reserved_stock,
            "available_stock": available_stock,
            "requested_quantity": requested_quantity,
            "is_available": True,
            "is_low_stock": available_stock <= product.min_stock_level
        }
    
    def validate_bulk_stock_availability(
        self, 
        items: List[Dict[str, Any]],
        exclude_transaction_id: Optional[UUID] = None
    ) -> Dict[str, Any]:
        """
        Validate stock availability for multiple items at once.
        
        Args:
            items: List of items with product_id and quantity
            exclude_transaction_id: Transaction ID to exclude from pending calculations
            
        Returns:
            Dict with validation results for all items
            
        Raises:
            InsufficientStockError: If any item has insufficient stock
        """
        validation_results = []
        total_issues = 0
        
        for item in items:
            try:
                result = self.validate_stock_availability(
                    product_id=UUID(item['product_id']),
                    requested_quantity=item['quantity'],
                    exclude_transaction_id=exclude_transaction_id
                )
                validation_results.append({
                    "item": item,
                    "validation": result,
                    "is_valid": True,
                    "error": None
                })
            except (ProductNotFoundError, InsufficientStockError, BusinessLogicError) as e:
                validation_results.append({
                    "item": item,
                    "validation": None,
                    "is_valid": False,
                    "error": {
                        "code": e.code,
                        "message": e.message,
                        "details": e.details
                    }
                })
                total_issues += 1
        
        # If any items have issues, raise the first error
        if total_issues > 0:
            first_error = next(r for r in validation_results if not r["is_valid"])
            error_info = first_error["error"]
            
            if error_info["code"] == "INSUFFICIENT_STOCK":
                details = error_info["details"]
                raise InsufficientStockError(
                    product_name=details["product_name"],
                    requested=details["requested_quantity"],
                    available=details["available_quantity"]
                )
            else:
                raise BusinessLogicError(
                    message=error_info["message"],
                    details=error_info["details"]
                )
        
        return {
            "all_items_valid": True,
            "total_items": len(items),
            "validation_results": validation_results
        }
    
    def validate_stock_adjustment(
        self,
        product_id: UUID,
        quantity_change: int,
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Validate a stock adjustment operation.
        
        Args:
            product_id: Product UUID
            quantity_change: Change in quantity (positive or negative)
            reason: Reason for the adjustment
            
        Returns:
            Dict with validation result
            
        Raises:
            ProductNotFoundError: If product doesn't exist
            BusinessLogicError: If adjustment would result in negative stock
        """
        product = self.db.query(Product).filter(Product.id == product_id).first()
        
        if not product:
            raise ProductNotFoundError(str(product_id))
        
        new_stock = product.stock_quantity + quantity_change
        
        if new_stock < 0:
            raise BusinessLogicError(
                f"Stock adjustment would result in negative stock for '{product.name}'. "
                f"Current: {product.stock_quantity}, Change: {quantity_change}, "
                f"Result: {new_stock}",
                details={
                    "product_id": str(product_id),
                    "product_name": product.name,
                    "current_stock": product.stock_quantity,
                    "quantity_change": quantity_change,
                    "resulting_stock": new_stock
                }
            )
        
        return {
            "product_id": str(product_id),
            "product_name": product.name,
            "current_stock": product.stock_quantity,
            "quantity_change": quantity_change,
            "new_stock": new_stock,
            "is_valid": True,
            "will_be_low_stock": new_stock <= product.min_stock_level
        }


class TransactionValidator:
    """
    Validator for transaction state and business rules.
    
    Implements validation according to requirements 4.1, 4.2 (transaction state validation).
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def validate_transaction_state(
        self,
        transaction_id: UUID,
        required_state: TransactionStatus,
        operation: str
    ) -> Dict[str, Any]:
        """
        Validate that a transaction is in the required state for an operation.
        
        Args:
            transaction_id: Transaction UUID
            required_state: Required transaction state
            operation: Operation being attempted
            
        Returns:
            Dict with validation result
            
        Raises:
            TransactionNotFoundError: If transaction doesn't exist
            InvalidTransactionStateError: If transaction is in wrong state
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise TransactionNotFoundError(str(transaction_id))
        
        current_state = TransactionStatus(transaction.status)
        
        if current_state != required_state:
            raise InvalidTransactionStateError(
                transaction_id=str(transaction_id),
                current_state=current_state.value,
                required_state=required_state.value
            )
        
        return {
            "transaction_id": str(transaction_id),
            "current_state": current_state.value,
            "required_state": required_state.value,
            "operation": operation,
            "is_valid": True
        }
    
    def validate_transaction_modifiable(
        self,
        transaction_id: UUID,
        operation: str
    ) -> Dict[str, Any]:
        """
        Validate that a transaction can be modified.
        
        Args:
            transaction_id: Transaction UUID
            operation: Operation being attempted
            
        Returns:
            Dict with validation result
            
        Raises:
            TransactionNotFoundError: If transaction doesn't exist
            InvalidTransactionStateError: If transaction cannot be modified
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise TransactionNotFoundError(str(transaction_id))
        
        if not transaction.is_modifiable():
            raise InvalidTransactionStateError(
                transaction_id=str(transaction_id),
                current_state=transaction.status,
                required_state="PENDING"
            )
        
        return {
            "transaction_id": str(transaction_id),
            "current_state": transaction.status,
            "is_modifiable": True,
            "operation": operation
        }
    
    def validate_transaction_completion(
        self,
        transaction_id: UUID
    ) -> Dict[str, Any]:
        """
        Validate that a transaction can be completed.
        
        Args:
            transaction_id: Transaction UUID
            
        Returns:
            Dict with validation result
            
        Raises:
            TransactionNotFoundError: If transaction doesn't exist
            BusinessLogicError: If transaction cannot be completed
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise TransactionNotFoundError(str(transaction_id))
        
        # Check transaction state
        if transaction.status != TransactionStatus.PENDING.value:
            raise InvalidTransactionStateError(
                transaction_id=str(transaction_id),
                current_state=transaction.status,
                required_state=TransactionStatus.PENDING.value
            )
        
        # Check if transaction has items
        if not transaction.items:
            raise BusinessLogicError(
                "Cannot complete transaction with no items",
                details={
                    "transaction_id": str(transaction_id),
                    "item_count": 0
                }
            )
        
        # Validate all items have positive quantities
        invalid_items = [
            item for item in transaction.items 
            if item.quantity <= 0
        ]
        
        if invalid_items:
            raise BusinessLogicError(
                "Transaction contains items with invalid quantities",
                details={
                    "transaction_id": str(transaction_id),
                    "invalid_items": [
                        {
                            "item_id": str(item.id),
                            "product_name": item.name,
                            "quantity": item.quantity
                        }
                        for item in invalid_items
                    ]
                }
            )
        
        # Validate total amount is positive
        if transaction.total_amount <= 0:
            raise BusinessLogicError(
                "Cannot complete transaction with zero or negative total",
                details={
                    "transaction_id": str(transaction_id),
                    "total_amount": float(transaction.total_amount)
                }
            )
        
        return {
            "transaction_id": str(transaction_id),
            "item_count": len(transaction.items),
            "total_amount": float(transaction.total_amount),
            "can_complete": True
        }
    
    def validate_payment_amount(
        self,
        transaction_id: UUID,
        payment_amount: Decimal,
        tolerance: Decimal = Decimal('0.01')
    ) -> Dict[str, Any]:
        """
        Validate payment amount against transaction total.
        
        Args:
            transaction_id: Transaction UUID
            payment_amount: Payment amount
            tolerance: Acceptable difference tolerance
            
        Returns:
            Dict with validation result
            
        Raises:
            TransactionNotFoundError: If transaction doesn't exist
            BusinessLogicError: If payment amount is invalid
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise TransactionNotFoundError(str(transaction_id))
        
        if payment_amount <= 0:
            raise BusinessLogicError(
                "Payment amount must be positive",
                details={
                    "payment_amount": float(payment_amount),
                    "transaction_total": float(transaction.total_amount)
                }
            )
        
        difference = payment_amount - transaction.total_amount
        is_valid = abs(difference) <= tolerance
        
        if difference < -tolerance:
            raise BusinessLogicError(
                f"Payment amount is insufficient. "
                f"Required: ${transaction.total_amount:.2f}, "
                f"Provided: ${payment_amount:.2f}, "
                f"Shortage: ${abs(difference):.2f}",
                details={
                    "payment_amount": float(payment_amount),
                    "transaction_total": float(transaction.total_amount),
                    "shortage": float(abs(difference))
                }
            )
        
        return {
            "transaction_id": str(transaction_id),
            "transaction_total": float(transaction.total_amount),
            "payment_amount": float(payment_amount),
            "difference": float(difference),
            "is_valid": is_valid,
            "change_due": float(max(Decimal('0.00'), difference))
        }


class EmployeePermissionValidator:
    """
    Validator for employee permissions and authorization.
    
    Implements validation according to requirement 3.3 (employee permission validation).
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def validate_employee_permission(
        self,
        employee_id: UUID,
        required_permission: Permission,
        resource: Optional[str] = None,
        action: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Validate that an employee has the required permission.
        
        Args:
            employee_id: Employee UUID
            required_permission: Required permission
            resource: Resource being accessed (optional)
            action: Action being performed (optional)
            
        Returns:
            Dict with validation result
            
        Raises:
            EmployeeNotFoundError: If employee doesn't exist
            AuthorizationError: If employee lacks permission
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            raise EmployeeNotFoundError(str(employee_id))
        
        if not employee.is_active:
            raise AuthorizationError(
                "Employee account is not active",
                details={
                    "employee_id": str(employee_id),
                    "username": employee.username,
                    "is_active": False
                }
            )
        
        if not employee.has_permission(required_permission):
            user_permissions = [perm.value for perm in employee.get_all_permissions()]
            
            raise AuthorizationError(
                f"Employee does not have required permission: {required_permission.value}",
                details={
                    "employee_id": str(employee_id),
                    "username": employee.username,
                    "role": employee.role.value,
                    "required_permission": required_permission.value,
                    "user_permissions": user_permissions,
                    "resource": resource,
                    "action": action
                }
            )
        
        return {
            "employee_id": str(employee_id),
            "username": employee.username,
            "role": employee.role.value,
            "required_permission": required_permission.value,
            "has_permission": True,
            "resource": resource,
            "action": action
        }
    
    def validate_employee_role_access(
        self,
        employee_id: UUID,
        required_roles: List[Role],
        resource: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Validate that an employee has one of the required roles.
        
        Args:
            employee_id: Employee UUID
            required_roles: List of acceptable roles
            resource: Resource being accessed (optional)
            
        Returns:
            Dict with validation result
            
        Raises:
            EmployeeNotFoundError: If employee doesn't exist
            AuthorizationError: If employee doesn't have required role
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            raise EmployeeNotFoundError(str(employee_id))
        
        if not employee.is_active:
            raise AuthorizationError(
                "Employee account is not active",
                details={
                    "employee_id": str(employee_id),
                    "username": employee.username,
                    "is_active": False
                }
            )
        
        if employee.role not in required_roles:
            raise AuthorizationError(
                f"Employee role '{employee.role.value}' is not authorized for this resource",
                details={
                    "employee_id": str(employee_id),
                    "username": employee.username,
                    "current_role": employee.role.value,
                    "required_roles": [role.value for role in required_roles],
                    "resource": resource
                }
            )
        
        return {
            "employee_id": str(employee_id),
            "username": employee.username,
            "current_role": employee.role.value,
            "required_roles": [role.value for role in required_roles],
            "has_access": True,
            "resource": resource
        }
    
    def validate_employee_active(
        self,
        employee_id: UUID
    ) -> Dict[str, Any]:
        """
        Validate that an employee account is active.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            Dict with validation result
            
        Raises:
            EmployeeNotFoundError: If employee doesn't exist
            AuthorizationError: If employee is not active
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            raise EmployeeNotFoundError(str(employee_id))
        
        if not employee.is_active:
            raise AuthorizationError(
                "Employee account is not active",
                details={
                    "employee_id": str(employee_id),
                    "username": employee.username,
                    "is_active": False,
                    "deactivated_at": employee.updated_at.isoformat() if employee.updated_at else None
                }
            )
        
        return {
            "employee_id": str(employee_id),
            "username": employee.username,
            "is_active": True,
            "last_login": employee.last_login.isoformat() if employee.last_login else None
        }


class BusinessRuleValidator:
    """
    Comprehensive validator for complex business rules.
    
    Combines multiple validation types for comprehensive business logic validation.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.stock_validator = StockValidator(db)
        self.transaction_validator = TransactionValidator(db)
        self.permission_validator = EmployeePermissionValidator(db)
    
    def validate_transaction_creation(
        self,
        employee_id: UUID,
        initial_items: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Validate transaction creation with employee permissions and stock availability.
        
        Args:
            employee_id: Employee creating the transaction
            initial_items: Initial items to add (optional)
            
        Returns:
            Dict with validation results
        """
        # Validate employee permissions
        self.permission_validator.validate_employee_permission(
            employee_id=employee_id,
            required_permission=Permission.PROCESS_TRANSACTIONS,
            resource="transactions",
            action="CREATE"
        )
        
        # Validate stock availability for initial items if provided
        stock_validation = None
        if initial_items:
            stock_validation = self.stock_validator.validate_bulk_stock_availability(
                items=initial_items
            )
        
        return {
            "employee_authorized": True,
            "stock_validation": stock_validation,
            "can_create_transaction": True
        }
    
    def validate_transaction_item_addition(
        self,
        transaction_id: UUID,
        employee_id: UUID,
        product_id: UUID,
        quantity: int
    ) -> Dict[str, Any]:
        """
        Validate adding an item to a transaction.
        
        Args:
            transaction_id: Transaction UUID
            employee_id: Employee performing the action
            product_id: Product being added
            quantity: Quantity being added
            
        Returns:
            Dict with validation results
        """
        # Validate transaction state
        self.transaction_validator.validate_transaction_modifiable(
            transaction_id=transaction_id,
            operation="ADD_ITEM"
        )
        
        # Validate employee permissions
        self.permission_validator.validate_employee_permission(
            employee_id=employee_id,
            required_permission=Permission.PROCESS_TRANSACTIONS,
            resource="transactions",
            action="MODIFY"
        )
        
        # Validate stock availability
        stock_validation = self.stock_validator.validate_stock_availability(
            product_id=product_id,
            requested_quantity=quantity,
            exclude_transaction_id=transaction_id
        )
        
        return {
            "transaction_modifiable": True,
            "employee_authorized": True,
            "stock_available": True,
            "stock_validation": stock_validation,
            "can_add_item": True
        }
    
    def validate_transaction_completion(
        self,
        transaction_id: UUID,
        employee_id: UUID,
        payment_amount: Optional[Decimal] = None
    ) -> Dict[str, Any]:
        """
        Validate transaction completion with all business rules.
        
        Args:
            transaction_id: Transaction UUID
            employee_id: Employee completing the transaction
            payment_amount: Payment amount (optional)
            
        Returns:
            Dict with validation results
        """
        # Validate employee permissions
        self.permission_validator.validate_employee_permission(
            employee_id=employee_id,
            required_permission=Permission.PROCESS_TRANSACTIONS,
            resource="transactions",
            action="COMPLETE"
        )
        
        # Validate transaction can be completed
        completion_validation = self.transaction_validator.validate_transaction_completion(
            transaction_id=transaction_id
        )
        
        # Get transaction for stock validation
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        # Validate stock availability for all items
        items = [
            {"product_id": str(item.product_id), "quantity": item.quantity}
            for item in transaction.items
        ]
        
        stock_validation = self.stock_validator.validate_bulk_stock_availability(
            items=items,
            exclude_transaction_id=transaction_id
        )
        
        # Validate payment amount if provided
        payment_validation = None
        if payment_amount is not None:
            payment_validation = self.transaction_validator.validate_payment_amount(
                transaction_id=transaction_id,
                payment_amount=payment_amount
            )
        
        return {
            "employee_authorized": True,
            "transaction_completable": True,
            "stock_available": True,
            "payment_valid": payment_validation is not None,
            "completion_validation": completion_validation,
            "stock_validation": stock_validation,
            "payment_validation": payment_validation,
            "can_complete": True
        }
    
    def validate_product_management_operation(
        self,
        employee_id: UUID,
        operation: str,
        product_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Validate product management operations.
        
        Args:
            employee_id: Employee performing the operation
            operation: Operation being performed (CREATE, UPDATE, DELETE)
            product_data: Product data for validation (optional)
            
        Returns:
            Dict with validation results
        """
        # Validate employee permissions
        if operation in ["CREATE", "UPDATE", "DELETE"]:
            required_permission = Permission.WRITE_PRODUCTS
        else:
            required_permission = Permission.READ_PRODUCTS
        
        self.permission_validator.validate_employee_permission(
            employee_id=employee_id,
            required_permission=required_permission,
            resource="products",
            action=operation
        )
        
        # Additional validation for stock adjustments
        stock_validation = None
        if product_data and "stock_quantity" in product_data and operation == "UPDATE":
            # This would need the current product to calculate the change
            # For now, just validate the new stock is not negative
            if product_data["stock_quantity"] < 0:
                raise BusinessLogicError(
                    "Stock quantity cannot be negative",
                    details={"stock_quantity": product_data["stock_quantity"]}
                )
        
        return {
            "employee_authorized": True,
            "operation": operation,
            "stock_validation": stock_validation,
            "can_perform_operation": True
        }