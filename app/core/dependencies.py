"""
FastAPI dependencies for authentication and authorization.

This module provides dependency functions for protecting routes with
authentication and role-based access control.
"""

from typing import Optional, List, Union
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.auth import verify_token, AuthenticationError, check_permission, check_any_permission
from app.core.database import get_db
from app.models.employee import Employee, Role, Permission
from app.schemas.employee import TokenData


# HTTP Bearer token security scheme
security = HTTPBearer()


async def get_current_user_token(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> TokenData:
    """
    Extract and validate JWT token from Authorization header.
    
    Args:
        credentials: HTTP Bearer credentials from request header
        
    Returns:
        TokenData: Validated token data
        
    Raises:
        HTTPException: If token is invalid or missing
    """
    try:
        token_data = verify_token(credentials.credentials)
        return token_data
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(
    token_data: TokenData = Depends(get_current_user_token),
    db: Session = Depends(get_db)
) -> Employee:
    """
    Get the current authenticated employee from the database.
    
    Args:
        token_data: Validated token data
        db: Database session
        
    Returns:
        Employee: Current authenticated employee
        
    Raises:
        HTTPException: If employee not found or inactive
    """
    employee = db.query(Employee).filter(Employee.id == token_data.employee_id).first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Employee not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not employee.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Employee account is inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return employee


async def get_current_active_user(
    current_user: Employee = Depends(get_current_user)
) -> Employee:
    """
    Get the current active employee (alias for get_current_user).
    
    Args:
        current_user: Current authenticated employee
        
    Returns:
        Employee: Current active employee
    """
    return current_user


def require_role(required_role: Role):
    """
    Create a dependency that requires a specific role.
    
    Args:
        required_role: The role required to access the endpoint
        
    Returns:
        Dependency function that checks for the required role
    """
    async def role_checker(
        current_user: Employee = Depends(get_current_user)
    ) -> Employee:
        if current_user.role != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role: {required_role.value}"
            )
        return current_user
    
    return role_checker


def require_roles(required_roles: List[Role]):
    """
    Create a dependency that requires one of several roles.
    
    Args:
        required_roles: List of roles that can access the endpoint
        
    Returns:
        Dependency function that checks for any of the required roles
    """
    async def roles_checker(
        current_user: Employee = Depends(get_current_user)
    ) -> Employee:
        if current_user.role not in required_roles:
            role_names = [role.value for role in required_roles]
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {', '.join(role_names)}"
            )
        return current_user
    
    return roles_checker


def require_permission(required_permission: Union[str, Permission]):
    """
    Create a dependency that requires a specific permission.
    
    Args:
        required_permission: The permission required to access the endpoint
        
    Returns:
        Dependency function that checks for the required permission
    """
    # Convert Permission enum to string if needed
    permission_str = required_permission.value if isinstance(required_permission, Permission) else required_permission
    
    async def permission_checker(
        token_data: TokenData = Depends(get_current_user_token),
        current_user: Employee = Depends(get_current_user)
    ) -> Employee:
        # Check if user has the permission in their token
        if not check_permission(token_data.permissions, permission_str):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required permission: {permission_str}"
            )
        return current_user
    
    return permission_checker


def require_permissions(required_permissions: List[Union[str, Permission]]):
    """
    Create a dependency that requires all specified permissions.
    
    Args:
        required_permissions: List of permissions required to access the endpoint
        
    Returns:
        Dependency function that checks for all required permissions
    """
    # Convert Permission enums to strings if needed
    permission_strs = [
        perm.value if isinstance(perm, Permission) else perm 
        for perm in required_permissions
    ]
    
    async def permissions_checker(
        token_data: TokenData = Depends(get_current_user_token),
        current_user: Employee = Depends(get_current_user)
    ) -> Employee:
        # Check if user has all required permissions
        missing_permissions = [
            perm for perm in permission_strs 
            if not check_permission(token_data.permissions, perm)
        ]
        
        if missing_permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Missing permissions: {', '.join(missing_permissions)}"
            )
        return current_user
    
    return permissions_checker


def require_any_permission(required_permissions: List[Union[str, Permission]]):
    """
    Create a dependency that requires at least one of the specified permissions.
    
    Args:
        required_permissions: List of permissions, user needs at least one
        
    Returns:
        Dependency function that checks for any of the required permissions
    """
    # Convert Permission enums to strings if needed
    permission_strs = [
        perm.value if isinstance(perm, Permission) else perm 
        for perm in required_permissions
    ]
    
    async def any_permission_checker(
        token_data: TokenData = Depends(get_current_user_token),
        current_user: Employee = Depends(get_current_user)
    ) -> Employee:
        # Check if user has any of the required permissions
        if not check_any_permission(token_data.permissions, permission_strs):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required permissions (any): {', '.join(permission_strs)}"
            )
        return current_user
    
    return any_permission_checker


def require_admin():
    """
    Create a dependency that requires admin role.
    
    Returns:
        Dependency function that checks for admin role
    """
    return require_role(Role.ADMIN)


def require_manager_or_above():
    """
    Create a dependency that requires manager or admin role.
    
    Returns:
        Dependency function that checks for manager or admin role
    """
    return require_roles([Role.MANAGER, Role.ADMIN])


def require_cashier_or_above():
    """
    Create a dependency that requires cashier, manager, or admin role.
    
    Returns:
        Dependency function that checks for cashier or above role
    """
    return require_roles([Role.CASHIER, Role.MANAGER, Role.ADMIN])


class RoleChecker:
    """
    Class-based role checker for more complex authorization logic.
    """
    
    def __init__(self, allowed_roles: List[Role]):
        self.allowed_roles = allowed_roles
    
    def __call__(self, current_user: Employee = Depends(get_current_user)) -> Employee:
        if current_user.role not in self.allowed_roles:
            role_names = [role.value for role in self.allowed_roles]
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {', '.join(role_names)}"
            )
        return current_user


class PermissionChecker:
    """
    Class-based permission checker for more complex authorization logic.
    """
    
    def __init__(self, required_permissions: List[Union[str, Permission]], require_all: bool = True):
        self.required_permissions = [
            perm.value if isinstance(perm, Permission) else perm 
            for perm in required_permissions
        ]
        self.require_all = require_all
    
    def __call__(
        self, 
        token_data: TokenData = Depends(get_current_user_token),
        current_user: Employee = Depends(get_current_user)
    ) -> Employee:
        if self.require_all:
            # Check if user has all required permissions
            missing_permissions = [
                perm for perm in self.required_permissions 
                if not check_permission(token_data.permissions, perm)
            ]
            
            if missing_permissions:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied. Missing permissions: {', '.join(missing_permissions)}"
                )
        else:
            # Check if user has any of the required permissions
            if not check_any_permission(token_data.permissions, self.required_permissions):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied. Required permissions (any): {', '.join(self.required_permissions)}"
                )
        
        return current_user


# Convenience instances for common permission checks
require_read_products = require_permission(Permission.READ_PRODUCTS)
require_write_products = require_permission(Permission.WRITE_PRODUCTS)
require_read_employees = require_permission(Permission.READ_EMPLOYEES)
require_write_employees = require_permission(Permission.WRITE_EMPLOYEES)
require_process_transactions = require_permission(Permission.PROCESS_TRANSACTIONS)
require_view_reports = require_permission(Permission.VIEW_REPORTS)


# Optional user dependency (doesn't raise exception if no token)
async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False)),
    db: Session = Depends(get_db)
) -> Optional[Employee]:
    """
    Get the current user if authenticated, otherwise return None.
    
    Args:
        credentials: Optional HTTP Bearer credentials
        db: Database session
        
    Returns:
        Employee or None: Current user if authenticated, None otherwise
    """
    if not credentials:
        return None
    
    try:
        token_data = verify_token(credentials.credentials)
        employee = db.query(Employee).filter(Employee.id == token_data.employee_id).first()
        
        if employee and employee.is_active:
            return employee
    except AuthenticationError:
        pass
    
    return None