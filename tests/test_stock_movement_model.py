"""
Tests for StockMovement model and schemas.
"""

import pytest
from decimal import Decimal
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from pydantic import ValidationError
import uuid

from app.core.database import Base, get_db_session, engine
from app.models.stock_movement import StockMovement, MovementType
from app.models.product import Product
from app.models.employee import Employee, Role
from app.models.transaction import Transaction, TransactionStatus
from app.schemas.stock_movement import (
    StockMovementCreate,
    StockMovementSaleCreate,
    StockMovementRestockCreate,
    StockMovementAdjustmentCreate,
    StockMovementReturnCreate,
    StockMovementResponse,
    StockMovementFilter
)


@pytest.fixture(scope="function")
def db_session():
    """Create a test database session."""
    Base.metadata.create_all(bind=engine)
    
    with get_db_session() as session:
        yield session
    
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def sample_employee(db_session: Session):
    """Create a sample employee for testing."""
    employee = Employee(
        username="testemployee",
        email="employee@example.com",
        password_hash="test_hash",
        first_name="Test",
        last_name="Employee",
        role=Role.MANAGER
    )
    db_session.add(employee)
    db_session.commit()
    return employee


@pytest.fixture
def sample_product(db_session: Session):
    """Create a sample product for testing."""
    product = Product(
        barcode="STOCK123",
        name="Stock Test Product",
        category="Test Category",
        price=Decimal("25.00"),
        cost=Decimal("15.00"),
        stock_quantity=50,
        min_stock_level=5
    )
    db_session.add(product)
    db_session.commit()
    return product


@pytest.fixture
def sample_transaction(db_session: Session, sample_employee):
    """Create a sample transaction for testing."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.COMPLETED.value,
        subtotal=Decimal("50.00"),
        tax_amount=Decimal("5.00"),
        total_amount=Decimal("55.00"),
        payment_method="CASH"
    )
    db_session.add(transaction)
    db_session.commit()
    return transaction


def test_stock_movement_model_creation(db_session: Session, sample_product, sample_employee):
    """Test creating a StockMovement model instance."""
    movement = StockMovement(
        product_id=sample_product.id,
        type=MovementType.SALE.value,
        quantity=-2,
        previous_stock=50,
        new_stock=48,
        employee_id=sample_employee.id,
        reason="Sale transaction"
    )
    
    db_session.add(movement)
    db_session.commit()
    
    # Verify creation
    assert movement.id is not None
    assert movement.created_at is not None
    assert movement.product_id == sample_product.id
    assert movement.type == MovementType.SALE.value
    assert movement.quantity == -2
    assert movement.previous_stock == 50
    assert movement.new_stock == 48
    assert movement.employee_id == sample_employee.id
    assert movement.reason == "Sale transaction"


def test_stock_movement_create_movement_method(sample_product, sample_employee):
    """Test StockMovement create_movement class method."""
    movement = StockMovement.create_movement(
        product_id=sample_product.id,
        movement_type=MovementType.RESTOCK,
        quantity=10,
        previous_stock=20,
        new_stock=30,
        employee_id=sample_employee.id,
        reason="Weekly restock"
    )
    
    assert movement.product_id == sample_product.id
    assert movement.type == MovementType.RESTOCK.value
    assert movement.quantity == 10
    assert movement.previous_stock == 20
    assert movement.new_stock == 30
    assert movement.employee_id == sample_employee.id
    assert movement.reason == "Weekly restock"


def test_stock_movement_create_sale_movement(sample_product, sample_employee, sample_transaction):
    """Test StockMovement create_sale_movement class method."""
    movement = StockMovement.create_sale_movement(
        product_id=sample_product.id,
        quantity_sold=3,
        previous_stock=50,
        employee_id=sample_employee.id,
        transaction_id=sample_transaction.id
    )
    
    assert movement.product_id == sample_product.id
    assert movement.type == MovementType.SALE.value
    assert movement.quantity == -3  # Negative for stock reduction
    assert movement.previous_stock == 50
    assert movement.new_stock == 47
    assert movement.employee_id == sample_employee.id
    assert movement.transaction_id == sample_transaction.id
    assert str(sample_transaction.id) in movement.reason


def test_stock_movement_create_restock_movement(sample_product, sample_employee):
    """Test StockMovement create_restock_movement class method."""
    movement = StockMovement.create_restock_movement(
        product_id=sample_product.id,
        quantity_added=25,
        previous_stock=10,
        employee_id=sample_employee.id,
        reason="Emergency restock"
    )
    
    assert movement.product_id == sample_product.id
    assert movement.type == MovementType.RESTOCK.value
    assert movement.quantity == 25  # Positive for stock increase
    assert movement.previous_stock == 10
    assert movement.new_stock == 35
    assert movement.employee_id == sample_employee.id
    assert movement.reason == "Emergency restock"


def test_stock_movement_create_adjustment_movement(sample_product, sample_employee):
    """Test StockMovement create_adjustment_movement class method."""
    # Positive adjustment
    movement = StockMovement.create_adjustment_movement(
        product_id=sample_product.id,
        quantity_change=5,
        previous_stock=20,
        employee_id=sample_employee.id,
        reason="Inventory count correction"
    )
    
    assert movement.product_id == sample_product.id
    assert movement.type == MovementType.ADJUSTMENT.value
    assert movement.quantity == 5
    assert movement.previous_stock == 20
    assert movement.new_stock == 25
    assert movement.reason == "Inventory count correction"
    
    # Negative adjustment
    movement_neg = StockMovement.create_adjustment_movement(
        product_id=sample_product.id,
        quantity_change=-3,
        previous_stock=20,
        employee_id=sample_employee.id,
        reason="Damaged goods removal"
    )
    
    assert movement_neg.quantity == -3
    assert movement_neg.new_stock == 17


def test_stock_movement_create_return_movement(sample_product, sample_employee, sample_transaction):
    """Test StockMovement create_return_movement class method."""
    movement = StockMovement.create_return_movement(
        product_id=sample_product.id,
        quantity_returned=2,
        previous_stock=48,
        employee_id=sample_employee.id,
        transaction_id=sample_transaction.id
    )
    
    assert movement.product_id == sample_product.id
    assert movement.type == MovementType.RETURN.value
    assert movement.quantity == 2  # Positive for stock increase
    assert movement.previous_stock == 48
    assert movement.new_stock == 50
    assert movement.employee_id == sample_employee.id
    assert movement.transaction_id == sample_transaction.id
    assert "return" in movement.reason.lower()


def test_stock_movement_helper_methods(sample_product, sample_employee):
    """Test StockMovement helper methods."""
    # Test stock increase
    increase_movement = StockMovement.create_restock_movement(
        product_id=sample_product.id,
        quantity_added=10,
        previous_stock=20,
        employee_id=sample_employee.id
    )
    
    assert increase_movement.is_stock_increase() is True
    assert increase_movement.is_stock_decrease() is False
    assert increase_movement.get_absolute_quantity() == 10
    
    # Test stock decrease
    decrease_movement = StockMovement.create_sale_movement(
        product_id=sample_product.id,
        quantity_sold=5,
        previous_stock=20,
        employee_id=sample_employee.id,
        transaction_id=uuid.uuid4()
    )
    
    assert decrease_movement.is_stock_increase() is False
    assert decrease_movement.is_stock_decrease() is True
    assert decrease_movement.get_absolute_quantity() == 5


def test_stock_movement_model_repr(sample_product, sample_employee):
    """Test StockMovement model string representation."""
    movement = StockMovement.create_sale_movement(
        product_id=sample_product.id,
        quantity_sold=3,
        previous_stock=50,
        employee_id=sample_employee.id,
        transaction_id=uuid.uuid4()
    )
    
    repr_str = repr(movement)
    assert "StockMovement" in repr_str
    assert str(sample_product.id) in repr_str
    assert "SALE" in repr_str
    assert "-3" in repr_str


def test_movement_type_enum():
    """Test MovementType enum values."""
    assert MovementType.SALE == "SALE"
    assert MovementType.RESTOCK == "RESTOCK"
    assert MovementType.ADJUSTMENT == "ADJUSTMENT"
    assert MovementType.RETURN == "RETURN"
    
    # Test enum can be used in comparisons
    movement_type = MovementType.SALE
    assert movement_type == "SALE"
    assert movement_type != "RESTOCK"


def test_stock_movement_create_schema():
    """Test StockMovementCreate schema validation."""
    product_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    
    # Valid movement data
    movement_create = StockMovementCreate(
        product_id=product_id,
        type=MovementType.SALE,
        quantity=-2,
        previous_stock=10,
        new_stock=8,
        employee_id=employee_id,
        reason="Test sale"
    )
    
    assert movement_create.product_id == product_id
    assert movement_create.type == MovementType.SALE
    assert movement_create.quantity == -2
    assert movement_create.previous_stock == 10
    assert movement_create.new_stock == 8
    
    # Test validation errors
    with pytest.raises(ValidationError):
        StockMovementCreate(
            product_id=product_id,
            type=MovementType.SALE,
            quantity=0,  # Invalid quantity (cannot be zero)
            previous_stock=10,
            new_stock=10
        )
    
    # Test stock consistency validation
    with pytest.raises(ValidationError):
        StockMovementCreate(
            product_id=product_id,
            type=MovementType.SALE,
            quantity=-2,
            previous_stock=10,
            new_stock=10  # Should be 8 (10 + (-2))
        )


def test_stock_movement_sale_create_schema():
    """Test StockMovementSaleCreate schema validation."""
    product_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    transaction_id = uuid.uuid4()
    
    # Valid sale data
    sale_create = StockMovementSaleCreate(
        product_id=product_id,
        quantity_sold=3,
        previous_stock=10,
        employee_id=employee_id,
        transaction_id=transaction_id
    )
    
    assert sale_create.quantity_sold == 3
    assert sale_create.previous_stock == 10
    
    # Test validation - quantity must be positive
    with pytest.raises(ValidationError):
        StockMovementSaleCreate(
            product_id=product_id,
            quantity_sold=0,  # Invalid quantity
            previous_stock=10,
            employee_id=employee_id,
            transaction_id=transaction_id
        )


def test_stock_movement_restock_create_schema():
    """Test StockMovementRestockCreate schema validation."""
    product_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    
    # Valid restock data
    restock_create = StockMovementRestockCreate(
        product_id=product_id,
        quantity_added=20,
        previous_stock=5,
        employee_id=employee_id,
        reason="Weekly delivery"
    )
    
    assert restock_create.quantity_added == 20
    assert restock_create.reason == "Weekly delivery"
    
    # Test validation - quantity must be positive
    with pytest.raises(ValidationError):
        StockMovementRestockCreate(
            product_id=product_id,
            quantity_added=0,  # Invalid quantity
            previous_stock=5,
            employee_id=employee_id
        )


def test_stock_movement_adjustment_create_schema():
    """Test StockMovementAdjustmentCreate schema validation."""
    product_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    
    # Valid positive adjustment
    adjustment_create = StockMovementAdjustmentCreate(
        product_id=product_id,
        quantity_change=5,
        previous_stock=10,
        employee_id=employee_id,
        reason="Found extra inventory"
    )
    
    assert adjustment_create.quantity_change == 5
    assert adjustment_create.reason == "Found extra inventory"
    
    # Valid negative adjustment
    neg_adjustment = StockMovementAdjustmentCreate(
        product_id=product_id,
        quantity_change=-3,
        previous_stock=10,
        employee_id=employee_id,
        reason="Damaged goods"
    )
    
    assert neg_adjustment.quantity_change == -3
    
    # Test validation errors
    with pytest.raises(ValidationError):
        StockMovementAdjustmentCreate(
            product_id=product_id,
            quantity_change=0,  # Cannot be zero
            previous_stock=10,
            employee_id=employee_id,
            reason="Test"
        )
    
    # Test reason is required
    with pytest.raises(ValidationError):
        StockMovementAdjustmentCreate(
            product_id=product_id,
            quantity_change=5,
            previous_stock=10,
            employee_id=employee_id,
            reason=""  # Empty reason
        )


def test_stock_movement_return_create_schema():
    """Test StockMovementReturnCreate schema validation."""
    product_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    transaction_id = uuid.uuid4()
    
    # Valid return data
    return_create = StockMovementReturnCreate(
        product_id=product_id,
        quantity_returned=2,
        previous_stock=48,
        employee_id=employee_id,
        transaction_id=transaction_id
    )
    
    assert return_create.quantity_returned == 2
    assert return_create.transaction_id == transaction_id
    
    # Test validation - quantity must be positive
    with pytest.raises(ValidationError):
        StockMovementReturnCreate(
            product_id=product_id,
            quantity_returned=0,  # Invalid quantity
            previous_stock=48,
            employee_id=employee_id
        )


def test_stock_movement_response_schema(db_session: Session, sample_product, sample_employee):
    """Test StockMovementResponse schema with model conversion."""
    # Create stock movement
    movement = StockMovement.create_sale_movement(
        product_id=sample_product.id,
        quantity_sold=3,
        previous_stock=50,
        employee_id=sample_employee.id,
        transaction_id=uuid.uuid4()
    )
    
    db_session.add(movement)
    db_session.commit()
    
    # Convert to response schema
    movement_response = StockMovementResponse.model_validate(movement)
    
    assert movement_response.id == movement.id
    assert movement_response.product_id == sample_product.id
    assert movement_response.type == MovementType.SALE
    assert movement_response.quantity == -3
    assert movement_response.previous_stock == 50
    assert movement_response.new_stock == 47
    assert movement_response.employee_id == sample_employee.id
    assert movement_response.created_at is not None
    
    # Test computed properties
    assert movement_response.is_stock_decrease is True
    assert movement_response.is_stock_increase is False
    assert movement_response.absolute_quantity == 3


def test_stock_movement_filter_schema():
    """Test StockMovementFilter schema validation."""
    product_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    date_from = datetime(2024, 1, 1, tzinfo=timezone.utc)
    date_to = datetime(2024, 1, 31, tzinfo=timezone.utc)
    
    # Valid filter
    movement_filter = StockMovementFilter(
        product_id=product_id,
        type=MovementType.SALE,
        employee_id=employee_id,
        date_from=date_from,
        date_to=date_to
    )
    
    assert movement_filter.product_id == product_id
    assert movement_filter.type == MovementType.SALE
    assert movement_filter.date_from == date_from
    assert movement_filter.date_to == date_to
    
    # Test date validation - date_to before date_from
    with pytest.raises(ValidationError):
        StockMovementFilter(
            date_from=date_to,
            date_to=date_from  # Invalid: to before from
        )


def test_stock_movement_database_indexes(db_session: Session, sample_product, sample_employee):
    """Test that database indexes are working properly."""
    # Create multiple movements for testing
    movements = []
    
    for i in range(5):
        movement = StockMovement.create_sale_movement(
            product_id=sample_product.id,
            quantity_sold=1,
            previous_stock=50 - i,
            employee_id=sample_employee.id,
            transaction_id=uuid.uuid4()
        )
        movements.append(movement)
    
    db_session.add_all(movements)
    db_session.commit()
    
    # Test querying by product_id (should use index)
    product_movements = db_session.query(StockMovement).filter_by(
        product_id=sample_product.id
    ).all()
    
    assert len(product_movements) == 5
    
    # Test querying by type (should use index)
    sale_movements = db_session.query(StockMovement).filter_by(
        type=MovementType.SALE.value
    ).all()
    
    assert len(sale_movements) == 5
    
    # Test querying by employee (should use index)
    employee_movements = db_session.query(StockMovement).filter_by(
        employee_id=sample_employee.id
    ).all()
    
    assert len(employee_movements) == 5