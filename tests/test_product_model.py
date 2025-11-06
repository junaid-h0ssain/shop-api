"""
Tests for Product model and schemas.
"""

import pytest
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError
from app.core.database import Base, get_db_session, engine
from app.models.product import Product
from app.schemas.product import (
    ProductCreate, 
    ProductUpdate, 
    ProductResponse,
    ProductStockUpdate,
    ProductBarcodeSearch
)


@pytest.fixture(scope="function")
def db_session():
    """Create a test database session."""
    # Create tables for testing
    Base.metadata.create_all(bind=engine)
    
    with get_db_session() as session:
        yield session
    
    # Clean up test tables
    Base.metadata.drop_all(bind=engine)


def test_product_model_creation(db_session: Session):
    """Test creating a Product model instance."""
    product = Product(
        barcode="TEST123",
        name="Test Product",
        description="A test product",
        category="Electronics",
        price=Decimal("99.99"),
        cost=Decimal("50.00"),
        stock_quantity=100,
        min_stock_level=10
    )
    
    db_session.add(product)
    db_session.commit()
    
    # Verify creation
    assert product.id is not None
    assert product.created_at is not None
    assert product.barcode == "TEST123"
    assert product.name == "Test Product"
    assert product.price == Decimal("99.99")
    assert product.cost == Decimal("50.00")
    assert product.stock_quantity == 100
    assert product.is_active is True


def test_product_barcode_uniqueness(db_session: Session):
    """Test that barcode uniqueness is enforced."""
    # Create first product
    product1 = Product(
        barcode="UNIQUE123",
        name="Product 1",
        category="Electronics",
        price=Decimal("99.99"),
        cost=Decimal("50.00"),
        stock_quantity=100,
        min_stock_level=10
    )
    db_session.add(product1)
    db_session.commit()
    
    # Try to create second product with same barcode
    product2 = Product(
        barcode="UNIQUE123",  # Same barcode
        name="Product 2",
        category="Electronics",
        price=Decimal("199.99"),
        cost=Decimal("100.00"),
        stock_quantity=50,
        min_stock_level=5
    )
    db_session.add(product2)
    
    # Should raise IntegrityError due to unique constraint
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_product_methods(db_session: Session):
    """Test Product model methods."""
    product = Product(
        barcode="METHOD123",
        name="Method Test Product",
        category="Electronics",
        price=Decimal("100.00"),
        cost=Decimal("60.00"),
        stock_quantity=5,
        min_stock_level=10
    )
    
    # Test is_low_stock method
    assert product.is_low_stock() is True  # 5 <= 10
    
    # Test is_available method
    assert product.is_available(3) is True   # 5 >= 3
    assert product.is_available(10) is False # 5 < 10
    
    # Test calculate_profit_margin method
    expected_margin = ((Decimal("100.00") - Decimal("60.00")) / Decimal("60.00")) * 100
    assert product.calculate_profit_margin() == expected_margin
    
    # Test update_stock method
    new_stock = product.update_stock(15)  # Add 15 to stock
    assert new_stock == 20
    assert product.stock_quantity == 20
    assert product.is_low_stock() is False  # 20 > 10


def test_product_create_schema():
    """Test ProductCreate schema validation."""
    # Valid product data
    valid_data = {
        "barcode": "SCHEMA123",
        "name": "Schema Test Product",
        "description": "Test description",
        "category": "Electronics",
        "price": Decimal("99.99"),
        "cost": Decimal("50.00"),
        "stock_quantity": 100,
        "min_stock_level": 10
    }
    
    product_create = ProductCreate(**valid_data)
    assert product_create.barcode == "SCHEMA123"
    assert product_create.name == "Schema Test Product"
    assert product_create.price == Decimal("99.99")
    assert product_create.is_active is True  # Default value


def test_product_create_schema_validation():
    """Test ProductCreate schema validation errors."""
    # Test empty barcode
    with pytest.raises(ValidationError) as exc_info:
        ProductCreate(
            barcode="",
            name="Test Product",
            category="Electronics",
            price=Decimal("99.99"),
            cost=Decimal("50.00"),
            stock_quantity=100,
            min_stock_level=10
        )
    assert "barcode" in str(exc_info.value)
    
    # Test negative price
    with pytest.raises(ValidationError) as exc_info:
        ProductCreate(
            barcode="TEST123",
            name="Test Product",
            category="Electronics",
            price=Decimal("-10.00"),
            cost=Decimal("50.00"),
            stock_quantity=100,
            min_stock_level=10
        )
    assert "price" in str(exc_info.value)
    
    # Test negative stock
    with pytest.raises(ValidationError) as exc_info:
        ProductCreate(
            barcode="TEST123",
            name="Test Product",
            category="Electronics",
            price=Decimal("99.99"),
            cost=Decimal("50.00"),
            stock_quantity=-5,
            min_stock_level=10
        )
    assert "stock_quantity" in str(exc_info.value)


def test_product_update_schema():
    """Test ProductUpdate schema with partial updates."""
    # Test partial update
    update_data = {
        "name": "Updated Product Name",
        "price": Decimal("149.99")
    }
    
    product_update = ProductUpdate(**update_data)
    assert product_update.name == "Updated Product Name"
    assert product_update.price == Decimal("149.99")
    assert product_update.barcode is None  # Not provided
    assert product_update.stock_quantity is None  # Not provided


def test_product_stock_update_schema():
    """Test ProductStockUpdate schema."""
    # Test positive stock change
    stock_update = ProductStockUpdate(
        quantity_change=50,
        reason="Restocking"
    )
    assert stock_update.quantity_change == 50
    assert stock_update.reason == "Restocking"
    
    # Test negative stock change
    stock_update = ProductStockUpdate(
        quantity_change=-10,
        reason="Sale"
    )
    assert stock_update.quantity_change == -10
    
    # Test validation error for excessive change
    with pytest.raises(ValidationError):
        ProductStockUpdate(quantity_change=1000000)


def test_product_response_schema(db_session: Session):
    """Test ProductResponse schema with model conversion."""
    # Create and save product
    product = Product(
        barcode="RESPONSE123",
        name="Response Test Product",
        category="Electronics",
        price=Decimal("99.99"),
        cost=Decimal("50.00"),
        stock_quantity=5,
        min_stock_level=10
    )
    db_session.add(product)
    db_session.commit()
    
    # Convert to response schema
    product_response = ProductResponse.model_validate(product)
    
    assert product_response.id == product.id
    assert product_response.barcode == "RESPONSE123"
    assert product_response.name == "Response Test Product"
    assert product_response.price == Decimal("99.99")
    assert product_response.is_low_stock is True  # Computed property
    assert product_response.profit_margin > 0  # Computed property


def test_product_barcode_search_schema():
    """Test ProductBarcodeSearch schema."""
    # Test found product
    search_result = ProductBarcodeSearch(
        barcode="SEARCH123",
        found=True,
        product=None  # Would contain ProductResponse in real scenario
    )
    assert search_result.barcode == "SEARCH123"
    assert search_result.found is True
    
    # Test not found
    search_result = ProductBarcodeSearch(
        barcode="NOTFOUND123",
        found=False,
        product=None
    )
    assert search_result.found is False


def test_product_model_repr():
    """Test Product model string representation."""
    product = Product(
        barcode="REPR123",
        name="Repr Test Product",
        category="Electronics",
        price=Decimal("99.99"),
        cost=Decimal("50.00"),
        stock_quantity=100,
        min_stock_level=10
    )
    
    repr_str = repr(product)
    assert "Product" in repr_str
    assert "REPR123" in repr_str
    assert "Repr Test Product" in repr_str
    assert "100" in repr_str