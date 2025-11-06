"""
Pydantic schemas for Employee model validation and serialization.
"""

from pydantic import BaseModel, Field, validator, EmailStr, ConfigDict
from datetime import datetime
from typing import Optional
import uuid
import re
from app.models.employee import Role, Permission


class EmployeeBase(BaseModel):
    """Base Employee schema with common fields."""
    
    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        description="Unique username for authentication"
    )
    email: EmailStr = Field(
        ...,
        description="Employee email address"
    )
    first_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Employee first name"
    )
    last_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Employee last name"
    )
    role: Role = Field(
        ...,
        description="Employee role determining base permissions"
    )
    
    @validator('username')
    def validate_username(cls, v):
        """Validate username format."""
        if not v or not v.strip():
            raise ValueError('Username cannot be empty')
        
        v = v.strip().lower()
        
        # Check for valid characters (alphanumeric and underscore only)
        if not re.match(r'^[a-z0-9_]+$', v):
            raise ValueError('Username can only contain lowercase letters, numbers, and underscores')
        
        # Must start with a letter
        if not v[0].isalpha():
            raise ValueError('Username must start with a letter')
        
        return v
    
    @validator('first_name')
    def validate_first_name(cls, v):
        """Validate first name."""
        if not v or not v.strip():
            raise ValueError('First name cannot be empty')
        
        v = v.strip()
        
        # Check for valid characters (letters, spaces, hyphens, apostrophes)
        if not re.match(r"^[a-zA-Z\s\-']+$", v):
            raise ValueError('First name can only contain letters, spaces, hyphens, and apostrophes')
        
        return v.title()
    
    @validator('last_name')
    def validate_last_name(cls, v):
        """Validate last name."""
        if not v or not v.strip():
            raise ValueError('Last name cannot be empty')
        
        v = v.strip()
        
        # Check for valid characters (letters, spaces, hyphens, apostrophes)
        if not re.match(r"^[a-zA-Z\s\-']+$", v):
            raise ValueError('Last name can only contain letters, spaces, hyphens, and apostrophes')
        
        return v.title()


class EmployeeCreate(EmployeeBase):
    """Schema for creating a new employee."""
    
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Employee password (will be hashed)"
    )
    permissions: list[Permission] = Field(
        default_factory=list,
        description="Additional permissions beyond role-based permissions"
    )
    is_active: bool = Field(
        default=True,
        description="Whether the employee account is active"
    )
    
    @validator('password')
    def validate_password(cls, v):
        """Validate password strength."""
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        
        # Check for at least one uppercase letter
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        
        # Check for at least one lowercase letter
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        
        # Check for at least one digit
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        
        # Check for at least one special character
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('Password must contain at least one special character')
        
        return v


class EmployeeUpdate(BaseModel):
    """Schema for updating an existing employee."""
    
    username: Optional[str] = Field(
        None,
        min_length=3,
        max_length=50,
        description="Unique username for authentication"
    )
    email: Optional[EmailStr] = Field(
        None,
        description="Employee email address"
    )
    first_name: Optional[str] = Field(
        None,
        min_length=1,
        max_length=100,
        description="Employee first name"
    )
    last_name: Optional[str] = Field(
        None,
        min_length=1,
        max_length=100,
        description="Employee last name"
    )
    role: Optional[Role] = Field(
        None,
        description="Employee role determining base permissions"
    )
    permissions: Optional[list[Permission]] = Field(
        None,
        description="Additional permissions beyond role-based permissions"
    )
    is_active: Optional[bool] = Field(
        None,
        description="Whether the employee account is active"
    )
    
    # Apply the same validators as EmployeeBase for non-None values
    @validator('username')
    def validate_username(cls, v):
        if v is not None:
            if not v or not v.strip():
                raise ValueError('Username cannot be empty')
            v = v.strip().lower()
            if not re.match(r'^[a-z0-9_]+$', v):
                raise ValueError('Username can only contain lowercase letters, numbers, and underscores')
            if not v[0].isalpha():
                raise ValueError('Username must start with a letter')
        return v
    
    @validator('first_name')
    def validate_first_name(cls, v):
        if v is not None:
            if not v or not v.strip():
                raise ValueError('First name cannot be empty')
            v = v.strip()
            if not re.match(r"^[a-zA-Z\s\-']+$", v):
                raise ValueError('First name can only contain letters, spaces, hyphens, and apostrophes')
            v = v.title()
        return v
    
    @validator('last_name')
    def validate_last_name(cls, v):
        if v is not None:
            if not v or not v.strip():
                raise ValueError('Last name cannot be empty')
            v = v.strip()
            if not re.match(r"^[a-zA-Z\s\-']+$", v):
                raise ValueError('Last name can only contain letters, spaces, hyphens, and apostrophes')
            v = v.title()
        return v


class EmployeePasswordUpdate(BaseModel):
    """Schema for updating employee password."""
    
    current_password: str = Field(
        ...,
        description="Current password for verification"
    )
    new_password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="New password"
    )
    
    @validator('new_password')
    def validate_new_password(cls, v):
        """Validate new password strength."""
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('Password must contain at least one special character')
        
        return v


class EmployeeResponse(EmployeeBase):
    """Schema for employee responses."""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(
        ...,
        description="Unique employee identifier"
    )
    permissions: list[Permission] = Field(
        ...,
        description="Additional permissions beyond role-based permissions"
    )
    is_active: bool = Field(
        ...,
        description="Whether the employee account is active"
    )
    last_login: Optional[datetime] = Field(
        None,
        description="Last login timestamp"
    )
    failed_login_attempts: int = Field(
        ...,
        description="Number of consecutive failed login attempts"
    )
    locked_until: Optional[datetime] = Field(
        None,
        description="Account lock expiration timestamp"
    )
    created_at: datetime = Field(
        ...,
        description="Employee creation timestamp"
    )
    updated_at: Optional[datetime] = Field(
        None,
        description="Employee last update timestamp"
    )
    
    # Computed fields
    @property
    def full_name(self) -> str:
        """Get the employee's full name."""
        return f"{self.first_name} {self.last_name}"
    
    @property
    def is_locked(self) -> bool:
        """Check if the account is currently locked."""
        if not self.locked_until:
            return False
        from datetime import datetime, timezone
        return datetime.now(timezone.utc) < self.locked_until


class EmployeeListResponse(BaseModel):
    """Schema for paginated employee list responses."""
    
    employees: list[EmployeeResponse] = Field(
        ...,
        description="List of employees"
    )
    total: int = Field(
        ...,
        description="Total number of employees"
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


class EmployeeLogin(BaseModel):
    """Schema for employee login requests."""
    
    username: str = Field(
        ...,
        description="Username or email for authentication"
    )
    password: str = Field(
        ...,
        description="Password for authentication"
    )


class EmployeeLoginResponse(BaseModel):
    """Schema for employee login responses."""
    
    access_token: str = Field(
        ...,
        description="JWT access token"
    )
    token_type: str = Field(
        default="bearer",
        description="Token type"
    )
    expires_in: int = Field(
        ...,
        description="Token expiration time in seconds"
    )
    employee: EmployeeResponse = Field(
        ...,
        description="Employee information"
    )


class EmployeePermissionUpdate(BaseModel):
    """Schema for updating employee permissions."""
    
    permissions: list[Permission] = Field(
        ...,
        description="List of permissions to assign to the employee"
    )


class EmployeeRoleUpdate(BaseModel):
    """Schema for updating employee role."""
    
    role: Role = Field(
        ...,
        description="New role to assign to the employee"
    )


class EmployeeProfile(BaseModel):
    """Schema for employee profile information (limited fields)."""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(
        ...,
        description="Unique employee identifier"
    )
    username: str = Field(
        ...,
        description="Username"
    )
    email: str = Field(
        ...,
        description="Email address"
    )
    first_name: str = Field(
        ...,
        description="First name"
    )
    last_name: str = Field(
        ...,
        description="Last name"
    )
    role: Role = Field(
        ...,
        description="Employee role"
    )
    permissions: list[str] = Field(
        ...,
        description="All permissions (role-based + custom)"
    )
    last_login: Optional[datetime] = Field(
        None,
        description="Last login timestamp"
    )
    
    @property
    def full_name(self) -> str:
        """Get the employee's full name."""
        return f"{self.first_name} {self.last_name}"


class TokenData(BaseModel):
    """Schema for JWT token data."""
    
    employee_id: uuid.UUID = Field(
        ...,
        description="Employee ID from token"
    )
    username: str = Field(
        ...,
        description="Username from token"
    )
    role: Role = Field(
        ...,
        description="Employee role from token"
    )
    permissions: list[str] = Field(
        ...,
        description="Employee permissions from token"
    )
    exp: int = Field(
        ...,
        description="Token expiration timestamp"
    )