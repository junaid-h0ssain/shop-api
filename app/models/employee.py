"""
Employee model for the Shop API.
"""

from sqlalchemy import Column, String, Boolean, DateTime, Integer, Enum as SQLEnum, Index, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from enum import Enum
from app.models.base import BaseModel, TimestampMixin
import uuid


class Role(str, Enum):
    """Employee roles with hierarchical permissions."""
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    CASHIER = "CASHIER"


class Permission(str, Enum):
    """Granular permissions for system operations."""
    # Product management
    READ_PRODUCTS = "READ_PRODUCTS"
    WRITE_PRODUCTS = "WRITE_PRODUCTS"
    DELETE_PRODUCTS = "DELETE_PRODUCTS"
    
    # Employee management
    READ_EMPLOYEES = "READ_EMPLOYEES"
    WRITE_EMPLOYEES = "WRITE_EMPLOYEES"
    DELETE_EMPLOYEES = "DELETE_EMPLOYEES"
    
    # Transaction processing
    PROCESS_TRANSACTIONS = "PROCESS_TRANSACTIONS"
    VOID_TRANSACTIONS = "VOID_TRANSACTIONS"
    
    # Reporting and analytics
    VIEW_REPORTS = "VIEW_REPORTS"
    VIEW_FINANCIAL_REPORTS = "VIEW_FINANCIAL_REPORTS"
    
    # System administration
    MANAGE_SYSTEM = "MANAGE_SYSTEM"


# Role-based permission mapping
ROLE_PERMISSIONS = {
    Role.CASHIER: [
        Permission.READ_PRODUCTS,
        Permission.PROCESS_TRANSACTIONS,
    ],
    Role.MANAGER: [
        Permission.READ_PRODUCTS,
        Permission.WRITE_PRODUCTS,
        Permission.READ_EMPLOYEES,
        Permission.PROCESS_TRANSACTIONS,
        Permission.VOID_TRANSACTIONS,
        Permission.VIEW_REPORTS,
    ],
    Role.ADMIN: [
        Permission.READ_PRODUCTS,
        Permission.WRITE_PRODUCTS,
        Permission.DELETE_PRODUCTS,
        Permission.READ_EMPLOYEES,
        Permission.WRITE_EMPLOYEES,
        Permission.DELETE_EMPLOYEES,
        Permission.PROCESS_TRANSACTIONS,
        Permission.VOID_TRANSACTIONS,
        Permission.VIEW_REPORTS,
        Permission.VIEW_FINANCIAL_REPORTS,
        Permission.MANAGE_SYSTEM,
    ]
}


class Employee(BaseModel, TimestampMixin):
    """
    Employee model representing system users with role-based access control.
    
    This model stores employee information, authentication credentials,
    and permission management for shop operations.
    """
    
    # Authentication fields
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    
    # Personal information
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    
    # Role and permissions
    role = Column(SQLEnum(Role), nullable=False)
    permissions = Column(JSON, nullable=False, default=list)
    
    # Status and activity tracking
    is_active = Column(Boolean, default=True, nullable=False)
    last_login = Column(DateTime(timezone=True))
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime(timezone=True))
    
    # Database constraints and indexes
    __table_args__ = (
        # Unique constraints
        Index('idx_employee_username_unique', 'username', unique=True),
        Index('idx_employee_email_unique', 'email', unique=True),
        # Index for active employees
        Index('idx_employee_active', 'is_active'),
        # Index for role-based queries
        Index('idx_employee_role', 'role'),
        # Composite index for authentication
        Index('idx_employee_auth', 'username', 'is_active'),
    )
    
    def __repr__(self) -> str:
        """String representation of the Employee."""
        return f"<Employee(username='{self.username}', role='{self.role}', active={self.is_active})>"
    
    @property
    def full_name(self) -> str:
        """Get the employee's full name."""
        return f"{self.first_name} {self.last_name}"
    
    def has_permission(self, permission: Permission) -> bool:
        """
        Check if the employee has a specific permission.
        
        Args:
            permission: The permission to check
            
        Returns:
            bool: True if employee has the permission, False otherwise
        """
        if not self.is_active:
            return False
        
        # Check if permission is in the employee's custom permissions
        if permission.value in (self.permissions or []):
            return True
        
        # Check role-based permissions
        role_perms = ROLE_PERMISSIONS.get(self.role, [])
        return permission in role_perms
    
    def has_any_permission(self, permissions: list[Permission]) -> bool:
        """
        Check if the employee has any of the specified permissions.
        
        Args:
            permissions: List of permissions to check
            
        Returns:
            bool: True if employee has at least one permission, False otherwise
        """
        return any(self.has_permission(perm) for perm in permissions)
    
    def has_all_permissions(self, permissions: list[Permission]) -> bool:
        """
        Check if the employee has all of the specified permissions.
        
        Args:
            permissions: List of permissions to check
            
        Returns:
            bool: True if employee has all permissions, False otherwise
        """
        return all(self.has_permission(perm) for perm in permissions)
    
    def get_all_permissions(self) -> set[Permission]:
        """
        Get all permissions for this employee (role-based + custom).
        
        Returns:
            set: Set of all permissions
        """
        if not self.is_active:
            return set()
        
        # Start with role-based permissions
        role_perms = set(ROLE_PERMISSIONS.get(self.role, []))
        
        # Add custom permissions
        custom_perms = set()
        for perm_str in (self.permissions or []):
            try:
                custom_perms.add(Permission(perm_str))
            except ValueError:
                # Skip invalid permission strings
                continue
        
        return role_perms | custom_perms
    
    def is_account_locked(self) -> bool:
        """
        Check if the account is currently locked due to failed login attempts.
        
        Returns:
            bool: True if account is locked, False otherwise
        """
        if not self.locked_until:
            return False
        
        from datetime import datetime, timezone
        return datetime.now(timezone.utc) < self.locked_until
    
    def record_login_attempt(self, success: bool) -> None:
        """
        Record a login attempt and handle account locking.
        
        Args:
            success: Whether the login attempt was successful
        """
        from datetime import datetime, timezone, timedelta
        
        if success:
            self.failed_login_attempts = 0
            self.locked_until = None
            self.last_login = datetime.now(timezone.utc)
        else:
            self.failed_login_attempts += 1
            
            # Lock account after 5 failed attempts for 30 minutes
            if self.failed_login_attempts >= 5:
                self.locked_until = datetime.now(timezone.utc) + timedelta(minutes=30)
    
    def unlock_account(self) -> None:
        """
        Manually unlock the account and reset failed login attempts.
        """
        self.failed_login_attempts = 0
        self.locked_until = None
    
    def add_permission(self, permission: Permission) -> None:
        """
        Add a custom permission to the employee.
        
        Args:
            permission: The permission to add
        """
        if self.permissions is None:
            self.permissions = []
        
        if permission.value not in self.permissions:
            self.permissions = list(self.permissions) + [permission.value]
    
    def remove_permission(self, permission: Permission) -> None:
        """
        Remove a custom permission from the employee.
        
        Args:
            permission: The permission to remove
        """
        if self.permissions and permission.value in self.permissions:
            self.permissions = [p for p in self.permissions if p != permission.value]
    
    def set_role(self, role: Role) -> None:
        """
        Set the employee's role and clear custom permissions.
        
        Args:
            role: The new role to assign
        """
        self.role = role
        # Clear custom permissions when role changes
        self.permissions = []