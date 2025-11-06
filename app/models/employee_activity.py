"""
Employee activity model for tracking user actions and audit logging.
"""

from sqlalchemy import Column, String, DateTime, Text, JSON, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from enum import Enum
from app.models.base import BaseModel, TimestampMixin
import uuid


class ActivityType(str, Enum):
    """Types of activities that can be logged."""
    
    # Authentication activities
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    LOGIN_FAILED = "LOGIN_FAILED"
    PASSWORD_CHANGED = "PASSWORD_CHANGED"
    ACCOUNT_LOCKED = "ACCOUNT_LOCKED"
    ACCOUNT_UNLOCKED = "ACCOUNT_UNLOCKED"
    
    # Employee management activities
    EMPLOYEE_CREATED = "EMPLOYEE_CREATED"
    EMPLOYEE_UPDATED = "EMPLOYEE_UPDATED"
    EMPLOYEE_DELETED = "EMPLOYEE_DELETED"
    EMPLOYEE_ACTIVATED = "EMPLOYEE_ACTIVATED"
    EMPLOYEE_DEACTIVATED = "EMPLOYEE_DEACTIVATED"
    ROLE_CHANGED = "ROLE_CHANGED"
    PERMISSIONS_CHANGED = "PERMISSIONS_CHANGED"
    
    # Product management activities
    PRODUCT_CREATED = "PRODUCT_CREATED"
    PRODUCT_UPDATED = "PRODUCT_UPDATED"
    PRODUCT_DELETED = "PRODUCT_DELETED"
    STOCK_UPDATED = "STOCK_UPDATED"
    BARCODE_SCANNED = "BARCODE_SCANNED"
    
    # Transaction activities
    TRANSACTION_STARTED = "TRANSACTION_STARTED"
    TRANSACTION_ITEM_ADDED = "TRANSACTION_ITEM_ADDED"
    TRANSACTION_ITEM_REMOVED = "TRANSACTION_ITEM_REMOVED"
    TRANSACTION_COMPLETED = "TRANSACTION_COMPLETED"
    TRANSACTION_VOIDED = "TRANSACTION_VOIDED"
    
    # System activities
    SYSTEM_ACCESS = "SYSTEM_ACCESS"
    REPORT_GENERATED = "REPORT_GENERATED"
    DATA_EXPORTED = "DATA_EXPORTED"
    CONFIGURATION_CHANGED = "CONFIGURATION_CHANGED"
    
    # Security activities
    UNAUTHORIZED_ACCESS_ATTEMPT = "UNAUTHORIZED_ACCESS_ATTEMPT"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    SUSPICIOUS_ACTIVITY = "SUSPICIOUS_ACTIVITY"


class ActivityLevel(str, Enum):
    """Activity severity levels."""
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class EmployeeActivity(BaseModel, TimestampMixin):
    """
    Employee activity model for tracking user actions and audit logging.
    
    This model provides comprehensive audit logging for all employee actions
    within the system for security, compliance, and performance tracking.
    """
    
    # Activity identification
    employee_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    session_id = Column(UUID(as_uuid=True), index=True)  # Optional session reference
    
    # Activity details
    activity_type = Column(String(50), nullable=False, index=True)
    activity_level = Column(String(20), nullable=False, default=ActivityLevel.INFO.value)
    description = Column(Text, nullable=False)
    
    # Context information
    resource_type = Column(String(50))  # 'employee', 'product', 'transaction', etc.
    resource_id = Column(String(100))   # ID of the affected resource
    
    # Request metadata
    ip_address = Column(String(45))     # IPv6 compatible
    user_agent = Column(Text)
    endpoint = Column(String(255))      # API endpoint accessed
    http_method = Column(String(10))    # GET, POST, PUT, DELETE
    
    # Additional data
    activity_metadata = Column(JSON)    # Additional context data
    
    # Timing
    timestamp = Column(DateTime(timezone=True), nullable=False, default=func.now())
    
    # Database constraints and indexes
    __table_args__ = (
        # Index for employee activity history
        Index('idx_employee_activity_employee', 'employee_id', 'timestamp'),
        # Index for activity type queries
        Index('idx_employee_activity_type', 'activity_type', 'timestamp'),
        # Index for resource tracking
        Index('idx_employee_activity_resource', 'resource_type', 'resource_id'),
        # Index for session activities
        Index('idx_employee_activity_session', 'session_id', 'timestamp'),
        # Index for security monitoring
        Index('idx_employee_activity_security', 'activity_level', 'timestamp'),
        # Composite index for audit queries
        Index('idx_employee_activity_audit', 'employee_id', 'activity_type', 'timestamp'),
    )
    
    def __repr__(self) -> str:
        """String representation of the EmployeeActivity."""
        return f"<EmployeeActivity(employee_id='{self.employee_id}', type='{self.activity_type}', timestamp='{self.timestamp}')>"
    
    @classmethod
    def create_activity(
        cls,
        employee_id: uuid.UUID,
        activity_type: ActivityType,
        description: str,
        session_id: uuid.UUID = None,
        resource_type: str = None,
        resource_id: str = None,
        ip_address: str = None,
        user_agent: str = None,
        endpoint: str = None,
        http_method: str = None,
        activity_metadata: dict = None,
        level: ActivityLevel = ActivityLevel.INFO
    ) -> 'EmployeeActivity':
        """
        Create a new activity log entry.
        
        Args:
            employee_id: ID of the employee performing the activity
            activity_type: Type of activity being logged
            description: Human-readable description of the activity
            session_id: Optional session ID
            resource_type: Type of resource affected
            resource_id: ID of the resource affected
            ip_address: IP address of the request
            user_agent: User agent string
            endpoint: API endpoint accessed
            http_method: HTTP method used
            activity_metadata: Additional context data
            level: Activity severity level
            
        Returns:
            EmployeeActivity: New activity instance
        """
        return cls(
            employee_id=employee_id,
            session_id=session_id,
            activity_type=activity_type.value,
            activity_level=level.value,
            description=description,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent,
            endpoint=endpoint,
            http_method=http_method,
            activity_metadata=activity_metadata or {}
        )
    
    def to_dict(self) -> dict:
        """
        Convert activity to dictionary.
        
        Returns:
            dict: Activity information
        """
        return {
            "id": str(self.id),
            "employee_id": str(self.employee_id),
            "session_id": str(self.session_id) if self.session_id else None,
            "activity_type": self.activity_type,
            "activity_level": self.activity_level,
            "description": self.description,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "endpoint": self.endpoint,
            "http_method": self.http_method,
            "activity_metadata": self.activity_metadata,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }