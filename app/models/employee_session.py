"""
Employee session model for tracking login sessions and work periods.
"""

from sqlalchemy import Column, String, DateTime, Boolean, Integer, Text, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from datetime import datetime, timezone
from app.models.base import BaseModel, TimestampMixin
import uuid


class EmployeeSession(BaseModel, TimestampMixin):
    """
    Employee session model for tracking login sessions and work periods.
    
    This model tracks when employees log in, log out, and their session duration
    for audit and work time tracking purposes.
    """
    
    # Session identification
    employee_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    session_token = Column(String(255), nullable=False, unique=True, index=True)
    
    # Session timing
    login_time = Column(DateTime(timezone=True), nullable=False, default=func.now())
    logout_time = Column(DateTime(timezone=True))
    last_activity = Column(DateTime(timezone=True), nullable=False, default=func.now())
    
    # Session metadata
    ip_address = Column(String(45))  # IPv6 compatible
    user_agent = Column(Text)
    device_info = Column(Text)
    
    # Session status
    is_active = Column(Boolean, default=True, nullable=False)
    session_duration_seconds = Column(Integer)  # Calculated on logout
    
    # Logout reason
    logout_reason = Column(String(50))  # 'manual', 'timeout', 'forced', 'expired'
    
    # Database constraints and indexes
    __table_args__ = (
        # Index for active sessions by employee
        Index('idx_employee_session_active', 'employee_id', 'is_active'),
        # Index for session lookup
        Index('idx_employee_session_token', 'session_token', unique=True),
        # Index for time-based queries
        Index('idx_employee_session_login_time', 'login_time'),
        # Composite index for employee session history
        Index('idx_employee_session_history', 'employee_id', 'login_time'),
    )
    
    def __repr__(self) -> str:
        """String representation of the EmployeeSession."""
        return f"<EmployeeSession(employee_id='{self.employee_id}', login_time='{self.login_time}', active={self.is_active})>"
    
    @property
    def duration_minutes(self) -> int:
        """
        Get session duration in minutes.
        
        Returns:
            int: Session duration in minutes, or 0 if session is still active
        """
        if self.session_duration_seconds:
            return self.session_duration_seconds // 60
        return 0
    
    @property
    def is_expired(self) -> bool:
        """
        Check if session is expired (inactive for more than 8 hours).
        
        Returns:
            bool: True if session is expired, False otherwise
        """
        if not self.is_active or self.logout_time:
            return True
        
        from datetime import timedelta
        expiry_time = self.last_activity + timedelta(hours=8)
        return datetime.now(timezone.utc) > expiry_time
    
    def update_activity(self) -> None:
        """Update the last activity timestamp."""
        self.last_activity = datetime.now(timezone.utc)
    
    def end_session(self, reason: str = 'manual') -> None:
        """
        End the session and calculate duration.
        
        Args:
            reason: Reason for ending the session
        """
        if not self.is_active:
            return
        
        now = datetime.now(timezone.utc)
        self.logout_time = now
        self.is_active = False
        self.logout_reason = reason
        
        # Calculate session duration
        if self.login_time:
            duration = now - self.login_time
            self.session_duration_seconds = int(duration.total_seconds())
    
    def get_session_info(self) -> dict:
        """
        Get session information as a dictionary.
        
        Returns:
            dict: Session information
        """
        return {
            "id": str(self.id),
            "employee_id": str(self.employee_id),
            "login_time": self.login_time.isoformat() if self.login_time else None,
            "logout_time": self.logout_time.isoformat() if self.logout_time else None,
            "last_activity": self.last_activity.isoformat() if self.last_activity else None,
            "duration_minutes": self.duration_minutes,
            "is_active": self.is_active,
            "is_expired": self.is_expired,
            "ip_address": self.ip_address,
            "logout_reason": self.logout_reason
        }