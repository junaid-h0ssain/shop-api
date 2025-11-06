"""
Transaction processing service for managing transaction lifecycle and billing operations.
"""

from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, asc, func
from fastapi import HTTPException, status
from decimal import Decimal
import uuid
from datetime import datetime, timezone

from app.models.transaction import Transaction, TransactionItem, TransactionStatus
from app.models.product import Product
from app.models.stock_movement import StockMovement, MovementType
from app.schemas.transaction import (
    TransactionCreate,
    TransactionUpdate,
    TransactionComplete,
    TransactionResponse,
    TransactionItemCreate,
    TransactionItemUpdate,
    TransactionItemResponse,
    TransactionListResponse,
    TransactionSummary,
    TransactionReceipt,
    TransactionReceiptItem,
    TransactionStats
)
from app.services.inventory import InventoryService
from app.core.exceptions import (
    TransactionNotFoundError,
    InvalidTransactionStateError,
    ProductNotFoundError,
    BusinessLogicError
)
from app.core.validators import TransactionValidator, BusinessRuleValidator


class TransactionService:
    """
    Service class for transaction processing and lifecycle management.
    
    Handles transaction creation, item management, billing calculations,
    and completion according to requirements 4.1-4.5.
    """
    
    def __init__(self, db: Session):
        """Initialize the transaction service with database session."""
        self.db = db
        self.inventory_service = InventoryService(db)
        self.transaction_validator = TransactionValidator(db)
        self.business_validator = BusinessRuleValidator(db)
    
    # Transaction Lifecycle Management (Requirement 4.1, 4.2, 4.5)
    
    def create_transaction(self, transaction_data: TransactionCreate) -> TransactionResponse:
        """
        Create a new transaction and initialize it.
        
        Args:
            transaction_data: Transaction creation data
            
        Returns:
            TransactionResponse: Created transaction details
        """
        # Create new transaction with PENDING status
        db_transaction = Transaction(
            employee_id=transaction_data.employee_id,
            status=TransactionStatus.PENDING.value,
            subtotal=Decimal('0.00'),
            tax_amount=Decimal('0.00'),
            total_amount=Decimal('0.00')
        )
        
        self.db.add(db_transaction)
        self.db.commit()
        self.db.refresh(db_transaction)
        
        return TransactionResponse.model_validate(db_transaction)
    
    def get_transaction(self, transaction_id: uuid.UUID) -> TransactionResponse:
        """
        Retrieve a transaction by ID with all items.
        
        Args:
            transaction_id: Transaction UUID
            
        Returns:
            TransactionResponse: Transaction details with items
            
        Raises:
            HTTPException: If transaction not found
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        return TransactionResponse.model_validate(transaction)
    
    def add_item_to_transaction(
        self, 
        transaction_id: uuid.UUID, 
        item_data: TransactionItemCreate
    ) -> TransactionItemResponse:
        """
        Add an item to an existing transaction.
        
        Args:
            transaction_id: Transaction UUID
            item_data: Item data to add
            
        Returns:
            TransactionItemResponse: Added item details
            
        Raises:
            HTTPException: If transaction not found, not modifiable, or insufficient stock
        """
        # Validate transaction state and stock availability using validators
        self.transaction_validator.validate_transaction_modifiable(
            transaction_id=transaction_id,
            operation="ADD_ITEM"
        )
        
        # Get transaction (we know it exists from validation)
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        # Get product and validate it exists and is active
        product = self.db.query(Product).filter(
            Product.id == item_data.product_id
        ).first()
        
        if not product:
            raise ProductNotFoundError(str(item_data.product_id))
        
        if not product.is_active:
            raise BusinessLogicError(
                f"Product '{product.name}' is not active and cannot be sold",
                details={"product_id": str(item_data.product_id), "product_name": product.name}
            )
        
        # Validate stock availability using inventory service (which now uses validators)
        stock_check = self.inventory_service.check_stock_availability(
            product.id, item_data.quantity
        )
        
        # Check if item already exists in transaction
        existing_item = self.db.query(TransactionItem).filter(
            and_(
                TransactionItem.transaction_id == transaction_id,
                TransactionItem.product_id == item_data.product_id
            )
        ).first()
        
        if existing_item:
            # Update existing item quantity
            new_quantity = existing_item.quantity + item_data.quantity
            
            # Verify total quantity availability (this will raise exception if insufficient)
            self.inventory_service.check_stock_availability(
                product.id, new_quantity
            )
            
            existing_item.update_quantity(new_quantity)
            self.db.flush()
            
            # Recalculate transaction totals
            transaction.calculate_totals()
            self.db.commit()
            self.db.refresh(existing_item)
            
            return TransactionItemResponse.model_validate(existing_item)
        else:
            # Create new transaction item
            transaction_item = TransactionItem(
                transaction_id=transaction_id,
                product_id=product.id,
                barcode=product.barcode,
                name=product.name,
                quantity=item_data.quantity,
                unit_price=product.price,
                total_price=product.price * item_data.quantity
            )
            
            self.db.add(transaction_item)
            self.db.flush()
            
            # Recalculate transaction totals
            transaction.calculate_totals()
            self.db.commit()
            self.db.refresh(transaction_item)
            
            return TransactionItemResponse.model_validate(transaction_item)
    
    def update_transaction_item(
        self,
        transaction_id: uuid.UUID,
        item_id: uuid.UUID,
        item_update: TransactionItemUpdate
    ) -> TransactionItemResponse:
        """
        Update an item in a transaction.
        
        Args:
            transaction_id: Transaction UUID
            item_id: Transaction item UUID
            item_update: Item update data
            
        Returns:
            TransactionItemResponse: Updated item details
            
        Raises:
            HTTPException: If transaction or item not found, not modifiable, or insufficient stock
        """
        # Get transaction and verify it's modifiable
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if not transaction.is_modifiable():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Transaction with status '{transaction.status}' cannot be modified"
            )
        
        # Get transaction item
        item = self.db.query(TransactionItem).filter(
            and_(
                TransactionItem.id == item_id,
                TransactionItem.transaction_id == transaction_id
            )
        ).first()
        
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction item with ID '{item_id}' not found in transaction"
            )
        
        # Update quantity if provided
        if item_update.quantity is not None:
            # Check stock availability for new quantity
            stock_check = self.inventory_service.check_stock_availability(
                item.product_id, item_update.quantity
            )
            
            if not stock_check["available"]:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Insufficient stock for '{item.name}'. "
                           f"Available: {stock_check['current_stock']}, "
                           f"Requested: {item_update.quantity}"
                )
            
            item.update_quantity(item_update.quantity)
        
        self.db.flush()
        
        # Recalculate transaction totals
        transaction.calculate_totals()
        self.db.commit()
        self.db.refresh(item)
        
        return TransactionItemResponse.model_validate(item)
    
    def remove_item_from_transaction(
        self,
        transaction_id: uuid.UUID,
        item_id: uuid.UUID
    ) -> bool:
        """
        Remove an item from a transaction.
        
        Args:
            transaction_id: Transaction UUID
            item_id: Transaction item UUID
            
        Returns:
            bool: True if item was removed
            
        Raises:
            HTTPException: If transaction or item not found, or not modifiable
        """
        # Get transaction and verify it's modifiable
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if not transaction.is_modifiable():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Transaction with status '{transaction.status}' cannot be modified"
            )
        
        # Get and remove transaction item
        item = self.db.query(TransactionItem).filter(
            and_(
                TransactionItem.id == item_id,
                TransactionItem.transaction_id == transaction_id
            )
        ).first()
        
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction item with ID '{item_id}' not found in transaction"
            )
        
        self.db.delete(item)
        self.db.flush()
        
        # Recalculate transaction totals
        transaction.calculate_totals()
        self.db.commit()
        
        return True
    
    def complete_transaction(
        self,
        transaction_id: uuid.UUID,
        completion_data: TransactionComplete,
        employee_id: Optional[uuid.UUID] = None
    ) -> TransactionResponse:
        """
        Complete a transaction and update inventory.
        
        Args:
            transaction_id: Transaction UUID
            completion_data: Transaction completion data
            employee_id: ID of employee completing the transaction
            
        Returns:
            TransactionResponse: Completed transaction details
            
        Raises:
            HTTPException: If transaction not found, not completable, or insufficient stock
        """
        # Get transaction and verify it can be completed
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if transaction.status != TransactionStatus.PENDING.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Transaction with status '{transaction.status}' cannot be completed"
            )
        
        if not transaction.items:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cannot complete transaction with no items"
            )
        
        # Verify stock availability for all items before processing
        for item in transaction.items:
            stock_check = self.inventory_service.check_stock_availability(
                item.product_id, item.quantity
            )
            
            if not stock_check["available"]:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Insufficient stock for '{item.name}'. "
                           f"Available: {stock_check['current_stock']}, "
                           f"Required: {item.quantity}"
                )
        
        try:
            # Update inventory for each item (Requirement 4.5, 1.1, 1.5)
            for item in transaction.items:
                # Deduct stock
                from app.schemas.product import ProductStockUpdate
                stock_update = ProductStockUpdate(
                    quantity_change=-item.quantity,
                    reason=f"Sale - Transaction {transaction.id}"
                )
                
                self.inventory_service.update_stock(
                    product_id=item.product_id,
                    stock_update=stock_update,
                    employee_id=employee_id,
                    transaction_id=transaction.id
                )
            
            # Complete the transaction
            transaction.complete_transaction(completion_data.payment_method)
            
            self.db.commit()
            self.db.refresh(transaction)
            
            return TransactionResponse.model_validate(transaction)
            
        except Exception as e:
            # Rollback on any error
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to complete transaction: {str(e)}"
            )
    
    def void_transaction(
        self,
        transaction_id: uuid.UUID,
        employee_id: Optional[uuid.UUID] = None,
        reason: Optional[str] = None
    ) -> TransactionResponse:
        """
        Void a transaction and restore inventory if it was completed.
        
        Args:
            transaction_id: Transaction UUID
            employee_id: ID of employee voiding the transaction
            reason: Reason for voiding
            
        Returns:
            TransactionResponse: Voided transaction details
            
        Raises:
            HTTPException: If transaction not found or cannot be voided
        """
        # Get transaction
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if transaction.status == TransactionStatus.VOIDED.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Transaction is already voided"
            )
        
        try:
            # If transaction was completed, restore inventory
            if transaction.status == TransactionStatus.COMPLETED.value:
                for item in transaction.items:
                    # Restore stock
                    from app.schemas.product import ProductStockUpdate
                    stock_update = ProductStockUpdate(
                        quantity_change=item.quantity,
                        reason=f"Void - Transaction {transaction.id}: {reason or 'No reason provided'}"
                    )
                    
                    self.inventory_service.update_stock(
                        product_id=item.product_id,
                        stock_update=stock_update,
                        employee_id=employee_id,
                        transaction_id=transaction.id
                    )
            
            # Void the transaction
            transaction.void_transaction()
            
            self.db.commit()
            self.db.refresh(transaction)
            
            return TransactionResponse.model_validate(transaction)
            
        except Exception as e:
            # Rollback on any error
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to void transaction: {str(e)}"
            )  
  
    # Billing Calculations (Requirements 4.1, 4.3)
    
    def calculate_transaction_totals(
        self,
        transaction_id: uuid.UUID,
        tax_rate: Optional[Decimal] = None,
        discount_amount: Optional[Decimal] = None,
        discount_percentage: Optional[Decimal] = None
    ) -> Dict[str, Decimal]:
        """
        Calculate subtotal, tax, and total for a transaction with support for discounts.
        
        Args:
            transaction_id: Transaction UUID
            tax_rate: Tax rate to apply (default from settings)
            discount_amount: Fixed discount amount
            discount_percentage: Percentage discount (0-100)
            
        Returns:
            Dict with calculated amounts
            
        Raises:
            HTTPException: If transaction not found
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        # Calculate subtotal from items
        subtotal = sum(item.total_price for item in transaction.items)
        
        # Apply discounts
        discounted_subtotal = subtotal
        discount_applied = Decimal('0.00')
        
        if discount_amount and discount_amount > 0:
            discount_applied = min(discount_amount, subtotal)
            discounted_subtotal = subtotal - discount_applied
        elif discount_percentage and discount_percentage > 0:
            if discount_percentage > 100:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Discount percentage cannot exceed 100%"
                )
            discount_applied = subtotal * (discount_percentage / 100)
            discounted_subtotal = subtotal - discount_applied
        
        # Calculate tax on discounted amount
        if tax_rate is None:
            tax_rate = Decimal('0.10')  # Default 10% tax rate
        
        tax_amount = discounted_subtotal * tax_rate
        total_amount = discounted_subtotal + tax_amount
        
        return {
            "subtotal": subtotal,
            "discount_applied": discount_applied,
            "discounted_subtotal": discounted_subtotal,
            "tax_rate": tax_rate,
            "tax_amount": tax_amount,
            "total_amount": total_amount
        }
    
    def update_transaction_totals(
        self,
        transaction_id: uuid.UUID,
        tax_rate: Optional[Decimal] = None,
        discount_amount: Optional[Decimal] = None,
        discount_percentage: Optional[Decimal] = None
    ) -> TransactionResponse:
        """
        Update transaction totals with new calculations.
        
        Args:
            transaction_id: Transaction UUID
            tax_rate: Tax rate to apply
            discount_amount: Fixed discount amount
            discount_percentage: Percentage discount
            
        Returns:
            TransactionResponse: Updated transaction
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if not transaction.is_modifiable():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Transaction with status '{transaction.status}' cannot be modified"
            )
        
        # Calculate new totals
        totals = self.calculate_transaction_totals(
            transaction_id, tax_rate, discount_amount, discount_percentage
        )
        
        # Update transaction
        transaction.subtotal = totals["discounted_subtotal"]
        transaction.tax_amount = totals["tax_amount"]
        transaction.total_amount = totals["total_amount"]
        
        self.db.commit()
        self.db.refresh(transaction)
        
        return TransactionResponse.model_validate(transaction)
    
    def validate_payment_amount(
        self,
        transaction_id: uuid.UUID,
        payment_amount: Decimal,
        tolerance: Decimal = Decimal('0.01')
    ) -> Dict[str, Any]:
        """
        Validate payment amount against transaction total.
        
        Args:
            transaction_id: Transaction UUID
            payment_amount: Amount being paid
            tolerance: Acceptable difference tolerance
            
        Returns:
            Dict with validation result
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        difference = payment_amount - transaction.total_amount
        is_valid = abs(difference) <= tolerance
        
        return {
            "transaction_total": transaction.total_amount,
            "payment_amount": payment_amount,
            "difference": difference,
            "is_valid": is_valid,
            "is_overpayment": difference > tolerance,
            "is_underpayment": difference < -tolerance,
            "change_due": max(Decimal('0.00'), difference) if is_valid else Decimal('0.00')
        }
    
    # Invoice Generation (Requirements 4.3, 4.4)
    
    def generate_transaction_receipt(
        self,
        transaction_id: uuid.UUID,
        include_employee_name: bool = True
    ) -> TransactionReceipt:
        """
        Generate detailed receipt/invoice for a completed transaction.
        
        Args:
            transaction_id: Transaction UUID
            include_employee_name: Whether to include employee name
            
        Returns:
            TransactionReceipt: Detailed receipt data
            
        Raises:
            HTTPException: If transaction not found or not completed
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if transaction.status != TransactionStatus.COMPLETED.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Receipt can only be generated for completed transactions"
            )
        
        # Get employee name if requested
        employee_name = "Unknown Employee"
        if include_employee_name:
            from app.models.employee import Employee
            employee = self.db.query(Employee).filter(
                Employee.id == transaction.employee_id
            ).first()
            if employee:
                employee_name = f"{employee.first_name} {employee.last_name}"
        
        # Convert transaction items to receipt items
        receipt_items = [
            TransactionReceiptItem(
                name=item.name,
                barcode=item.barcode,
                quantity=item.quantity,
                unit_price=item.unit_price,
                total_price=item.total_price
            )
            for item in transaction.items
        ]
        
        return TransactionReceipt(
            transaction_id=transaction.id,
            employee_name=employee_name,
            items=receipt_items,
            subtotal=transaction.subtotal,
            tax_amount=transaction.tax_amount,
            total_amount=transaction.total_amount,
            payment_method=transaction.payment_method,
            completed_at=transaction.completed_at
        )
    
    def generate_transaction_summary(self, transaction_id: uuid.UUID) -> TransactionSummary:
        """
        Generate transaction summary information.
        
        Args:
            transaction_id: Transaction UUID
            
        Returns:
            TransactionSummary: Summary data
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        return TransactionSummary(
            id=transaction.id,
            employee_id=transaction.employee_id,
            status=TransactionStatus(transaction.status),
            item_count=transaction.get_item_count(),
            total_amount=transaction.total_amount,
            payment_method=transaction.payment_method,
            completed_at=transaction.completed_at,
            created_at=transaction.created_at
        )
    
    # Transaction Listing and Search
    
    def list_transactions(
        self,
        skip: int = 0,
        limit: int = 100,
        employee_id: Optional[uuid.UUID] = None,
        status: Optional[TransactionStatus] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc"
    ) -> TransactionListResponse:
        """
        List transactions with filtering and pagination.
        
        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return
            employee_id: Filter by employee
            status: Filter by transaction status
            start_date: Filter by start date
            end_date: Filter by end date
            sort_by: Field to sort by
            sort_order: Sort order (asc, desc)
            
        Returns:
            TransactionListResponse: Paginated list of transactions
        """
        query = self.db.query(Transaction)
        
        # Apply filters
        if employee_id:
            query = query.filter(Transaction.employee_id == employee_id)
        
        if status:
            query = query.filter(Transaction.status == status.value)
        
        if start_date:
            query = query.filter(Transaction.created_at >= start_date)
        
        if end_date:
            query = query.filter(Transaction.created_at <= end_date)
        
        # Apply sorting
        sort_column = getattr(Transaction, sort_by, Transaction.created_at)
        if sort_order.lower() == "desc":
            query = query.order_by(desc(sort_column))
        else:
            query = query.order_by(asc(sort_column))
        
        # Get total count
        total = query.count()
        
        # Apply pagination
        transactions = query.offset(skip).limit(limit).all()
        
        # Calculate pagination info
        pages = (total + limit - 1) // limit if limit > 0 else 1
        current_page = (skip // limit) + 1 if limit > 0 else 1
        
        return TransactionListResponse(
            transactions=[TransactionResponse.model_validate(t) for t in transactions],
            total=total,
            page=current_page,
            size=limit,
            pages=pages
        )
    
    def get_transaction_statistics(
        self,
        employee_id: Optional[uuid.UUID] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> TransactionStats:
        """
        Get transaction statistics for reporting.
        
        Args:
            employee_id: Filter by employee
            start_date: Filter by start date
            end_date: Filter by end date
            
        Returns:
            TransactionStats: Statistical data
        """
        query = self.db.query(Transaction)
        
        # Apply filters
        if employee_id:
            query = query.filter(Transaction.employee_id == employee_id)
        
        if start_date:
            query = query.filter(Transaction.created_at >= start_date)
        
        if end_date:
            query = query.filter(Transaction.created_at <= end_date)
        
        # Get counts by status
        total_transactions = query.count()
        completed_transactions = query.filter(
            Transaction.status == TransactionStatus.COMPLETED.value
        ).count()
        voided_transactions = query.filter(
            Transaction.status == TransactionStatus.VOIDED.value
        ).count()
        pending_transactions = query.filter(
            Transaction.status == TransactionStatus.PENDING.value
        ).count()
        
        # Calculate revenue from completed transactions
        completed_query = query.filter(
            Transaction.status == TransactionStatus.COMPLETED.value
        )
        
        revenue_result = completed_query.with_entities(
            func.sum(Transaction.total_amount).label('total_revenue'),
            func.avg(Transaction.total_amount).label('avg_transaction')
        ).first()
        
        total_revenue = revenue_result.total_revenue or Decimal('0.00')
        average_transaction_value = revenue_result.avg_transaction or Decimal('0.00')
        
        # Calculate total items sold
        items_query = self.db.query(func.sum(TransactionItem.quantity)).join(
            Transaction
        ).filter(Transaction.status == TransactionStatus.COMPLETED.value)
        
        if employee_id:
            items_query = items_query.filter(Transaction.employee_id == employee_id)
        if start_date:
            items_query = items_query.filter(Transaction.created_at >= start_date)
        if end_date:
            items_query = items_query.filter(Transaction.created_at <= end_date)
        
        total_items_sold = items_query.scalar() or 0
        
        return TransactionStats(
            total_transactions=total_transactions,
            completed_transactions=completed_transactions,
            voided_transactions=voided_transactions,
            pending_transactions=pending_transactions,
            total_revenue=total_revenue,
            average_transaction_value=average_transaction_value,
            total_items_sold=total_items_sold
        )


class BillingService:
    """
    Specialized service for billing calculations and currency handling.
    
    Provides advanced billing features including multiple tax rates,
    discounts, and currency validation according to requirements 4.1, 4.3.
    """
    
    def __init__(self, db: Session):
        """Initialize the billing service with database session."""
        self.db = db
    
    @staticmethod
    def calculate_item_total(
        unit_price: Decimal, 
        quantity: int, 
        discount_percentage: Optional[Decimal] = None
    ) -> Dict[str, Decimal]:
        """
        Calculate total price for an item with optional discount.
        
        Args:
            unit_price: Price per unit
            quantity: Number of units
            discount_percentage: Percentage discount (0-100)
            
        Returns:
            Dict with price calculations
        """
        if unit_price < 0:
            raise ValueError("Unit price cannot be negative")
        if quantity < 0:
            raise ValueError("Quantity cannot be negative")
        
        subtotal = unit_price * quantity
        discount_amount = Decimal('0.00')
        
        if discount_percentage and discount_percentage > 0:
            if discount_percentage > 100:
                raise ValueError("Discount percentage cannot exceed 100%")
            discount_amount = subtotal * (discount_percentage / 100)
        
        final_total = subtotal - discount_amount
        
        return {
            "unit_price": unit_price,
            "quantity": quantity,
            "subtotal": subtotal,
            "discount_percentage": discount_percentage or Decimal('0.00'),
            "discount_amount": discount_amount,
            "final_total": final_total
        }
    
    @staticmethod
    def calculate_tax_breakdown(
        subtotal: Decimal,
        tax_rates: Dict[str, Decimal]
    ) -> Dict[str, Decimal]:
        """
        Calculate tax breakdown with multiple tax rates.
        
        Args:
            subtotal: Amount to calculate tax on
            tax_rates: Dictionary of tax names and rates (e.g., {"sales_tax": 0.08, "city_tax": 0.02})
            
        Returns:
            Dict with tax breakdown
        """
        if subtotal < 0:
            raise ValueError("Subtotal cannot be negative")
        
        tax_breakdown = {}
        total_tax = Decimal('0.00')
        
        for tax_name, rate in tax_rates.items():
            if rate < 0:
                raise ValueError(f"Tax rate for {tax_name} cannot be negative")
            if rate > 1:
                raise ValueError(f"Tax rate for {tax_name} cannot exceed 100% (1.0)")
            
            tax_amount = subtotal * rate
            tax_breakdown[tax_name] = tax_amount
            total_tax += tax_amount
        
        tax_breakdown["total_tax"] = total_tax
        tax_breakdown["total_with_tax"] = subtotal + total_tax
        
        return tax_breakdown
    
    @staticmethod
    def apply_discount_tiers(
        subtotal: Decimal,
        discount_tiers: List[Dict[str, Any]]
    ) -> Dict[str, Decimal]:
        """
        Apply tiered discount based on subtotal amount.
        
        Args:
            subtotal: Amount to apply discount to
            discount_tiers: List of discount tiers with 'min_amount' and 'discount_percentage'
            
        Returns:
            Dict with discount calculations
        """
        if subtotal < 0:
            raise ValueError("Subtotal cannot be negative")
        
        # Sort tiers by minimum amount (descending) to find highest applicable tier
        sorted_tiers = sorted(
            discount_tiers, 
            key=lambda x: x.get('min_amount', 0), 
            reverse=True
        )
        
        applicable_tier = None
        for tier in sorted_tiers:
            if subtotal >= tier.get('min_amount', 0):
                applicable_tier = tier
                break
        
        if not applicable_tier:
            return {
                "original_subtotal": subtotal,
                "discount_tier": None,
                "discount_percentage": Decimal('0.00'),
                "discount_amount": Decimal('0.00'),
                "discounted_subtotal": subtotal
            }
        
        discount_percentage = Decimal(str(applicable_tier.get('discount_percentage', 0)))
        discount_amount = subtotal * (discount_percentage / 100)
        discounted_subtotal = subtotal - discount_amount
        
        return {
            "original_subtotal": subtotal,
            "discount_tier": applicable_tier,
            "discount_percentage": discount_percentage,
            "discount_amount": discount_amount,
            "discounted_subtotal": discounted_subtotal
        }
    
    @staticmethod
    def calculate_change(
        total_amount: Decimal,
        payment_amount: Decimal,
        currency_denominations: Optional[List[Decimal]] = None
    ) -> Dict[str, Any]:
        """
        Calculate change and optimal denomination breakdown.
        
        Args:
            total_amount: Total amount due
            payment_amount: Amount paid by customer
            currency_denominations: Available currency denominations
            
        Returns:
            Dict with change calculations and denomination breakdown
        """
        if total_amount < 0:
            raise ValueError("Total amount cannot be negative")
        if payment_amount < 0:
            raise ValueError("Payment amount cannot be negative")
        
        change_due = payment_amount - total_amount
        
        result = {
            "total_amount": total_amount,
            "payment_amount": payment_amount,
            "change_due": change_due,
            "is_exact_payment": change_due == 0,
            "is_overpayment": change_due > 0,
            "is_underpayment": change_due < 0
        }
        
        # Calculate denomination breakdown if change is due and denominations provided
        if change_due > 0 and currency_denominations:
            # Sort denominations in descending order
            sorted_denoms = sorted(currency_denominations, reverse=True)
            denomination_breakdown = {}
            remaining_change = change_due
            
            for denom in sorted_denoms:
                if remaining_change >= denom:
                    count = int(remaining_change // denom)
                    denomination_breakdown[str(denom)] = count
                    remaining_change -= count * denom
                    remaining_change = remaining_change.quantize(Decimal('0.01'))
            
            result["denomination_breakdown"] = denomination_breakdown
            result["remaining_change"] = remaining_change
        
        return result
    
    @staticmethod
    def validate_currency_amount(
        amount: Decimal,
        min_amount: Decimal = Decimal('0.01'),
        max_amount: Decimal = Decimal('999999.99')
    ) -> bool:
        """
        Validate currency amount is within acceptable range and precision.
        
        Args:
            amount: Amount to validate
            min_amount: Minimum allowed amount
            max_amount: Maximum allowed amount
            
        Returns:
            bool: True if amount is valid
            
        Raises:
            ValueError: If amount is invalid
        """
        if amount < min_amount:
            raise ValueError(f"Amount cannot be less than {min_amount}")
        
        if amount > max_amount:
            raise ValueError(f"Amount cannot exceed {max_amount}")
        
        # Check decimal places (should not exceed 2 for currency)
        if amount.as_tuple().exponent < -2:
            raise ValueError("Currency amount cannot have more than 2 decimal places")
        
        return True
    
    @staticmethod
    def round_currency(amount: Decimal, rounding_method: str = "ROUND_HALF_UP") -> Decimal:
        """
        Round currency amount to 2 decimal places.
        
        Args:
            amount: Amount to round
            rounding_method: Rounding method to use
            
        Returns:
            Decimal: Rounded amount
        """
        from decimal import ROUND_HALF_UP, ROUND_DOWN, ROUND_UP
        
        rounding_methods = {
            "ROUND_HALF_UP": ROUND_HALF_UP,
            "ROUND_DOWN": ROUND_DOWN,
            "ROUND_UP": ROUND_UP
        }
        
        method = rounding_methods.get(rounding_method, ROUND_HALF_UP)
        return amount.quantize(Decimal('0.01'), rounding=method)
    
    def calculate_comprehensive_total(
        self,
        items: List[Dict[str, Any]],
        tax_rates: Optional[Dict[str, Decimal]] = None,
        discount_tiers: Optional[List[Dict[str, Any]]] = None,
        global_discount_percentage: Optional[Decimal] = None,
        global_discount_amount: Optional[Decimal] = None
    ) -> Dict[str, Any]:
        """
        Calculate comprehensive transaction total with all billing features.
        
        Args:
            items: List of items with unit_price, quantity, and optional item_discount
            tax_rates: Dictionary of tax rates to apply
            discount_tiers: Tiered discount configuration
            global_discount_percentage: Global percentage discount
            global_discount_amount: Global fixed discount amount
            
        Returns:
            Dict with comprehensive billing breakdown
        """
        if not items:
            raise ValueError("Items list cannot be empty")
        
        # Calculate item totals
        item_calculations = []
        items_subtotal = Decimal('0.00')
        
        for item in items:
            item_calc = self.calculate_item_total(
                unit_price=Decimal(str(item['unit_price'])),
                quantity=item['quantity'],
                discount_percentage=item.get('item_discount_percentage')
            )
            item_calculations.append(item_calc)
            items_subtotal += item_calc['final_total']
        
        # Apply tiered discount if configured
        tier_discount = Decimal('0.00')
        tier_info = None
        if discount_tiers:
            tier_result = self.apply_discount_tiers(items_subtotal, discount_tiers)
            tier_discount = tier_result['discount_amount']
            tier_info = tier_result['discount_tier']
            items_subtotal = tier_result['discounted_subtotal']
        
        # Apply global discounts
        global_discount = Decimal('0.00')
        
        if global_discount_amount and global_discount_amount > 0:
            global_discount = min(global_discount_amount, items_subtotal)
        elif global_discount_percentage and global_discount_percentage > 0:
            if global_discount_percentage > 100:
                raise ValueError("Global discount percentage cannot exceed 100%")
            global_discount = items_subtotal * (global_discount_percentage / 100)
        
        discounted_subtotal = items_subtotal - global_discount
        
        # Calculate taxes
        tax_breakdown = {}
        total_tax = Decimal('0.00')
        
        if tax_rates:
            tax_breakdown = self.calculate_tax_breakdown(discounted_subtotal, tax_rates)
            total_tax = tax_breakdown['total_tax']
        
        # Final total
        final_total = discounted_subtotal + total_tax
        
        return {
            "item_calculations": item_calculations,
            "items_subtotal_before_discounts": sum(calc['subtotal'] for calc in item_calculations),
            "item_level_discounts": sum(calc['discount_amount'] for calc in item_calculations),
            "subtotal_after_item_discounts": sum(calc['final_total'] for calc in item_calculations),
            "tier_discount_info": tier_info,
            "tier_discount_amount": tier_discount,
            "global_discount_amount": global_discount,
            "subtotal_after_all_discounts": discounted_subtotal,
            "tax_breakdown": tax_breakdown,
            "total_tax": total_tax,
            "final_total": self.round_currency(final_total),
            "total_discounts": tier_discount + global_discount + sum(calc['discount_amount'] for calc in item_calculations)
        }


class InvoiceService:
    """
    Specialized service for invoice generation and formatting.
    
    Provides comprehensive invoice generation with unique IDs,
    detailed formatting, and various output formats according to requirements 4.3, 4.4.
    """
    
    def __init__(self, db: Session):
        """Initialize the invoice service with database session."""
        self.db = db
    
    def generate_unique_invoice_id(self, transaction_id: uuid.UUID) -> str:
        """
        Generate a unique invoice ID based on transaction.
        
        Args:
            transaction_id: Transaction UUID
            
        Returns:
            str: Unique invoice identifier
        """
        # Get transaction to extract date and sequence info
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        # Format: INV-YYYYMMDD-HHMMSS-XXXX (where XXXX is last 4 chars of transaction ID)
        created_at = transaction.created_at
        date_part = created_at.strftime("%Y%m%d")
        time_part = created_at.strftime("%H%M%S")
        id_suffix = str(transaction_id).replace('-', '')[-4:].upper()
        
        return f"INV-{date_part}-{time_part}-{id_suffix}"
    
    def generate_detailed_invoice(
        self,
        transaction_id: uuid.UUID,
        business_info: Optional[Dict[str, str]] = None,
        customer_info: Optional[Dict[str, str]] = None,
        include_tax_breakdown: bool = True,
        include_payment_details: bool = True
    ) -> Dict[str, Any]:
        """
        Generate a detailed invoice with comprehensive information.
        
        Args:
            transaction_id: Transaction UUID
            business_info: Business/store information
            customer_info: Customer information (optional)
            include_tax_breakdown: Whether to include detailed tax breakdown
            include_payment_details: Whether to include payment information
            
        Returns:
            Dict with detailed invoice data
        """
        # Get transaction with all details
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if transaction.status != TransactionStatus.COMPLETED.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invoice can only be generated for completed transactions"
            )
        
        # Generate unique invoice ID
        invoice_id = self.generate_unique_invoice_id(transaction_id)
        
        # Get employee information
        from app.models.employee import Employee
        employee = self.db.query(Employee).filter(
            Employee.id == transaction.employee_id
        ).first()
        
        employee_info = {
            "id": str(transaction.employee_id),
            "name": "Unknown Employee",
            "username": "unknown"
        }
        
        if employee:
            employee_info = {
                "id": str(employee.id),
                "name": f"{employee.first_name} {employee.last_name}",
                "username": employee.username
            }
        
        # Default business information
        default_business_info = {
            "name": "Shop API Store",
            "address": "123 Main Street",
            "city": "Anytown",
            "state": "ST",
            "zip": "12345",
            "phone": "(555) 123-4567",
            "email": "info@shopapi.com",
            "tax_id": "12-3456789"
        }
        
        business_data = {**default_business_info, **(business_info or {})}
        
        # Prepare line items
        line_items = []
        for item in transaction.items:
            line_item = {
                "product_id": str(item.product_id),
                "barcode": item.barcode,
                "name": item.name,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price),
                "total_price": float(item.total_price),
                "unit_price_formatted": f"${item.unit_price:.2f}",
                "total_price_formatted": f"${item.total_price:.2f}"
            }
            line_items.append(line_item)
        
        # Calculate totals and formatting
        subtotal = float(transaction.subtotal)
        tax_amount = float(transaction.tax_amount)
        total_amount = float(transaction.total_amount)
        
        # Tax breakdown (simplified - could be enhanced with multiple tax rates)
        tax_breakdown = []
        if include_tax_breakdown and tax_amount > 0:
            tax_rate = (tax_amount / subtotal) * 100 if subtotal > 0 else 0
            tax_breakdown.append({
                "name": "Sales Tax",
                "rate": f"{tax_rate:.2f}%",
                "amount": tax_amount,
                "amount_formatted": f"${tax_amount:.2f}"
            })
        
        # Payment details
        payment_details = {}
        if include_payment_details:
            payment_details = {
                "method": transaction.payment_method or "Unknown",
                "amount": total_amount,
                "amount_formatted": f"${total_amount:.2f}",
                "processed_at": transaction.completed_at.isoformat() if transaction.completed_at else None
            }
        
        # Build comprehensive invoice
        invoice = {
            "invoice_id": invoice_id,
            "transaction_id": str(transaction_id),
            "status": "PAID",
            "created_at": transaction.created_at.isoformat(),
            "completed_at": transaction.completed_at.isoformat() if transaction.completed_at else None,
            
            # Business information
            "business": business_data,
            
            # Customer information (if provided)
            "customer": customer_info,
            
            # Employee information
            "employee": employee_info,
            
            # Line items
            "line_items": line_items,
            "item_count": len(line_items),
            "total_quantity": sum(item.quantity for item in transaction.items),
            
            # Financial totals
            "subtotal": subtotal,
            "subtotal_formatted": f"${subtotal:.2f}",
            "tax_breakdown": tax_breakdown,
            "total_tax": tax_amount,
            "total_tax_formatted": f"${tax_amount:.2f}",
            "total_amount": total_amount,
            "total_amount_formatted": f"${total_amount:.2f}",
            
            # Payment information
            "payment": payment_details,
            
            # Additional metadata
            "currency": "USD",
            "locale": "en_US",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "version": "1.0"
        }
        
        return invoice
    
    def generate_simple_receipt(
        self,
        transaction_id: uuid.UUID,
        store_name: str = "Shop API Store"
    ) -> Dict[str, Any]:
        """
        Generate a simple receipt format suitable for printing.
        
        Args:
            transaction_id: Transaction UUID
            store_name: Name of the store
            
        Returns:
            Dict with simple receipt data
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if transaction.status != TransactionStatus.COMPLETED.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Receipt can only be generated for completed transactions"
            )
        
        # Generate receipt ID (shorter format for receipts)
        receipt_id = f"R{str(transaction_id).replace('-', '')[-8:].upper()}"
        
        # Format items for receipt
        receipt_items = []
        for item in transaction.items:
            receipt_items.append({
                "name": item.name[:30],  # Truncate for receipt width
                "qty": item.quantity,
                "price": f"${item.unit_price:.2f}",
                "total": f"${item.total_price:.2f}"
            })
        
        receipt = {
            "store_name": store_name,
            "receipt_id": receipt_id,
            "date": transaction.completed_at.strftime("%m/%d/%Y") if transaction.completed_at else "",
            "time": transaction.completed_at.strftime("%I:%M %p") if transaction.completed_at else "",
            "items": receipt_items,
            "subtotal": f"${transaction.subtotal:.2f}",
            "tax": f"${transaction.tax_amount:.2f}",
            "total": f"${transaction.total_amount:.2f}",
            "payment_method": transaction.payment_method or "CASH",
            "thank_you_message": "Thank you for your business!"
        }
        
        return receipt
    
    def generate_invoice_summary(
        self,
        transaction_id: uuid.UUID
    ) -> Dict[str, Any]:
        """
        Generate invoice summary for quick reference.
        
        Args:
            transaction_id: Transaction UUID
            
        Returns:
            Dict with invoice summary
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        invoice_id = self.generate_unique_invoice_id(transaction_id)
        
        return {
            "invoice_id": invoice_id,
            "transaction_id": str(transaction_id),
            "status": transaction.status,
            "total_amount": float(transaction.total_amount),
            "total_amount_formatted": f"${transaction.total_amount:.2f}",
            "item_count": len(transaction.items),
            "created_at": transaction.created_at.isoformat(),
            "completed_at": transaction.completed_at.isoformat() if transaction.completed_at else None,
            "payment_method": transaction.payment_method
        }
    
    def format_invoice_for_print(
        self,
        invoice_data: Dict[str, Any],
        width: int = 40
    ) -> str:
        """
        Format invoice data for text-based printing (thermal printers, etc.).
        
        Args:
            invoice_data: Invoice data from generate_detailed_invoice
            width: Character width for formatting
            
        Returns:
            str: Formatted invoice text
        """
        lines = []
        
        # Header
        store_name = invoice_data.get("business", {}).get("name", "Shop API Store")
        lines.append(store_name.center(width))
        lines.append("=" * width)
        
        # Invoice info
        lines.append(f"Invoice: {invoice_data['invoice_id']}")
        lines.append(f"Date: {invoice_data['created_at'][:10]}")
        lines.append(f"Time: {invoice_data['created_at'][11:19]}")
        
        if invoice_data.get("employee"):
            lines.append(f"Cashier: {invoice_data['employee']['name']}")
        
        lines.append("-" * width)
        
        # Items
        for item in invoice_data["line_items"]:
            name = item["name"][:width-15]  # Leave space for qty and price
            qty = item["quantity"]
            total = item["total_price_formatted"]
            
            lines.append(f"{name}")
            lines.append(f"  {qty} x {item['unit_price_formatted']} = {total}")
        
        lines.append("-" * width)
        
        # Totals
        lines.append(f"Subtotal: {invoice_data['subtotal_formatted']:>10}")
        lines.append(f"Tax: {invoice_data['total_tax_formatted']:>15}")
        lines.append("=" * width)
        lines.append(f"TOTAL: {invoice_data['total_amount_formatted']:>12}")
        
        # Payment
        if invoice_data.get("payment"):
            lines.append(f"Payment: {invoice_data['payment']['method']}")
        
        lines.append("")
        lines.append("Thank you for your business!".center(width))
        
        return "\n".join(lines)

class TransactionInventoryIntegration:
    """
    Service for managing inventory integration with transactions.
    
    Handles automatic stock deduction, audit trail logging, and rollback
    mechanisms according to requirements 4.5, 1.1, 1.5.
    """
    
    def __init__(self, db: Session):
        """Initialize the integration service with database session."""
        self.db = db
        self.inventory_service = InventoryService(db)
    
    def reserve_stock_for_transaction(
        self,
        transaction_id: uuid.UUID,
        employee_id: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Reserve stock for all items in a pending transaction.
        
        This creates a "soft reservation" by checking availability without
        actually deducting stock until transaction completion.
        
        Args:
            transaction_id: Transaction UUID
            employee_id: ID of employee making the reservation
            
        Returns:
            Dict with reservation results
            
        Raises:
            HTTPException: If transaction not found or stock unavailable
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if transaction.status != TransactionStatus.PENDING.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Stock can only be reserved for pending transactions"
            )
        
        reservation_results = []
        total_items = 0
        unavailable_items = []
        
        for item in transaction.items:
            stock_check = self.inventory_service.check_stock_availability(
                item.product_id, item.quantity
            )
            
            result = {
                "product_id": str(item.product_id),
                "barcode": item.barcode,
                "name": item.name,
                "requested_quantity": item.quantity,
                "available_stock": stock_check["current_stock"],
                "can_reserve": stock_check["available"],
                "shortage": stock_check.get("shortage", 0)
            }
            
            reservation_results.append(result)
            total_items += item.quantity
            
            if not stock_check["available"]:
                unavailable_items.append(result)
        
        reservation_summary = {
            "transaction_id": str(transaction_id),
            "total_items": total_items,
            "total_products": len(transaction.items),
            "all_available": len(unavailable_items) == 0,
            "unavailable_count": len(unavailable_items),
            "reservation_results": reservation_results,
            "unavailable_items": unavailable_items,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "checked_by": str(employee_id) if employee_id else None
        }
        
        return reservation_summary
    
    def process_inventory_deduction(
        self,
        transaction_id: uuid.UUID,
        employee_id: Optional[uuid.UUID] = None,
        create_audit_trail: bool = True
    ) -> Dict[str, Any]:
        """
        Process inventory deduction for a completed transaction.
        
        Args:
            transaction_id: Transaction UUID
            employee_id: ID of employee processing the deduction
            create_audit_trail: Whether to create detailed audit trail
            
        Returns:
            Dict with deduction results
            
        Raises:
            HTTPException: If transaction not found or cannot be processed
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        if transaction.status != TransactionStatus.COMPLETED.value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Inventory can only be deducted for completed transactions"
            )
        
        deduction_results = []
        total_deducted = 0
        
        try:
            for item in transaction.items:
                # Check current stock before deduction
                product = self.db.query(Product).filter(
                    Product.id == item.product_id
                ).first()
                
                if not product:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Product with ID '{item.product_id}' not found"
                    )
                
                stock_before = product.stock_quantity
                
                # Perform stock deduction
                from app.schemas.product import ProductStockUpdate
                stock_update = ProductStockUpdate(
                    quantity_change=-item.quantity,
                    reason=f"Sale - Transaction {transaction_id}"
                )
                
                updated_product = self.inventory_service.update_stock(
                    product_id=item.product_id,
                    stock_update=stock_update,
                    employee_id=employee_id,
                    transaction_id=transaction_id
                )
                
                deduction_result = {
                    "product_id": str(item.product_id),
                    "barcode": item.barcode,
                    "name": item.name,
                    "quantity_deducted": item.quantity,
                    "stock_before": stock_before,
                    "stock_after": updated_product.stock_quantity,
                    "deduction_successful": True
                }
                
                deduction_results.append(deduction_result)
                total_deducted += item.quantity
            
            # Create comprehensive audit trail if requested
            audit_entries = []
            if create_audit_trail:
                audit_entries = self._create_transaction_audit_trail(
                    transaction_id, employee_id, "INVENTORY_DEDUCTION"
                )
            
            return {
                "transaction_id": str(transaction_id),
                "deduction_successful": True,
                "total_items_deducted": total_deducted,
                "products_processed": len(deduction_results),
                "deduction_results": deduction_results,
                "audit_entries": audit_entries,
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "processed_by": str(employee_id) if employee_id else None
            }
            
        except Exception as e:
            # Rollback any partial changes
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to process inventory deduction: {str(e)}"
            )
    
    def rollback_inventory_changes(
        self,
        transaction_id: uuid.UUID,
        employee_id: Optional[uuid.UUID] = None,
        reason: str = "Transaction rollback"
    ) -> Dict[str, Any]:
        """
        Rollback inventory changes for a voided transaction.
        
        Args:
            transaction_id: Transaction UUID
            employee_id: ID of employee performing rollback
            reason: Reason for rollback
            
        Returns:
            Dict with rollback results
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        # Check if transaction was previously completed (and thus had inventory deducted)
        if transaction.status not in [TransactionStatus.COMPLETED.value, TransactionStatus.VOIDED.value]:
            return {
                "transaction_id": str(transaction_id),
                "rollback_needed": False,
                "message": "No inventory changes to rollback for pending transaction"
            }
        
        rollback_results = []
        total_restored = 0
        
        try:
            for item in transaction.items:
                # Get current product stock
                product = self.db.query(Product).filter(
                    Product.id == item.product_id
                ).first()
                
                if not product:
                    # Product might have been deleted, log but continue
                    rollback_results.append({
                        "product_id": str(item.product_id),
                        "barcode": item.barcode,
                        "name": item.name,
                        "quantity_to_restore": item.quantity,
                        "rollback_successful": False,
                        "error": "Product not found"
                    })
                    continue
                
                stock_before = product.stock_quantity
                
                # Restore stock
                from app.schemas.product import ProductStockUpdate
                stock_update = ProductStockUpdate(
                    quantity_change=item.quantity,
                    reason=f"Rollback - {reason} - Transaction {transaction_id}"
                )
                
                updated_product = self.inventory_service.update_stock(
                    product_id=item.product_id,
                    stock_update=stock_update,
                    employee_id=employee_id,
                    transaction_id=transaction_id
                )
                
                rollback_result = {
                    "product_id": str(item.product_id),
                    "barcode": item.barcode,
                    "name": item.name,
                    "quantity_restored": item.quantity,
                    "stock_before": stock_before,
                    "stock_after": updated_product.stock_quantity,
                    "rollback_successful": True
                }
                
                rollback_results.append(rollback_result)
                total_restored += item.quantity
            
            # Create audit trail for rollback
            audit_entries = self._create_transaction_audit_trail(
                transaction_id, employee_id, "INVENTORY_ROLLBACK", reason
            )
            
            return {
                "transaction_id": str(transaction_id),
                "rollback_successful": True,
                "total_items_restored": total_restored,
                "products_processed": len(rollback_results),
                "rollback_results": rollback_results,
                "audit_entries": audit_entries,
                "reason": reason,
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "processed_by": str(employee_id) if employee_id else None
            }
            
        except Exception as e:
            # Rollback any partial changes
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to rollback inventory changes: {str(e)}"
            )
    
    def _create_transaction_audit_trail(
        self,
        transaction_id: uuid.UUID,
        employee_id: Optional[uuid.UUID],
        action_type: str,
        additional_info: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Create detailed audit trail entries for transaction inventory operations.
        
        Args:
            transaction_id: Transaction UUID
            employee_id: ID of employee performing action
            action_type: Type of action (INVENTORY_DEDUCTION, INVENTORY_ROLLBACK, etc.)
            additional_info: Additional information to log
            
        Returns:
            List of audit trail entries
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            return []
        
        audit_entries = []
        
        # Main transaction audit entry
        main_entry = {
            "transaction_id": str(transaction_id),
            "action_type": action_type,
            "employee_id": str(employee_id) if employee_id else None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "transaction_status": transaction.status,
            "transaction_total": float(transaction.total_amount),
            "item_count": len(transaction.items),
            "additional_info": additional_info
        }
        audit_entries.append(main_entry)
        
        # Individual item audit entries
        for item in transaction.items:
            item_entry = {
                "transaction_id": str(transaction_id),
                "action_type": f"{action_type}_ITEM",
                "product_id": str(item.product_id),
                "barcode": item.barcode,
                "product_name": item.name,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price),
                "total_price": float(item.total_price),
                "employee_id": str(employee_id) if employee_id else None,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            audit_entries.append(item_entry)
        
        return audit_entries
    
    def get_transaction_inventory_history(
        self,
        transaction_id: uuid.UUID
    ) -> Dict[str, Any]:
        """
        Get complete inventory history for a transaction.
        
        Args:
            transaction_id: Transaction UUID
            
        Returns:
            Dict with inventory history
        """
        transaction = self.db.query(Transaction).filter(
            Transaction.id == transaction_id
        ).first()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction with ID '{transaction_id}' not found"
            )
        
        # Get all stock movements related to this transaction
        stock_movements = self.db.query(StockMovement).filter(
            StockMovement.transaction_id == transaction_id
        ).order_by(StockMovement.created_at).all()
        
        movement_history = []
        for movement in stock_movements:
            # Get product info
            product = self.db.query(Product).filter(
                Product.id == movement.product_id
            ).first()
            
            movement_entry = {
                "id": str(movement.id),
                "product_id": str(movement.product_id),
                "product_name": product.name if product else "Unknown Product",
                "barcode": product.barcode if product else "Unknown",
                "movement_type": movement.type.value,
                "quantity": movement.quantity,
                "previous_stock": movement.previous_stock,
                "new_stock": movement.new_stock,
                "reason": movement.reason,
                "created_at": movement.created_at.isoformat(),
                "employee_id": str(movement.employee_id) if movement.employee_id else None
            }
            movement_history.append(movement_entry)
        
        return {
            "transaction_id": str(transaction_id),
            "transaction_status": transaction.status,
            "total_movements": len(movement_history),
            "movement_history": movement_history,
            "summary": {
                "items_affected": len(set(m["product_id"] for m in movement_history)),
                "total_quantity_changes": sum(abs(m["quantity"]) for m in movement_history),
                "movement_types": list(set(m["movement_type"] for m in movement_history))
            }
        }