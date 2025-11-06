# Pydantic schemas for request/response validation

from app.schemas.product import (
    ProductBase,
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    ProductListResponse,
    ProductStockUpdate,
    ProductBarcodeSearch,
    ProductLowStockAlert
)

from app.schemas.employee import (
    EmployeeBase,
    EmployeeCreate,
    EmployeeUpdate,
    EmployeePasswordUpdate,
    EmployeeResponse,
    EmployeeListResponse,
    EmployeeLogin,
    EmployeeLoginResponse,
    EmployeePermissionUpdate,
    EmployeeRoleUpdate,
    EmployeeProfile,
    TokenData
)

from app.schemas.transaction import (
    TransactionItemBase,
    TransactionItemCreate,
    TransactionItemUpdate,
    TransactionItemResponse,
    TransactionBase,
    TransactionCreate,
    TransactionUpdate,
    TransactionComplete,
    TransactionResponse,
    TransactionListResponse,
    TransactionSummary,
    TransactionReceiptItem,
    TransactionReceipt,
    TransactionStats
)

from app.schemas.stock_movement import (
    StockMovementBase,
    StockMovementCreate,
    StockMovementSaleCreate,
    StockMovementRestockCreate,
    StockMovementAdjustmentCreate,
    StockMovementReturnCreate,
    StockMovementResponse,
    StockMovementListResponse,
    StockMovementSummary,
    StockMovementFilter
)

from app.schemas.employee_session import (
    EmployeeSessionBase,
    EmployeeSessionCreate,
    EmployeeSessionUpdate,
    EmployeeSessionResponse,
    EmployeeSessionListResponse,
    EmployeeSessionSummary,
    WorkSessionStats
)

from app.schemas.employee_activity import (
    EmployeeActivityBase,
    EmployeeActivityCreate,
    EmployeeActivityResponse,
    EmployeeActivityListResponse,
    ActivitySummary,
    ActivityFilter,
    SecurityAlert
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
    ReportPeriod,
    SalesReportSummary,
    TopSellingProduct,
    EmployeePerformanceSummary
)

__all__ = [
    # Product schemas
    "ProductBase",
    "ProductCreate", 
    "ProductUpdate",
    "ProductResponse",
    "ProductListResponse",
    "ProductStockUpdate",
    "ProductBarcodeSearch",
    "ProductLowStockAlert",
    
    # Employee schemas
    "EmployeeBase",
    "EmployeeCreate",
    "EmployeeUpdate", 
    "EmployeePasswordUpdate",
    "EmployeeResponse",
    "EmployeeListResponse",
    "EmployeeLogin",
    "EmployeeLoginResponse",
    "EmployeePermissionUpdate",
    "EmployeeRoleUpdate",
    "EmployeeProfile",
    "TokenData",
    
    # Transaction schemas
    "TransactionItemBase",
    "TransactionItemCreate",
    "TransactionItemUpdate",
    "TransactionItemResponse",
    "TransactionBase",
    "TransactionCreate",
    "TransactionUpdate",
    "TransactionComplete",
    "TransactionResponse",
    "TransactionListResponse",
    "TransactionSummary",
    "TransactionReceiptItem",
    "TransactionReceipt",
    "TransactionStats",
    
    # Stock Movement schemas
    "StockMovementBase",
    "StockMovementCreate",
    "StockMovementSaleCreate",
    "StockMovementRestockCreate",
    "StockMovementAdjustmentCreate",
    "StockMovementReturnCreate",
    "StockMovementResponse",
    "StockMovementListResponse",
    "StockMovementSummary",
    "StockMovementFilter",
    
    # Employee Session schemas
    "EmployeeSessionBase",
    "EmployeeSessionCreate",
    "EmployeeSessionUpdate",
    "EmployeeSessionResponse",
    "EmployeeSessionListResponse",
    "EmployeeSessionSummary",
    "WorkSessionStats",
    
    # Employee Activity schemas
    "EmployeeActivityBase",
    "EmployeeActivityCreate",
    "EmployeeActivityResponse",
    "EmployeeActivityListResponse",
    "ActivitySummary",
    "ActivityFilter",
    "SecurityAlert",
    
    # Reporting schemas
    "DailySalesReport",
    "WeeklySalesReport", 
    "MonthlySalesReport",
    "RevenueAnalysisReport",
    "InventoryStatusReport",
    "LowStockAlertsReport",
    "StockMovementHistoryReport",
    "EmployeeSalesPerformanceReport",
    "EmployeeTransactionProcessingReport",
    "ReportPeriod",
    "SalesReportSummary",
    "TopSellingProduct",
    "EmployeePerformanceSummary"
]