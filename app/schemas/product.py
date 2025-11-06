"""
Pydantic schemas for Product model validation and serialization.
"""

from pydantic import BaseModel, Field, validator, ConfigDict
from decimal import Decimal
from datetime import datetime
from typing import Optional
import uuid
import re


class ProductBase(BaseModel):
    """Base Product schema with common fields."""
    
    barcode: str = Field(
        ..., 
        min_length=1, 
        max_length=50,
        description="Unique product barcode identifier"
    )
    name: str = Field(
        ..., 
        min_length=1, 
        max_length=200,
        description="Product name"
    )
    description: Optional[str] = Field(
        None,
        description="Detailed product description"
    )
    category: str = Field(
        ..., 
        min_length=1, 
        max_length=100,
        description="Product category"
    )
    price: Decimal = Field(
        ..., 
        gt=0, 
        decimal_places=2,
        description="Selling price of the product"
    )
    cost: Decimal = Field(
        ..., 
        gt=0, 
        decimal_places=2,
        description="Cost price of the product"
    )
    stock_quantity: int = Field(
        ..., 
        ge=0,
        description="Current stock quantity"
    )
    min_stock_level: int = Field(
        ..., 
        ge=0,
        description="Minimum stock level for alerts"
    )
    
    @validator('barcode')
    def validate_barcode(cls, v):
        """Validate barcode format."""
        if not v or not v.strip():
            raise ValueError('Barcode cannot be empty')
        
        # Remove whitespace
        v = v.strip()
        
        # Check for valid characters (alphanumeric and some special chars)
        if not re.match(r'^[A-Za-z0-9\-_]+$', v):
            raise ValueError('Barcode can only contain alphanumeric characters, hyphens, and underscores')
        
        return v
    
    @validator('name')
    def validate_name(cls, v):
        """Validate product name."""
        if not v or not v.strip():
            raise ValueError('Product name cannot be empty')
        return v.strip()
    
    @validator('category')
    def validate_category(cls, v):
        """Validate category."""
        if not v or not v.strip():
            raise ValueError('Category cannot be empty')
        return v.strip()
    
    @validator('price')
    def validate_price(cls, v):
        """Validate price is positive and has reasonable precision."""
        if v <= 0:
            raise ValueError('Price must be greater than 0')
        if v > Decimal('999999.99'):
            raise ValueError('Price cannot exceed 999,999.99')
        return v
    
    @validator('cost')
    def validate_cost(cls, v):
        """Validate cost is positive and has reasonable precision."""
        if v <= 0:
            raise ValueError('Cost must be greater than 0')
        if v > Decimal('999999.99'):
            raise ValueError('Cost cannot exceed 999,999.99')
        return v
    
    @validator('stock_quantity')
    def validate_stock_quantity(cls, v):
        """Validate stock quantity is non-negative."""
        if v < 0:
            raise ValueError('Stock quantity cannot be negative')
        if v > 999999:
            raise ValueError('Stock quantity cannot exceed 999,999')
        return v
    
    @validator('min_stock_level')
    def validate_min_stock_level(cls, v):
        """Validate minimum stock level is non-negative."""
        if v < 0:
            raise ValueError('Minimum stock level cannot be negative')
        if v > 999999:
            raise ValueError('Minimum stock level cannot exceed 999,999')
        return v


class ProductCreate(ProductBase):
    """Schema for creating a new product."""
    
    is_active: bool = Field(
        default=True,
        description="Whether the product is active"
    )


class ProductUpdate(BaseModel):
    """Schema for updating an existing product."""
    
    barcode: Optional[str] = Field(
        None, 
        min_length=1, 
        max_length=50,
        description="Unique product barcode identifier"
    )
    name: Optional[str] = Field(
        None, 
        min_length=1, 
        max_length=200,
        description="Product name"
    )
    description: Optional[str] = Field(
        None,
        description="Detailed product description"
    )
    category: Optional[str] = Field(
        None, 
        min_length=1, 
        max_length=100,
        description="Product category"
    )
    price: Optional[Decimal] = Field(
        None, 
        gt=0, 
        decimal_places=2,
        description="Selling price of the product"
    )
    cost: Optional[Decimal] = Field(
        None, 
        gt=0, 
        decimal_places=2,
        description="Cost price of the product"
    )
    stock_quantity: Optional[int] = Field(
        None, 
        ge=0,
        description="Current stock quantity"
    )
    min_stock_level: Optional[int] = Field(
        None, 
        ge=0,
        description="Minimum stock level for alerts"
    )
    is_active: Optional[bool] = Field(
        None,
        description="Whether the product is active"
    )
    
    # Apply the same validators as ProductBase for non-None values
    @validator('barcode')
    def validate_barcode(cls, v):
        if v is not None:
            if not v or not v.strip():
                raise ValueError('Barcode cannot be empty')
            v = v.strip()
            if not re.match(r'^[A-Za-z0-9\-_]+$', v):
                raise ValueError('Barcode can only contain alphanumeric characters, hyphens, and underscores')
        return v
    
    @validator('name')
    def validate_name(cls, v):
        if v is not None:
            if not v or not v.strip():
                raise ValueError('Product name cannot be empty')
            v = v.strip()
        return v
    
    @validator('category')
    def validate_category(cls, v):
        if v is not None:
            if not v or not v.strip():
                raise ValueError('Category cannot be empty')
            v = v.strip()
        return v
    
    @validator('price')
    def validate_price(cls, v):
        if v is not None:
            if v <= 0:
                raise ValueError('Price must be greater than 0')
            if v > Decimal('999999.99'):
                raise ValueError('Price cannot exceed 999,999.99')
        return v
    
    @validator('cost')
    def validate_cost(cls, v):
        if v is not None:
            if v <= 0:
                raise ValueError('Cost must be greater than 0')
            if v > Decimal('999999.99'):
                raise ValueError('Cost cannot exceed 999,999.99')
        return v
    
    @validator('stock_quantity')
    def validate_stock_quantity(cls, v):
        if v is not None:
            if v < 0:
                raise ValueError('Stock quantity cannot be negative')
            if v > 999999:
                raise ValueError('Stock quantity cannot exceed 999,999')
        return v
    
    @validator('min_stock_level')
    def validate_min_stock_level(cls, v):
        if v is not None:
            if v < 0:
                raise ValueError('Minimum stock level cannot be negative')
            if v > 999999:
                raise ValueError('Minimum stock level cannot exceed 999,999')
        return v


class ProductResponse(ProductBase):
    """Schema for product responses."""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(
        ...,
        description="Unique product identifier"
    )
    is_active: bool = Field(
        ...,
        description="Whether the product is active"
    )
    created_at: datetime = Field(
        ...,
        description="Product creation timestamp"
    )
    updated_at: Optional[datetime] = Field(
        None,
        description="Product last update timestamp"
    )
    
    # Computed fields
    @property
    def is_low_stock(self) -> bool:
        """Check if product is below minimum stock level."""
        return self.stock_quantity <= self.min_stock_level
    
    @property
    def profit_margin(self) -> Decimal:
        """Calculate profit margin percentage."""
        if self.cost == 0:
            return Decimal('0')
        return ((self.price - self.cost) / self.cost) * 100


class ProductListResponse(BaseModel):
    """Schema for paginated product list responses."""
    
    products: list[ProductResponse] = Field(
        ...,
        description="List of products"
    )
    total: int = Field(
        ...,
        description="Total number of products"
    )
    page: int = Field(
        ...,
        description="Current page number"
    )
    size: int = Field(
        ...,
        description="Number of items per page"
    )
    pages: int = Field(
        ...,
        description="Total number of pages"
    )


class ProductStockUpdate(BaseModel):
    """Schema for stock quantity updates."""
    
    quantity_change: int = Field(
        ...,
        description="Change in stock quantity (positive for increase, negative for decrease)"
    )
    reason: Optional[str] = Field(
        None,
        max_length=255,
        description="Reason for stock change"
    )
    
    @validator('quantity_change')
    def validate_quantity_change(cls, v):
        """Validate quantity change is within reasonable bounds."""
        if abs(v) > 999999:
            raise ValueError('Quantity change cannot exceed 999,999 in absolute value')
        return v


class ProductBarcodeSearch(BaseModel):
    """Schema for barcode search responses."""
    
    barcode: str = Field(
        ...,
        description="Searched barcode"
    )
    found: bool = Field(
        ...,
        description="Whether product was found"
    )
    product: Optional[ProductResponse] = Field(
        None,
        description="Product details if found"
    )


class ProductLowStockAlert(BaseModel):
    """Schema for low stock alert responses."""
    
    id: uuid.UUID = Field(
        ...,
        description="Product ID"
    )
    barcode: str = Field(
        ...,
        description="Product barcode"
    )
    name: str = Field(
        ...,
        description="Product name"
    )
    current_stock: int = Field(
        ...,
        description="Current stock quantity"
    )
    min_stock_level: int = Field(
        ...,
        description="Minimum stock level"
    )
    shortage: int = Field(
        ...,
        description="Amount below minimum stock level"
    )
    
    model_config = ConfigDict(from_attributes=True)