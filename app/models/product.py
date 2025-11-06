"""
Product model for the Shop API.
"""

from sqlalchemy import Column, String, Numeric, Integer, Boolean, Text, Index
from sqlalchemy.dialects.postgresql import UUID
from decimal import Decimal
from app.models.base import BaseModel, TimestampMixin


class Product(BaseModel, TimestampMixin):
    """
    Product model representing items in the inventory.
    
    This model stores product information including barcode, pricing,
    stock levels, and category information for retail operations.
    """
    
    # Product identification
    barcode = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    category = Column(String(100), nullable=False)
    
    # Pricing information
    price = Column(Numeric(10, 2), nullable=False)
    cost = Column(Numeric(10, 2), nullable=False)
    
    # Inventory tracking
    stock_quantity = Column(Integer, nullable=False, default=0)
    min_stock_level = Column(Integer, nullable=False, default=0)
    
    # Status
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Database constraints and indexes
    __table_args__ = (
        # Ensure barcode uniqueness across active products
        Index('idx_product_barcode_unique', 'barcode', unique=True),
        # Index for efficient category filtering
        Index('idx_product_category', 'category'),
        # Index for active products
        Index('idx_product_active', 'is_active'),
        # Composite index for low stock queries
        Index('idx_product_stock_alert', 'stock_quantity', 'min_stock_level', 'is_active'),
    )
    
    def __repr__(self) -> str:
        """String representation of the Product."""
        return f"<Product(barcode='{self.barcode}', name='{self.name}', stock={self.stock_quantity})>"
    
    def is_low_stock(self) -> bool:
        """
        Check if the product is below minimum stock level.
        
        Returns:
            bool: True if stock is below minimum level, False otherwise
        """
        return self.stock_quantity <= self.min_stock_level
    
    def is_available(self, requested_quantity: int = 1) -> bool:
        """
        Check if the requested quantity is available in stock.
        
        Args:
            requested_quantity: The quantity to check availability for
            
        Returns:
            bool: True if requested quantity is available, False otherwise
        """
        # Default is_active to True if not set (for new instances)
        active = getattr(self, 'is_active', True)
        return active and self.stock_quantity >= requested_quantity
    
    def calculate_profit_margin(self) -> Decimal:
        """
        Calculate the profit margin percentage.
        
        Returns:
            Decimal: Profit margin as a percentage
        """
        if self.cost == 0:
            return Decimal('0')
        return ((self.price - self.cost) / self.cost) * 100
    
    def update_stock(self, quantity_change: int) -> int:
        """
        Update stock quantity and return the new stock level.
        
        Args:
            quantity_change: Positive for stock increase, negative for decrease
            
        Returns:
            int: New stock quantity after update
        """
        self.stock_quantity += quantity_change
        return self.stock_quantity