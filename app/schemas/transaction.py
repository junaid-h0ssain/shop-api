"""
Pydantic schemas for Transaction and TransactionItem model validation and serialization.
"""

from pydantic import BaseModel, Field, validator, ConfigDict
from decimal import Decimal
from datetime import datetime
from typing import Optional
import uuid
from app.models.transaction import TransactionStatus


class TransactionItemBase(BaseModel):
    """Base TransactionItem schema with common fields."""
    
    product_id: uuid.UUID = Field(
        ...,
        description="ID of the product"
    )
    quantity: int = Field(
        ...,
        gt=0,
        description="Quantity of the product"
    )
    
    @validator('quantity')
    def validate_quantity(cls, v):
        """Validate quantity is positive and reasonable."""
        if v <= 0:
            raise ValueError('Quantity must be greater than 0')
        if v > 9999:
            raise ValueError('Quantity cannot exceed 9,999 per item')
        return v


class TransactionItemCreate(TransactionItemBase):
    """Schema for creating a new transaction item."""
    pass


class TransactionItemUpdate(BaseModel):
    """Schema for updating an existing transaction item."""
    
    quantity: Optional[int] = Field(
        None,
        gt=0,
        description="New quantity for the item"
    )
    
    @validator('quantity')
    def validate_quantity(cls, v):
        if v is not None:
            if v <= 0:
                raise ValueError('Quantity must be greater than 0')
            if v > 9999:
                raise ValueError('Quantity cannot exceed 9,999 per item')
        return v


class TransactionItemResponse(BaseModel):
    """Schema for transaction item responses."""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(
        ...,
        description="Unique transaction item identifier"
    )
    transaction_id: uuid.UUID = Field(
        ...,
        description="ID of the parent transaction"
    )
    product_id: uuid.UUID = Field(
        ...,
        description="ID of the product"
    )
    barcode: str = Field(
        ...,
        description="Product barcode at time of sale"
    )
    name: str = Field(
        ...,
        description="Product name at time of sale"
    )
    quantity: int = Field(
        ...,
        description="Quantity of the product"
    )
    unit_price: Decimal = Field(
        ...,
        description="Unit price at time of sale"
    )
    total_price: Decimal = Field(
        ...,
        description="Total price for this item (quantity × unit_price)"
    )


class TransactionBase(BaseModel):
    """Base Transaction schema with common fields."""
    
    employee_id: uuid.UUID = Field(
        ...,
        description="ID of the employee processing the transaction"
    )


class TransactionCreate(TransactionBase):
    """Schema for creating a new transaction."""
    pass


class TransactionUpdate(BaseModel):
    """Schema for updating an existing transaction."""
    
    payment_method: Optional[str] = Field(
        None,
        max_length=50,
        description="Payment method used for the transaction"
    )
    
    @validator('payment_method')
    def validate_payment_method(cls, v):
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError('Payment method cannot be empty')
            # Validate against allowed payment methods
            allowed_methods = {'CASH', 'CARD', 'MOBILE', 'CHECK', 'GIFT_CARD'}
            if v.upper() not in allowed_methods:
                raise ValueError(f'Payment method must be one of: {", ".join(allowed_methods)}')
            return v.upper()
        return v


class TransactionComplete(BaseModel):
    """Schema for completing a transaction."""
    
    payment_method: str = Field(
        ...,
        max_length=50,
        description="Payment method used for the transaction"
    )
    
    @validator('payment_method')
    def validate_payment_method(cls, v):
        v = v.strip()
        if not v:
            raise ValueError('Payment method cannot be empty')
        
        # Validate against allowed payment methods
        allowed_methods = {'CASH', 'CARD', 'MOBILE', 'CHECK', 'GIFT_CARD'}
        if v.upper() not in allowed_methods:
            raise ValueError(f'Payment method must be one of: {", ".join(allowed_methods)}')
        
        return v.upper()


class TransactionResponse(BaseModel):
    """Schema for transaction responses."""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(
        ...,
        description="Unique transaction identifier"
    )
    employee_id: uuid.UUID = Field(
        ...,
        description="ID of the employee who processed the transaction"
    )
    status: TransactionStatus = Field(
        ...,
        description="Current status of the transaction"
    )
    items: list[TransactionItemResponse] = Field(
        default_factory=list,
        description="List of items in the transaction"
    )
    subtotal: Decimal = Field(
        ...,
        description="Subtotal before tax"
    )
    tax_amount: Decimal = Field(
        ...,
        description="Tax amount applied"
    )
    total_amount: Decimal = Field(
        ...,
        description="Total amount including tax"
    )
    payment_method: Optional[str] = Field(
        None,
        description="Payment method used"
    )
    completed_at: Optional[datetime] = Field(
        None,
        description="Transaction completion timestamp"
    )
    created_at: datetime = Field(
        ...,
        description="Transaction creation timestamp"
    )
    updated_at: Optional[datetime] = Field(
        None,
        description="Transaction last update timestamp"
    )
    
    # Computed fields
    @property
    def item_count(self) -> int:
        """Get the total number of items in the transaction."""
        return sum(item.quantity for item in self.items)
    
    @property
    def is_modifiable(self) -> bool:
        """Check if the transaction can be modified."""
        return self.status == TransactionStatus.PENDING


class TransactionListResponse(BaseModel):
    """Schema for paginated transaction list responses."""
    
    transactions: list[TransactionResponse] = Field(
        ...,
        description="List of transactions"
    )
    total: int = Field(
        ...,
        description="Total number of transactions"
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


class TransactionSummary(BaseModel):
    """Schema for transaction summary information."""
    
    id: uuid.UUID = Field(
        ...,
        description="Transaction ID"
    )
    employee_id: uuid.UUID = Field(
        ...,
        description="Employee ID"
    )
    status: TransactionStatus = Field(
        ...,
        description="Transaction status"
    )
    item_count: int = Field(
        ...,
        description="Total number of items"
    )
    total_amount: Decimal = Field(
        ...,
        description="Total transaction amount"
    )
    payment_method: Optional[str] = Field(
        None,
        description="Payment method used"
    )
    completed_at: Optional[datetime] = Field(
        None,
        description="Completion timestamp"
    )
    created_at: datetime = Field(
        ...,
        description="Creation timestamp"
    )
    
    model_config = ConfigDict(from_attributes=True)


class TransactionReceiptItem(BaseModel):
    """Schema for receipt item information."""
    
    name: str = Field(
        ...,
        description="Product name"
    )
    barcode: str = Field(
        ...,
        description="Product barcode"
    )
    quantity: int = Field(
        ...,
        description="Quantity purchased"
    )
    unit_price: Decimal = Field(
        ...,
        description="Unit price"
    )
    total_price: Decimal = Field(
        ...,
        description="Total price for this item"
    )


class TransactionReceipt(BaseModel):
    """Schema for transaction receipt generation."""
    
    transaction_id: uuid.UUID = Field(
        ...,
        description="Transaction ID"
    )
    employee_name: str = Field(
        ...,
        description="Name of employee who processed the transaction"
    )
    items: list[TransactionReceiptItem] = Field(
        ...,
        description="List of purchased items"
    )
    subtotal: Decimal = Field(
        ...,
        description="Subtotal before tax"
    )
    tax_amount: Decimal = Field(
        ...,
        description="Tax amount"
    )
    total_amount: Decimal = Field(
        ...,
        description="Total amount paid"
    )
    payment_method: str = Field(
        ...,
        description="Payment method used"
    )
    completed_at: datetime = Field(
        ...,
        description="Transaction completion time"
    )
    
    model_config = ConfigDict(from_attributes=True)


class TransactionStats(BaseModel):
    """Schema for transaction statistics."""
    
    total_transactions: int = Field(
        ...,
        description="Total number of transactions"
    )
    completed_transactions: int = Field(
        ...,
        description="Number of completed transactions"
    )
    voided_transactions: int = Field(
        ...,
        description="Number of voided transactions"
    )
    pending_transactions: int = Field(
        ...,
        description="Number of pending transactions"
    )
    total_revenue: Decimal = Field(
        ...,
        description="Total revenue from completed transactions"
    )
    average_transaction_value: Decimal = Field(
        ...,
        description="Average value per completed transaction"
    )
    total_items_sold: int = Field(
        ...,
        description="Total number of items sold"
    )