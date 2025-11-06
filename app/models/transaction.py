"""
Transaction and TransactionItem models for the Shop API.
"""

from sqlalchemy import Column, String, Numeric, Integer, DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum
from decimal import Decimal
from app.models.base import BaseModel, TimestampMixin
import uuid


class TransactionStatus(str, Enum):
    """Transaction status enumeration."""
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    VOIDED = "VOIDED"


class Transaction(BaseModel, TimestampMixin):
    """
    Transaction model representing a complete sale record.
    
    This model stores transaction information including employee who processed it,
    status, totals, and payment information for retail operations.
    """
    
    # Employee who processed the transaction
    employee_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    # Transaction status
    status = Column(String(20), nullable=False, default=TransactionStatus.PENDING.value)
    
    # Financial totals
    subtotal = Column(Numeric(10, 2), nullable=False, default=0)
    tax_amount = Column(Numeric(10, 2), nullable=False, default=0)
    total_amount = Column(Numeric(10, 2), nullable=False, default=0)
    
    # Payment information
    payment_method = Column(String(50))
    
    # Completion timestamp
    completed_at = Column(DateTime(timezone=True))
    
    # Relationship to transaction items
    items = relationship(
        "TransactionItem", 
        back_populates="transaction",
        cascade="all, delete-orphan",
        lazy="select"
    )
    
    # Database constraints and indexes
    __table_args__ = (
        # Index for employee transactions
        Index('idx_transaction_employee', 'employee_id'),
        # Index for transaction status
        Index('idx_transaction_status', 'status'),
        # Index for completed transactions by date
        Index('idx_transaction_completed', 'completed_at', 'status'),
        # Composite index for reporting queries
        Index('idx_transaction_reporting', 'status', 'completed_at', 'employee_id'),
    )
    
    def __repr__(self) -> str:
        """String representation of the Transaction."""
        return f"<Transaction(id='{self.id}', status='{self.status}', total={self.total_amount})>"
    
    def add_item(self, product_id: uuid.UUID, barcode: str, name: str, 
                 quantity: int, unit_price: Decimal) -> 'TransactionItem':
        """
        Add an item to the transaction.
        
        Args:
            product_id: ID of the product
            barcode: Product barcode
            name: Product name
            quantity: Quantity of the product
            unit_price: Unit price of the product
            
        Returns:
            TransactionItem: The created transaction item
        """
        total_price = unit_price * quantity
        
        item = TransactionItem(
            transaction_id=self.id,
            product_id=product_id,
            barcode=barcode,
            name=name,
            quantity=quantity,
            unit_price=unit_price,
            total_price=total_price
        )
        
        self.items.append(item)
        return item
    
    def calculate_totals(self, tax_rate: Decimal = Decimal('0.10')) -> None:
        """
        Calculate transaction totals based on items.
        
        Args:
            tax_rate: Tax rate to apply (default 10%)
        """
        self.subtotal = sum(item.total_price for item in self.items)
        self.tax_amount = self.subtotal * tax_rate
        self.total_amount = self.subtotal + self.tax_amount
    
    def complete_transaction(self, payment_method: str) -> None:
        """
        Mark the transaction as completed.
        
        Args:
            payment_method: Method of payment used
        """
        from datetime import datetime, timezone
        
        self.status = TransactionStatus.COMPLETED.value
        self.payment_method = payment_method
        self.completed_at = datetime.now(timezone.utc)
    
    def void_transaction(self) -> None:
        """
        Mark the transaction as voided.
        """
        from datetime import datetime, timezone
        
        self.status = TransactionStatus.VOIDED.value
        self.completed_at = datetime.now(timezone.utc)
    
    def is_modifiable(self) -> bool:
        """
        Check if the transaction can be modified.
        
        Returns:
            bool: True if transaction can be modified, False otherwise
        """
        return self.status == TransactionStatus.PENDING.value
    
    def get_item_count(self) -> int:
        """
        Get the total number of items in the transaction.
        
        Returns:
            int: Total quantity of all items
        """
        return sum(item.quantity for item in self.items)


class TransactionItem(BaseModel):
    """
    TransactionItem model representing individual items within a transaction.
    
    This model stores item-specific information including product details,
    quantities, and pricing for each item in a transaction.
    """
    
    # Foreign key to transaction
    transaction_id = Column(UUID(as_uuid=True), ForeignKey("transactions.id"), nullable=False)
    
    # Product information (denormalized for historical accuracy)
    product_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    barcode = Column(String(50), nullable=False)
    name = Column(String(200), nullable=False)
    
    # Quantity and pricing
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    total_price = Column(Numeric(10, 2), nullable=False)
    
    # Relationship to transaction
    transaction = relationship("Transaction", back_populates="items")
    
    # Database constraints and indexes
    __table_args__ = (
        # Index for transaction items lookup
        Index('idx_transaction_item_transaction', 'transaction_id'),
        # Index for product analysis
        Index('idx_transaction_item_product', 'product_id'),
        # Index for barcode lookup
        Index('idx_transaction_item_barcode', 'barcode'),
        # Composite index for reporting
        Index('idx_transaction_item_reporting', 'product_id', 'transaction_id'),
    )
    
    def __repr__(self) -> str:
        """String representation of the TransactionItem."""
        return f"<TransactionItem(product_id='{self.product_id}', quantity={self.quantity}, total={self.total_price})>"
    
    def calculate_total_price(self) -> Decimal:
        """
        Calculate and update the total price based on quantity and unit price.
        
        Returns:
            Decimal: The calculated total price
        """
        self.total_price = self.unit_price * self.quantity
        return self.total_price
    
    def update_quantity(self, new_quantity: int) -> None:
        """
        Update the quantity and recalculate total price.
        
        Args:
            new_quantity: New quantity for the item
        """
        if new_quantity <= 0:
            raise ValueError("Quantity must be greater than 0")
        
        self.quantity = new_quantity
        self.calculate_total_price()
    
    def update_unit_price(self, new_unit_price: Decimal) -> None:
        """
        Update the unit price and recalculate total price.
        
        Args:
            new_unit_price: New unit price for the item
        """
        if new_unit_price <= 0:
            raise ValueError("Unit price must be greater than 0")
        
        self.unit_price = new_unit_price
        self.calculate_total_price()