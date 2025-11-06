"""
Tests for Employee model, schemas, and authentication utilities.
"""

import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError

from app.core.database import Base, get_db_session, engine
from app.models.employee import Employee, Role, Permission, ROLE_PERMISSIONS
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeePasswordUpdate,
    EmployeeResponse,
    EmployeeLogin,
    TokenData
)
from app.core.auth import (
    hash_password,
    verify_password,
    create_access_token,
    verify_token,
    create_employee_token,
    authenticate_employee,
    generate_secure_password
)


@pytest.fixture(scope="function")
def db_session():
    """Create a test database session."""
    Base.metadata.create_all(bind=engine)
    
    with get_db_session() as session:
        yield session
    
    Base.metadata.drop_all(bind=engine)


def test_employee_model_creation(db_session: Session):
    """Test creating an Employee model instance."""
    password_hash = hash_password("TestPass123!")
    
    employee = Employee(
        username="testuser",
        email="test@example.com",
        password_hash=password_hash,
        first_name="John",
        last_name="Doe",
        role=Role.CASHIER,
        permissions=[]
    )
    
    db_session.add(employee)
    db_session.commit()
    
    # Verify creation
    assert employee.id is not None
    assert employee.created_at is not None
    assert employee.username == "testuser"
    assert employee.email == "test@example.com"
    assert employee.role == Role.CASHIER
    assert employee.is_active is True
    assert employee.failed_login_attempts == 0


def test_employee_username_uniqueness(db_session: Session):
    """Test that username uniqueness is enforced."""
    password_hash = hash_password("TestPass123!")
    
    # Create first employee
    employee1 = Employee(
        username="uniqueuser",
        email="user1@example.com",
        password_hash=password_hash,
        first_name="John",
        last_name="Doe",
        role=Role.CASHIER
    )
    db_session.add(employee1)
    db_session.commit()
    
    # Try to create second employee with same username
    employee2 = Employee(
        username="uniqueuser",  # Same username
        email="user2@example.com",
        password_hash=password_hash,
        first_name="Jane",
        last_name="Smith",
        role=Role.MANAGER
    )
    db_session.add(employee2)
    
    # Should raise IntegrityError due to unique constraint
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_employee_email_uniqueness(db_session: Session):
    """Test that email uniqueness is enforced."""
    password_hash = hash_password("TestPass123!")
    
    # Create first employee
    employee1 = Employee(
        username="user1",
        email="unique@example.com",
        password_hash=password_hash,
        first_name="John",
        last_name="Doe",
        role=Role.CASHIER
    )
    db_session.add(employee1)
    db_session.commit()
    
    # Try to create second employee with same email
    employee2 = Employee(
        username="user2",
        email="unique@example.com",  # Same email
        password_hash=password_hash,
        first_name="Jane",
        last_name="Smith",
        role=Role.MANAGER
    )
    db_session.add(employee2)
    
    # Should raise IntegrityError due to unique constraint
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_employee_permissions():
    """Test Employee permission methods."""
    employee = Employee(
        username="permtest",
        email="perm@example.com",
        password_hash="hash",
        first_name="Test",
        last_name="User",
        role=Role.MANAGER,
        permissions=[Permission.DELETE_PRODUCTS.value]  # Custom permission
    )
    
    # Test role-based permissions
    assert employee.has_permission(Permission.READ_PRODUCTS) is True
    assert employee.has_permission(Permission.WRITE_PRODUCTS) is True
    assert employee.has_permission(Permission.VIEW_REPORTS) is True
    
    # Test custom permission
    assert employee.has_permission(Permission.DELETE_PRODUCTS) is True
    
    # Test permission not granted
    assert employee.has_permission(Permission.MANAGE_SYSTEM) is False
    
    # Test has_any_permission
    assert employee.has_any_permission([Permission.READ_PRODUCTS, Permission.MANAGE_SYSTEM]) is True
    assert employee.has_any_permission([Permission.MANAGE_SYSTEM]) is False
    
    # Test has_all_permissions
    assert employee.has_all_permissions([Permission.READ_PRODUCTS, Permission.WRITE_PRODUCTS]) is True
    assert employee.has_all_permissions([Permission.READ_PRODUCTS, Permission.MANAGE_SYSTEM]) is False


def test_employee_account_locking():
    """Test Employee account locking functionality."""
    employee = Employee(
        username="locktest",
        email="lock@example.com",
        password_hash="hash",
        first_name="Test",
        last_name="User",
        role=Role.CASHIER
    )
    
    # Initially not locked
    assert employee.is_account_locked() is False
    assert employee.failed_login_attempts == 0
    
    # Record failed attempts
    for i in range(4):
        employee.record_login_attempt(False)
        assert employee.failed_login_attempts == i + 1
        assert employee.is_account_locked() is False
    
    # Fifth failed attempt should lock account
    employee.record_login_attempt(False)
    assert employee.failed_login_attempts == 5
    assert employee.is_account_locked() is True
    assert employee.locked_until is not None
    
    # Successful login should unlock
    employee.record_login_attempt(True)
    assert employee.failed_login_attempts == 0
    assert employee.locked_until is None
    assert employee.is_account_locked() is False


def test_employee_full_name_property():
    """Test Employee full_name property."""
    employee = Employee(
        username="nametest",
        email="name@example.com",
        password_hash="hash",
        first_name="John",
        last_name="Doe",
        role=Role.CASHIER
    )
    
    assert employee.full_name == "John Doe"


def test_employee_permission_management():
    """Test adding and removing custom permissions."""
    employee = Employee(
        username="customperm",
        email="custom@example.com",
        password_hash="hash",
        first_name="Test",
        last_name="User",
        role=Role.CASHIER,
        permissions=[]
    )
    
    # Add permission
    employee.add_permission(Permission.VIEW_REPORTS)
    assert Permission.VIEW_REPORTS.value in employee.permissions
    assert employee.has_permission(Permission.VIEW_REPORTS) is True
    
    # Remove permission
    employee.remove_permission(Permission.VIEW_REPORTS)
    assert Permission.VIEW_REPORTS.value not in employee.permissions
    assert employee.has_permission(Permission.VIEW_REPORTS) is False


def test_employee_role_change():
    """Test changing employee role."""
    employee = Employee(
        username="rolechange",
        email="role@example.com",
        password_hash="hash",
        first_name="Test",
        last_name="User",
        role=Role.CASHIER,
        permissions=[Permission.VIEW_REPORTS.value]
    )
    
    # Change role should clear custom permissions
    employee.set_role(Role.MANAGER)
    assert employee.role == Role.MANAGER
    assert employee.permissions == []


def test_password_hashing():
    """Test password hashing and verification."""
    password = "TestPassword123!"
    
    # Hash password
    hashed = hash_password(password)
    assert hashed != password
    assert len(hashed) > 0
    
    # Verify correct password
    assert verify_password(password, hashed) is True
    
    # Verify incorrect password
    assert verify_password("WrongPassword", hashed) is False


def test_employee_create_schema():
    """Test EmployeeCreate schema validation."""
    valid_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password": "TestPass123!",
        "first_name": "John",
        "last_name": "Doe",
        "role": Role.CASHIER,
        "permissions": [Permission.VIEW_REPORTS]
    }
    
    employee_create = EmployeeCreate(**valid_data)
    assert employee_create.username == "testuser"
    assert employee_create.email == "test@example.com"
    assert employee_create.first_name == "John"
    assert employee_create.last_name == "Doe"
    assert employee_create.role == Role.CASHIER
    assert employee_create.is_active is True


def test_employee_create_schema_validation():
    """Test EmployeeCreate schema validation errors."""
    # Test invalid username (too short)
    with pytest.raises(ValidationError) as exc_info:
        EmployeeCreate(
            username="ab",
            email="test@example.com",
            password="TestPass123!",
            first_name="John",
            last_name="Doe",
            role=Role.CASHIER
        )
    assert "username" in str(exc_info.value)
    
    # Test invalid password (too weak)
    with pytest.raises(ValidationError) as exc_info:
        EmployeeCreate(
            username="testuser",
            email="test@example.com",
            password="weak",
            first_name="John",
            last_name="Doe",
            role=Role.CASHIER
        )
    assert "password" in str(exc_info.value)
    
    # Test invalid email
    with pytest.raises(ValidationError) as exc_info:
        EmployeeCreate(
            username="testuser",
            email="invalid-email",
            password="TestPass123!",
            first_name="John",
            last_name="Doe",
            role=Role.CASHIER
        )
    assert "email" in str(exc_info.value)


def test_employee_password_update_schema():
    """Test EmployeePasswordUpdate schema."""
    password_update = EmployeePasswordUpdate(
        current_password="OldPass123!",
        new_password="NewPass456@"
    )
    
    assert password_update.current_password == "OldPass123!"
    assert password_update.new_password == "NewPass456@"
    
    # Test weak new password
    with pytest.raises(ValidationError):
        EmployeePasswordUpdate(
            current_password="OldPass123!",
            new_password="weak"
        )


def test_jwt_token_creation_and_verification():
    """Test JWT token creation and verification."""
    import uuid
    
    employee_id = uuid.uuid4()
    username = "testuser"
    role = Role.MANAGER
    permissions = ["READ_PRODUCTS", "WRITE_PRODUCTS"]
    
    # Create token
    token, expires_in = create_employee_token(
        employee_id=employee_id,
        username=username,
        role=role,
        permissions=permissions
    )
    
    assert isinstance(token, str)
    assert expires_in > 0
    
    # Verify token
    token_data = verify_token(token)
    assert token_data.employee_id == employee_id
    assert token_data.username == username
    assert token_data.role == role
    assert token_data.permissions == permissions


def test_authenticate_employee():
    """Test employee authentication function."""
    password = "TestPass123!"
    password_hash = hash_password(password)
    
    # Valid employee data
    employee_data = {
        "username": "testuser",
        "password_hash": password_hash,
        "is_active": True,
        "locked_until": None
    }
    
    # Test successful authentication
    assert authenticate_employee("testuser", password, employee_data) is True
    
    # Test wrong password
    assert authenticate_employee("testuser", "WrongPass", employee_data) is False
    
    # Test inactive account
    employee_data["is_active"] = False
    assert authenticate_employee("testuser", password, employee_data) is False
    
    # Test locked account
    employee_data["is_active"] = True
    employee_data["locked_until"] = datetime.now(timezone.utc) + timedelta(minutes=30)
    assert authenticate_employee("testuser", password, employee_data) is False


def test_generate_secure_password():
    """Test secure password generation."""
    password = generate_secure_password()
    
    assert len(password) >= 8
    assert any(c.isupper() for c in password)  # Has uppercase
    assert any(c.islower() for c in password)  # Has lowercase
    assert any(c.isdigit() for c in password)  # Has digit
    assert any(c in "!@#$%^&*" for c in password)  # Has special char


def test_role_permissions_mapping():
    """Test that role permissions are correctly mapped."""
    # Test CASHIER permissions
    cashier_perms = ROLE_PERMISSIONS[Role.CASHIER]
    assert Permission.READ_PRODUCTS in cashier_perms
    assert Permission.PROCESS_TRANSACTIONS in cashier_perms
    assert Permission.WRITE_PRODUCTS not in cashier_perms
    
    # Test MANAGER permissions
    manager_perms = ROLE_PERMISSIONS[Role.MANAGER]
    assert Permission.READ_PRODUCTS in manager_perms
    assert Permission.WRITE_PRODUCTS in manager_perms
    assert Permission.VIEW_REPORTS in manager_perms
    assert Permission.MANAGE_SYSTEM not in manager_perms
    
    # Test ADMIN permissions
    admin_perms = ROLE_PERMISSIONS[Role.ADMIN]
    assert Permission.MANAGE_SYSTEM in admin_perms
    assert Permission.DELETE_PRODUCTS in admin_perms
    assert len(admin_perms) > len(manager_perms)


def test_employee_response_schema(db_session: Session):
    """Test EmployeeResponse schema with model conversion."""
    password_hash = hash_password("TestPass123!")
    
    employee = Employee(
        username="responsetest",
        email="response@example.com",
        password_hash=password_hash,
        first_name="John",
        last_name="Doe",
        role=Role.MANAGER,
        permissions=[Permission.DELETE_PRODUCTS.value]
    )
    
    db_session.add(employee)
    db_session.commit()
    
    # Convert to response schema
    employee_response = EmployeeResponse.model_validate(employee)
    
    assert employee_response.id == employee.id
    assert employee_response.username == "responsetest"
    assert employee_response.email == "response@example.com"
    assert employee_response.full_name == "John Doe"
    assert employee_response.role == Role.MANAGER
    assert employee_response.is_active is True


def test_employee_model_repr():
    """Test Employee model string representation."""
    employee = Employee(
        username="reprtest",
        email="repr@example.com",
        password_hash="hash",
        first_name="Test",
        last_name="User",
        role=Role.CASHIER
    )
    
    repr_str = repr(employee)
    assert "Employee" in repr_str
    assert "reprtest" in repr_str
    assert "CASHIER" in repr_str
    assert "True" in repr_str  # is_active