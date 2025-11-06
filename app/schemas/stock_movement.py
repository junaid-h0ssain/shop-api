"""
Pydantic schemas for StockMovement model validation and serialization.
"""

from pydantic import BaseModel, Field, validator, ConfigDict
from datetime import datetime
from typing import Optional
import uuid
from app.models.stock_movement import MovementType


class StockMovementBase(BaseModel):
    """Base StockMovement schema with common fields."""
    
    product_id: uuid.UUID = Field(
        ...,
        description="ID of the product"
    )
    type: MovementType = Field(
        ...,
        description="Type of stock movement"
    )
    quantity: int = Field(
        ...,
        description="Quantity changed (positive for increases, negative for decreases)"
    )
    previous_stock: int = Field(
        ...,
        ge=0,
        description="Stock level before the movement"
    )
    new_stock: int = Field(
        ...,
        ge=0,
        description="Stock level after the movement"
    )
    reason: Optional[str] = Field(
        None,
        max_length=255,
        description="Reason for the stock movement"
    )
    
    @validator('quantity')
    def validate_quantity(cls, v):
        """Validate quantity is not zero."""
        if v == 0:
            raise ValueError('Quantity cannot be zero')
        return v
    
    @validator('new_stock')
    def validate_stock_consistency(cls, v, values):
        """Validate that new_stock = previous_stock + quantity."""
        if 'previous_stock' in values and 'quantity' in values:
            expected_new_stock = values['previous_stock'] + values['quantity']
            if v != expected_new_stock:
                raise ValueError(
                    f'New stock ({v}) must equal previous stock ({values["previous_stock"]}) '
                    f'plus quantity ({values["quantity"]}) = {expected_new_stock}'
                )
        return v


class StockMovementCreate(StockMovementBase):
    """Schema for creating a new stock movement."""
    
    employee_id: Optional[uuid.UUID] = Field(
        None,
        description="ID of employee who made the change"
    )
    transaction_id: Optional[uuid.UUID] = Field(
        None,
        description="ID of related transaction"
    )


class StockMovementSaleCreate(BaseModel):
    """Schema for creating a stock movement from a sale."""
    
    product_id: uuid.UUID = Field(
        ...,
        description="ID of the product sold"
    )
    quantity_sold: int = Field(
        ...,
        gt=0,
        description="Quantity sold (positive number)"
    )
    previous_stock: int = Field(
        ...,
        ge=0,
        description="Stock level before the sale"
    )
    employee_id: uuid.UUID = Field(
        ...,
        description="ID of employee who processed the sale"
    )
    transaction_id: uuid.UUID = Field(
        ...,
        description="ID of the sale transaction"
    )
    
    @validator('quantity_sold')
    def validate_quantity_sold(cls, v, values):
        """Validate that there's enough stock for the sale."""
        if 'previous_stock' in values and v > values['previous_stock']:
            raise ValueError(
                f'Cannot sell {v} items when only {values["previous_stock"]} in stock'
            )
        return v


class StockMovementRestockCreate(BaseModel):
    """Schema for creating a stock movement from restocking."""
    
    product_id: uuid.UUID = Field(
        ...,
        description="ID of the product restocked"
    )
    quantity_added: int = Field(
        ...,
        gt=0,
        description="Quantity added (positive number)"
    )
    previous_stock: int = Field(
        ...,
        ge=0,
        description="Stock level before restocking"
    )
    employee_id: uuid.UUID = Field(
        ...,
        description="ID of employee who performed the restock"
    )
    reason: Optional[str] = Field(
        None,
        max_length=255,
        description="Reason for restocking"
    )


class StockMovementAdjustmentCreate(BaseModel):
    """Schema for creating a stock movement from manual adjustment."""
    
    product_id: uuid.UUID = Field(
        ...,
        description="ID of the product adjusted"
    )
    quantity_change: int = Field(
        ...,
        description="Quantity change (positive or negative)"
    )
    previous_stock: int = Field(
        ...,
        ge=0,
        description="Stock level before adjustment"
    )
    employee_id: uuid.UUID = Field(
        ...,
        description="ID of employee who made the adjustment"
    )
    reason: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Reason for the adjustment (required)"
    )
    
    @validator('quantity_change')
    def validate_quantity_change_and_stock(cls, v, values):
        """Validate quantity change is not zero and doesn't result in negative stock."""
        if v == 0:
            raise ValueError('Quantity change cannot be zero')
        
        # Validate that adjustment doesn't result in negative stock
        if 'previous_stock' in values:
            new_stock = values['previous_stock'] + v
            if new_stock < 0:
                raise ValueError(
                    f'Adjustment would result in negative stock: '
                    f'{values["previous_stock"]} + {v} = {new_stock}'
                )
        return v


class StockMovementReturnCreate(BaseModel):
    """Schema for creating a stock movement from product return."""
    
    product_id: uuid.UUID = Field(
        ...,
        description="ID of the product returned"
    )
    quantity_returned: int = Field(
        ...,
        gt=0,
        description="Quantity returned (positive number)"
    )
    previous_stock: int = Field(
        ...,
        ge=0,
        description="Stock level before return"
    )
    employee_id: uuid.UUID = Field(
        ...,
        description="ID of employee who processed the return"
    )
    transaction_id: Optional[uuid.UUID] = Field(
        None,
        description="ID of related transaction"
    )


class StockMovementResponse(BaseModel):
    """Schema for stock movement responses."""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(
        ...,
        description="Unique stock movement identifier"
    )
    product_id: uuid.UUID = Field(
        ...,
        description="ID of the product"
    )
    type: MovementType = Field(
        ...,
        description="Type of stock movement"
    )
    quantity: int = Field(
        ...,
        description="Quantity changed"
    )
    previous_stock: int = Field(
        ...,
        description="Stock level before the movement"
    )
    new_stock: int = Field(
        ...,
        description="Stock level after the movement"
    )
    employee_id: Optional[uuid.UUID] = Field(
        None,
        description="ID of employee who made the change"
    )
    transaction_id: Optional[uuid.UUID] = Field(
        None,
        description="ID of related transaction"
    )
    reason: Optional[str] = Field(
        None,
        description="Reason for the stock movement"
    )
    created_by: Optional[uuid.UUID] = Field(
        None,
        description="ID of user who created the record"
    )
    updated_by: Optional[uuid.UUID] = Field(
        None,
        description="ID of user who last updated the record"
    )
    created_at: datetime = Field(
        ...,
        description="Movement creation timestamp"
    )
    updated_at: Optional[datetime] = Field(
        None,
        description="Movement last update timestamp"
    )
    
    # Computed properties
    @property
    def is_stock_increase(self) -> bool:
        """Check if this movement increases stock."""
        return self.quantity > 0
    
    @property
    def is_stock_decrease(self) -> bool:
        """Check if this movement decreases stock."""
        return self.quantity < 0
    
    @property
    def absolute_quantity(self) -> int:
        """Get the absolute quantity changed."""
        return abs(self.quantity)


class StockMovementListResponse(BaseModel):
    """Schema for paginated stock movement list responses."""
    
    movements: list[StockMovementResponse] = Field(
        ...,
        description="List of stock movements"
    )
    total: int = Field(
        ...,
        description="Total number of movements"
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


class StockMovementSummary(BaseModel):
    """Schema for stock movement summary information."""
    
    product_id: uuid.UUID = Field(
        ...,
        description="Product ID"
    )
    total_movements: int = Field(
        ...,
        description="Total number of movements"
    )
    total_sales: int = Field(
        ...,
        description="Total quantity sold"
    )
    total_restocks: int = Field(
        ...,
        description="Total quantity restocked"
    )
    total_adjustments: int = Field(
        ...,
        description="Net quantity from adjustments"
    )
    total_returns: int = Field(
        ...,
        description="Total quantity returned"
    )
    current_stock: int = Field(
        ...,
        description="Current stock level"
    )
    last_movement_at: Optional[datetime] = Field(
        None,
        description="Timestamp of last movement"
    )


class StockMovementFilter(BaseModel):
    """Schema for filtering stock movements."""
    
    product_id: Optional[uuid.UUID] = Field(
        None,
        description="Filter by product ID"
    )
    type: Optional[MovementType] = Field(
        None,
        description="Filter by movement type"
    )
    employee_id: Optional[uuid.UUID] = Field(
        None,
        description="Filter by employee ID"
    )
    transaction_id: Optional[uuid.UUID] = Field(
        None,
        description="Filter by transaction ID"
    )
    date_from: Optional[datetime] = Field(
        None,
        description="Filter movements from this date"
    )
    date_to: Optional[datetime] = Field(
        None,
        description="Filter movements to this date"
    )
    
    @validator('date_to')
    def validate_date_range(cls, v, values):
        """Validate that date_to is after date_from."""
        if v is not None and 'date_from' in values and values['date_from'] is not None:
            if v < values['date_from']:
                raise ValueError('date_to must be after date_from')
        return v