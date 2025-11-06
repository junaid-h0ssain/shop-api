"""
Employee service for managing employee CRUD operations and business logic.
"""

from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from fastapi import HTTPException, status

from app.models.employee import Employee, Role, Permission, ROLE_PERMISSIONS
from app.schemas.employee import (
    EmployeeCreate, 
    EmployeeUpdate, 
    EmployeeResponse,
    EmployeePasswordUpdate,
    EmployeePermissionUpdate,
    EmployeeRoleUpdate
)
from app.core.auth import hash_password, verify_password, generate_secure_password


class EmployeeService:
    """Service class for employee management operations."""
    
    def __init__(self, db: Session):
        """
        Initialize the employee service.
        
        Args:
            db: Database session
        """
        self.db = db
    
    def create_employee(self, employee_data: EmployeeCreate) -> EmployeeResponse:
        """
        Create a new employee.
        
        Args:
            employee_data: Employee creation data
            
        Returns:
            EmployeeResponse: Created employee information
            
        Raises:
            HTTPException: If username or email already exists
        """
        # Check if username already exists
        existing_username = self.db.query(Employee).filter(
            Employee.username == employee_data.username.lower()
        ).first()
        
        if existing_username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists"
            )
        
        # Check if email already exists
        existing_email = self.db.query(Employee).filter(      
      Employee.email == employee_data.email.lower()
        ).first()
        
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already exists"
            )
        
        # Hash the password
        password_hash = hash_password(employee_data.password)
        
        # Create employee instance
        employee = Employee(
            username=employee_data.username.lower(),
            email=employee_data.email.lower(),
            password_hash=password_hash,
            first_name=employee_data.first_name,
            last_name=employee_data.last_name,
            role=employee_data.role,
            permissions=employee_data.permissions or [],
            is_active=employee_data.is_active
        )
        
        # Add to database
        self.db.add(employee)
        self.db.commit()
        self.db.refresh(employee)
        
        return EmployeeResponse.model_validate(employee)
    
    def get_employee_by_id(self, employee_id: UUID) -> Optional[EmployeeResponse]:
        """
        Get an employee by ID.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            EmployeeResponse: Employee information or None if not found
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return None
        
        return EmployeeResponse.model_validate(employee)
    
    def get_employee_by_username(self, username: str) -> Optional[EmployeeResponse]:
        """
        Get an employee by username.
        
        Args:
            username: Employee username
            
        Returns:
            EmployeeResponse: Employee information or None if not found
        """
        employee = self.db.query(Employee).filter(
            Employee.username == username.lower()
        ).first()
        
        if not employee:
            return None
        
        return EmployeeResponse.model_validate(employee)
    
    def get_employee_by_email(self, email: str) -> Optional[EmployeeResponse]:
        """
        Get an employee by email.
        
        Args:
            email: Employee email
            
        Returns:
            EmployeeResponse: Employee information or None if not found
        """
        employee = self.db.query(Employee).filter(
            Employee.email == email.lower()
        ).first()
        
        if not employee:
            return None
        
        return EmployeeResponse.model_validate(employee) 
   
    def get_employees(
        self, 
        skip: int = 0, 
        limit: int = 100,
        role: Optional[Role] = None,
        is_active: Optional[bool] = None,
        search: Optional[str] = None
    ) -> List[EmployeeResponse]:
        """
        Get a list of employees with optional filtering.
        
        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return
            role: Filter by role
            is_active: Filter by active status
            search: Search in username, email, first_name, last_name
            
        Returns:
            List[EmployeeResponse]: List of employees
        """
        query = self.db.query(Employee)
        
        # Apply filters
        if role is not None:
            query = query.filter(Employee.role == role)
        
        if is_active is not None:
            query = query.filter(Employee.is_active == is_active)
        
        if search:
            search_term = f"%{search.lower()}%"
            query = query.filter(
                or_(
                    Employee.username.ilike(search_term),
                    Employee.email.ilike(search_term),
                    Employee.first_name.ilike(search_term),
                    Employee.last_name.ilike(search_term)
                )
            )
        
        # Apply pagination and ordering
        employees = query.order_by(Employee.created_at.desc()).offset(skip).limit(limit).all()
        
        return [EmployeeResponse.model_validate(emp) for emp in employees]
    
    def count_employees(
        self,
        role: Optional[Role] = None,
        is_active: Optional[bool] = None,
        search: Optional[str] = None
    ) -> int:
        """
        Count employees with optional filtering.
        
        Args:
            role: Filter by role
            is_active: Filter by active status
            search: Search in username, email, first_name, last_name
            
        Returns:
            int: Number of employees matching criteria
        """
        query = self.db.query(Employee)
        
        # Apply same filters as get_employees
        if role is not None:
            query = query.filter(Employee.role == role)
        
        if is_active is not None:
            query = query.filter(Employee.is_active == is_active)
        
        if search:
            search_term = f"%{search.lower()}%"
            query = query.filter(
                or_(
                    Employee.username.ilike(search_term),
                    Employee.email.ilike(search_term),
                    Employee.first_name.ilike(search_term),
                    Employee.last_name.ilike(search_term)
                )
            )
        
        return query.count()
    
    def update_employee(
        self, 
        employee_id: UUID, 
        employee_data: EmployeeUpdate
    ) -> Optional[EmployeeResponse]:
        """
        Update an employee's information.
        
        Args:
            employee_id: Employee UUID
            employee_data: Updated employee data
            
        Returns:
            EmployeeResponse: Updated employee information or None if not found
            
        Raises:
            HTTPException: If username or email conflicts exist
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return None  
      
        # Check for username conflicts (if username is being updated)
        if employee_data.username and employee_data.username.lower() != employee.username:
            existing_username = self.db.query(Employee).filter(
                and_(
                    Employee.username == employee_data.username.lower(),
                    Employee.id != employee_id
                )
            ).first()
            
            if existing_username:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Username already exists"
                )
        
        # Check for email conflicts (if email is being updated)
        if employee_data.email and employee_data.email.lower() != employee.email:
            existing_email = self.db.query(Employee).filter(
                and_(
                    Employee.email == employee_data.email.lower(),
                    Employee.id != employee_id
                )
            ).first()
            
            if existing_email:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email already exists"
                )
        
        # Update fields
        update_data = employee_data.model_dump(exclude_unset=True)
        
        for field, value in update_data.items():
            if field in ['username', 'email'] and value:
                value = value.lower()
            setattr(employee, field, value)
        
        # Update timestamp
        employee.updated_at = datetime.now(timezone.utc)
        
        self.db.commit()
        self.db.refresh(employee)
        
        return EmployeeResponse.model_validate(employee)
    
    def update_employee_password(
        self, 
        employee_id: UUID, 
        password_data: EmployeePasswordUpdate
    ) -> bool:
        """
        Update an employee's password.
        
        Args:
            employee_id: Employee UUID
            password_data: Password update data
            
        Returns:
            bool: True if password updated successfully, False if employee not found
            
        Raises:
            HTTPException: If current password is incorrect
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return False
        
        # Verify current password
        if not verify_password(password_data.current_password, employee.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect"
            )
        
        # Hash and set new password
        employee.password_hash = hash_password(password_data.new_password)
        employee.updated_at = datetime.now(timezone.utc)
        
        self.db.commit()
        
        return True
    
    def update_employee_role(
        self, 
        employee_id: UUID, 
        role_data: EmployeeRoleUpdate
    ) -> Optional[EmployeeResponse]:
        """
        Update an employee's role.
        
        Args:
            employee_id: Employee UUID
            role_data: Role update data
            
        Returns:
            EmployeeResponse: Updated employee information or None if not found
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return None
        
        # Update role and clear custom permissions (role change resets permissions)
        employee.role = role_data.role
        employee.permissions = []
        employee.updated_at = datetime.now(timezone.utc)
        
        self.db.commit()
        self.db.refresh(employee)
        
        return EmployeeResponse.model_validate(employee)  
  
    def update_employee_permissions(
        self, 
        employee_id: UUID, 
        permission_data: EmployeePermissionUpdate
    ) -> Optional[EmployeeResponse]:
        """
        Update an employee's custom permissions.
        
        Args:
            employee_id: Employee UUID
            permission_data: Permission update data
            
        Returns:
            EmployeeResponse: Updated employee information or None if not found
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return None
        
        # Convert permissions to strings
        permission_strings = [perm.value for perm in permission_data.permissions]
        
        # Update permissions
        employee.permissions = permission_strings
        employee.updated_at = datetime.now(timezone.utc)
        
        self.db.commit()
        self.db.refresh(employee)
        
        return EmployeeResponse.model_validate(employee)
    
    def deactivate_employee(self, employee_id: UUID) -> Optional[EmployeeResponse]:
        """
        Deactivate an employee account.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            EmployeeResponse: Updated employee information or None if not found
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return None
        
        employee.is_active = False
        employee.updated_at = datetime.now(timezone.utc)
        
        self.db.commit()
        self.db.refresh(employee)
        
        return EmployeeResponse.model_validate(employee)
    
    def activate_employee(self, employee_id: UUID) -> Optional[EmployeeResponse]:
        """
        Activate an employee account.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            EmployeeResponse: Updated employee information or None if not found
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return None
        
        employee.is_active = True
        employee.updated_at = datetime.now(timezone.utc)
        
        self.db.commit()
        self.db.refresh(employee)
        
        return EmployeeResponse.model_validate(employee)
    
    def delete_employee(self, employee_id: UUID) -> bool:
        """
        Delete an employee (soft delete by deactivating).
        
        Note: This performs a soft delete by deactivating the employee
        to preserve referential integrity with transactions and audit logs.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            bool: True if employee was deleted, False if not found
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return False
        
        # Soft delete by deactivating
        employee.is_active = False
        employee.updated_at = datetime.now(timezone.utc)
        
        self.db.commit()
        
        return True
    
    def unlock_employee_account(self, employee_id: UUID) -> Optional[EmployeeResponse]:
        """
        Unlock an employee account that was locked due to failed login attempts.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            EmployeeResponse: Updated employee information or None if not found
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return None
        
        employee.unlock_account()
        employee.updated_at = datetime.now(timezone.utc)
        
        self.db.commit()
        self.db.refresh(employee)
        
        return EmployeeResponse.model_validate(employee)    

    def reset_employee_password(self, employee_id: UUID) -> Optional[str]:
        """
        Reset an employee's password to a secure random password.
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            str: New temporary password or None if employee not found
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return None
        
        # Generate secure temporary password
        temp_password = generate_secure_password()
        
        # Hash and set new password
        employee.password_hash = hash_password(temp_password)
        employee.updated_at = datetime.now(timezone.utc)
        
        # Reset failed login attempts and unlock account
        employee.unlock_account()
        
        self.db.commit()
        
        return temp_password
    
    def get_employee_permissions(self, employee_id: UUID) -> Optional[Dict[str, Any]]:
        """
        Get all permissions for an employee (role-based + custom).
        
        Args:
            employee_id: Employee UUID
            
        Returns:
            dict: Employee permissions information or None if not found
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return None
        
        # Get role-based permissions
        role_permissions = ROLE_PERMISSIONS.get(employee.role, [])
        role_permission_strings = [perm.value for perm in role_permissions]
        
        # Get custom permissions
        custom_permissions = employee.permissions or []
        
        # Get all permissions
        all_permissions = employee.get_all_permissions()
        all_permission_strings = [perm.value for perm in all_permissions]
        
        return {
            "employee_id": str(employee.id),
            "username": employee.username,
            "role": employee.role.value,
            "role_permissions": role_permission_strings,
            "custom_permissions": custom_permissions,
            "all_permissions": all_permission_strings,
            "is_active": employee.is_active
        }
    
    def check_employee_permission(
        self, 
        employee_id: UUID, 
        permission: Permission
    ) -> bool:
        """
        Check if an employee has a specific permission.
        
        Args:
            employee_id: Employee UUID
            permission: Permission to check
            
        Returns:
            bool: True if employee has permission, False otherwise
        """
        employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
        
        if not employee:
            return False
        
        return employee.has_permission(permission)
    
    def get_employees_by_role(self, role: Role) -> List[EmployeeResponse]:
        """
        Get all employees with a specific role.
        
        Args:
            role: Role to filter by
            
        Returns:
            List[EmployeeResponse]: List of employees with the specified role
        """
        employees = self.db.query(Employee).filter(
            and_(Employee.role == role, Employee.is_active == True)
        ).order_by(Employee.created_at.desc()).all()
        
        return [EmployeeResponse.model_validate(emp) for emp in employees]
    
    def get_active_employees_count(self) -> int:
        """
        Get the count of active employees.
        
        Returns:
            int: Number of active employees
        """
        return self.db.query(Employee).filter(Employee.is_active == True).count()
    
    def get_employees_statistics(self) -> Dict[str, Any]:
        """
        Get employee statistics.
        
        Returns:
            dict: Employee statistics including counts by role and status
        """
        total_employees = self.db.query(Employee).count()
        active_employees = self.db.query(Employee).filter(Employee.is_active == True).count()
        inactive_employees = total_employees - active_employees
        
        # Count by role
        role_counts = {}
        for role in Role:
            count = self.db.query(Employee).filter(
                and_(Employee.role == role, Employee.is_active == True)
            ).count()
            role_counts[role.value] = count
        
        # Count locked accounts
        locked_accounts = self.db.query(Employee).filter(
            and_(
                Employee.locked_until.isnot(None),
                Employee.locked_until > datetime.now(timezone.utc)
            )
        ).count()
        
        return {
            "total_employees": total_employees,
            "active_employees": active_employees,
            "inactive_employees": inactive_employees,
            "locked_accounts": locked_accounts,
            "employees_by_role": role_counts
        }