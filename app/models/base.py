"""
Base model classes and mixins for the Shop API.
"""

from sqlalchemy import Column, DateTime, UUID, Boolean
from sqlalchemy.sql import func
from sqlalchemy.ext.declarative import declared_attr
from app.core.database import Base
import uuid
from datetime import datetime
from typing import Any, Dict


class TimestampMixin:
    """
    Mixin to add timestamp fields to models.
    """
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SoftDeleteMixin:
    """
    Mixin to add soft delete functionality to models.
    """
    is_deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True))
    
    def soft_delete(self) -> None:
        """
        Mark the record as deleted without actually removing it.
        """
        self.is_deleted = True
        self.deleted_at = func.now()
    
    def restore(self) -> None:
        """
        Restore a soft-deleted record.
        """
        self.is_deleted = False
        self.deleted_at = None


class BaseModel(Base):
    """
    Abstract base model with common functionality.
    All models should inherit from this class.
    """
    __abstract__ = True
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    
    @declared_attr
    def __tablename__(cls):
        """
        Generate table name from class name.
        Convert CamelCase to snake_case and pluralize.
        """
        import re
        # Convert CamelCase to snake_case
        name = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', cls.__name__)
        name = re.sub('([a-z0-9])([A-Z])', r'\1_\2', name).lower()
        
        # Simple pluralization rules
        if name.endswith('y'):
            return name[:-1] + 'ies'
        elif name.endswith(('s', 'sh', 'ch', 'x', 'z')):
            return name + 'es'
        else:
            return name + 's'
    
    def to_dict(self, exclude: set = None) -> Dict[str, Any]:
        """
        Convert model instance to dictionary.
        
        Args:
            exclude: Set of field names to exclude from the dictionary
        
        Returns:
            Dictionary representation of the model
        """
        exclude = exclude or set()
        result = {}
        
        for column in self.__table__.columns:
            if column.name not in exclude:
                value = getattr(self, column.name)
                # Handle datetime serialization
                if isinstance(value, datetime):
                    result[column.name] = value.isoformat()
                # Handle UUID serialization
                elif isinstance(value, uuid.UUID):
                    result[column.name] = str(value)
                else:
                    result[column.name] = value
        
        return result
    
    def update_from_dict(self, data: Dict[str, Any], exclude: set = None) -> None:
        """
        Update model instance from dictionary.
        
        Args:
            data: Dictionary with field names and values
            exclude: Set of field names to exclude from update
        """
        exclude = exclude or {'id', 'created_at'}
        
        for key, value in data.items():
            if key not in exclude and hasattr(self, key):
                setattr(self, key, value)
    
    def __repr__(self) -> str:
        """
        String representation of the model.
        """
        return f"<{self.__class__.__name__}(id={self.id})>"
    
    def __str__(self) -> str:
        """
        Human-readable string representation.
        """
        return self.__repr__()


class AuditMixin:
    """
    Mixin to add audit trail fields to models.
    """
    created_by = Column(UUID(as_uuid=True))
    updated_by = Column(UUID(as_uuid=True))
    
    def set_audit_fields(self, user_id: uuid.UUID, is_update: bool = False) -> None:
        """
        Set audit fields for create/update operations.
        
        Args:
            user_id: ID of the user performing the operation
            is_update: Whether this is an update operation
        """
        if not is_update:
            self.created_by = user_id
        self.updated_by = user_id