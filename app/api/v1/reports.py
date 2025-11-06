"""
Reporting and analytics API endpoints.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from datetime import datetime, timezone, timedelta, date
import uuid

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_permission
from app.models.employee import Permission
from app.models.stock_movement import MovementType
from app.services.reporting import (
    SalesReportingService,
    InventoryReportingService,
    EmployeePerformanceReportingService
)
from app.schemas.reporting import (
    DailySalesReport,
    WeeklySalesReport,
    MonthlySalesReport,
    RevenueAnalysisReport,
    InventoryStatusReport,
    LowStockAlertsReport,
    StockMovementHistoryReport,
    EmployeeSalesPerformanceReport,
    EmployeeTransactionProcessingReport,
    WorkSessionProductivityReport
)

router = APIRouter()


def get_sales_reporting_service(db: Session = Depends(get_db)) -> SalesReportingService:
    """Get sales reporting service instance."""
    return SalesReportingService(db)


def get_inventory_reporting_service(db: Session = Depends(get_db)) -> InventoryReportingService:
    """Get inventory reporting service instance."""
    return InventoryReportingService(db)


def get_employee_performance_reporting_service(db: Session = Depends(get_db)) -> EmployeePerformanceReportingService:
    """Get employee performance reporting service instance."""
    return EmployeePerformanceReportingService(db)


# Sales Reporting Endpoints

@router.get("/sales/daily", response_model=DailySalesReport)
async def get_daily_sales_report(
    report_date: Optional[date] = Query(None, description="Date for the report (defaults to today)"),
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by specific employee"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    sales_service: SalesReportingService = Depends(get_sales_reporting_service)
):
    """
    Generate daily sales report.
    
    Provides comprehensive daily sales analytics including:
    - Total transactions, revenue, and items sold
    - Hourly breakdown of sales activity
    - Top-selling products for the day
    - Employee performance metrics
    
    Requirements: 5.1, 5.2, 5.4
    """
    try:
        # Convert date to datetime if provided
        report_datetime = None
        if report_date:
            report_datetime = datetime.combine(report_date, datetime.min.time()).replace(tzinfo=timezone.utc)
        
        report_data = sales_service.get_daily_sales_report(
            date=report_datetime,
            employee_id=employee_id
        )
        
        return DailySalesReport(**report_data)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate daily sales report: {str(e)}"
        )


@router.get("/sales/weekly", response_model=WeeklySalesReport)
async def get_weekly_sales_report(
    week_start: Optional[date] = Query(None, description="Start date of the week (defaults to current week)"),
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by specific employee"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    sales_service: SalesReportingService = Depends(get_sales_reporting_service)
):
    """
    Generate weekly sales report.
    
    Provides comprehensive weekly sales analytics including:
    - Total transactions, revenue, and items sold for the week
    - Daily breakdown of sales activity
    - Top-selling products for the week
    - Employee performance metrics
    
    Requirements: 5.1, 5.2, 5.4
    """
    try:
        # Convert date to datetime if provided
        start_datetime = None
        if week_start:
            start_datetime = datetime.combine(week_start, datetime.min.time()).replace(tzinfo=timezone.utc)
        
        report_data = sales_service.get_weekly_sales_report(
            start_date=start_datetime,
            employee_id=employee_id
        )
        
        return WeeklySalesReport(**report_data)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate weekly sales report: {str(e)}"
        )


@router.get("/sales/monthly", response_model=MonthlySalesReport)
async def get_monthly_sales_report(
    year: Optional[int] = Query(None, description="Year for the report (defaults to current year)"),
    month: Optional[int] = Query(None, ge=1, le=12, description="Month for the report (defaults to current month)"),
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by specific employee"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    sales_service: SalesReportingService = Depends(get_sales_reporting_service)
):
    """
    Generate monthly sales report.
    
    Provides comprehensive monthly sales analytics including:
    - Total transactions, revenue, and items sold for the month
    - Weekly breakdown of sales activity
    - Top-selling products for the month
    - Employee performance metrics
    
    Requirements: 5.1, 5.2, 5.4
    """
    try:
        report_data = sales_service.get_monthly_sales_report(
            year=year,
            month=month,
            employee_id=employee_id
        )
        
        return MonthlySalesReport(**report_data)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate monthly sales report: {str(e)}"
        )


@router.get("/sales/revenue-analysis", response_model=RevenueAnalysisReport)
async def get_revenue_analysis_report(
    start_date: datetime = Query(..., description="Analysis start date"),
    end_date: datetime = Query(..., description="Analysis end date"),
    group_by: str = Query("day", pattern="^(day|week|month)$", description="Grouping method for analysis"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    sales_service: SalesReportingService = Depends(get_sales_reporting_service)
):
    """
    Generate detailed revenue analysis report.
    
    Provides flexible revenue analysis with customizable grouping:
    - Revenue breakdown by day, week, or month
    - Tax and subtotal analysis
    - Transaction volume metrics
    - Average transaction value trends
    
    Requirements: 5.1, 5.2, 5.4
    """
    try:
        # Validate date range
        if end_date <= start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="End date must be after start date"
            )
        
        # Limit analysis to reasonable time ranges
        max_days = 365
        if (end_date - start_date).days > max_days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Date range cannot exceed {max_days} days"
            )
        
        report_data = sales_service.get_revenue_analysis(
            start_date=start_date,
            end_date=end_date,
            group_by=group_by
        )
        
        return RevenueAnalysisReport(**report_data)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate revenue analysis report: {str(e)}"
        )


# Inventory Reporting Endpoints

@router.get("/inventory/status", response_model=InventoryStatusReport)
async def get_inventory_status_report(
    category: Optional[str] = Query(None, description="Filter by product category"),
    low_stock_only: bool = Query(False, description="Only include products with low stock"),
    include_inactive: bool = Query(False, description="Include inactive products"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    inventory_service: InventoryReportingService = Depends(get_inventory_reporting_service)
):
    """
    Generate current inventory status report.
    
    Provides comprehensive inventory status including:
    - Total products and stock quantities
    - Stock value calculations (cost and retail)
    - Category breakdown and analysis
    - Stock status categorization (in stock, low stock, out of stock)
    - Detailed product inventory information
    
    Requirements: 5.3, 1.3
    """
    try:
        report_data = inventory_service.get_inventory_status_report(
            category=category,
            low_stock_only=low_stock_only,
            include_inactive=include_inactive
        )
        
        return InventoryStatusReport(**report_data)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate inventory status report: {str(e)}"
        )


@router.get("/inventory/low-stock-alerts", response_model=LowStockAlertsReport)
async def get_low_stock_alerts_report(
    category: Optional[str] = Query(None, description="Filter by product category"),
    severity_threshold: float = Query(0.5, ge=0.0, le=1.0, description="Threshold for critical low stock alerts"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    inventory_service: InventoryReportingService = Depends(get_inventory_reporting_service)
):
    """
    Generate low stock alerts and reorder recommendations.
    
    Provides intelligent stock management alerts including:
    - Critical and warning low stock alerts
    - Severity analysis based on stock ratios
    - Estimated days until stockout
    - Suggested reorder quantities and costs
    - Reorder cost calculations
    
    Requirements: 5.3, 1.3
    """
    try:
        report_data = inventory_service.get_low_stock_alerts_report(
            category=category,
            severity_threshold=severity_threshold
        )
        
        return LowStockAlertsReport(**report_data)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate low stock alerts report: {str(e)}"
        )


@router.get("/inventory/stock-movement-history", response_model=StockMovementHistoryReport)
async def get_stock_movement_history_report(
    start_date: datetime = Query(..., description="Report start date"),
    end_date: datetime = Query(..., description="Report end date"),
    product_id: Optional[uuid.UUID] = Query(None, description="Filter by specific product"),
    movement_type: Optional[MovementType] = Query(None, description="Filter by movement type"),
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by employee"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    inventory_service: InventoryReportingService = Depends(get_inventory_reporting_service)
):
    """
    Generate stock movement history report.
    
    Provides detailed audit trail of inventory changes including:
    - Complete movement history with timestamps
    - Movement type breakdown (sales, restocks, adjustments, returns)
    - Product-level movement summaries
    - Employee activity tracking
    - Net stock change calculations
    
    Requirements: 5.5, 1.3
    """
    try:
        # Validate date range
        if end_date <= start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="End date must be after start date"
            )
        
        # Limit analysis to reasonable time ranges
        max_days = 365
        if (end_date - start_date).days > max_days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Date range cannot exceed {max_days} days"
            )
        
        report_data = inventory_service.get_stock_movement_history_report(
            start_date=start_date,
            end_date=end_date,
            product_id=product_id,
            movement_type=movement_type,
            employee_id=employee_id
        )
        
        return StockMovementHistoryReport(**report_data)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate stock movement history report: {str(e)}"
        )


# Employee Performance Reporting Endpoints

@router.get("/employees/sales-performance", response_model=EmployeeSalesPerformanceReport)
async def get_employee_sales_performance_report(
    start_date: datetime = Query(..., description="Report start date"),
    end_date: datetime = Query(..., description="Report end date"),
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by specific employee"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    performance_service: EmployeePerformanceReportingService = Depends(get_employee_performance_reporting_service)
):
    """
    Generate employee sales performance report.
    
    Provides detailed employee performance analytics including:
    - Individual employee sales metrics
    - Transaction processing statistics
    - Revenue generation analysis
    - Performance comparisons and rankings
    
    Requirements: 5.1, 5.2
    """
    try:
        # Validate date range
        if end_date <= start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="End date must be after start date"
            )
        
        # Limit analysis to reasonable time ranges
        max_days = 365
        if (end_date - start_date).days > max_days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Date range cannot exceed {max_days} days"
            )
        
        report_data = performance_service.get_employee_sales_performance_report(
            start_date=start_date,
            end_date=end_date,
            employee_id=employee_id
        )
        
        return EmployeeSalesPerformanceReport(**report_data)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate employee sales performance report: {str(e)}"
        )


@router.get("/employees/transaction-processing", response_model=EmployeeTransactionProcessingReport)
async def get_employee_transaction_processing_report(
    start_date: datetime = Query(..., description="Report start date"),
    end_date: datetime = Query(..., description="Report end date"),
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by specific employee"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    performance_service: EmployeePerformanceReportingService = Depends(get_employee_performance_reporting_service)
):
    """
    Generate employee transaction processing statistics report.
    
    Provides detailed transaction processing analytics including:
    - Transaction completion and void rates
    - Processing time statistics
    - Efficiency metrics and comparisons
    - Work session productivity analysis
    
    Requirements: 5.1, 5.2
    """
    try:
        # Validate date range
        if end_date <= start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="End date must be after start date"
            )
        
        # Limit analysis to reasonable time ranges
        max_days = 365
        if (end_date - start_date).days > max_days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Date range cannot exceed {max_days} days"
            )
        
        report_data = performance_service.get_transaction_processing_statistics(
            start_date=start_date,
            end_date=end_date,
            employee_id=employee_id
        )
        
        return EmployeeTransactionProcessingReport(**report_data)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate employee transaction processing report: {str(e)}"
        )


@router.get("/employees/work-session-productivity", response_model=WorkSessionProductivityReport)
async def get_work_session_productivity_report(
    start_date: datetime = Query(..., description="Report start date"),
    end_date: datetime = Query(..., description="Report end date"),
    employee_id: Optional[uuid.UUID] = Query(None, description="Filter by specific employee"),
    current_user=Depends(get_current_user),
    _=Depends(require_permission(Permission.VIEW_REPORTS)),
    performance_service: EmployeePerformanceReportingService = Depends(get_employee_performance_reporting_service)
):
    """
    Generate work session and productivity report.
    
    Provides comprehensive work session and productivity analytics including:
    - Work session duration and frequency metrics
    - Productivity metrics (transactions/revenue/items per hour)
    - Efficiency scoring and performance comparisons
    - Individual session tracking and analysis
    
    Requirements: 5.1, 5.2
    """
    try:
        # Validate date range
        if end_date <= start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="End date must be after start date"
            )
        
        # Limit analysis to reasonable time ranges
        max_days = 365
        if (end_date - start_date).days > max_days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Date range cannot exceed {max_days} days"
            )
        
        report_data = performance_service.get_work_session_productivity_report(
            start_date=start_date,
            end_date=end_date,
            employee_id=employee_id
        )
        
        return WorkSessionProductivityReport(**report_data)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate work session productivity report: {str(e)}"
        )