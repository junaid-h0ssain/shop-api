"""
Authentication utilities for the Shop API.

This module provides password hashing, JWT token generation and validation,
and other authentication-related functionality.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Union
import uuid

from jose import JWTError, jwt
from passlib.context import CryptContext
from passlib.hash import bcrypt
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.employee import TokenData
from app.models.employee import Role


# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT settings
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


class AuthenticationError(Exception):
    """Raised when authentication fails."""
    pass


class AuthorizationError(Exception):
    """Raised when authorization fails."""
    pass


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.
    
    Args:
        password: Plain text password to hash
        
    Returns:
        str: Hashed password
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against its hash.
    
    Args:
        plain_password: Plain text password to verify
        hashed_password: Hashed password to verify against
        
    Returns:
        bool: True if password matches, False otherwise
    """
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create a JWT access token.
    
    Args:
        data: Data to encode in the token
        expires_delta: Token expiration time (defaults to 30 minutes)
        
    Returns:
        str: Encoded JWT token
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    
    # Use a default secret key if not configured (for development)
    secret_key = getattr(settings, 'SECRET_KEY', 'dev-secret-key-change-in-production')
    
    encoded_jwt = jwt.encode(to_encode, secret_key, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> TokenData:
    """
    Verify and decode a JWT token.
    
    Args:
        token: JWT token to verify
        
    Returns:
        TokenData: Decoded token data
        
    Raises:
        AuthenticationError: If token is invalid or expired
    """
    try:
        # Use a default secret key if not configured (for development)
        secret_key = getattr(settings, 'SECRET_KEY', 'dev-secret-key-change-in-production')
        
        payload = jwt.decode(token, secret_key, algorithms=[ALGORITHM])
        
        # Extract required fields
        employee_id_str = payload.get("sub")
        username = payload.get("username")
        role_str = payload.get("role")
        permissions = payload.get("permissions", [])
        exp = payload.get("exp")
        
        if not employee_id_str or not username or not role_str:
            raise AuthenticationError("Invalid token: missing required fields")
        
        # Convert employee_id to UUID
        try:
            employee_id = uuid.UUID(employee_id_str)
        except ValueError:
            raise AuthenticationError("Invalid token: invalid employee ID format")
        
        # Convert role string to Role enum
        try:
            role = Role(role_str)
        except ValueError:
            raise AuthenticationError("Invalid token: invalid role")
        
        return TokenData(
            employee_id=employee_id,
            username=username,
            role=role,
            permissions=permissions,
            exp=exp
        )
        
    except JWTError as e:
        raise AuthenticationError(f"Invalid token: {str(e)}")
    except ValidationError as e:
        raise AuthenticationError(f"Invalid token data: {str(e)}")


def create_employee_token(
    employee_id: uuid.UUID,
    username: str,
    role: Role,
    permissions: list[str],
    expires_delta: Optional[timedelta] = None
) -> tuple[str, int]:
    """
    Create an access token for an employee.
    
    Args:
        employee_id: Employee's unique identifier
        username: Employee's username
        role: Employee's role
        permissions: List of employee permissions
        expires_delta: Token expiration time
        
    Returns:
        tuple: (token, expires_in_seconds)
    """
    if expires_delta is None:
        expires_delta = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    token_data = {
        "sub": str(employee_id),
        "username": username,
        "role": role.value,
        "permissions": permissions,
        "iat": datetime.now(timezone.utc),
        "type": "access"
    }
    
    token = create_access_token(token_data, expires_delta)
    expires_in = int(expires_delta.total_seconds())
    
    return token, expires_in


def get_password_hash(password: str) -> str:
    """
    Get password hash (alias for hash_password for backward compatibility).
    
    Args:
        password: Plain text password
        
    Returns:
        str: Hashed password
    """
    return hash_password(password)


def authenticate_employee(username: str, password: str, employee_data: dict) -> bool:
    """
    Authenticate an employee with username/password.
    
    Args:
        username: Username or email
        password: Plain text password
        employee_data: Employee data from database including password_hash
        
    Returns:
        bool: True if authentication successful, False otherwise
    """
    if not employee_data:
        return False
    
    # Check if account is active
    if not employee_data.get('is_active', False):
        return False
    
    # Check if account is locked
    locked_until = employee_data.get('locked_until')
    if locked_until and datetime.now(timezone.utc) < locked_until:
        return False
    
    # Verify password
    password_hash = employee_data.get('password_hash')
    if not password_hash:
        return False
    
    return verify_password(password, password_hash)


def check_permission(user_permissions: list[str], required_permission: str) -> bool:
    """
    Check if user has a specific permission.
    
    Args:
        user_permissions: List of user's permissions
        required_permission: Permission to check for
        
    Returns:
        bool: True if user has permission, False otherwise
    """
    return required_permission in user_permissions


def check_any_permission(user_permissions: list[str], required_permissions: list[str]) -> bool:
    """
    Check if user has any of the specified permissions.
    
    Args:
        user_permissions: List of user's permissions
        required_permissions: List of permissions to check for
        
    Returns:
        bool: True if user has at least one permission, False otherwise
    """
    return any(perm in user_permissions for perm in required_permissions)


def check_all_permissions(user_permissions: list[str], required_permissions: list[str]) -> bool:
    """
    Check if user has all of the specified permissions.
    
    Args:
        user_permissions: List of user's permissions
        required_permissions: List of permissions to check for
        
    Returns:
        bool: True if user has all permissions, False otherwise
    """
    return all(perm in user_permissions for perm in required_permissions)


def is_admin(role: Role) -> bool:
    """
    Check if the role is admin.
    
    Args:
        role: Employee role
        
    Returns:
        bool: True if role is admin, False otherwise
    """
    return role == Role.ADMIN


def is_manager_or_above(role: Role) -> bool:
    """
    Check if the role is manager or above.
    
    Args:
        role: Employee role
        
    Returns:
        bool: True if role is manager or admin, False otherwise
    """
    return role in [Role.MANAGER, Role.ADMIN]


def can_manage_employees(role: Role) -> bool:
    """
    Check if the role can manage other employees.
    
    Args:
        role: Employee role
        
    Returns:
        bool: True if role can manage employees, False otherwise
    """
    return role == Role.ADMIN


def generate_secure_password() -> str:
    """
    Generate a secure random password for temporary use.
    
    Returns:
        str: Randomly generated secure password
    """
    import secrets
    import string
    
    # Define character sets
    lowercase = string.ascii_lowercase
    uppercase = string.ascii_uppercase
    digits = string.digits
    special = "!@#$%^&*"
    
    # Ensure at least one character from each set
    password = [
        secrets.choice(lowercase),
        secrets.choice(uppercase),
        secrets.choice(digits),
        secrets.choice(special)
    ]
    
    # Fill the rest with random characters
    all_chars = lowercase + uppercase + digits + special
    for _ in range(8):  # Total length will be 12
        password.append(secrets.choice(all_chars))
    
    # Shuffle the password
    secrets.SystemRandom().shuffle(password)
    
    return ''.join(password)