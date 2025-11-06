"""
Employee management endpoints for CRUD operations.
"""

from typing import Any, List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    get_current_user, 
    require_permission,
    require_any_permission,
    require_role
)
from app.models.employee import Employee, Role, Permission
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeResponse,
    EmployeeListResponse,
    EmployeePasswordUpdate,
    EmployeePermissionUpdate,
    EmployeeRoleUpdate
)
from app.schemas.employee_session import (
    EmployeeSessionResponse,
    EmployeeSessionSummary,
    WorkSessionStats
)
from app.schemas.employee_activity import (
    EmployeeActivityResponse,
    ActivitySummary,
    SecurityAlert
)
from app.models.employee_activity import ActivityType
from app.services.employee import EmployeeService


router = APIRouter()


@router.post("/", response_model=EmployeeResponse)
async def create_employee(
    employee_data: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.WRITE_EMPLOYEES))
) -> Any:
    """
    Create a new employee.
    
    Requires WRITE_EMPLOYEES permission.
    
    Args:
        employee_data: Employee creation data
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeResponse: Created employee information
        
    Raises:
        HTTPException: If username or email already exists
    """
    employee_service = EmployeeService(db)
    
    try:
        return employee_service.create_employee(employee_data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create employee: {str(e)}"
        )


@router.get("/", response_model=EmployeeListResponse)
async def get_employees(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    role: Optional[Role] = Query(None, description="Filter by role"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    search: Optional[str] = Query(None, description="Search in username, email, or name"),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.READ_EMPLOYEES))
) -> Any:
    """
    Get a list of employees with optional filtering and pagination.
    
    Requires READ_EMPLOYEES permission.
    
    Args:
        skip: Number of records to skip for pagination
        limit: Maximum number of records to return
        role: Optional role filter
        is_active: Optional active status filter
        search: Optional search term
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeListResponse: Paginated list of employees
    """
    employee_service = EmployeeService(db)
    
    # Get employees and total count
    employees = employee_service.get_employees(
        skip=skip,
        limit=limit,
        role=role,
        is_active=is_active,
        search=search
    )
    
    total = employee_service.count_employees(
        role=role,
        is_active=is_active,
        search=search
    )
    
    # Calculate pagination info
    pages = (total + limit - 1) // limit  # Ceiling division
    
    return EmployeeListResponse(
        employees=employees,
        total=total,
        page=(skip // limit) + 1,
        size=len(employees),
        pages=pages
    )

@router.get("/{employee_id}", response_model=EmployeeResponse)
async def get_employee(
    employee_id: UUID,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.READ_EMPLOYEES))
) -> Any:
    """
    Get an employee by ID.
    
    Requires READ_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeResponse: Employee information
        
    Raises:
        HTTPException: If employee not found
    """
    employee_service = EmployeeService(db)
    
    employee = employee_service.get_employee_by_id(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    return employee


@router.put("/{employee_id}", response_model=EmployeeResponse)
async def update_employee(
    employee_id: UUID,
    employee_data: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.WRITE_EMPLOYEES))
) -> Any:
    """
    Update an employee's information.
    
    Requires WRITE_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        employee_data: Updated employee data
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeResponse: Updated employee information
        
    Raises:
        HTTPException: If employee not found or validation errors
    """
    employee_service = EmployeeService(db)
    
    try:
        employee = employee_service.update_employee(employee_id, employee_data)
        
        if not employee:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee not found"
            )
        
        return employee
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update employee: {str(e)}"
        )


@router.put("/{employee_id}/password")
async def update_employee_password(
    employee_id: UUID,
    password_data: EmployeePasswordUpdate,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user)
) -> Any:
    """
    Update an employee's password.
    
    Employees can update their own password, or users with WRITE_EMPLOYEES 
    permission can update any employee's password.
    
    Args:
        employee_id: Employee UUID
        password_data: Password update data
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        dict: Success message
        
    Raises:
        HTTPException: If employee not found, unauthorized, or validation errors
    """
    # Check if user is updating their own password or has permission
    if current_user.id != employee_id:
        if not current_user.has_permission(Permission.WRITE_EMPLOYEES):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to update this employee's password"
            )
    
    employee_service = EmployeeService(db)
    
    try:
        success = employee_service.update_employee_password(employee_id, password_data)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee not found"
            )
        
        return {"message": "Password updated successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update password: {str(e)}"
        )

@router.put("/{employee_id}/role", response_model=EmployeeResponse)
async def update_employee_role(
    employee_id: UUID,
    role_data: EmployeeRoleUpdate,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.WRITE_EMPLOYEES))
) -> Any:
    """
    Update an employee's role.
    
    Requires WRITE_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        role_data: Role update data
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeResponse: Updated employee information
        
    Raises:
        HTTPException: If employee not found
    """
    employee_service = EmployeeService(db)
    
    employee = employee_service.update_employee_role(employee_id, role_data)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    return employee


@router.put("/{employee_id}/permissions", response_model=EmployeeResponse)
async def update_employee_permissions(
    employee_id: UUID,
    permission_data: EmployeePermissionUpdate,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.WRITE_EMPLOYEES))
) -> Any:
    """
    Update an employee's custom permissions.
    
    Requires WRITE_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        permission_data: Permission update data
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeResponse: Updated employee information
        
    Raises:
        HTTPException: If employee not found
    """
    employee_service = EmployeeService(db)
    
    employee = employee_service.update_employee_permissions(employee_id, permission_data)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    return employee


@router.post("/{employee_id}/deactivate", response_model=EmployeeResponse)
async def deactivate_employee(
    employee_id: UUID,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.WRITE_EMPLOYEES))
) -> Any:
    """
    Deactivate an employee account.
    
    Requires WRITE_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeResponse: Updated employee information
        
    Raises:
        HTTPException: If employee not found or trying to deactivate self
    """
    # Prevent self-deactivation
    if current_user.id == employee_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate your own account"
        )
    
    employee_service = EmployeeService(db)
    
    employee = employee_service.deactivate_employee(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    return employee


@router.post("/{employee_id}/activate", response_model=EmployeeResponse)
async def activate_employee(
    employee_id: UUID,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.WRITE_EMPLOYEES))
) -> Any:
    """
    Activate an employee account.
    
    Requires WRITE_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeResponse: Updated employee information
        
    Raises:
        HTTPException: If employee not found
    """
    employee_service = EmployeeService(db)
    
    employee = employee_service.activate_employee(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    return employee
@router.delete("/{employee_id}")
async def delete_employee(
    employee_id: UUID,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.DELETE_EMPLOYEES))
) -> Any:
    """
    Delete an employee (soft delete by deactivating).
    
    Requires DELETE_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        dict: Success message
        
    Raises:
        HTTPException: If employee not found or trying to delete self
    """
    # Prevent self-deletion
    if current_user.id == employee_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account"
        )
    
    employee_service = EmployeeService(db)
    
    success = employee_service.delete_employee(employee_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    return {"message": "Employee deleted successfully"}


@router.post("/{employee_id}/unlock", response_model=EmployeeResponse)
async def unlock_employee_account(
    employee_id: UUID,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.WRITE_EMPLOYEES))
) -> Any:
    """
    Unlock an employee account that was locked due to failed login attempts.
    
    Requires WRITE_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeResponse: Updated employee information
        
    Raises:
        HTTPException: If employee not found
    """
    employee_service = EmployeeService(db)
    
    employee = employee_service.unlock_employee_account(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    return employee


@router.post("/{employee_id}/reset-password")
async def reset_employee_password(
    employee_id: UUID,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.WRITE_EMPLOYEES))
) -> Any:
    """
    Reset an employee's password to a secure random password.
    
    Requires WRITE_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        dict: New temporary password
        
    Raises:
        HTTPException: If employee not found
    """
    employee_service = EmployeeService(db)
    
    temp_password = employee_service.reset_employee_password(employee_id)
    
    if not temp_password:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    return {
        "message": "Password reset successfully",
        "temporary_password": temp_password,
        "note": "Employee should change this password on next login"
    }


@router.get("/{employee_id}/permissions")
async def get_employee_permissions(
    employee_id: UUID,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.READ_EMPLOYEES))
) -> Any:
    """
    Get all permissions for an employee.
    
    Requires READ_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        dict: Employee permissions information
        
    Raises:
        HTTPException: If employee not found
    """
    employee_service = EmployeeService(db)
    
    permissions = employee_service.get_employee_permissions(employee_id)
    
    if not permissions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    return permissions


@router.get("/statistics/overview")
async def get_employee_statistics(
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.VIEW_REPORTS))
) -> Any:
    """
    Get employee statistics and overview.
    
    Requires VIEW_REPORTS permission.
    
    Args:
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        dict: Employee statistics
    """
    employee_service = EmployeeService(db)
    
    return employee_service.get_employees_statistics()


@router.get("/by-role/{role}", response_model=List[EmployeeResponse])
async def get_employees_by_role(
    role: Role,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.READ_EMPLOYEES))
) -> Any:
    """
    Get all employees with a specific role.
    
    Requires READ_EMPLOYEES permission.
    
    Args:
        role: Role to filter by
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        List[EmployeeResponse]: List of employees with the specified role
    """
    employee_service = EmployeeService(db)
    
    return employee_service.get_employees_by_role(role)
# Session and Activity Tracking Endpoints

@router.get("/{employee_id}/sessions", response_model=List[EmployeeSessionResponse])
async def get_employee_sessions(
    employee_id: UUID,
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of records to return"),
    active_only: bool = Query(False, description="Return only active sessions"),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.READ_EMPLOYEES))
) -> Any:
    """
    Get sessions for an employee.
    
    Requires READ_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        skip: Number of records to skip
        limit: Maximum number of records to return
        active_only: Whether to return only active sessions
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        List[EmployeeSessionResponse]: List of employee sessions
        
    Raises:
        HTTPException: If employee not found
    """
    from app.services.employee_session import EmployeeSessionService
    
    # Check if employee exists
    employee_service = EmployeeService(db)
    employee = employee_service.get_employee_by_id(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    session_service = EmployeeSessionService(db)
    
    return session_service.get_employee_sessions(
        employee_id=employee_id,
        skip=skip,
        limit=limit,
        active_only=active_only
    )


@router.get("/{employee_id}/sessions/summary", response_model=EmployeeSessionSummary)
async def get_employee_session_summary(
    employee_id: UUID,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.READ_EMPLOYEES))
) -> Any:
    """
    Get session summary statistics for an employee.
    
    Requires READ_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        EmployeeSessionSummary: Session summary statistics
        
    Raises:
        HTTPException: If employee not found
    """
    from app.services.employee_session import EmployeeSessionService
    
    # Check if employee exists
    employee_service = EmployeeService(db)
    employee = employee_service.get_employee_by_id(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    session_service = EmployeeSessionService(db)
    
    return session_service.get_session_summary(employee_id)


@router.get("/{employee_id}/activities", response_model=List[EmployeeActivityResponse])
async def get_employee_activities(
    employee_id: UUID,
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of records to return"),
    activity_type: Optional[ActivityType] = Query(None, description="Filter by activity type"),
    start_date: Optional[datetime] = Query(None, description="Filter activities after this date"),
    end_date: Optional[datetime] = Query(None, description="Filter activities before this date"),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.READ_EMPLOYEES))
) -> Any:
    """
    Get activities for an employee with optional filtering.
    
    Requires READ_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        skip: Number of records to skip
        limit: Maximum number of records to return
        activity_type: Optional activity type filter
        start_date: Optional start date filter
        end_date: Optional end date filter
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        List[EmployeeActivityResponse]: List of employee activities
        
    Raises:
        HTTPException: If employee not found
    """
    from app.services.employee_activity import EmployeeActivityService
    from app.models.employee_activity import ActivityType
    
    # Check if employee exists
    employee_service = EmployeeService(db)
    employee = employee_service.get_employee_by_id(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    activity_service = EmployeeActivityService(db)
    
    return activity_service.get_employee_activities(
        employee_id=employee_id,
        skip=skip,
        limit=limit,
        activity_type=activity_type,
        start_date=start_date,
        end_date=end_date
    )


@router.get("/{employee_id}/activities/summary")
async def get_employee_activity_summary(
    employee_id: UUID,
    date: datetime = Query(..., description="Date to get activity summary for"),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.READ_EMPLOYEES))
) -> Any:
    """
    Get activity summary for an employee on a specific date.
    
    Requires READ_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        date: Date to get summary for
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        ActivitySummary: Activity summary statistics
        
    Raises:
        HTTPException: If employee not found
    """
    from app.services.employee_activity import EmployeeActivityService
    
    # Check if employee exists
    employee_service = EmployeeService(db)
    employee = employee_service.get_employee_by_id(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    activity_service = EmployeeActivityService(db)
    
    return activity_service.get_activity_summary(employee_id, date)


@router.get("/{employee_id}/activities/stats")
async def get_employee_activity_stats(
    employee_id: UUID,
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.READ_EMPLOYEES))
) -> Any:
    """
    Get activity statistics for an employee over a period.
    
    Requires READ_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        days: Number of days to analyze
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        dict: Activity statistics
        
    Raises:
        HTTPException: If employee not found
    """
    from app.services.employee_activity import EmployeeActivityService
    
    # Check if employee exists
    employee_service = EmployeeService(db)
    employee = employee_service.get_employee_by_id(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    activity_service = EmployeeActivityService(db)
    
    return activity_service.get_employee_activity_stats(employee_id, days)


@router.post("/{employee_id}/sessions/end-all")
async def end_employee_sessions(
    employee_id: UUID,
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.WRITE_EMPLOYEES))
) -> Any:
    """
    End all active sessions for an employee.
    
    Requires WRITE_EMPLOYEES permission.
    
    Args:
        employee_id: Employee UUID
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        dict: Number of sessions ended
        
    Raises:
        HTTPException: If employee not found
    """
    from app.services.employee_session import EmployeeSessionService
    
    # Check if employee exists
    employee_service = EmployeeService(db)
    employee = employee_service.get_employee_by_id(employee_id)
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found"
        )
    
    session_service = EmployeeSessionService(db)
    
    sessions_ended = session_service.end_employee_sessions(employee_id, reason='forced')
    
    return {
        "message": f"Ended {sessions_ended} active sessions",
        "sessions_ended": sessions_ended,
        "employee_id": str(employee_id)
    }


# Global session and activity endpoints

@router.get("/sessions/active", response_model=List[EmployeeSessionResponse])
async def get_all_active_sessions(
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.VIEW_REPORTS))
) -> Any:
    """
    Get all currently active sessions across all employees.
    
    Requires VIEW_REPORTS permission.
    
    Args:
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        List[EmployeeSessionResponse]: List of active sessions
    """
    from app.services.employee_session import EmployeeSessionService
    
    session_service = EmployeeSessionService(db)
    
    return session_service.get_all_active_sessions()


@router.get("/activities/security-alerts", response_model=List[SecurityAlert])
async def get_security_alerts(
    start_date: Optional[datetime] = Query(None, description="Start date for alerts"),
    end_date: Optional[datetime] = Query(None, description="End date for alerts"),
    employee_id: Optional[UUID] = Query(None, description="Filter by employee ID"),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.VIEW_REPORTS))
) -> Any:
    """
    Get security alerts based on suspicious activity patterns.
    
    Requires VIEW_REPORTS permission.
    
    Args:
        start_date: Optional start date filter
        end_date: Optional end date filter
        employee_id: Optional employee filter
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        List[SecurityAlert]: List of security alerts
    """
    from app.services.employee_activity import EmployeeActivityService
    
    activity_service = EmployeeActivityService(db)
    
    return activity_service.get_security_alerts(
        start_date=start_date,
        end_date=end_date,
        employee_id=employee_id
    )


@router.get("/sessions/work-stats", response_model=List[WorkSessionStats])
async def get_work_session_stats(
    start_date: datetime = Query(..., description="Start date for statistics"),
    end_date: datetime = Query(..., description="End date for statistics"),
    employee_id: Optional[UUID] = Query(None, description="Filter by employee ID"),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user),
    _: None = Depends(require_permission(Permission.VIEW_REPORTS))
) -> Any:
    """
    Get work session statistics for a date range.
    
    Requires VIEW_REPORTS permission.
    
    Args:
        start_date: Start date for statistics
        end_date: End date for statistics
        employee_id: Optional employee filter
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        List[WorkSessionStats]: Daily work session statistics
    """
    from app.services.employee_session import EmployeeSessionService
    
    session_service = EmployeeSessionService(db)
    
    return session_service.get_work_session_stats(
        start_date=start_date,
        end_date=end_date,
        employee_id=employee_id
    )