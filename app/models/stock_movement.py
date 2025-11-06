"""
StockMovement model for inventory tracking and audit trail.
"""

from sqlalchemy import Column, String, Integer, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from enum import Enum
from app.models.base import BaseModel, TimestampMixin, AuditMixin
import uuid


class MovementType(str, Enum):
    """Stock movement type enumeration."""
    SALE = "SALE"
    RESTOCK = "RESTOCK"
    ADJUSTMENT = "ADJUSTMENT"
    RETURN = "RETURN"


class StockMovement(BaseModel, TimestampMixin, AuditMixin):
    """
    StockMovement model for tracking all inventory changes.
    
    This model provides a complete audit trail of stock level changes,
    recording what changed, when, why, and who made the change.
    """
    
    # Product reference
    product_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    # Movement details
    type = Column(String(20), nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    previous_stock = Column(Integer, nullable=False)
    new_stock = Column(Integer, nullable=False)
    
    # Audit information
    employee_id = Column(UUID(as_uuid=True), index=True)
    transaction_id = Column(UUID(as_uuid=True), index=True)
    reason = Column(String(255))
    
    # Database constraints and indexes
    __table_args__ = (
        # Index for product stock history queries
        Index('idx_stock_movement_product', 'product_id'),
        # Index for movement type analysis
        Index('idx_stock_movement_type', 'type'),
        # Index for date-based queries (efficient querying by date)
        Index('idx_stock_movement_date', 'created_at'),
        # Composite index for product and date queries (efficient querying by product and date)
        Index('idx_stock_movement_product_date', 'product_id', 'created_at'),
        # Index for employee activity tracking
        Index('idx_stock_movement_employee', 'employee_id'),
        # Index for transaction-related movements
        Index('idx_stock_movement_transaction', 'transaction_id'),
        # Composite index for reporting queries
        Index('idx_stock_movement_reporting', 'type', 'created_at', 'product_id'),
    )
    
    def __repr__(self) -> str:
        """String representation of the StockMovement."""
        return f"<StockMovement(product_id='{self.product_id}', type='{self.type}', quantity={self.quantity})>"
    
    @classmethod
    def create_movement(
        cls,
        product_id: uuid.UUID,
        movement_type: MovementType,
        quantity: int,
        previous_stock: int,
        new_stock: int,
        employee_id: uuid.UUID = None,
        transaction_id: uuid.UUID = None,
        reason: str = None
    ) -> 'StockMovement':
        """
        Create a new stock movement record.
        
        Args:
            product_id: ID of the product
            movement_type: Type of movement (SALE, RESTOCK, etc.)
            quantity: Quantity changed (positive for increases, negative for decreases)
            previous_stock: Stock level before the movement
            new_stock: Stock level after the movement
            employee_id: ID of employee who made the change (optional)
            transaction_id: ID of related transaction (optional)
            reason: Reason for the movement (optional)
            
        Returns:
            StockMovement: The created stock movement record
        """
        return cls(
            product_id=product_id,
            type=movement_type.value,
            quantity=quantity,
            previous_stock=previous_stock,
            new_stock=new_stock,
            employee_id=employee_id,
            transaction_id=transaction_id,
            reason=reason
        )
    
    @classmethod
    def create_sale_movement(
        cls,
        product_id: uuid.UUID,
        quantity_sold: int,
        previous_stock: int,
        employee_id: uuid.UUID,
        transaction_id: uuid.UUID
    ) -> 'StockMovement':
        """
        Create a stock movement for a sale transaction.
        
        Args:
            product_id: ID of the product sold
            quantity_sold: Quantity sold (positive number)
            previous_stock: Stock level before the sale
            employee_id: ID of employee who processed the sale
            transaction_id: ID of the sale transaction
            
        Returns:
            StockMovement: The created stock movement record
        """
        new_stock = previous_stock - quantity_sold
        return cls.create_movement(
            product_id=product_id,
            movement_type=MovementType.SALE,
            quantity=-quantity_sold,  # Negative for stock reduction
            previous_stock=previous_stock,
            new_stock=new_stock,
            employee_id=employee_id,
            transaction_id=transaction_id,
            reason=f"Sale transaction {transaction_id}"
        )
    
    @classmethod
    def create_restock_movement(
        cls,
        product_id: uuid.UUID,
        quantity_added: int,
        previous_stock: int,
        employee_id: uuid.UUID,
        reason: str = None
    ) -> 'StockMovement':
        """
        Create a stock movement for restocking.
        
        Args:
            product_id: ID of the product restocked
            quantity_added: Quantity added (positive number)
            previous_stock: Stock level before restocking
            employee_id: ID of employee who performed the restock
            reason: Reason for restocking (optional)
            
        Returns:
            StockMovement: The created stock movement record
        """
        new_stock = previous_stock + quantity_added
        return cls.create_movement(
            product_id=product_id,
            movement_type=MovementType.RESTOCK,
            quantity=quantity_added,  # Positive for stock increase
            previous_stock=previous_stock,
            new_stock=new_stock,
            employee_id=employee_id,
            reason=reason or f"Restock operation"
        )
    
    @classmethod
    def create_adjustment_movement(
        cls,
        product_id: uuid.UUID,
        quantity_change: int,
        previous_stock: int,
        employee_id: uuid.UUID,
        reason: str
    ) -> 'StockMovement':
        """
        Create a stock movement for manual adjustment.
        
        Args:
            product_id: ID of the product adjusted
            quantity_change: Quantity change (positive or negative)
            previous_stock: Stock level before adjustment
            employee_id: ID of employee who made the adjustment
            reason: Reason for the adjustment (required)
            
        Returns:
            StockMovement: The created stock movement record
        """
        new_stock = previous_stock + quantity_change
        return cls.create_movement(
            product_id=product_id,
            movement_type=MovementType.ADJUSTMENT,
            quantity=quantity_change,
            previous_stock=previous_stock,
            new_stock=new_stock,
            employee_id=employee_id,
            reason=reason
        )
    
    @classmethod
    def create_return_movement(
        cls,
        product_id: uuid.UUID,
        quantity_returned: int,
        previous_stock: int,
        employee_id: uuid.UUID,
        transaction_id: uuid.UUID = None
    ) -> 'StockMovement':
        """
        Create a stock movement for product return.
        
        Args:
            product_id: ID of the product returned
            quantity_returned: Quantity returned (positive number)
            previous_stock: Stock level before return
            employee_id: ID of employee who processed the return
            transaction_id: ID of related transaction (optional)
            
        Returns:
            StockMovement: The created stock movement record
        """
        new_stock = previous_stock + quantity_returned
        return cls.create_movement(
            product_id=product_id,
            movement_type=MovementType.RETURN,
            quantity=quantity_returned,  # Positive for stock increase
            previous_stock=previous_stock,
            new_stock=new_stock,
            employee_id=employee_id,
            transaction_id=transaction_id,
            reason=f"Product return{' for transaction ' + str(transaction_id) if transaction_id else ''}"
        )
    
    def is_stock_increase(self) -> bool:
        """
        Check if this movement increases stock.
        
        Returns:
            bool: True if movement increases stock, False otherwise
        """
        return self.quantity > 0
    
    def is_stock_decrease(self) -> bool:
        """
        Check if this movement decreases stock.
        
        Returns:
            bool: True if movement decreases stock, False otherwise
        """
        return self.quantity < 0
    
    def get_absolute_quantity(self) -> int:
        """
        Get the absolute quantity changed.
        
        Returns:
            int: Absolute value of quantity changed
        """
        return abs(self.quantity)