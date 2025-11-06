"""
Employee activity service for tracking user actions and audit logging.
"""

from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from fastapi import HTTPException, status

from app.models.employee_activity import EmployeeActivity, ActivityType, ActivityLevel
from app.schemas.employee_activity import (
    EmployeeActivityCreate,
    EmployeeActivityResponse,
    ActivitySummary,
    ActivityFilter,
    SecurityAlert
)


class EmployeeActivityService:
    """Service class for employee activity tracking and audit logging."""
    
    def __init__(self, db: Session):
        """
        Initialize the employee activity service.
        
        Args:
            db: Database session
        """
        self.db = db
    
    def log_activity(
        self,
        employee_id: UUID,
        activity_type: ActivityType,
        description: str,
        session_id: Optional[UUID] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        endpoint: Optional[str] = None,
        http_method: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        level: ActivityLevel = ActivityLevel.INFO
    ) -> EmployeeActivityResponse:
        """
        Log a new employee activity.
        
        Args:
            employee_id: Employee UUID
            activity_type: Type of activity
            description: Activity description
            session_id: Optional session ID
            resource_type: Type of resource affected
            resource_id: ID of resource affected
            ip_address: Client IP address
            user_agent: Client user agent
            endpoint: API endpoint accessed
            http_method: HTTP method used
            metadata: Additional context data
            level: Activity severity level
            
        Returns:
            EmployeeActivityResponse: Created activity log entry
        """
        activity = EmployeeActivity.create_activity(
            employee_id=employee_id,
            activity_type=activity_type,
            description=description,
            session_id=session_id,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent,
            endpoint=endpoint,
            http_method=http_method,
            metadata=metadata,
            level=level
        )
        
        self.db.add(activity)
        self.db.commit()
        self.db.refresh(activity)
        
        return EmployeeActivityResponse.model_validate(activity)
    
    def get_employee_activities(
        self,
        employee_id: UUID,
        skip: int = 0,
        limit: int = 100,
        activity_type: Optional[ActivityType] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[EmployeeActivityResponse]:
        """
        Get activities for an employee with optional filtering.
        
        Args:
            employee_id: Employee UUID
            skip: Number of records to skip
            limit: Maximum number of records to return
            activity_type: Optional activity type filter
            start_date: Optional start date filter
            end_date: Optional end date filter
            
        Returns:
            List[EmployeeActivityResponse]: List of activities
        """
        query = self.db.query(EmployeeActivity).filter(
            EmployeeActivity.employee_id == employee_id
        )
        
        if activity_type:
            query = query.filter(EmployeeActivity.activity_type == activity_type.value)
        
        if start_date:
            query = query.filter(EmployeeActivity.timestamp >= start_date)
        
        if end_date:
            query = query.filter(EmployeeActivity.timestamp <= end_date)
        
        activities = query.order_by(desc(EmployeeActivity.timestamp)).offset(skip).limit(limit).all()
        
        return [EmployeeActivityResponse.model_validate(activity) for activity in activities]
    
    def get_activities_by_filter(
        self,
        activity_filter: ActivityFilter,
        skip: int = 0,
        limit: int = 100
    ) -> List[EmployeeActivityResponse]:
        """
        Get activities using a filter object.
        
        Args:
            activity_filter: Filter criteria
            skip: Number of records to skip
            limit: Maximum number of records to return
            
        Returns:
            List[EmployeeActivityResponse]: List of activities
        """
        query = self.db.query(EmployeeActivity)
        
        # Apply filters
        if activity_filter.employee_id:
            query = query.filter(EmployeeActivity.employee_id == activity_filter.employee_id)
        
        if activity_filter.activity_type:
            query = query.filter(EmployeeActivity.activity_type == activity_filter.activity_type.value)
        
        if activity_filter.activity_level:
            query = query.filter(EmployeeActivity.activity_level == activity_filter.activity_level.value)
        
        if activity_filter.resource_type:
            query = query.filter(EmployeeActivity.resource_type == activity_filter.resource_type)
        
        if activity_filter.resource_id:
            query = query.filter(EmployeeActivity.resource_id == activity_filter.resource_id)
        
        if activity_filter.start_date:
            query = query.filter(EmployeeActivity.timestamp >= activity_filter.start_date)
        
        if activity_filter.end_date:
            query = query.filter(EmployeeActivity.timestamp <= activity_filter.end_date)
        
        if activity_filter.ip_address:
            query = query.filter(EmployeeActivity.ip_address == activity_filter.ip_address)
        
        activities = query.order_by(desc(EmployeeActivity.timestamp)).offset(skip).limit(limit).all()
        
        return [EmployeeActivityResponse.model_validate(activity) for activity in activities]
    
    def get_activity_summary(
        self,
        employee_id: UUID,
        date: datetime
    ) -> ActivitySummary:
        """
        Get activity summary for an employee on a specific date.
        
        Args:
            employee_id: Employee UUID
            date: Date to get summary for
            
        Returns:
            ActivitySummary: Activity summary statistics
        """
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)
        
        activities = self.db.query(EmployeeActivity).filter(
            and_(
                EmployeeActivity.employee_id == employee_id,
                EmployeeActivity.timestamp >= start_of_day,
                EmployeeActivity.timestamp < end_of_day
            )
        ).all()
        
        # Count by type
        activities_by_type = {}
        for activity in activities:
            activity_type = activity.activity_type
            activities_by_type[activity_type] = activities_by_type.get(activity_type, 0) + 1
        
        # Count by level
        activities_by_level = {}
        for activity in activities:
            level = activity.activity_level
            activities_by_level[level] = activities_by_level.get(level, 0) + 1
        
        # Get first and last activity
        first_activity = min(activities, key=lambda x: x.timestamp) if activities else None
        last_activity = max(activities, key=lambda x: x.timestamp) if activities else None
        
        return ActivitySummary(
            employee_id=employee_id,
            date=date.date().isoformat(),
            total_activities=len(activities),
            activities_by_type=activities_by_type,
            activities_by_level=activities_by_level,
            first_activity=first_activity.timestamp if first_activity else None,
            last_activity=last_activity.timestamp if last_activity else None
        )
    
    def get_security_alerts(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        employee_id: Optional[UUID] = None
    ) -> List[SecurityAlert]:
        """
        Get security alerts based on suspicious activity patterns.
        
        Args:
            start_date: Optional start date filter
            end_date: Optional end date filter
            employee_id: Optional employee filter
            
        Returns:
            List[SecurityAlert]: List of security alerts
        """
        if not start_date:
            start_date = datetime.now(timezone.utc) - timedelta(days=7)
        
        if not end_date:
            end_date = datetime.now(timezone.utc)
        
        query = self.db.query(EmployeeActivity).filter(
            and_(
                EmployeeActivity.timestamp >= start_date,
                EmployeeActivity.timestamp <= end_date,
                EmployeeActivity.activity_level.in_([
                    ActivityLevel.WARNING.value,
                    ActivityLevel.ERROR.value,
                    ActivityLevel.CRITICAL.value
                ])
            )
        )
        
        if employee_id:
            query = query.filter(EmployeeActivity.employee_id == employee_id)
        
        suspicious_activities = query.all()
        
        # Group by employee and activity type to identify patterns
        alerts = []
        employee_patterns = {}
        
        for activity in suspicious_activities:
            emp_id = activity.employee_id
            act_type = activity.activity_type
            
            key = f"{emp_id}_{act_type}"
            if key not in employee_patterns:
                employee_patterns[key] = {
                    'employee_id': emp_id,
                    'activity_type': act_type,
                    'activities': [],
                    'level': activity.activity_level
                }
            
            employee_patterns[key]['activities'].append(activity)
        
        # Generate alerts for patterns with multiple occurrences
        for pattern_key, pattern_data in employee_patterns.items():
            activities = pattern_data['activities']
            
            if len(activities) >= 3:  # Alert if 3+ suspicious activities of same type
                first_activity = min(activities, key=lambda x: x.timestamp)
                last_activity = max(activities, key=lambda x: x.timestamp)
                
                alert = SecurityAlert(
                    alert_id=f"SEC_{pattern_key}_{int(datetime.now().timestamp())}",
                    employee_id=pattern_data['employee_id'],
                    alert_type=f"REPEATED_{pattern_data['activity_type']}",
                    severity=ActivityLevel(pattern_data['level']),
                    description=f"Multiple {pattern_data['activity_type']} activities detected",
                    activity_count=len(activities),
                    first_occurrence=first_activity.timestamp,
                    last_occurrence=last_activity.timestamp,
                    is_resolved=False
                )
                
                alerts.append(alert)
        
        return alerts
    
    def get_resource_activity_history(
        self,
        resource_type: str,
        resource_id: str,
        limit: int = 50
    ) -> List[EmployeeActivityResponse]:
        """
        Get activity history for a specific resource.
        
        Args:
            resource_type: Type of resource
            resource_id: ID of resource
            limit: Maximum number of records to return
            
        Returns:
            List[EmployeeActivityResponse]: List of activities for the resource
        """
        activities = self.db.query(EmployeeActivity).filter(
            and_(
                EmployeeActivity.resource_type == resource_type,
                EmployeeActivity.resource_id == resource_id
            )
        ).order_by(desc(EmployeeActivity.timestamp)).limit(limit).all()
        
        return [EmployeeActivityResponse.model_validate(activity) for activity in activities]
    
    def count_activities(
        self,
        employee_id: Optional[UUID] = None,
        activity_type: Optional[ActivityType] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> int:
        """
        Count activities with optional filtering.
        
        Args:
            employee_id: Optional employee filter
            activity_type: Optional activity type filter
            start_date: Optional start date filter
            end_date: Optional end date filter
            
        Returns:
            int: Number of activities matching criteria
        """
        query = self.db.query(EmployeeActivity)
        
        if employee_id:
            query = query.filter(EmployeeActivity.employee_id == employee_id)
        
        if activity_type:
            query = query.filter(EmployeeActivity.activity_type == activity_type.value)
        
        if start_date:
            query = query.filter(EmployeeActivity.timestamp >= start_date)
        
        if end_date:
            query = query.filter(EmployeeActivity.timestamp <= end_date)
        
        return query.count()
    
    def cleanup_old_activities(self, days_to_keep: int = 90) -> int:
        """
        Clean up old activity logs to manage database size.
        
        Args:
            days_to_keep: Number of days of activities to keep
            
        Returns:
            int: Number of activities deleted
        """
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_to_keep)
        
        # Keep critical and error level activities longer
        old_activities = self.db.query(EmployeeActivity).filter(
            and_(
                EmployeeActivity.timestamp < cutoff_date,
                EmployeeActivity.activity_level.in_([
                    ActivityLevel.INFO.value,
                    ActivityLevel.WARNING.value
                ])
            )
        )
        
        count = old_activities.count()
        old_activities.delete()
        self.db.commit()
        
        return count
    
    def get_employee_activity_stats(
        self,
        employee_id: UUID,
        days: int = 30
    ) -> Dict[str, Any]:
        """
        Get activity statistics for an employee over a period.
        
        Args:
            employee_id: Employee UUID
            days: Number of days to analyze
            
        Returns:
            dict: Activity statistics
        """
        start_date = datetime.now(timezone.utc) - timedelta(days=days)
        
        activities = self.db.query(EmployeeActivity).filter(
            and_(
                EmployeeActivity.employee_id == employee_id,
                EmployeeActivity.timestamp >= start_date
            )
        ).all()
        
        # Calculate statistics
        total_activities = len(activities)
        
        # Activities by type
        type_counts = {}
        for activity in activities:
            activity_type = activity.activity_type
            type_counts[activity_type] = type_counts.get(activity_type, 0) + 1
        
        # Activities by level
        level_counts = {}
        for activity in activities:
            level = activity.activity_level
            level_counts[level] = level_counts.get(level, 0) + 1
        
        # Daily activity counts
        daily_counts = {}
        for activity in activities:
            date_str = activity.timestamp.date().isoformat()
            daily_counts[date_str] = daily_counts.get(date_str, 0) + 1
        
        # Most active hours
        hourly_counts = {}
        for activity in activities:
            hour = activity.timestamp.hour
            hourly_counts[hour] = hourly_counts.get(hour, 0) + 1
        
        return {
            "employee_id": str(employee_id),
            "period_days": days,
            "total_activities": total_activities,
            "activities_by_type": type_counts,
            "activities_by_level": level_counts,
            "daily_activity_counts": daily_counts,
            "hourly_activity_counts": hourly_counts,
            "average_daily_activities": total_activities / days if days > 0 else 0
        }