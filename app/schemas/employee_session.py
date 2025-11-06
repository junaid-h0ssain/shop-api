"""
Pydantic schemas for EmployeeSession model validation and serialization.
"""

from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from typing import Optional
import uuid


class EmployeeSessionBase(BaseModel):
    """Base EmployeeSession schema with common fields."""
    
    employee_id: uuid.UUID = Field(
        ...,
        description="Employee ID associated with the session"
    )
    ip_address: Optional[str] = Field(
        None,
        max_length=45,
        description="IP address of the session"
    )
    user_agent: Optional[str] = Field(
        None,
        description="User agent string from the client"
    )
    device_info: Optional[str] = Field(
        None,
        description="Additional device information"
    )


class EmployeeSessionCreate(EmployeeSessionBase):
    """Schema for creating a new employee session."""
    
    session_token: str = Field(
        ...,
        max_length=255,
        description="Unique session token"
    )


class EmployeeSessionUpdate(BaseModel):
    """Schema for updating an employee session."""
    
    last_activity: Optional[datetime] = Field(
        None,
        description="Last activity timestamp"
    )
    logout_time: Optional[datetime] = Field(
        None,
        description="Session logout timestamp"
    )
    logout_reason: Optional[str] = Field(
        None,
        max_length=50,
        description="Reason for session logout"
    )
    is_active: Optional[bool] = Field(
        None,
        description="Whether the session is active"
    )


class EmployeeSessionResponse(EmployeeSessionBase):
    """Schema for employee session responses."""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(
        ...,
        description="Unique session identifier"
    )
    session_token: str = Field(
        ...,
        description="Session token"
    )
    login_time: datetime = Field(
        ...,
        description="Session login timestamp"
    )
    logout_time: Optional[datetime] = Field(
        None,
        description="Session logout timestamp"
    )
    last_activity: datetime = Field(
        ...,
        description="Last activity timestamp"
    )
    is_active: bool = Field(
        ...,
        description="Whether the session is active"
    )
    session_duration_seconds: Optional[int] = Field(
        None,
        description="Session duration in seconds"
    )
    logout_reason: Optional[str] = Field(
        None,
        description="Reason for session logout"
    )
    created_at: datetime = Field(
        ...,
        description="Session creation timestamp"
    )
    updated_at: Optional[datetime] = Field(
        None,
        description="Session last update timestamp"
    )
    
    # Computed properties
    @property
    def duration_minutes(self) -> int:
        """Get session duration in minutes."""
        if self.session_duration_seconds:
            return self.session_duration_seconds // 60
        return 0
    
    @property
    def is_expired(self) -> bool:
        """Check if session is expired."""
        if not self.is_active or self.logout_time:
            return True
        
        from datetime import datetime, timezone, timedelta
        expiry_time = self.last_activity + timedelta(hours=8)
        return datetime.now(timezone.utc) > expiry_time


class EmployeeSessionListResponse(BaseModel):
    """Schema for paginated employee session list responses."""
    
    sessions: list[EmployeeSessionResponse] = Field(
        ...,
        description="List of employee sessions"
    )
    total: int = Field(
        ...,
        description="Total number of sessions"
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


class EmployeeSessionSummary(BaseModel):
    """Schema for employee session summary statistics."""
    
    employee_id: uuid.UUID = Field(
        ...,
        description="Employee ID"
    )
    total_sessions: int = Field(
        ...,
        description="Total number of sessions"
    )
    active_sessions: int = Field(
        ...,
        description="Number of active sessions"
    )
    total_work_hours: float = Field(
        ...,
        description="Total work hours across all sessions"
    )
    average_session_duration: float = Field(
        ...,
        description="Average session duration in minutes"
    )
    last_login: Optional[datetime] = Field(
        None,
        description="Last login timestamp"
    )
    last_logout: Optional[datetime] = Field(
        None,
        description="Last logout timestamp"
    )


class WorkSessionStats(BaseModel):
    """Schema for work session statistics."""
    
    date: str = Field(
        ...,
        description="Date in YYYY-MM-DD format"
    )
    total_sessions: int = Field(
        ...,
        description="Total sessions for the date"
    )
    total_work_minutes: int = Field(
        ...,
        description="Total work minutes for the date"
    )
    average_session_minutes: float = Field(
        ...,
        description="Average session duration in minutes"
    )
    employees_active: int = Field(
        ...,
        description="Number of employees who were active"
    )