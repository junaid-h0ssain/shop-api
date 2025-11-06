"""
Transaction processing and management API endpoints.
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
import uuid
from datetime import datetime

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_permission
from app.models.employee import Permission
from app.models.transaction import TransactionStatus
from app.services.transaction import TransactionService, BillingService, InvoiceService
from app.schemas.transaction import (
    TransactionCreate,
    TransactionUpdate,
    TransactionComplete,
    TransactionResponse,
    TransactionItemCreate,
    TransactionItemUpdate,
    TransactionItemResponse,
    TransactionListResponse,
    TransactionSummary,
    TransactionReceipt,
    TransactionStats
)

router = APIRouter()


def get_transaction_service(db: Session = Depends(get_db)) -> TransactionService:
    """Dependency to get transaction service instance."""
    return TransactionService(db)


def get_billing_service(db: Session = Depends(get_db)) -> BillingService:
    """Dependency to get billing service instance."""
    return BillingService(db)


def get_invoice_service(db: Session = Depends(get_db)) -> InvoiceService:
    """Dependency to get invoice service instance."""
    return InvoiceService(db)


# Transaction Lifecycle Endpoints

@router.post("/", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    transaction_data: TransactionCreate,
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Create a new transaction and initialize it.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return transaction_service.create_transaction(transaction_data)


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: uuid.UUID,
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Get a transaction by ID with all items.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return transaction_service.get_transaction(transaction_id)


@router.get("/", response_model=TransactionListResponse)
async def list_transactions(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by employee ID"),
    status: Optional[TransactionStatus] = Query(None, description="Filter by transaction status"),
    start_date: Optional[datetime] = Query(None, description="Filter by start date"),
    end_date: Optional[datetime] = Query(None, description="Filter by end date"),
    sort_by: str = Query("created_at", pattern="^(created_at|completed_at|total_amount|status)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    List transactions with filtering and pagination.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return transaction_service.list_transactions(
        skip=skip,
        limit=limit,
        employee_id=employee_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
        sort_by=sort_by,
        sort_order=sort_order
    )


@router.put("/{transaction_id}/complete", response_model=TransactionResponse)
async def complete_transaction(
    transaction_id: uuid.UUID,
    completion_data: TransactionComplete,
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Complete a transaction and update inventory.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return transaction_service.complete_transaction(
        transaction_id, 
        completion_data, 
        current_user.id
    )


@router.post("/{transaction_id}/void", response_model=TransactionResponse)
async def void_transaction(
    transaction_id: uuid.UUID,
    reason: Optional[str] = Query(None, description="Reason for voiding the transaction"),
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Void a transaction and restore inventory if it was completed.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return transaction_service.void_transaction(
        transaction_id, 
        current_user.id, 
        reason
    )


# Transaction Item Management Endpoints

@router.post("/{transaction_id}/items", response_model=TransactionItemResponse)
async def add_item_to_transaction(
    transaction_id: uuid.UUID,
    item_data: TransactionItemCreate,
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Add an item to an existing transaction.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return transaction_service.add_item_to_transaction(transaction_id, item_data)


@router.put("/{transaction_id}/items/{item_id}", response_model=TransactionItemResponse)
async def update_transaction_item(
    transaction_id: uuid.UUID,
    item_id: uuid.UUID,
    item_update: TransactionItemUpdate,
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Update an item in a transaction.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return transaction_service.update_transaction_item(
        transaction_id, 
        item_id, 
        item_update
    )


@router.delete("/{transaction_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_item_from_transaction(
    transaction_id: uuid.UUID,
    item_id: uuid.UUID,
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Remove an item from a transaction.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    transaction_service.remove_item_from_transaction(transaction_id, item_id)


# Billing and Calculation Endpoints

@router.get("/{transaction_id}/totals")
async def get_transaction_totals(
    transaction_id: uuid.UUID,
    tax_rate: Optional[float] = Query(None, ge=0, le=1, description="Tax rate to apply (0-1)"),
    discount_amount: Optional[float] = Query(None, ge=0, description="Fixed discount amount"),
    discount_percentage: Optional[float] = Query(None, ge=0, le=100, description="Percentage discount (0-100)"),
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Calculate transaction totals with optional tax and discount adjustments.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    from decimal import Decimal
    
    tax_rate_decimal = Decimal(str(tax_rate)) if tax_rate is not None else None
    discount_amount_decimal = Decimal(str(discount_amount)) if discount_amount is not None else None
    discount_percentage_decimal = Decimal(str(discount_percentage)) if discount_percentage is not None else None
    
    return transaction_service.calculate_transaction_totals(
        transaction_id,
        tax_rate_decimal,
        discount_amount_decimal,
        discount_percentage_decimal
    )


@router.put("/{transaction_id}/totals", response_model=TransactionResponse)
async def update_transaction_totals(
    transaction_id: uuid.UUID,
    tax_rate: Optional[float] = Query(None, ge=0, le=1, description="Tax rate to apply (0-1)"),
    discount_amount: Optional[float] = Query(None, ge=0, description="Fixed discount amount"),
    discount_percentage: Optional[float] = Query(None, ge=0, le=100, description="Percentage discount (0-100)"),
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Update transaction totals with new calculations.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    from decimal import Decimal
    
    tax_rate_decimal = Decimal(str(tax_rate)) if tax_rate is not None else None
    discount_amount_decimal = Decimal(str(discount_amount)) if discount_amount is not None else None
    discount_percentage_decimal = Decimal(str(discount_percentage)) if discount_percentage is not None else None
    
    return transaction_service.update_transaction_totals(
        transaction_id,
        tax_rate_decimal,
        discount_amount_decimal,
        discount_percentage_decimal
    )


@router.post("/{transaction_id}/validate-payment")
async def validate_payment_amount(
    transaction_id: uuid.UUID,
    payment_amount: float = Query(..., ge=0, description="Payment amount to validate"),
    tolerance: float = Query(0.01, ge=0, description="Acceptable difference tolerance"),
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Validate payment amount against transaction total.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    from decimal import Decimal
    
    return transaction_service.validate_payment_amount(
        transaction_id,
        Decimal(str(payment_amount)),
        Decimal(str(tolerance))
    )


# Invoice and Receipt Generation Endpoints

@router.get("/{transaction_id}/receipt", response_model=TransactionReceipt)
async def generate_transaction_receipt(
    transaction_id: uuid.UUID,
    include_employee_name: bool = Query(True, description="Include employee name in receipt"),
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Generate detailed receipt/invoice for a completed transaction.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return transaction_service.generate_transaction_receipt(
        transaction_id, 
        include_employee_name
    )


@router.get("/{transaction_id}/invoice")
async def generate_detailed_invoice(
    transaction_id: uuid.UUID,
    include_tax_breakdown: bool = Query(True, description="Include detailed tax breakdown"),
    include_payment_details: bool = Query(True, description="Include payment information"),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Generate a detailed invoice with comprehensive information.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return invoice_service.generate_detailed_invoice(
        transaction_id,
        include_tax_breakdown=include_tax_breakdown,
        include_payment_details=include_payment_details
    )


@router.get("/{transaction_id}/invoice/simple")
async def generate_simple_receipt(
    transaction_id: uuid.UUID,
    store_name: str = Query("Shop API Store", description="Name of the store"),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Generate a simple receipt format suitable for printing.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return invoice_service.generate_simple_receipt(transaction_id, store_name)


@router.get("/{transaction_id}/invoice/print")
async def generate_printable_invoice(
    transaction_id: uuid.UUID,
    width: int = Query(40, ge=20, le=80, description="Character width for formatting"),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Generate invoice formatted for text-based printing (thermal printers, etc.).
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    invoice_data = invoice_service.generate_detailed_invoice(transaction_id)
    formatted_text = invoice_service.format_invoice_for_print(invoice_data, width)
    
    return {
        "transaction_id": str(transaction_id),
        "formatted_invoice": formatted_text,
        "width": width,
        "line_count": len(formatted_text.split('\n'))
    }


@router.get("/{transaction_id}/summary", response_model=TransactionSummary)
async def get_transaction_summary(
    transaction_id: uuid.UUID,
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Generate transaction summary information.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return transaction_service.generate_transaction_summary(transaction_id)


# Transaction Statistics and Reporting Endpoints

@router.get("/statistics/overview", response_model=TransactionStats)
async def get_transaction_statistics(
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by employee ID"),
    start_date: Optional[datetime] = Query(None, description="Filter by start date"),
    end_date: Optional[datetime] = Query(None, description="Filter by end date"),
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.VIEW_REPORTS))
):
    """
    Get transaction statistics for reporting.
    
    Requires VIEW_REPORTS permission.
    """
    return transaction_service.get_transaction_statistics(
        employee_id=employee_id,
        start_date=start_date,
        end_date=end_date
    )


@router.get("/by-employee/{employee_id}", response_model=TransactionListResponse)
async def get_transactions_by_employee(
    employee_id: uuid.UUID,
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    status: Optional[TransactionStatus] = Query(None, description="Filter by transaction status"),
    start_date: Optional[datetime] = Query(None, description="Filter by start date"),
    end_date: Optional[datetime] = Query(None, description="Filter by end date"),
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.VIEW_REPORTS))
):
    """
    Get transactions processed by a specific employee.
    
    Requires VIEW_REPORTS permission.
    """
    return transaction_service.list_transactions(
        skip=skip,
        limit=limit,
        employee_id=employee_id,
        status=status,
        start_date=start_date,
        end_date=end_date
    )


@router.get("/by-status/{status}", response_model=TransactionListResponse)
async def get_transactions_by_status(
    status: TransactionStatus,
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by employee ID"),
    start_date: Optional[datetime] = Query(None, description="Filter by start date"),
    end_date: Optional[datetime] = Query(None, description="Filter by end date"),
    transaction_service: TransactionService = Depends(get_transaction_service),
    current_user = Depends(require_permission(Permission.VIEW_REPORTS))
):
    """
    Get transactions with a specific status.
    
    Requires VIEW_REPORTS permission.
    """
    return transaction_service.list_transactions(
        skip=skip,
        limit=limit,
        employee_id=employee_id,
        status=status,
        start_date=start_date,
        end_date=end_date
    )


# Utility and Health Check Endpoints

@router.get("/health")
async def transaction_health_check(
    transaction_service: TransactionService = Depends(get_transaction_service)
):
    """
    Health check endpoint for transaction service.
    """
    try:
        # Simple database connectivity check by getting transaction statistics
        stats = transaction_service.get_transaction_statistics()
        return {
            "status": "healthy",
            "service": "transactions",
            "database": "connected",
            "total_transactions": stats.total_transactions
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Transaction service unhealthy: {str(e)}"
        )


# Advanced Billing Endpoints

@router.post("/calculate-comprehensive-total")
async def calculate_comprehensive_total(
    items: List[Dict[str, Any]],
    tax_rates: Optional[Dict[str, float]] = None,
    global_discount_percentage: Optional[float] = Query(None, ge=0, le=100),
    global_discount_amount: Optional[float] = Query(None, ge=0),
    billing_service: BillingService = Depends(get_billing_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Calculate comprehensive transaction total with all billing features.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    from decimal import Decimal
    
    # Convert tax rates to Decimal
    tax_rates_decimal = None
    if tax_rates:
        tax_rates_decimal = {k: Decimal(str(v)) for k, v in tax_rates.items()}
    
    global_discount_percentage_decimal = None
    if global_discount_percentage is not None:
        global_discount_percentage_decimal = Decimal(str(global_discount_percentage))
    
    global_discount_amount_decimal = None
    if global_discount_amount is not None:
        global_discount_amount_decimal = Decimal(str(global_discount_amount))
    
    return billing_service.calculate_comprehensive_total(
        items=items,
        tax_rates=tax_rates_decimal,
        global_discount_percentage=global_discount_percentage_decimal,
        global_discount_amount=global_discount_amount_decimal
    )


@router.post("/calculate-change")
async def calculate_change(
    total_amount: float = Query(..., ge=0, description="Total amount due"),
    payment_amount: float = Query(..., ge=0, description="Amount paid by customer"),
    currency_denominations: Optional[List[float]] = Query(None, description="Available currency denominations"),
    billing_service: BillingService = Depends(get_billing_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Calculate change and optimal denomination breakdown.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    from decimal import Decimal
    
    currency_denominations_decimal = None
    if currency_denominations:
        currency_denominations_decimal = [Decimal(str(d)) for d in currency_denominations]
    
    return billing_service.calculate_change(
        total_amount=Decimal(str(total_amount)),
        payment_amount=Decimal(str(payment_amount)),
        currency_denominations=currency_denominations_decimal
    )