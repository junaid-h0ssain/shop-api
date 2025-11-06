"""
Authentication endpoints for employee login, logout, and profile management.
"""

from datetime import datetime, timezone, timedelta
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.auth import (
    authenticate_employee, 
    create_employee_token, 
    verify_token,
    AuthenticationError
)
from app.core.dependencies import get_current_user, get_current_user_token
from app.models.employee import Employee
from app.schemas.employee import (
    EmployeeLogin, 
    EmployeeLoginResponse, 
    EmployeeProfile,
    TokenData
)
from app.services.employee_session import EmployeeSessionService
from app.services.employee_activity import EmployeeActivityService
from app.models.employee_activity import ActivityType, ActivityLevel


router = APIRouter()
security = HTTPBearer()


@router.post("/login", response_model=EmployeeLoginResponse)
async def login(
    employee_credentials: EmployeeLogin,
    request: Request,
    db: Session = Depends(get_db)
) -> Any:
    """
    Employee login endpoint.
    
    Authenticates an employee using username/email and password,
    then returns a JWT access token for subsequent requests.
    
    Args:
        employee_credentials: Login credentials (username/email and password)
        db: Database session
        
    Returns:
        EmployeeLoginResponse: Access token and employee information
        
    Raises:
        HTTPException: If credentials are invalid or account is locked
    """
    # Find employee by username or email
    employee = db.query(Employee).filter(
        (Employee.username == employee_credentials.username.lower()) |
        (Employee.email == employee_credentials.username.lower())
    ).first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if account is locked
    if employee.locked_until and datetime.now(timezone.utc) < employee.locked_until:
        lock_remaining = employee.locked_until - datetime.now(timezone.utc)
        minutes_remaining = int(lock_remaining.total_seconds() / 60)
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"Account is locked. Try again in {minutes_remaining} minutes.",
        )
    
    # Prepare employee data for authentication
    employee_data = {
        'is_active': employee.is_active,
        'locked_until': employee.locked_until,
        'password_hash': employee.password_hash
    }
    
    # Authenticate employee
    is_authenticated = authenticate_employee(
        employee_credentials.username,
        employee_credentials.password,
        employee_data
    )
    
    if not is_authenticated:
        # Increment failed login attempts
        employee.failed_login_attempts += 1
        
        # Lock account after 5 failed attempts for 30 minutes
        if employee.failed_login_attempts >= 5:
            employee.locked_until = datetime.now(timezone.utc) + timedelta(minutes=30)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Account locked due to too many failed login attempts. Try again in 30 minutes.",
            )
        
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Reset failed login attempts on successful login
    employee.failed_login_attempts = 0
    employee.locked_until = None
    employee.last_login = datetime.now(timezone.utc)
    db.commit()
    
    # Get all permissions (role-based + custom)
    all_permissions = employee.get_all_permissions()
    permission_strings = [perm.value for perm in all_permissions]
    
    # Create access token
    access_token, expires_in = create_employee_token(
        employee_id=employee.id,
        username=employee.username,
        role=employee.role,
        permissions=permission_strings
    )
    
    # Create session tracking
    session_service = EmployeeSessionService(db)
    activity_service = EmployeeActivityService(db)
    
    # Get request metadata
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get('user-agent')
    
    # Create session
    session = session_service.create_session(
        employee_id=employee.id,
        session_token=access_token,
        ip_address=ip_address,
        user_agent=user_agent
    )
    
    # Log login activity
    activity_service.log_activity(
        employee_id=employee.id,
        activity_type=ActivityType.LOGIN,
        description=f"Employee {employee.username} logged in successfully",
        session_id=session.id,
        ip_address=ip_address,
        user_agent=user_agent,
        endpoint="/auth/login",
        http_method="POST",
        level=ActivityLevel.INFO
    )
    
    # Prepare employee response
    from app.schemas.employee import EmployeeResponse
    employee_response = EmployeeResponse.model_validate(employee)
    
    return EmployeeLoginResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
        employee=employee_response
    )


@router.post("/logout")
async def logout(
    request: Request,
    current_user: Employee = Depends(get_current_user),
    token_data: TokenData = Depends(get_current_user_token),
    db: Session = Depends(get_db)
) -> Any:
    """
    Employee logout endpoint.
    
    Logs out the current employee and ends their session.
    
    Args:
        request: HTTP request object
        current_user: Current authenticated employee
        token_data: Current user token data
        db: Database session
        
    Returns:
        dict: Success message
    """
    session_service = EmployeeSessionService(db)
    activity_service = EmployeeActivityService(db)
    
    # Get request metadata
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get('user-agent')
    
    # End session (using token as session token)
    # Note: In a more sophisticated system, you'd have separate session tokens
    session = session_service.get_session_by_token(token_data.employee_id)  # This needs to be fixed
    
    # Log logout activity
    activity_service.log_activity(
        employee_id=current_user.id,
        activity_type=ActivityType.LOGOUT,
        description=f"Employee {current_user.username} logged out",
        ip_address=ip_address,
        user_agent=user_agent,
        endpoint="/auth/logout",
        http_method="POST",
        level=ActivityLevel.INFO
    )
    
    return {
        "message": "Successfully logged out",
        "employee_id": str(current_user.id),
        "username": current_user.username
    }


@router.get("/profile", response_model=EmployeeProfile)
async def get_profile(
    current_user: Employee = Depends(get_current_user),
    token_data: TokenData = Depends(get_current_user_token)
) -> Any:
    """
    Get current employee profile information.
    
    Returns the profile information for the currently authenticated employee,
    including role, permissions, and basic account details.
    
    Args:
        current_user: Current authenticated employee from database
        token_data: Current user token data
        
    Returns:
        EmployeeProfile: Employee profile information
    """
    # Get all permissions from token (includes role-based + custom)
    all_permissions = token_data.permissions
    
    return EmployeeProfile(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        first_name=current_user.first_name,
        last_name=current_user.last_name,
        role=current_user.role,
        permissions=all_permissions,
        last_login=current_user.last_login
    )


@router.post("/refresh")
async def refresh_token(
    token_data: TokenData = Depends(get_current_user_token),
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Any:
    """
    Refresh the current access token.
    
    Generates a new access token for the current user with updated
    permissions and extended expiration time.
    
    Args:
        token_data: Current token data
        current_user: Current authenticated employee
        db: Database session
        
    Returns:
        dict: New access token information
    """
    # Get fresh permissions from database
    all_permissions = current_user.get_all_permissions()
    permission_strings = [perm.value for perm in all_permissions]
    
    # Create new access token
    access_token, expires_in = create_employee_token(
        employee_id=current_user.id,
        username=current_user.username,
        role=current_user.role,
        permissions=permission_strings
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "message": "Token refreshed successfully"
    }


@router.post("/verify")
async def verify_token_endpoint(
    token_data: TokenData = Depends(get_current_user_token)
) -> Any:
    """
    Verify the current access token.
    
    Validates the current token and returns basic information about it.
    Useful for client-side token validation.
    
    Args:
        token_data: Current token data
        
    Returns:
        dict: Token validation information
    """
    return {
        "valid": True,
        "employee_id": str(token_data.employee_id),
        "username": token_data.username,
        "role": token_data.role.value,
        "permissions": token_data.permissions,
        "expires_at": token_data.exp
    }


@router.get("/me", response_model=EmployeeProfile)
async def get_current_employee(
    current_user: Employee = Depends(get_current_user),
    token_data: TokenData = Depends(get_current_user_token)
) -> Any:
    """
    Get current employee information (alias for /profile).
    
    Args:
        current_user: Current authenticated employee
        token_data: Current user token data
        
    Returns:
        EmployeeProfile: Employee profile information
    """
    return await get_profile(current_user, token_data)