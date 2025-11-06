"""
Tests for Transaction and TransactionItem models and schemas.
"""

import pytest
from decimal import Decimal
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from pydantic import ValidationError
import uuid

from app.core.database import Base, get_db_session, engine
from app.models.transaction import Transaction, TransactionItem, TransactionStatus
from app.models.product import Product
from app.models.employee import Employee, Role
from app.schemas.transaction import (
    TransactionCreate,
    TransactionUpdate,
    TransactionComplete,
    TransactionResponse,
    TransactionItemCreate,
    TransactionItemUpdate,
    TransactionItemResponse,
    TransactionSummary,
    TransactionReceipt,
    TransactionStats
)
from app.core.auth import hash_password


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
        username="testcashier",
        email="cashier@example.com",
        password_hash="test_hash",  # Use simple hash for testing
        first_name="Test",
        last_name="Cashier",
        role=Role.CASHIER
    )
    db_session.add(employee)
    db_session.commit()
    return employee


@pytest.fixture
def sample_product(db_session: Session):
    """Create a sample product for testing."""
    product = Product(
        barcode="TEST123",
        name="Test Product",
        category="Electronics",
        price=Decimal("99.99"),
        cost=Decimal("50.00"),
        stock_quantity=100,
        min_stock_level=10
    )
    db_session.add(product)
    db_session.commit()
    return product


def test_transaction_model_creation(db_session: Session, sample_employee):
    """Test creating a Transaction model instance."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value,
        subtotal=Decimal("99.99"),
        tax_amount=Decimal("10.00"),
        total_amount=Decimal("109.99")
    )
    
    db_session.add(transaction)
    db_session.commit()
    
    # Verify creation
    assert transaction.id is not None
    assert transaction.created_at is not None
    assert transaction.employee_id == sample_employee.id
    assert transaction.status == TransactionStatus.PENDING.value
    assert transaction.subtotal == Decimal("99.99")
    assert transaction.tax_amount == Decimal("10.00")
    assert transaction.total_amount == Decimal("109.99")
    assert transaction.payment_method is None
    assert transaction.completed_at is None


def test_transaction_item_model_creation(db_session: Session, sample_employee, sample_product):
    """Test creating a TransactionItem model instance."""
    # Create transaction first
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    db_session.add(transaction)
    db_session.commit()
    
    # Create transaction item
    item = TransactionItem(
        transaction_id=transaction.id,
        product_id=sample_product.id,
        barcode=sample_product.barcode,
        name=sample_product.name,
        quantity=2,
        unit_price=sample_product.price,
        total_price=sample_product.price * 2
    )
    
    db_session.add(item)
    db_session.commit()
    
    # Verify creation
    assert item.id is not None
    assert item.transaction_id == transaction.id
    assert item.product_id == sample_product.id
    assert item.barcode == sample_product.barcode
    assert item.name == sample_product.name
    assert item.quantity == 2
    assert item.unit_price == sample_product.price
    assert item.total_price == sample_product.price * 2


def test_transaction_add_item_method(db_session: Session, sample_employee, sample_product):
    """Test Transaction add_item method."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    db_session.add(transaction)
    db_session.commit()
    
    # Add item using method
    item = transaction.add_item(
        product_id=sample_product.id,
        barcode=sample_product.barcode,
        name=sample_product.name,
        quantity=3,
        unit_price=sample_product.price
    )
    
    # Verify item was added
    assert len(transaction.items) == 1
    assert item.quantity == 3
    assert item.unit_price == sample_product.price
    assert item.total_price == sample_product.price * 3
    assert item.transaction_id == transaction.id


def test_transaction_calculate_totals(db_session: Session, sample_employee, sample_product):
    """Test Transaction calculate_totals method."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    db_session.add(transaction)
    db_session.commit()
    
    # Add multiple items
    transaction.add_item(
        product_id=sample_product.id,
        barcode=sample_product.barcode,
        name=sample_product.name,
        quantity=2,
        unit_price=Decimal("50.00")
    )
    
    transaction.add_item(
        product_id=sample_product.id,
        barcode="TEST456",
        name="Another Product",
        quantity=1,
        unit_price=Decimal("30.00")
    )
    
    # Calculate totals with 10% tax
    transaction.calculate_totals(tax_rate=Decimal("0.10"))
    
    expected_subtotal = Decimal("130.00")  # (2 * 50) + (1 * 30)
    expected_tax = Decimal("13.00")        # 130 * 0.10
    expected_total = Decimal("143.00")     # 130 + 13
    
    assert transaction.subtotal == expected_subtotal
    assert transaction.tax_amount == expected_tax
    assert transaction.total_amount == expected_total


def test_transaction_complete_method(db_session: Session, sample_employee):
    """Test Transaction complete_transaction method."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    db_session.add(transaction)
    db_session.commit()
    
    # Complete transaction
    transaction.complete_transaction("CASH")
    
    assert transaction.status == TransactionStatus.COMPLETED.value
    assert transaction.payment_method == "CASH"
    assert transaction.completed_at is not None
    assert isinstance(transaction.completed_at, datetime)


def test_transaction_void_method(db_session: Session, sample_employee):
    """Test Transaction void_transaction method."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    db_session.add(transaction)
    db_session.commit()
    
    # Void transaction
    transaction.void_transaction()
    
    assert transaction.status == TransactionStatus.VOIDED.value
    assert transaction.completed_at is not None


def test_transaction_is_modifiable(db_session: Session, sample_employee):
    """Test Transaction is_modifiable method."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    
    # Pending transaction should be modifiable
    assert transaction.is_modifiable() is True
    
    # Completed transaction should not be modifiable
    transaction.status = TransactionStatus.COMPLETED.value
    assert transaction.is_modifiable() is False
    
    # Voided transaction should not be modifiable
    transaction.status = TransactionStatus.VOIDED.value
    assert transaction.is_modifiable() is False


def test_transaction_get_item_count(db_session: Session, sample_employee, sample_product):
    """Test Transaction get_item_count method."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    db_session.add(transaction)
    db_session.commit()
    
    # Add items with different quantities
    transaction.add_item(
        product_id=sample_product.id,
        barcode=sample_product.barcode,
        name=sample_product.name,
        quantity=3,
        unit_price=Decimal("10.00")
    )
    
    transaction.add_item(
        product_id=sample_product.id,
        barcode="TEST456",
        name="Another Product",
        quantity=2,
        unit_price=Decimal("20.00")
    )
    
    # Total item count should be 5 (3 + 2)
    assert transaction.get_item_count() == 5


def test_transaction_item_methods(db_session: Session, sample_employee, sample_product):
    """Test TransactionItem model methods."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    db_session.add(transaction)
    db_session.commit()
    
    item = TransactionItem(
        transaction_id=transaction.id,
        product_id=sample_product.id,
        barcode=sample_product.barcode,
        name=sample_product.name,
        quantity=2,
        unit_price=Decimal("25.00"),
        total_price=Decimal("50.00")
    )
    
    # Test calculate_total_price
    item.unit_price = Decimal("30.00")
    calculated_total = item.calculate_total_price()
    assert calculated_total == Decimal("60.00")
    assert item.total_price == Decimal("60.00")
    
    # Test update_quantity
    item.update_quantity(5)
    assert item.quantity == 5
    assert item.total_price == Decimal("150.00")  # 5 * 30
    
    # Test update_unit_price
    item.update_unit_price(Decimal("20.00"))
    assert item.unit_price == Decimal("20.00")
    assert item.total_price == Decimal("100.00")  # 5 * 20
    
    # Test validation errors
    with pytest.raises(ValueError):
        item.update_quantity(0)
    
    with pytest.raises(ValueError):
        item.update_unit_price(Decimal("-10.00"))


def test_transaction_create_schema():
    """Test TransactionCreate schema validation."""
    employee_id = uuid.uuid4()
    
    transaction_create = TransactionCreate(employee_id=employee_id)
    assert transaction_create.employee_id == employee_id


def test_transaction_item_create_schema():
    """Test TransactionItemCreate schema validation."""
    product_id = uuid.uuid4()
    
    # Valid item data
    item_create = TransactionItemCreate(
        product_id=product_id,
        quantity=3
    )
    assert item_create.product_id == product_id
    assert item_create.quantity == 3
    
    # Test validation errors
    with pytest.raises(ValidationError):
        TransactionItemCreate(
            product_id=product_id,
            quantity=0  # Invalid quantity
        )
    
    with pytest.raises(ValidationError):
        TransactionItemCreate(
            product_id=product_id,
            quantity=10000  # Exceeds maximum
        )


def test_transaction_complete_schema():
    """Test TransactionComplete schema validation."""
    # Valid payment methods
    valid_methods = ["CASH", "CARD", "MOBILE", "CHECK", "GIFT_CARD"]
    
    for method in valid_methods:
        complete_data = TransactionComplete(payment_method=method)
        assert complete_data.payment_method == method
    
    # Test case insensitive
    complete_data = TransactionComplete(payment_method="cash")
    assert complete_data.payment_method == "CASH"
    
    # Test invalid payment method
    with pytest.raises(ValidationError):
        TransactionComplete(payment_method="INVALID_METHOD")
    
    # Test empty payment method
    with pytest.raises(ValidationError):
        TransactionComplete(payment_method="")


def test_transaction_update_schema():
    """Test TransactionUpdate schema validation."""
    # Valid update
    update_data = TransactionUpdate(payment_method="CARD")
    assert update_data.payment_method == "CARD"
    
    # Test case insensitive
    update_data = TransactionUpdate(payment_method="card")
    assert update_data.payment_method == "CARD"
    
    # Test None value (optional field)
    update_data = TransactionUpdate(payment_method=None)
    assert update_data.payment_method is None


def test_transaction_response_schema(db_session: Session, sample_employee, sample_product):
    """Test TransactionResponse schema with model conversion."""
    # Create transaction with items
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.COMPLETED.value,
        subtotal=Decimal("99.99"),
        tax_amount=Decimal("10.00"),
        total_amount=Decimal("109.99"),
        payment_method="CASH"
    )
    db_session.add(transaction)
    db_session.commit()
    
    # Add item
    item = TransactionItem(
        transaction_id=transaction.id,
        product_id=sample_product.id,
        barcode=sample_product.barcode,
        name=sample_product.name,
        quantity=2,
        unit_price=Decimal("49.995"),
        total_price=Decimal("99.99")
    )
    db_session.add(item)
    db_session.commit()
    
    # Refresh to load relationships
    db_session.refresh(transaction)
    
    # Convert to response schema
    transaction_response = TransactionResponse.model_validate(transaction)
    
    assert transaction_response.id == transaction.id
    assert transaction_response.employee_id == sample_employee.id
    assert transaction_response.status == TransactionStatus.COMPLETED
    assert transaction_response.subtotal == Decimal("99.99")
    assert transaction_response.total_amount == Decimal("109.99")
    assert transaction_response.payment_method == "CASH"
    assert len(transaction_response.items) == 1
    assert transaction_response.item_count == 2  # Computed property
    assert transaction_response.is_modifiable is False  # Computed property


def test_transaction_item_response_schema(db_session: Session, sample_employee, sample_product):
    """Test TransactionItemResponse schema with model conversion."""
    # Create transaction and item
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    db_session.add(transaction)
    db_session.commit()
    
    item = TransactionItem(
        transaction_id=transaction.id,
        product_id=sample_product.id,
        barcode=sample_product.barcode,
        name=sample_product.name,
        quantity=3,
        unit_price=Decimal("33.33"),
        total_price=Decimal("99.99")
    )
    db_session.add(item)
    db_session.commit()
    
    # Convert to response schema
    item_response = TransactionItemResponse.model_validate(item)
    
    assert item_response.id == item.id
    assert item_response.transaction_id == transaction.id
    assert item_response.product_id == sample_product.id
    assert item_response.barcode == sample_product.barcode
    assert item_response.name == sample_product.name
    assert item_response.quantity == 3
    assert item_response.unit_price == Decimal("33.33")
    assert item_response.total_price == Decimal("99.99")


def test_transaction_model_repr(sample_employee):
    """Test Transaction model string representation."""
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.COMPLETED.value,
        total_amount=Decimal("109.99")
    )
    
    repr_str = repr(transaction)
    assert "Transaction" in repr_str
    assert "COMPLETED" in repr_str
    assert "109.99" in repr_str


def test_transaction_item_model_repr(sample_product):
    """Test TransactionItem model string representation."""
    transaction_id = uuid.uuid4()
    
    item = TransactionItem(
        transaction_id=transaction_id,
        product_id=sample_product.id,
        barcode=sample_product.barcode,
        name=sample_product.name,
        quantity=2,
        unit_price=Decimal("50.00"),
        total_price=Decimal("100.00")
    )
    
    repr_str = repr(item)
    assert "TransactionItem" in repr_str
    assert str(sample_product.id) in repr_str
    assert "2" in repr_str
    assert "100.00" in repr_str


def test_transaction_status_enum():
    """Test TransactionStatus enum values."""
    assert TransactionStatus.PENDING == "PENDING"
    assert TransactionStatus.COMPLETED == "COMPLETED"
    assert TransactionStatus.VOIDED == "VOIDED"
    
    # Test enum can be used in comparisons
    status = TransactionStatus.PENDING
    assert status == "PENDING"
    assert status != "COMPLETED"


def test_transaction_relationships(db_session: Session, sample_employee, sample_product):
    """Test Transaction and TransactionItem relationships."""
    # Create transaction
    transaction = Transaction(
        employee_id=sample_employee.id,
        status=TransactionStatus.PENDING.value
    )
    db_session.add(transaction)
    db_session.commit()
    
    # Add multiple items
    item1 = TransactionItem(
        transaction_id=transaction.id,
        product_id=sample_product.id,
        barcode="ITEM1",
        name="Item 1",
        quantity=1,
        unit_price=Decimal("10.00"),
        total_price=Decimal("10.00")
    )
    
    item2 = TransactionItem(
        transaction_id=transaction.id,
        product_id=sample_product.id,
        barcode="ITEM2",
        name="Item 2",
        quantity=2,
        unit_price=Decimal("20.00"),
        total_price=Decimal("40.00")
    )
    
    db_session.add_all([item1, item2])
    db_session.commit()
    
    # Refresh to load relationships
    db_session.refresh(transaction)
    
    # Test relationship loading
    assert len(transaction.items) == 2
    assert item1.transaction == transaction
    assert item2.transaction == transaction
    
    # Test cascade delete
    db_session.delete(transaction)
    db_session.commit()
    
    # Items should be deleted due to cascade
    remaining_items = db_session.query(TransactionItem).filter_by(transaction_id=transaction.id).all()
    assert len(remaining_items) == 0