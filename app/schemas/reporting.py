"""
Pydantic schemas for reporting and analytics endpoints.
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from decimal import Decimal
from enum import Enum

from app.models.stock_movement import MovementType


class ReportPeriod(BaseModel):
    """Schema for report period specification."""
    
    start: datetime = Field(
        ...,
        description="Report period start date and time"
    )
    end: datetime = Field(
        ...,
        description="Report period end date and time"
    )


class SalesReportSummary(BaseModel):
    """Schema for sales report summary metrics."""
    
    total_transactions: int = Field(
        ...,
        description="Total number of transactions"
    )
    total_revenue: float = Field(
        ...,
        description="Total revenue amount"
    )
    total_items_sold: int = Field(
        ...,
        description="Total number of items sold"
    )
    average_transaction_value: float = Field(
        ...,
        description="Average transaction value"
    )


class TopSellingProduct(BaseModel):
    """Schema for top-selling product information."""
    
    product_id: str = Field(
        ...,
        description="Product UUID"
    )
    barcode: str = Field(
        ...,
        description="Product barcode"
    )
    name: str = Field(
        ...,
        description="Product name"
    )
    total_quantity_sold: int = Field(
        ...,
        description="Total quantity sold in period"
    )
    total_revenue: float = Field(
        ...,
        description="Total revenue from this product"
    )
    transaction_count: int = Field(
        ...,
        description="Number of transactions containing this product"
    )
    average_price: float = Field(
        ...,
        description="Average selling price"
    )


class EmployeePerformanceSummary(BaseModel):
    """Schema for employee performance summary."""
    
    employee_id: str = Field(
        ...,
        description="Employee UUID"
    )
    employee_name: str = Field(
        ...,
        description="Employee full name"
    )
    employee_username: str = Field(
        ...,
        description="Employee username"
    )
    transaction_count: int = Field(
        ...,
        description="Number of transactions processed"
    )
    total_revenue: float = Field(
        ...,
        description="Total revenue generated"
    )
    total_items_sold: int = Field(
        ...,
        description="Total items sold"
    )
    average_transaction_value: float = Field(
        ...,
        description="Average transaction value"
    )


class DailySalesReport(BaseModel):
    """Schema for daily sales report response."""
    
    report_type: str = Field(
        default="daily_sales",
        description="Type of report"
    )
    date: str = Field(
        ...,
        description="Report date (ISO format)"
    )
    period: ReportPeriod = Field(
        ...,
        description="Report period details"
    )
    summary: SalesReportSummary = Field(
        ...,
        description="Sales summary metrics"
    )
    hourly_breakdown: Dict[str, Dict[str, Any]] = Field(
        ...,
        description="Hourly sales breakdown"
    )
    top_products: List[TopSellingProduct] = Field(
        ...,
        description="Top-selling products for the day"
    )
    employee_performance: List[EmployeePerformanceSummary] = Field(
        ...,
        description="Employee performance for the day"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


class WeeklySalesReport(BaseModel):
    """Schema for weekly sales report response."""
    
    report_type: str = Field(
        default="weekly_sales",
        description="Type of report"
    )
    week_start: str = Field(
        ...,
        description="Week start date (ISO format)"
    )
    period: ReportPeriod = Field(
        ...,
        description="Report period details"
    )
    summary: SalesReportSummary = Field(
        ...,
        description="Sales summary metrics"
    )
    daily_breakdown: Dict[str, Dict[str, Any]] = Field(
        ...,
        description="Daily sales breakdown for the week"
    )
    top_products: List[TopSellingProduct] = Field(
        ...,
        description="Top-selling products for the week"
    )
    employee_performance: List[EmployeePerformanceSummary] = Field(
        ...,
        description="Employee performance for the week"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


class MonthlySalesReport(BaseModel):
    """Schema for monthly sales report response."""
    
    report_type: str = Field(
        default="monthly_sales",
        description="Type of report"
    )
    year: int = Field(
        ...,
        description="Report year"
    )
    month: int = Field(
        ...,
        description="Report month"
    )
    month_name: str = Field(
        ...,
        description="Month name"
    )
    period: ReportPeriod = Field(
        ...,
        description="Report period details"
    )
    summary: SalesReportSummary = Field(
        ...,
        description="Sales summary metrics"
    )
    weekly_breakdown: Dict[str, Dict[str, Any]] = Field(
        ...,
        description="Weekly sales breakdown for the month"
    )
    top_products: List[TopSellingProduct] = Field(
        ...,
        description="Top-selling products for the month"
    )
    employee_performance: List[EmployeePerformanceSummary] = Field(
        ...,
        description="Employee performance for the month"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


class RevenueAnalysisBreakdown(BaseModel):
    """Schema for revenue analysis breakdown by period."""
    
    period: str = Field(
        ...,
        description="Period identifier"
    )
    transactions: int = Field(
        ...,
        description="Number of transactions in period"
    )
    revenue: float = Field(
        ...,
        description="Total revenue for period"
    )
    tax: float = Field(
        ...,
        description="Total tax collected"
    )
    subtotal: float = Field(
        ...,
        description="Subtotal before tax"
    )
    items: int = Field(
        ...,
        description="Total items sold"
    )
    average_transaction_value: float = Field(
        ...,
        description="Average transaction value for period"
    )


class RevenueAnalysisReport(BaseModel):
    """Schema for revenue analysis report response."""
    
    analysis_type: str = Field(
        default="revenue_analysis",
        description="Type of analysis"
    )
    period: Dict[str, str] = Field(
        ...,
        description="Analysis period and grouping"
    )
    summary: SalesReportSummary = Field(
        ...,
        description="Overall summary metrics"
    )
    revenue_breakdown: List[RevenueAnalysisBreakdown] = Field(
        ...,
        description="Revenue breakdown by period"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


# Inventory Reporting Schemas

class InventoryStatusSummary(BaseModel):
    """Schema for inventory status summary."""
    
    total_products: int = Field(
        ...,
        description="Total number of products"
    )
    total_items_in_stock: int = Field(
        ...,
        description="Total items in stock"
    )
    total_stock_value: float = Field(
        ...,
        description="Total stock value at cost"
    )
    total_retail_value: float = Field(
        ...,
        description="Total retail value"
    )
    in_stock_count: int = Field(
        ...,
        description="Number of products in stock"
    )
    low_stock_count: int = Field(
        ...,
        description="Number of products with low stock"
    )
    out_of_stock_count: int = Field(
        ...,
        description="Number of out-of-stock products"
    )


class ProductInventoryDetail(BaseModel):
    """Schema for individual product inventory details."""
    
    product_id: str = Field(
        ...,
        description="Product UUID"
    )
    barcode: str = Field(
        ...,
        description="Product barcode"
    )
    name: str = Field(
        ...,
        description="Product name"
    )
    category: str = Field(
        ...,
        description="Product category"
    )
    current_stock: int = Field(
        ...,
        description="Current stock quantity"
    )
    min_stock_level: int = Field(
        ...,
        description="Minimum stock level"
    )
    stock_status: str = Field(
        ...,
        description="Stock status (in_stock, low_stock, out_of_stock)"
    )
    unit_cost: float = Field(
        ...,
        description="Unit cost"
    )
    unit_price: float = Field(
        ...,
        description="Unit selling price"
    )
    stock_value: float = Field(
        ...,
        description="Total stock value at cost"
    )
    retail_value: float = Field(
        ...,
        description="Total retail value"
    )
    is_active: bool = Field(
        ...,
        description="Whether product is active"
    )


class InventoryStatusReport(BaseModel):
    """Schema for inventory status report response."""
    
    report_type: str = Field(
        default="inventory_status",
        description="Type of report"
    )
    filters: Dict[str, Any] = Field(
        ...,
        description="Applied filters"
    )
    summary: InventoryStatusSummary = Field(
        ...,
        description="Inventory summary metrics"
    )
    category_breakdown: Dict[str, Dict[str, Any]] = Field(
        ...,
        description="Breakdown by product category"
    )
    products: List[ProductInventoryDetail] = Field(
        ...,
        description="Detailed product inventory information"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


class LowStockAlert(BaseModel):
    """Schema for low stock alert information."""
    
    product_id: str = Field(
        ...,
        description="Product UUID"
    )
    barcode: str = Field(
        ...,
        description="Product barcode"
    )
    name: str = Field(
        ...,
        description="Product name"
    )
    category: str = Field(
        ...,
        description="Product category"
    )
    current_stock: int = Field(
        ...,
        description="Current stock quantity"
    )
    min_stock_level: int = Field(
        ...,
        description="Minimum stock level"
    )
    severity_ratio: float = Field(
        ...,
        description="Severity ratio (current/minimum)"
    )
    days_until_stockout: Optional[int] = Field(
        None,
        description="Estimated days until stockout"
    )
    suggested_reorder_quantity: int = Field(
        ...,
        description="Suggested reorder quantity"
    )
    estimated_reorder_cost: float = Field(
        ...,
        description="Estimated cost to reorder"
    )
    unit_cost: float = Field(
        ...,
        description="Unit cost"
    )
    unit_price: float = Field(
        ...,
        description="Unit selling price"
    )


class LowStockAlertsReport(BaseModel):
    """Schema for low stock alerts report response."""
    
    report_type: str = Field(
        default="low_stock_alerts",
        description="Type of report"
    )
    filters: Dict[str, Any] = Field(
        ...,
        description="Applied filters"
    )
    summary: Dict[str, Any] = Field(
        ...,
        description="Alert summary metrics"
    )
    critical_alerts: List[LowStockAlert] = Field(
        ...,
        description="Critical low stock alerts"
    )
    warning_alerts: List[LowStockAlert] = Field(
        ...,
        description="Warning low stock alerts"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


class StockMovementRecord(BaseModel):
    """Schema for stock movement record."""
    
    movement_id: str = Field(
        ...,
        description="Movement UUID"
    )
    product_id: str = Field(
        ...,
        description="Product UUID"
    )
    product_name: str = Field(
        ...,
        description="Product name"
    )
    product_barcode: str = Field(
        ...,
        description="Product barcode"
    )
    movement_type: str = Field(
        ...,
        description="Type of movement"
    )
    quantity: int = Field(
        ...,
        description="Quantity moved"
    )
    previous_stock: int = Field(
        ...,
        description="Stock level before movement"
    )
    new_stock: int = Field(
        ...,
        description="Stock level after movement"
    )
    employee_id: Optional[str] = Field(
        None,
        description="Employee who made the movement"
    )
    employee_name: str = Field(
        ...,
        description="Employee name"
    )
    transaction_id: Optional[str] = Field(
        None,
        description="Related transaction ID"
    )
    reason: Optional[str] = Field(
        None,
        description="Reason for movement"
    )
    created_at: str = Field(
        ...,
        description="Movement timestamp"
    )


class StockMovementHistoryReport(BaseModel):
    """Schema for stock movement history report response."""
    
    report_type: str = Field(
        default="stock_movement_history",
        description="Type of report"
    )
    period: ReportPeriod = Field(
        ...,
        description="Report period"
    )
    filters: Dict[str, Any] = Field(
        ...,
        description="Applied filters"
    )
    summary: Dict[str, Any] = Field(
        ...,
        description="Movement summary metrics"
    )
    product_summary: List[Dict[str, Any]] = Field(
        ...,
        description="Summary by product"
    )
    movement_records: List[StockMovementRecord] = Field(
        ...,
        description="Detailed movement records"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


# Employee Performance Reporting Schemas

class EmployeeTransactionStatistics(BaseModel):
    """Schema for employee transaction processing statistics."""
    
    total_transactions_created: int = Field(
        ...,
        description="Total transactions created"
    )
    completed_transactions: int = Field(
        ...,
        description="Number of completed transactions"
    )
    voided_transactions: int = Field(
        ...,
        description="Number of voided transactions"
    )
    pending_transactions: int = Field(
        ...,
        description="Number of pending transactions"
    )
    completion_rate: float = Field(
        ...,
        description="Transaction completion rate percentage"
    )
    void_rate: float = Field(
        ...,
        description="Transaction void rate percentage"
    )
    average_processing_time_minutes: float = Field(
        ...,
        description="Average processing time in minutes"
    )
    fastest_transaction_minutes: Optional[float] = Field(
        None,
        description="Fastest transaction processing time"
    )
    slowest_transaction_minutes: Optional[float] = Field(
        None,
        description="Slowest transaction processing time"
    )


class EmployeePerformanceDetail(BaseModel):
    """Schema for detailed employee performance information."""
    
    employee_id: str = Field(
        ...,
        description="Employee UUID"
    )
    employee_name: str = Field(
        ...,
        description="Employee full name"
    )
    employee_username: str = Field(
        ...,
        description="Employee username"
    )
    employee_role: str = Field(
        ...,
        description="Employee role"
    )
    transactions: List[Dict[str, Any]] = Field(
        ...,
        description="List of transactions processed"
    )
    metrics: Dict[str, Any] = Field(
        ...,
        description="Performance metrics"
    )


class EmployeeSalesPerformanceReport(BaseModel):
    """Schema for employee sales performance report response."""
    
    report_type: str = Field(
        default="employee_sales_performance",
        description="Type of report"
    )
    period: ReportPeriod = Field(
        ...,
        description="Report period"
    )
    summary: Dict[str, Any] = Field(
        ...,
        description="Overall performance summary"
    )
    employee_performance: List[EmployeePerformanceDetail] = Field(
        ...,
        description="Detailed employee performance data"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


class EmployeeTransactionProcessingReport(BaseModel):
    """Schema for employee transaction processing statistics report."""
    
    report_type: str = Field(
        default="transaction_processing_statistics",
        description="Type of report"
    )
    period: ReportPeriod = Field(
        ...,
        description="Report period"
    )
    summary: Dict[str, Any] = Field(
        ...,
        description="Overall processing statistics"
    )
    employee_statistics: List[Dict[str, Any]] = Field(
        ...,
        description="Employee processing statistics"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


class WorkSessionMetrics(BaseModel):
    """Schema for work session metrics."""
    
    total_sessions: int = Field(
        ...,
        description="Total number of work sessions"
    )
    total_work_hours: float = Field(
        ...,
        description="Total work hours"
    )
    average_session_hours: float = Field(
        ...,
        description="Average session duration in hours"
    )
    longest_session_hours: float = Field(
        ...,
        description="Longest session duration in hours"
    )
    shortest_session_hours: Optional[float] = Field(
        None,
        description="Shortest session duration in hours"
    )
    total_work_days: int = Field(
        ...,
        description="Number of unique work days"
    )


class ProductivityMetrics(BaseModel):
    """Schema for productivity metrics."""
    
    transactions_per_hour: float = Field(
        ...,
        description="Average transactions processed per hour"
    )
    revenue_per_hour: float = Field(
        ...,
        description="Average revenue generated per hour"
    )
    items_per_hour: float = Field(
        ...,
        description="Average items processed per hour"
    )
    efficiency_score: float = Field(
        ...,
        description="Overall efficiency score (0-100)"
    )


class SessionDetail(BaseModel):
    """Schema for individual session details."""
    
    session_id: str = Field(
        ...,
        description="Session UUID"
    )
    login_time: Optional[str] = Field(
        None,
        description="Session login time"
    )
    logout_time: Optional[str] = Field(
        None,
        description="Session logout time"
    )
    duration_hours: float = Field(
        ...,
        description="Session duration in hours"
    )
    is_active: bool = Field(
        ...,
        description="Whether session is currently active"
    )


class EmployeeProductivityDetail(BaseModel):
    """Schema for detailed employee productivity information."""
    
    employee_id: str = Field(
        ...,
        description="Employee UUID"
    )
    employee_name: str = Field(
        ...,
        description="Employee full name"
    )
    employee_username: str = Field(
        ...,
        description="Employee username"
    )
    employee_role: str = Field(
        ...,
        description="Employee role"
    )
    work_sessions: WorkSessionMetrics = Field(
        ...,
        description="Work session metrics"
    )
    productivity_metrics: ProductivityMetrics = Field(
        ...,
        description="Productivity metrics"
    )
    session_details: List[SessionDetail] = Field(
        ...,
        description="Individual session details"
    )


class WorkSessionProductivityReport(BaseModel):
    """Schema for work session productivity report response."""
    
    report_type: str = Field(
        default="work_session_productivity",
        description="Type of report"
    )
    period: ReportPeriod = Field(
        ...,
        description="Report period"
    )
    summary: Dict[str, Any] = Field(
        ...,
        description="Overall productivity summary"
    )
    employee_productivity: List[EmployeeProductivityDetail] = Field(
        ...,
        description="Detailed employee productivity data"
    )
    generated_at: str = Field(
        ...,
        description="Report generation timestamp"
    )


# Request Schemas

class DateRangeRequest(BaseModel):
    """Schema for date range request parameters."""
    
    start_date: datetime = Field(
        ...,
        description="Start date for the report"
    )
    end_date: datetime = Field(
        ...,
        description="End date for the report"
    )
    
    @validator('end_date')
    def end_date_must_be_after_start_date(cls, v, values):
        if 'start_date' in values and v <= values['start_date']:
            raise ValueError('end_date must be after start_date')
        return v


class RevenueAnalysisRequest(DateRangeRequest):
    """Schema for revenue analysis request parameters."""
    
    group_by: str = Field(
        default="day",
        pattern="^(day|week|month)$",
        description="Grouping method for analysis"
    )


class InventoryReportFilters(BaseModel):
    """Schema for inventory report filter parameters."""
    
    category: Optional[str] = Field(
        None,
        description="Filter by product category"
    )
    low_stock_only: bool = Field(
        default=False,
        description="Only include products with low stock"
    )
    include_inactive: bool = Field(
        default=False,
        description="Include inactive products"
    )


class LowStockAlertsFilters(BaseModel):
    """Schema for low stock alerts filter parameters."""
    
    category: Optional[str] = Field(
        None,
        description="Filter by product category"
    )
    severity_threshold: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Threshold for critical low stock alerts"
    )


class StockMovementFilters(DateRangeRequest):
    """Schema for stock movement report filter parameters."""
    
    product_id: Optional[str] = Field(
        None,
        description="Filter by specific product"
    )
    movement_type: Optional[MovementType] = Field(
        None,
        description="Filter by movement type"
    )
    employee_id: Optional[str] = Field(
        None,
        description="Filter by employee"
    )