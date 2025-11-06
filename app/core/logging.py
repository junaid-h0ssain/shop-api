import logging
import sys
import json
import traceback
from datetime import datetime
from typing import Any, Dict, Optional
from app.core.config import settings


class JSONFormatter(logging.Formatter):
    """
    Custom JSON formatter for structured logging.
    """
    
    def format(self, record: logging.LogRecord) -> str:
        log_entry: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add exception information if present
        if record.exc_info:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                "message": str(record.exc_info[1]) if record.exc_info[1] else None,
                "traceback": traceback.format_exception(*record.exc_info)
            }
        
        # Add request context if available
        if hasattr(record, "request_id"):
            log_entry["request_id"] = record.request_id
            
        if hasattr(record, "user_id"):
            log_entry["user_id"] = record.user_id
            
        if hasattr(record, "employee_id"):
            log_entry["employee_id"] = record.employee_id
            
        # Add operation context for audit logging
        if hasattr(record, "operation"):
            log_entry["operation"] = record.operation
            
        if hasattr(record, "resource"):
            log_entry["resource"] = record.resource
            
        if hasattr(record, "resource_id"):
            log_entry["resource_id"] = record.resource_id
            
        # Add performance metrics if available
        if hasattr(record, "duration"):
            log_entry["duration_ms"] = record.duration
            
        if hasattr(record, "status_code"):
            log_entry["status_code"] = record.status_code
            
        # Add extra fields from record
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            log_entry.update(record.extra_fields)
        
        return json.dumps(log_entry, default=str)


def setup_logging():
    """
    Configure application logging with structured JSON format.
    """
    # Create main application logger
    logger = logging.getLogger("shop_api")
    logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper()))
    
    # Clear any existing handlers
    logger.handlers.clear()
    
    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, settings.LOG_LEVEL.upper()))
    
    # Create formatter
    if settings.DEBUG:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
    else:
        formatter = JSONFormatter()
    
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Prevent propagation to root logger to avoid duplicate logs
    logger.propagate = False
    
    return logger


def setup_audit_logger():
    """
    Configure audit logging for sensitive operations.
    """
    audit_logger = logging.getLogger("shop_api.audit")
    audit_logger.setLevel(logging.INFO)
    
    # Clear any existing handlers
    audit_logger.handlers.clear()
    
    # Create console handler for audit logs
    audit_handler = logging.StreamHandler(sys.stdout)
    audit_handler.setLevel(logging.INFO)
    
    # Always use JSON formatter for audit logs
    audit_formatter = JSONFormatter()
    audit_handler.setFormatter(audit_formatter)
    audit_logger.addHandler(audit_handler)
    
    # Prevent propagation to avoid duplicate logs
    audit_logger.propagate = False
    
    return audit_logger


class AuditLogger:
    """
    Specialized logger for audit trail of sensitive operations.
    """
    
    def __init__(self):
        self.logger = setup_audit_logger()
    
    def log_operation(
        self,
        operation: str,
        resource: str,
        resource_id: Optional[str] = None,
        employee_id: Optional[str] = None,
        user_id: Optional[str] = None,
        request_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        success: bool = True
    ):
        """
        Log an audit event for sensitive operations.
        
        Args:
            operation: The operation being performed (e.g., 'CREATE', 'UPDATE', 'DELETE')
            resource: The resource being operated on (e.g., 'product', 'employee', 'transaction')
            resource_id: The ID of the resource being operated on
            employee_id: The ID of the employee performing the operation
            user_id: The ID of the user (if different from employee)
            request_id: The request ID for correlation
            details: Additional details about the operation
            success: Whether the operation was successful
        """
        message = f"Audit: {operation} {resource}"
        if resource_id:
            message += f" (ID: {resource_id})"
        
        extra_fields = {
            "audit": True,
            "operation": operation,
            "resource": resource,
            "success": success
        }
        
        if resource_id:
            extra_fields["resource_id"] = resource_id
        if employee_id:
            extra_fields["employee_id"] = employee_id
        if user_id:
            extra_fields["user_id"] = user_id
        if request_id:
            extra_fields["request_id"] = request_id
        if details:
            extra_fields["details"] = details
        
        # Create a log record with extra fields
        record = self.logger.makeRecord(
            name=self.logger.name,
            level=logging.INFO,
            fn="",
            lno=0,
            msg=message,
            args=(),
            exc_info=None
        )
        record.extra_fields = extra_fields
        
        self.logger.handle(record)
    
    def log_authentication(
        self,
        employee_id: str,
        success: bool,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ):
        """Log authentication attempts."""
        self.log_operation(
            operation="AUTHENTICATE",
            resource="employee",
            resource_id=employee_id,
            employee_id=employee_id,
            request_id=request_id,
            details={
                "ip_address": ip_address,
                "user_agent": user_agent
            },
            success=success
        )
    
    def log_transaction(
        self,
        operation: str,
        transaction_id: str,
        employee_id: str,
        request_id: Optional[str] = None,
        amount: Optional[float] = None,
        items_count: Optional[int] = None
    ):
        """Log transaction operations."""
        details = {}
        if amount is not None:
            details["amount"] = amount
        if items_count is not None:
            details["items_count"] = items_count
            
        self.log_operation(
            operation=operation,
            resource="transaction",
            resource_id=transaction_id,
            employee_id=employee_id,
            request_id=request_id,
            details=details,
            success=True
        )
    
    def log_inventory_change(
        self,
        operation: str,
        product_id: str,
        employee_id: str,
        request_id: Optional[str] = None,
        old_quantity: Optional[int] = None,
        new_quantity: Optional[int] = None,
        reason: Optional[str] = None
    ):
        """Log inventory changes."""
        details = {}
        if old_quantity is not None:
            details["old_quantity"] = old_quantity
        if new_quantity is not None:
            details["new_quantity"] = new_quantity
        if reason:
            details["reason"] = reason
            
        self.log_operation(
            operation=operation,
            resource="product_inventory",
            resource_id=product_id,
            employee_id=employee_id,
            request_id=request_id,
            details=details,
            success=True
        )


# Initialize loggers
logger = setup_logging()
audit_logger = AuditLogger()