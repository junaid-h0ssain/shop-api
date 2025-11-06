"""
Tests for database configuration and base models.
"""

import pytest
from sqlalchemy import Column, String, Integer
from sqlalchemy.orm import Session
from app.core.database import Base, get_db_session, engine, create_tables, drop_tables
from app.core.database_utils import check_database_connection, get_table_names, table_exists
from app.models.base import BaseModel, TimestampMixin, SoftDeleteMixin, AuditMixin
import uuid


class TestModel(BaseModel, TimestampMixin):
    """Test model for database testing."""
    __tablename__ = "test_models"
    
    name = Column(String(100), nullable=False)
    value = Column(Integer, default=0)


class TestSoftDeleteModel(BaseModel, SoftDeleteMixin):
    """Test model with soft delete functionality."""
    __tablename__ = "test_soft_delete_models"
    
    name = Column(String(100), nullable=False)


class TestAuditModel(BaseModel, AuditMixin):
    """Test model with audit functionality."""
    __tablename__ = "test_audit_models"
    
    name = Column(String(100), nullable=False)


@pytest.fixture(scope="function")
def db_session():
    """Create a test database session."""
    # Create tables for testing
    Base.metadata.create_all(bind=engine)
    
    with get_db_session() as session:
        yield session
    
    # Clean up test tables
    Base.metadata.drop_all(bind=engine)


def test_database_connection():
    """Test database connection."""
    assert check_database_connection() is True


def test_base_model_creation(db_session: Session):
    """Test creating a model with BaseModel."""
    # Create test instance
    test_obj = TestModel(name="Test Object", value=42)
    db_session.add(test_obj)
    db_session.commit()
    
    # Verify it was created
    assert test_obj.id is not None
    assert test_obj.created_at is not None
    assert test_obj.name == "Test Object"
    assert test_obj.value == 42


def test_base_model_to_dict(db_session: Session):
    """Test BaseModel to_dict method."""
    test_obj = TestModel(name="Test Object", value=42)
    db_session.add(test_obj)
    db_session.commit()
    
    # Convert to dict
    obj_dict = test_obj.to_dict()
    
    assert "id" in obj_dict
    assert "name" in obj_dict
    assert "value" in obj_dict
    assert "created_at" in obj_dict
    assert obj_dict["name"] == "Test Object"
    assert obj_dict["value"] == 42


def test_base_model_update_from_dict(db_session: Session):
    """Test BaseModel update_from_dict method."""
    test_obj = TestModel(name="Original", value=1)
    db_session.add(test_obj)
    db_session.commit()
    
    original_id = test_obj.id
    
    # Update from dict
    update_data = {"name": "Updated", "value": 99}
    test_obj.update_from_dict(update_data)
    db_session.commit()
    
    # Verify update
    assert test_obj.id == original_id  # ID should not change
    assert test_obj.name == "Updated"
    assert test_obj.value == 99


def test_soft_delete_mixin(db_session: Session):
    """Test SoftDeleteMixin functionality."""
    test_obj = TestSoftDeleteModel(name="Test Object")
    db_session.add(test_obj)
    db_session.commit()
    
    # Initially not deleted
    assert test_obj.is_deleted is False
    assert test_obj.deleted_at is None
    
    # Soft delete
    test_obj.soft_delete()
    db_session.commit()
    
    assert test_obj.is_deleted is True
    assert test_obj.deleted_at is not None
    
    # Restore
    test_obj.restore()
    db_session.commit()
    
    assert test_obj.is_deleted is False
    assert test_obj.deleted_at is None


def test_audit_mixin(db_session: Session):
    """Test AuditMixin functionality."""
    user_id = uuid.uuid4()
    test_obj = TestAuditModel(name="Test Object")
    
    # Set audit fields for creation
    test_obj.set_audit_fields(user_id, is_update=False)
    db_session.add(test_obj)
    db_session.commit()
    
    assert test_obj.created_by == user_id
    assert test_obj.updated_by == user_id
    
    # Update audit fields
    new_user_id = uuid.uuid4()
    test_obj.set_audit_fields(new_user_id, is_update=True)
    db_session.commit()
    
    assert test_obj.created_by == user_id  # Should not change
    assert test_obj.updated_by == new_user_id  # Should change


def test_table_name_generation():
    """Test automatic table name generation."""
    assert TestModel.__tablename__ == "test_models"
    assert TestSoftDeleteModel.__tablename__ == "test_soft_delete_models"
    assert TestAuditModel.__tablename__ == "test_audit_models"


def test_database_utilities():
    """Test database utility functions."""
    # Test connection check
    assert check_database_connection() is True
    
    # Create test tables
    Base.metadata.create_all(bind=engine)
    
    # Test table operations
    table_names = get_table_names()
    assert isinstance(table_names, list)
    
    # Test table existence check
    assert table_exists("test_models") is True
    assert table_exists("nonexistent_table") is False
    
    # Clean up
    Base.metadata.drop_all(bind=engine)


def test_model_repr():
    """Test model string representation."""
    test_obj = TestModel(name="Test Object", value=42)
    repr_str = repr(test_obj)
    
    assert "TestModel" in repr_str
    assert str(test_obj.id) in repr_str