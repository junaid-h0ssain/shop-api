"""
Pydantic schemas for EmployeeActivity model validation and serialization.
"""

from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from typing import Optional, Dict, Any
import uuid
from app.models.employee_activity import ActivityType, ActivityLevel


class EmployeeActivityBase(BaseModel):
    """Base EmployeeActivity schema with common fields."""
    
    employee_id: uuid.UUID = Field(
        ...,
        description="Employee ID who performed the activity"
    )
    activity_type: ActivityType = Field(
        ...,
        description="Type of activity performed"
    )
    description: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Human-readable description of the activity"
    )
    activity_level: ActivityLevel = Field(
        default=ActivityLevel.INFO,
        description="Severity level of the activity"
    )
    resource_type: Optional[str] = Field(
        None,
        max_length=50,
        description="Type of resource affected by the activity"
    )
    resource_id: Optional[str] = Field(
        None,
        max_length=100,
        description="ID of the resource affected by the activity"
    )


class EmployeeActivityCreate(EmployeeActivityBase):
    """Schema for creating a new employee activity log."""
    
    session_id: Optional[uuid.UUID] = Field(
        None,
        description="Session ID associated with the activity"
    )
    ip_address: Optional[str] = Field(
        None,
        max_length=45,
        description="IP address from which the activity was performed"
    )
    user_agent: Optional[str] = Field(
        None,
        description="User agent string from the client"
    )
    endpoint: Optional[str] = Field(
        None,
        max_length=255,
        description="API endpoint accessed"
    )
    http_method: Optional[str] = Field(
        None,
        max_length=10,
        description="HTTP method used (GET, POST, PUT, DELETE)"
    )
    metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Additional context data for the activity"
    )


class EmployeeActivityResponse(EmployeeActivityBase):
    """Schema for employee activity responses."""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(
        ...,
        description="Unique activity identifier"
    )
    session_id: Optional[uuid.UUID] = Field(
        None,
        description="Session ID associated with the activity"
    )
    ip_address: Optional[str] = Field(
        None,
        description="IP address from which the activity was performed"
    )
    user_agent: Optional[str] = Field(
        None,
        description="User agent string from the client"
    )
    endpoint: Optional[str] = Field(
        None,
        description="API endpoint accessed"
    )
    http_method: Optional[str] = Field(
        None,
        description="HTTP method used"
    )
    metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Additional context data for the activity"
    )
    timestamp: datetime = Field(
        ...,
        description="Activity timestamp"
    )
    created_at: datetime = Field(
        ...,
        description="Activity creation timestamp"
    )
    updated_at: Optional[datetime] = Field(
        None,
        description="Activity last update timestamp"
    )


class EmployeeActivityListResponse(BaseModel):
    """Schema for paginated employee activity list responses."""
    
    activities: list[EmployeeActivityResponse] = Field(
        ...,
        description="List of employee activities"
    )
    total: int = Field(
        ...,
        description="Total number of activities"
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


class ActivitySummary(BaseModel):
    """Schema for activity summary statistics."""
    
    employee_id: uuid.UUID = Field(
        ...,
        description="Employee ID"
    )
    date: str = Field(
        ...,
        description="Date in YYYY-MM-DD format"
    )
    total_activities: int = Field(
        ...,
        description="Total number of activities"
    )
    activities_by_type: Dict[str, int] = Field(
        ...,
        description="Count of activities by type"
    )
    activities_by_level: Dict[str, int] = Field(
        ...,
        description="Count of activities by severity level"
    )
    first_activity: Optional[datetime] = Field(
        None,
        description="Timestamp of first activity"
    )
    last_activity: Optional[datetime] = Field(
        None,
        description="Timestamp of last activity"
    )


class ActivityFilter(BaseModel):
    """Schema for filtering employee activities."""
    
    employee_id: Optional[uuid.UUID] = Field(
        None,
        description="Filter by employee ID"
    )
    activity_type: Optional[ActivityType] = Field(
        None,
        description="Filter by activity type"
    )
    activity_level: Optional[ActivityLevel] = Field(
        None,
        description="Filter by activity level"
    )
    resource_type: Optional[str] = Field(
        None,
        description="Filter by resource type"
    )
    resource_id: Optional[str] = Field(
        None,
        description="Filter by resource ID"
    )
    start_date: Optional[datetime] = Field(
        None,
        description="Filter activities after this date"
    )
    end_date: Optional[datetime] = Field(
        None,
        description="Filter activities before this date"
    )
    ip_address: Optional[str] = Field(
        None,
        description="Filter by IP address"
    )


class SecurityAlert(BaseModel):
    """Schema for security-related activity alerts."""
    
    alert_id: str = Field(
        ...,
        description="Unique alert identifier"
    )
    employee_id: uuid.UUID = Field(
        ...,
        description="Employee ID associated with the alert"
    )
    alert_type: str = Field(
        ...,
        description="Type of security alert"
    )
    severity: ActivityLevel = Field(
        ...,
        description="Alert severity level"
    )
    description: str = Field(
        ...,
        description="Alert description"
    )
    activity_count: int = Field(
        ...,
        description="Number of related activities"
    )
    first_occurrence: datetime = Field(
        ...,
        description="First occurrence timestamp"
    )
    last_occurrence: datetime = Field(
        ...,
        description="Last occurrence timestamp"
    )
    is_resolved: bool = Field(
        default=False,
        description="Whether the alert has been resolved"
    )