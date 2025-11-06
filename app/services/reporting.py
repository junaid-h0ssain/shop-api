"""
Reporting and analytics service for generating business intelligence reports.
"""

from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, asc, func, text
from fastapi import HTTPException, status
from decimal import Decimal
import uuid
from datetime import datetime, timezone, timedelta

from app.models.transaction import Transaction, TransactionItem, TransactionStatus
from app.models.product import Product
from app.models.stock_movement import StockMovement, MovementType
from app.models.employee import Employee


class SalesReportingService:
    """
    Service for generating sales reports and analytics.
    
    Provides daily, weekly, and monthly sales reports with revenue calculations
    and top-selling products analysis according to requirements 5.1, 5.2, 5.4.
    """
    
    def __init__(self, db: Session):
        """Initialize the sales reporting service with database session."""
        self.db = db
    
    def get_daily_sales_report(
        self,
        date: Optional[datetime] = None,
        employee_id: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Generate daily sales report for a specific date.
        
        Args:
            date: Date to generate report for (defaults to today)
            employee_id: Filter by specific employee
            
        Returns:
            Dict with daily sales data
        """
        if date is None:
            date = datetime.now(timezone.utc).date()
        else:
            date = date.date() if isinstance(date, datetime) else date
        
        # Define date range for the day
        start_date = datetime.combine(date, datetime.min.time()).replace(tzinfo=timezone.utc)
        end_date = start_date + timedelta(days=1)
        
        # Base query for completed transactions
        query = self.db.query(Transaction).filter(
            and_(
                Transaction.status == TransactionStatus.COMPLETED.value,
                Transaction.completed_at >= start_date,
                Transaction.completed_at < end_date
            )
        )
        
        if employee_id:
            query = query.filter(Transaction.employee_id == employee_id)
        
        transactions = query.all()
        
        # Calculate metrics
        total_transactions = len(transactions)
        total_revenue = sum(t.total_amount for t in transactions)
        total_items_sold = sum(t.get_item_count() for t in transactions)
        average_transaction_value = total_revenue / total_transactions if total_transactions > 0 else Decimal('0.00')
        
        # Calculate hourly breakdown
        hourly_sales = {}
        for hour in range(24):
            hourly_sales[f"{hour:02d}:00"] = {
                "transactions": 0,
                "revenue": Decimal('0.00'),
                "items": 0
            }
        
        for transaction in transactions:
            if transaction.completed_at:
                hour = transaction.completed_at.hour
                hour_key = f"{hour:02d}:00"
                hourly_sales[hour_key]["transactions"] += 1
                hourly_sales[hour_key]["revenue"] += transaction.total_amount
                hourly_sales[hour_key]["items"] += transaction.get_item_count()
        
        # Get top-selling products for the day
        top_products = self._get_top_selling_products_for_period(start_date, end_date, limit=10)
        
        # Get employee performance for the day
        employee_performance = self._get_employee_performance_for_period(start_date, end_date)
        
        return {
            "report_type": "daily_sales",
            "date": date.isoformat(),
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat()
            },
            "summary": {
                "total_transactions": total_transactions,
                "total_revenue": float(total_revenue),
                "total_items_sold": total_items_sold,
                "average_transaction_value": float(average_transaction_value)
            },
            "hourly_breakdown": hourly_sales,
            "top_products": top_products,
            "employee_performance": employee_performance,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    
    def get_weekly_sales_report(
        self,
        start_date: Optional[datetime] = None,
        employee_id: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Generate weekly sales report.
        
        Args:
            start_date: Start date of the week (defaults to current week)
            employee_id: Filter by specific employee
            
        Returns:
            Dict with weekly sales data
        """
        if start_date is None:
            # Get start of current week (Monday)
            today = datetime.now(timezone.utc).date()
            start_date = today - timedelta(days=today.weekday())
        else:
            start_date = start_date.date() if isinstance(start_date, datetime) else start_date
        
        # Define week range
        start_datetime = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc)
        end_datetime = start_datetime + timedelta(days=7)
        
        # Base query for completed transactions
        query = self.db.query(Transaction).filter(
            and_(
                Transaction.status == TransactionStatus.COMPLETED.value,
                Transaction.completed_at >= start_datetime,
                Transaction.completed_at < end_datetime
            )
        )
        
        if employee_id:
            query = query.filter(Transaction.employee_id == employee_id)
        
        transactions = query.all()
        
        # Calculate weekly metrics
        total_transactions = len(transactions)
        total_revenue = sum(t.total_amount for t in transactions)
        total_items_sold = sum(t.get_item_count() for t in transactions)
        average_transaction_value = total_revenue / total_transactions if total_transactions > 0 else Decimal('0.00')
        
        # Calculate daily breakdown for the week
        daily_sales = {}
        for i in range(7):
            day_date = start_date + timedelta(days=i)
            day_name = day_date.strftime("%A")
            daily_sales[day_name] = {
                "date": day_date.isoformat(),
                "transactions": 0,
                "revenue": Decimal('0.00'),
                "items": 0
            }
        
        for transaction in transactions:
            if transaction.completed_at:
                day_name = transaction.completed_at.strftime("%A")
                if day_name in daily_sales:
                    daily_sales[day_name]["transactions"] += 1
                    daily_sales[day_name]["revenue"] += transaction.total_amount
                    daily_sales[day_name]["items"] += transaction.get_item_count()
        
        # Convert Decimal to float for JSON serialization
        for day_data in daily_sales.values():
            day_data["revenue"] = float(day_data["revenue"])
        
        # Get top-selling products for the week
        top_products = self._get_top_selling_products_for_period(start_datetime, end_datetime, limit=15)
        
        # Get employee performance for the week
        employee_performance = self._get_employee_performance_for_period(start_datetime, end_datetime)
        
        return {
            "report_type": "weekly_sales",
            "week_start": start_date.isoformat(),
            "period": {
                "start": start_datetime.isoformat(),
                "end": end_datetime.isoformat()
            },
            "summary": {
                "total_transactions": total_transactions,
                "total_revenue": float(total_revenue),
                "total_items_sold": total_items_sold,
                "average_transaction_value": float(average_transaction_value)
            },
            "daily_breakdown": daily_sales,
            "top_products": top_products,
            "employee_performance": employee_performance,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    
    def get_monthly_sales_report(
        self,
        year: Optional[int] = None,
        month: Optional[int] = None,
        employee_id: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Generate monthly sales report.
        
        Args:
            year: Year for the report (defaults to current year)
            month: Month for the report (defaults to current month)
            employee_id: Filter by specific employee
            
        Returns:
            Dict with monthly sales data
        """
        now = datetime.now(timezone.utc)
        if year is None:
            year = now.year
        if month is None:
            month = now.month
        
        # Define month range
        start_date = datetime(year, month, 1, tzinfo=timezone.utc)
        if month == 12:
            end_date = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
        else:
            end_date = datetime(year, month + 1, 1, tzinfo=timezone.utc)
        
        # Base query for completed transactions
        query = self.db.query(Transaction).filter(
            and_(
                Transaction.status == TransactionStatus.COMPLETED.value,
                Transaction.completed_at >= start_date,
                Transaction.completed_at < end_date
            )
        )
        
        if employee_id:
            query = query.filter(Transaction.employee_id == employee_id)
        
        transactions = query.all()
        
        # Calculate monthly metrics
        total_transactions = len(transactions)
        total_revenue = sum(t.total_amount for t in transactions)
        total_items_sold = sum(t.get_item_count() for t in transactions)
        average_transaction_value = total_revenue / total_transactions if total_transactions > 0 else Decimal('0.00')
        
        # Calculate weekly breakdown for the month
        weekly_sales = {}
        current_date = start_date.date()
        week_number = 1
        
        while current_date < end_date.date():
            week_start = current_date
            week_end = min(current_date + timedelta(days=6), end_date.date() - timedelta(days=1))
            
            week_key = f"Week {week_number}"
            weekly_sales[week_key] = {
                "start_date": week_start.isoformat(),
                "end_date": week_end.isoformat(),
                "transactions": 0,
                "revenue": Decimal('0.00'),
                "items": 0
            }
            
            current_date = week_end + timedelta(days=1)
            week_number += 1
        
        # Populate weekly data
        for transaction in transactions:
            if transaction.completed_at:
                transaction_date = transaction.completed_at.date()
                
                # Find which week this transaction belongs to
                current_date = start_date.date()
                week_number = 1
                
                while current_date < end_date.date():
                    week_start = current_date
                    week_end = min(current_date + timedelta(days=6), end_date.date() - timedelta(days=1))
                    
                    if week_start <= transaction_date <= week_end:
                        week_key = f"Week {week_number}"
                        if week_key in weekly_sales:
                            weekly_sales[week_key]["transactions"] += 1
                            weekly_sales[week_key]["revenue"] += transaction.total_amount
                            weekly_sales[week_key]["items"] += transaction.get_item_count()
                        break
                    
                    current_date = week_end + timedelta(days=1)
                    week_number += 1
        
        # Convert Decimal to float for JSON serialization
        for week_data in weekly_sales.values():
            week_data["revenue"] = float(week_data["revenue"])
        
        # Get top-selling products for the month
        top_products = self._get_top_selling_products_for_period(start_date, end_date, limit=20)
        
        # Get employee performance for the month
        employee_performance = self._get_employee_performance_for_period(start_date, end_date)
        
        return {
            "report_type": "monthly_sales",
            "year": year,
            "month": month,
            "month_name": start_date.strftime("%B"),
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat()
            },
            "summary": {
                "total_transactions": total_transactions,
                "total_revenue": float(total_revenue),
                "total_items_sold": total_items_sold,
                "average_transaction_value": float(average_transaction_value)
            },
            "weekly_breakdown": weekly_sales,
            "top_products": top_products,
            "employee_performance": employee_performance,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    
    def _get_top_selling_products_for_period(
        self,
        start_date: datetime,
        end_date: datetime,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Get top-selling products for a specific period.
        
        Args:
            start_date: Period start date
            end_date: Period end date
            limit: Maximum number of products to return
            
        Returns:
            List of top-selling products with sales data
        """
        # Query to get product sales data
        query = self.db.query(
            TransactionItem.product_id,
            TransactionItem.barcode,
            TransactionItem.name,
            func.sum(TransactionItem.quantity).label('total_quantity'),
            func.sum(TransactionItem.total_price).label('total_revenue'),
            func.count(TransactionItem.id).label('transaction_count'),
            func.avg(TransactionItem.unit_price).label('average_price')
        ).join(
            Transaction, TransactionItem.transaction_id == Transaction.id
        ).filter(
            and_(
                Transaction.status == TransactionStatus.COMPLETED.value,
                Transaction.completed_at >= start_date,
                Transaction.completed_at < end_date
            )
        ).group_by(
            TransactionItem.product_id,
            TransactionItem.barcode,
            TransactionItem.name
        ).order_by(
            desc('total_quantity')
        ).limit(limit)
        
        results = query.all()
        
        top_products = []
        for result in results:
            top_products.append({
                "product_id": str(result.product_id),
                "barcode": result.barcode,
                "name": result.name,
                "total_quantity_sold": result.total_quantity,
                "total_revenue": float(result.total_revenue),
                "transaction_count": result.transaction_count,
                "average_price": float(result.average_price)
            })
        
        return top_products
    
    def _get_employee_performance_for_period(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """
        Get employee performance data for a specific period.
        
        Args:
            start_date: Period start date
            end_date: Period end date
            
        Returns:
            List of employee performance data
        """
        # Query to get employee performance data
        query = self.db.query(
            Transaction.employee_id,
            func.count(Transaction.id).label('transaction_count'),
            func.sum(Transaction.total_amount).label('total_revenue'),
            func.sum(
                self.db.query(func.sum(TransactionItem.quantity))
                .filter(TransactionItem.transaction_id == Transaction.id)
                .scalar_subquery()
            ).label('total_items_sold'),
            func.avg(Transaction.total_amount).label('average_transaction_value')
        ).filter(
            and_(
                Transaction.status == TransactionStatus.COMPLETED.value,
                Transaction.completed_at >= start_date,
                Transaction.completed_at < end_date
            )
        ).group_by(
            Transaction.employee_id
        ).order_by(
            desc('total_revenue')
        )
        
        results = query.all()
        
        employee_performance = []
        for result in results:
            # Get employee details
            employee = self.db.query(Employee).filter(
                Employee.id == result.employee_id
            ).first()
            
            employee_name = "Unknown Employee"
            employee_username = "unknown"
            
            if employee:
                employee_name = f"{employee.first_name} {employee.last_name}"
                employee_username = employee.username
            
            employee_performance.append({
                "employee_id": str(result.employee_id),
                "employee_name": employee_name,
                "employee_username": employee_username,
                "transaction_count": result.transaction_count,
                "total_revenue": float(result.total_revenue or 0),
                "total_items_sold": result.total_items_sold or 0,
                "average_transaction_value": float(result.average_transaction_value or 0)
            })
        
        return employee_performance
    
    def get_revenue_analysis(
        self,
        start_date: datetime,
        end_date: datetime,
        group_by: str = "day"  # day, week, month
    ) -> Dict[str, Any]:
        """
        Get detailed revenue analysis for a period with flexible grouping.
        
        Args:
            start_date: Analysis start date
            end_date: Analysis end date
            group_by: Grouping method (day, week, month)
            
        Returns:
            Dict with revenue analysis data
        """
        # Base query for completed transactions
        query = self.db.query(Transaction).filter(
            and_(
                Transaction.status == TransactionStatus.COMPLETED.value,
                Transaction.completed_at >= start_date,
                Transaction.completed_at < end_date
            )
        )
        
        transactions = query.all()
        
        # Calculate overall metrics
        total_transactions = len(transactions)
        total_revenue = sum(t.total_amount for t in transactions)
        total_tax = sum(t.tax_amount for t in transactions)
        total_subtotal = sum(t.subtotal for t in transactions)
        
        # Group transactions by specified period
        grouped_data = {}
        
        for transaction in transactions:
            if not transaction.completed_at:
                continue
            
            # Determine grouping key
            if group_by == "day":
                key = transaction.completed_at.date().isoformat()
            elif group_by == "week":
                # Get Monday of the week
                monday = transaction.completed_at.date() - timedelta(days=transaction.completed_at.weekday())
                key = f"Week of {monday.isoformat()}"
            elif group_by == "month":
                key = transaction.completed_at.strftime("%Y-%m")
            else:
                key = "all"
            
            if key not in grouped_data:
                grouped_data[key] = {
                    "transactions": 0,
                    "revenue": Decimal('0.00'),
                    "tax": Decimal('0.00'),
                    "subtotal": Decimal('0.00'),
                    "items": 0
                }
            
            grouped_data[key]["transactions"] += 1
            grouped_data[key]["revenue"] += transaction.total_amount
            grouped_data[key]["tax"] += transaction.tax_amount
            grouped_data[key]["subtotal"] += transaction.subtotal
            grouped_data[key]["items"] += transaction.get_item_count()
        
        # Convert to list and sort
        revenue_breakdown = []
        for period, data in sorted(grouped_data.items()):
            revenue_breakdown.append({
                "period": period,
                "transactions": data["transactions"],
                "revenue": float(data["revenue"]),
                "tax": float(data["tax"]),
                "subtotal": float(data["subtotal"]),
                "items": data["items"],
                "average_transaction_value": float(data["revenue"] / data["transactions"]) if data["transactions"] > 0 else 0.0
            })
        
        return {
            "analysis_type": "revenue_analysis",
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "group_by": group_by
            },
            "summary": {
                "total_transactions": total_transactions,
                "total_revenue": float(total_revenue),
                "total_tax": float(total_tax),
                "total_subtotal": float(total_subtotal),
                "average_transaction_value": float(total_revenue / total_transactions) if total_transactions > 0 else 0.0
            },
            "revenue_breakdown": revenue_breakdown,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }

class InventoryReportingService:
    """
    Service for generating inventory reports and analytics.
    
    Provides current inventory status, low stock alerts, and stock movement
    history reports according to requirements 5.3, 5.5, 1.3.
    """
    
    def __init__(self, db: Session):
        """Initialize the inventory reporting service with database session."""
        self.db = db
    
    def get_inventory_status_report(
        self,
        category: Optional[str] = None,
        low_stock_only: bool = False,
        include_inactive: bool = False
    ) -> Dict[str, Any]:
        """
        Generate current inventory status report.
        
        Args:
            category: Filter by product category
            low_stock_only: Only include products with low stock
            include_inactive: Include inactive products
            
        Returns:
            Dict with inventory status data
        """
        # Base query for products
        query = self.db.query(Product)
        
        if not include_inactive:
            query = query.filter(Product.is_active == True)
        
        if category:
            query = query.filter(Product.category == category)
        
        if low_stock_only:
            query = query.filter(Product.stock_quantity <= Product.min_stock_level)
        
        products = query.all()
        
        # Calculate inventory metrics
        total_products = len(products)
        total_stock_value = sum(p.stock_quantity * p.cost for p in products)
        total_retail_value = sum(p.stock_quantity * p.price for p in products)
        total_items_in_stock = sum(p.stock_quantity for p in products)
        
        # Categorize products by stock status
        in_stock = [p for p in products if p.stock_quantity > p.min_stock_level]
        low_stock = [p for p in products if 0 < p.stock_quantity <= p.min_stock_level]
        out_of_stock = [p for p in products if p.stock_quantity == 0]
        
        # Calculate category breakdown
        category_breakdown = {}
        for product in products:
            cat = product.category
            if cat not in category_breakdown:
                category_breakdown[cat] = {
                    "product_count": 0,
                    "total_items": 0,
                    "stock_value": Decimal('0.00'),
                    "retail_value": Decimal('0.00'),
                    "low_stock_count": 0,
                    "out_of_stock_count": 0
                }
            
            category_breakdown[cat]["product_count"] += 1
            category_breakdown[cat]["total_items"] += product.stock_quantity
            category_breakdown[cat]["stock_value"] += product.stock_quantity * product.cost
            category_breakdown[cat]["retail_value"] += product.stock_quantity * product.price
            
            if product.stock_quantity == 0:
                category_breakdown[cat]["out_of_stock_count"] += 1
            elif product.stock_quantity <= product.min_stock_level:
                category_breakdown[cat]["low_stock_count"] += 1
        
        # Convert Decimal to float for JSON serialization
        for cat_data in category_breakdown.values():
            cat_data["stock_value"] = float(cat_data["stock_value"])
            cat_data["retail_value"] = float(cat_data["retail_value"])
        
        # Prepare product details
        product_details = []
        for product in products:
            stock_status = "in_stock"
            if product.stock_quantity == 0:
                stock_status = "out_of_stock"
            elif product.stock_quantity <= product.min_stock_level:
                stock_status = "low_stock"
            
            product_details.append({
                "product_id": str(product.id),
                "barcode": product.barcode,
                "name": product.name,
                "category": product.category,
                "current_stock": product.stock_quantity,
                "min_stock_level": product.min_stock_level,
                "stock_status": stock_status,
                "unit_cost": float(product.cost),
                "unit_price": float(product.price),
                "stock_value": float(product.stock_quantity * product.cost),
                "retail_value": float(product.stock_quantity * product.price),
                "is_active": product.is_active
            })
        
        return {
            "report_type": "inventory_status",
            "filters": {
                "category": category,
                "low_stock_only": low_stock_only,
                "include_inactive": include_inactive
            },
            "summary": {
                "total_products": total_products,
                "total_items_in_stock": total_items_in_stock,
                "total_stock_value": float(total_stock_value),
                "total_retail_value": float(total_retail_value),
                "in_stock_count": len(in_stock),
                "low_stock_count": len(low_stock),
                "out_of_stock_count": len(out_of_stock)
            },
            "category_breakdown": category_breakdown,
            "products": product_details,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    
    def get_low_stock_alerts_report(
        self,
        category: Optional[str] = None,
        severity_threshold: float = 0.5
    ) -> Dict[str, Any]:
        """
        Generate low stock alerts and reorder recommendations.
        
        Args:
            category: Filter by product category
            severity_threshold: Threshold for critical low stock (as ratio of min_stock_level)
            
        Returns:
            Dict with low stock alerts and recommendations
        """
        # Query for products with low stock
        query = self.db.query(Product).filter(
            and_(
                Product.is_active == True,
                Product.stock_quantity <= Product.min_stock_level
            )
        )
        
        if category:
            query = query.filter(Product.category == category)
        
        low_stock_products = query.all()
        
        # Categorize by severity
        critical_alerts = []
        warning_alerts = []
        
        for product in low_stock_products:
            # Calculate severity based on how far below minimum stock
            if product.min_stock_level > 0:
                severity_ratio = product.stock_quantity / product.min_stock_level
            else:
                severity_ratio = 1.0 if product.stock_quantity > 0 else 0.0
            
            # Calculate suggested reorder quantity (simple algorithm)
            # Reorder to 2x minimum stock level or current stock + 50, whichever is higher
            suggested_reorder = max(
                product.min_stock_level * 2 - product.stock_quantity,
                50
            )
            
            alert_data = {
                "product_id": str(product.id),
                "barcode": product.barcode,
                "name": product.name,
                "category": product.category,
                "current_stock": product.stock_quantity,
                "min_stock_level": product.min_stock_level,
                "severity_ratio": round(severity_ratio, 2),
                "days_until_stockout": self._estimate_days_until_stockout(product.id),
                "suggested_reorder_quantity": suggested_reorder,
                "estimated_reorder_cost": float(suggested_reorder * product.cost),
                "unit_cost": float(product.cost),
                "unit_price": float(product.price)
            }
            
            if severity_ratio <= severity_threshold:
                critical_alerts.append(alert_data)
            else:
                warning_alerts.append(alert_data)
        
        # Sort by severity (most critical first)
        critical_alerts.sort(key=lambda x: x["severity_ratio"])
        warning_alerts.sort(key=lambda x: x["severity_ratio"])
        
        # Calculate total reorder costs
        total_critical_cost = sum(alert["estimated_reorder_cost"] for alert in critical_alerts)
        total_warning_cost = sum(alert["estimated_reorder_cost"] for alert in warning_alerts)
        
        return {
            "report_type": "low_stock_alerts",
            "filters": {
                "category": category,
                "severity_threshold": severity_threshold
            },
            "summary": {
                "total_low_stock_products": len(low_stock_products),
                "critical_alerts_count": len(critical_alerts),
                "warning_alerts_count": len(warning_alerts),
                "total_critical_reorder_cost": total_critical_cost,
                "total_warning_reorder_cost": total_warning_cost,
                "total_estimated_reorder_cost": total_critical_cost + total_warning_cost
            },
            "critical_alerts": critical_alerts,
            "warning_alerts": warning_alerts,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    
    def get_stock_movement_history_report(
        self,
        start_date: datetime,
        end_date: datetime,
        product_id: Optional[uuid.UUID] = None,
        movement_type: Optional[MovementType] = None,
        employee_id: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Generate stock movement history report.
        
        Args:
            start_date: Report start date
            end_date: Report end date
            product_id: Filter by specific product
            movement_type: Filter by movement type
            employee_id: Filter by employee
            
        Returns:
            Dict with stock movement history
        """
        # Base query for stock movements
        query = self.db.query(StockMovement).filter(
            and_(
                StockMovement.created_at >= start_date,
                StockMovement.created_at < end_date
            )
        )
        
        if product_id:
            query = query.filter(StockMovement.product_id == product_id)
        
        if movement_type:
            query = query.filter(StockMovement.type == movement_type.value)
        
        if employee_id:
            query = query.filter(StockMovement.employee_id == employee_id)
        
        movements = query.order_by(desc(StockMovement.created_at)).all()
        
        # Calculate summary statistics
        total_movements = len(movements)
        
        # Group by movement type
        movement_summary = {}
        for movement_type_enum in MovementType:
            movement_summary[movement_type_enum.value] = {
                "count": 0,
                "total_quantity": 0,
                "net_change": 0
            }
        
        # Group by product
        product_summary = {}
        
        for movement in movements:
            # Update movement type summary
            movement_summary[movement.type]["count"] += 1
            movement_summary[movement.type]["total_quantity"] += abs(movement.quantity)
            
            # Net change calculation (positive for increases, negative for decreases)
            if movement.type in [MovementType.RESTOCK.value, MovementType.RETURN.value]:
                movement_summary[movement.type]["net_change"] += movement.quantity
            else:  # SALE, ADJUSTMENT (assuming negative adjustments)
                movement_summary[movement.type]["net_change"] += movement.quantity
            
            # Update product summary
            product_key = str(movement.product_id)
            if product_key not in product_summary:
                # Get product details
                product = self.db.query(Product).filter(Product.id == movement.product_id).first()
                product_name = product.name if product else "Unknown Product"
                product_barcode = product.barcode if product else "Unknown"
                
                product_summary[product_key] = {
                    "product_id": product_key,
                    "product_name": product_name,
                    "product_barcode": product_barcode,
                    "movement_count": 0,
                    "total_quantity_moved": 0,
                    "net_stock_change": 0,
                    "final_stock_level": product.stock_quantity if product else 0
                }
            
            product_summary[product_key]["movement_count"] += 1
            product_summary[product_key]["total_quantity_moved"] += abs(movement.quantity)
            product_summary[product_key]["net_stock_change"] += movement.quantity
        
        # Prepare detailed movement records
        movement_records = []
        for movement in movements:
            # Get product and employee details
            product = self.db.query(Product).filter(Product.id == movement.product_id).first()
            employee = None
            if movement.employee_id:
                employee = self.db.query(Employee).filter(Employee.id == movement.employee_id).first()
            
            movement_records.append({
                "movement_id": str(movement.id),
                "product_id": str(movement.product_id),
                "product_name": product.name if product else "Unknown Product",
                "product_barcode": product.barcode if product else "Unknown",
                "movement_type": movement.type,
                "quantity": movement.quantity,
                "previous_stock": movement.previous_stock,
                "new_stock": movement.new_stock,
                "employee_id": str(movement.employee_id) if movement.employee_id else None,
                "employee_name": f"{employee.first_name} {employee.last_name}" if employee else "System",
                "transaction_id": str(movement.transaction_id) if movement.transaction_id else None,
                "reason": movement.reason,
                "created_at": movement.created_at.isoformat()
            })
        
        return {
            "report_type": "stock_movement_history",
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat()
            },
            "filters": {
                "product_id": str(product_id) if product_id else None,
                "movement_type": movement_type.value if movement_type else None,
                "employee_id": str(employee_id) if employee_id else None
            },
            "summary": {
                "total_movements": total_movements,
                "movement_type_breakdown": movement_summary,
                "products_affected": len(product_summary)
            },
            "product_summary": list(product_summary.values()),
            "movement_records": movement_records,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    
    def _estimate_days_until_stockout(self, product_id: uuid.UUID) -> Optional[int]:
        """
        Estimate days until product stockout based on recent sales velocity.
        
        Args:
            product_id: Product UUID
            
        Returns:
            Estimated days until stockout, or None if cannot estimate
        """
        # Get product current stock
        product = self.db.query(Product).filter(Product.id == product_id).first()
        if not product or product.stock_quantity <= 0:
            return 0
        
        # Calculate average daily sales over last 30 days
        thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
        
        # Get sales movements for this product
        sales_query = self.db.query(func.sum(StockMovement.quantity)).filter(
            and_(
                StockMovement.product_id == product_id,
                StockMovement.type == MovementType.SALE.value,
                StockMovement.created_at >= thirty_days_ago
            )
        )
        
        total_sold = sales_query.scalar() or 0
        
        if total_sold <= 0:
            return None  # No sales history to base estimate on
        
        # Calculate daily average (absolute value since sales are negative quantities)
        daily_average = abs(total_sold) / 30
        
        if daily_average <= 0:
            return None
        
        # Estimate days until stockout
        days_until_stockout = int(product.stock_quantity / daily_average)
        
        return max(0, days_until_stockout)


class EmployeePerformanceReportingService:
    """
    Service for generating employee performance reports.
    
    Provides employee sales performance metrics, transaction processing statistics,
    and work session productivity reports according to requirements 5.1, 5.2.
    """
    
    def __init__(self, db: Session):
        """Initialize the employee performance reporting service with database session."""
        self.db = db
    
    def get_employee_sales_performance_report(
        self,
        start_date: datetime,
        end_date: datetime,
        employee_id: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Generate employee sales performance report.
        
        Args:
            start_date: Report start date
            end_date: Report end date
            employee_id: Filter by specific employee
            
        Returns:
            Dict with employee performance data
        """
        # Base query for completed transactions
        query = self.db.query(Transaction).filter(
            and_(
                Transaction.status == TransactionStatus.COMPLETED.value,
                Transaction.completed_at >= start_date,
                Transaction.completed_at < end_date
            )
        )
        
        if employee_id:
            query = query.filter(Transaction.employee_id == employee_id)
        
        transactions = query.all()
        
        # Group transactions by employee
        employee_performance = {}
        
        for transaction in transactions:
            emp_id = str(transaction.employee_id)
            
            if emp_id not in employee_performance:
                # Get employee details
                employee = self.db.query(Employee).filter(
                    Employee.id == transaction.employee_id
                ).first()
                
                employee_performance[emp_id] = {
                    "employee_id": emp_id,
                    "employee_name": f"{employee.first_name} {employee.last_name}" if employee else "Unknown",
                    "employee_username": employee.username if employee else "unknown",
                    "employee_role": employee.role.value if employee else "unknown",
                    "transactions": [],
                    "metrics": {
                        "total_transactions": 0,
                        "total_revenue": Decimal('0.00'),
                        "total_items_sold": 0,
                        "average_transaction_value": Decimal('0.00'),
                        "largest_transaction": Decimal('0.00'),
                        "smallest_transaction": None,
                        "total_tax_collected": Decimal('0.00')
                    }
                }
            
            # Add transaction to employee's record
            employee_performance[emp_id]["transactions"].append({
                "transaction_id": str(transaction.id),
                "total_amount": float(transaction.total_amount),
                "item_count": transaction.get_item_count(),
                "completed_at": transaction.completed_at.isoformat() if transaction.completed_at else None
            })
            
            # Update metrics
            metrics = employee_performance[emp_id]["metrics"]
            metrics["total_transactions"] += 1
            metrics["total_revenue"] += transaction.total_amount
            metrics["total_items_sold"] += transaction.get_item_count()
            metrics["total_tax_collected"] += transaction.tax_amount
            
            # Update largest transaction
            if transaction.total_amount > metrics["largest_transaction"]:
                metrics["largest_transaction"] = transaction.total_amount
            
            # Update smallest transaction
            if metrics["smallest_transaction"] is None or transaction.total_amount < metrics["smallest_transaction"]:
                metrics["smallest_transaction"] = transaction.total_amount
        
        # Calculate averages and convert to serializable format
        performance_list = []
        for emp_data in employee_performance.values():
            metrics = emp_data["metrics"]
            
            if metrics["total_transactions"] > 0:
                metrics["average_transaction_value"] = metrics["total_revenue"] / metrics["total_transactions"]
            
            # Convert Decimal to float for JSON serialization
            metrics["total_revenue"] = float(metrics["total_revenue"])
            metrics["average_transaction_value"] = float(metrics["average_transaction_value"])
            metrics["largest_transaction"] = float(metrics["largest_transaction"])
            metrics["smallest_transaction"] = float(metrics["smallest_transaction"]) if metrics["smallest_transaction"] else 0.0
            metrics["total_tax_collected"] = float(metrics["total_tax_collected"])
            
            performance_list.append(emp_data)
        
        # Sort by total revenue (descending)
        performance_list.sort(key=lambda x: x["metrics"]["total_revenue"], reverse=True)
        
        # Calculate overall summary
        total_transactions = sum(emp["metrics"]["total_transactions"] for emp in performance_list)
        total_revenue = sum(emp["metrics"]["total_revenue"] for emp in performance_list)
        total_items_sold = sum(emp["metrics"]["total_items_sold"] for emp in performance_list)
        
        return {
            "report_type": "employee_sales_performance",
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat()
            },
            "summary": {
                "total_employees": len(performance_list),
                "total_transactions": total_transactions,
                "total_revenue": total_revenue,
                "total_items_sold": total_items_sold,
                "average_revenue_per_employee": total_revenue / len(performance_list) if performance_list else 0.0
            },
            "employee_performance": performance_list,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    
    def get_transaction_processing_statistics(
        self,
        start_date: datetime,
        end_date: datetime,
        employee_id: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Generate transaction processing statistics report.
        
        Args:
            start_date: Report start date
            end_date: Report end date
            employee_id: Filter by specific employee
            
        Returns:
            Dict with transaction processing statistics
        """
        # Query for all transactions in period (all statuses)
        query = self.db.query(Transaction).filter(
            and_(
                Transaction.created_at >= start_date,
                Transaction.created_at < end_date
            )
        )
        
        if employee_id:
            query = query.filter(Transaction.employee_id == employee_id)
        
        transactions = query.all()
        
        # Group by employee and calculate statistics
        employee_stats = {}
        
        for transaction in transactions:
            emp_id = str(transaction.employee_id)
            
            if emp_id not in employee_stats:
                # Get employee details
                employee = self.db.query(Employee).filter(
                    Employee.id == transaction.employee_id
                ).first()
                
                employee_stats[emp_id] = {
                    "employee_id": emp_id,
                    "employee_name": f"{employee.first_name} {employee.last_name}" if employee else "Unknown",
                    "employee_username": employee.username if employee else "unknown",
                    "statistics": {
                        "total_transactions_created": 0,
                        "completed_transactions": 0,
                        "voided_transactions": 0,
                        "pending_transactions": 0,
                        "completion_rate": 0.0,
                        "void_rate": 0.0,
                        "average_processing_time_minutes": 0.0,
                        "fastest_transaction_minutes": None,
                        "slowest_transaction_minutes": None
                    },
                    "processing_times": []
                }
            
            stats = employee_stats[emp_id]["statistics"]
            stats["total_transactions_created"] += 1
            
            # Count by status
            if transaction.status == TransactionStatus.COMPLETED.value:
                stats["completed_transactions"] += 1
                
                # Calculate processing time if completed
                if transaction.completed_at and transaction.created_at:
                    processing_time = (transaction.completed_at - transaction.created_at).total_seconds() / 60
                    employee_stats[emp_id]["processing_times"].append(processing_time)
                    
                    if stats["fastest_transaction_minutes"] is None or processing_time < stats["fastest_transaction_minutes"]:
                        stats["fastest_transaction_minutes"] = processing_time
                    
                    if stats["slowest_transaction_minutes"] is None or processing_time > stats["slowest_transaction_minutes"]:
                        stats["slowest_transaction_minutes"] = processing_time
                        
            elif transaction.status == TransactionStatus.VOIDED.value:
                stats["voided_transactions"] += 1
            elif transaction.status == TransactionStatus.PENDING.value:
                stats["pending_transactions"] += 1
        
        # Calculate rates and averages
        stats_list = []
        for emp_data in employee_stats.values():
            stats = emp_data["statistics"]
            processing_times = emp_data["processing_times"]
            
            # Calculate rates
            if stats["total_transactions_created"] > 0:
                stats["completion_rate"] = (stats["completed_transactions"] / stats["total_transactions_created"]) * 100
                stats["void_rate"] = (stats["voided_transactions"] / stats["total_transactions_created"]) * 100
            
            # Calculate average processing time
            if processing_times:
                stats["average_processing_time_minutes"] = sum(processing_times) / len(processing_times)
            
            # Round values for readability
            stats["completion_rate"] = round(stats["completion_rate"], 2)
            stats["void_rate"] = round(stats["void_rate"], 2)
            stats["average_processing_time_minutes"] = round(stats["average_processing_time_minutes"], 2)
            
            if stats["fastest_transaction_minutes"]:
                stats["fastest_transaction_minutes"] = round(stats["fastest_transaction_minutes"], 2)
            if stats["slowest_transaction_minutes"]:
                stats["slowest_transaction_minutes"] = round(stats["slowest_transaction_minutes"], 2)
            
            # Remove processing_times from output (internal use only)
            del emp_data["processing_times"]
            stats_list.append(emp_data)
        
        # Sort by completion rate (descending)
        stats_list.sort(key=lambda x: x["statistics"]["completion_rate"], reverse=True)
        
        # Calculate overall statistics
        total_created = sum(emp["statistics"]["total_transactions_created"] for emp in stats_list)
        total_completed = sum(emp["statistics"]["completed_transactions"] for emp in stats_list)
        total_voided = sum(emp["statistics"]["voided_transactions"] for emp in stats_list)
        total_pending = sum(emp["statistics"]["pending_transactions"] for emp in stats_list)
        
        overall_completion_rate = (total_completed / total_created * 100) if total_created > 0 else 0.0
        overall_void_rate = (total_voided / total_created * 100) if total_created > 0 else 0.0
        
        return {
            "report_type": "transaction_processing_statistics",
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat()
            },
            "summary": {
                "total_employees": len(stats_list),
                "total_transactions_created": total_created,
                "total_completed": total_completed,
                "total_voided": total_voided,
                "total_pending": total_pending,
                "overall_completion_rate": round(overall_completion_rate, 2),
                "overall_void_rate": round(overall_void_rate, 2)
            },
            "employee_statistics": stats_list,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    
    def get_work_session_productivity_report(
        self,
        start_date: datetime,
        end_date: datetime,
        employee_id: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Generate work session and productivity report.
        
        Args:
            start_date: Report start date
            end_date: Report end date
            employee_id: Filter by specific employee
            
        Returns:
            Dict with work session productivity data
        """
        from app.models.employee_session import EmployeeSession
        
        # Query for employee sessions in the period
        session_query = self.db.query(EmployeeSession).filter(
            and_(
                EmployeeSession.login_time >= start_date,
                EmployeeSession.login_time < end_date
            )
        )
        
        if employee_id:
            session_query = session_query.filter(EmployeeSession.employee_id == employee_id)
        
        sessions = session_query.all()
        
        # Query for transactions in the same period
        transaction_query = self.db.query(Transaction).filter(
            and_(
                Transaction.created_at >= start_date,
                Transaction.created_at < end_date
            )
        )
        
        if employee_id:
            transaction_query = transaction_query.filter(Transaction.employee_id == employee_id)
        
        transactions = transaction_query.all()
        
        # Group data by employee
        employee_productivity = {}
        
        # Process sessions
        for session in sessions:
            emp_id = str(session.employee_id)
            
            if emp_id not in employee_productivity:
                # Get employee details
                employee = self.db.query(Employee).filter(
                    Employee.id == session.employee_id
                ).first()
                
                employee_productivity[emp_id] = {
                    "employee_id": emp_id,
                    "employee_name": f"{employee.first_name} {employee.last_name}" if employee else "Unknown",
                    "employee_username": employee.username if employee else "unknown",
                    "employee_role": employee.role.value if employee else "unknown",
                    "work_sessions": {
                        "total_sessions": 0,
                        "total_work_hours": 0.0,
                        "average_session_hours": 0.0,
                        "longest_session_hours": 0.0,
                        "shortest_session_hours": None,
                        "total_work_days": 0
                    },
                    "productivity_metrics": {
                        "transactions_per_hour": 0.0,
                        "revenue_per_hour": 0.0,
                        "items_per_hour": 0.0,
                        "efficiency_score": 0.0
                    },
                    "session_details": []
                }
            
            emp_data = employee_productivity[emp_id]
            
            # Calculate session duration in hours
            session_hours = 0.0
            if session.session_duration_seconds:
                session_hours = session.session_duration_seconds / 3600
            
            # Update work session metrics
            emp_data["work_sessions"]["total_sessions"] += 1
            emp_data["work_sessions"]["total_work_hours"] += session_hours
            
            if session_hours > emp_data["work_sessions"]["longest_session_hours"]:
                emp_data["work_sessions"]["longest_session_hours"] = session_hours
            
            if (emp_data["work_sessions"]["shortest_session_hours"] is None or 
                session_hours < emp_data["work_sessions"]["shortest_session_hours"]):
                emp_data["work_sessions"]["shortest_session_hours"] = session_hours
            
            # Add session details
            emp_data["session_details"].append({
                "session_id": str(session.id),
                "login_time": session.login_time.isoformat() if session.login_time else None,
                "logout_time": session.logout_time.isoformat() if session.logout_time else None,
                "duration_hours": round(session_hours, 2),
                "is_active": session.is_active
            })
        
        # Process transactions for productivity metrics
        for transaction in transactions:
            emp_id = str(transaction.employee_id)
            
            if emp_id in employee_productivity:
                # These will be calculated after processing all data
                pass
        
        # Calculate final metrics for each employee
        productivity_list = []
        for emp_data in employee_productivity.values():
            work_sessions = emp_data["work_sessions"]
            
            # Calculate average session hours
            if work_sessions["total_sessions"] > 0:
                work_sessions["average_session_hours"] = work_sessions["total_work_hours"] / work_sessions["total_sessions"]
            
            # Count unique work days
            unique_days = set()
            for session_detail in emp_data["session_details"]:
                if session_detail["login_time"]:
                    login_date = datetime.fromisoformat(session_detail["login_time"].replace('Z', '+00:00')).date()
                    unique_days.add(login_date)
            work_sessions["total_work_days"] = len(unique_days)
            
            # Calculate productivity metrics
            emp_transactions = [t for t in transactions if str(t.employee_id) == emp_data["employee_id"]]
            
            if work_sessions["total_work_hours"] > 0:
                # Transactions per hour
                emp_data["productivity_metrics"]["transactions_per_hour"] = len(emp_transactions) / work_sessions["total_work_hours"]
                
                # Revenue per hour (only completed transactions)
                completed_transactions = [t for t in emp_transactions if t.status == TransactionStatus.COMPLETED.value]
                total_revenue = sum(t.total_amount for t in completed_transactions)
                emp_data["productivity_metrics"]["revenue_per_hour"] = float(total_revenue) / work_sessions["total_work_hours"]
                
                # Items per hour
                total_items = sum(t.get_item_count() for t in completed_transactions)
                emp_data["productivity_metrics"]["items_per_hour"] = total_items / work_sessions["total_work_hours"]
                
                # Efficiency score (combination of completion rate and speed)
                completion_rate = len(completed_transactions) / len(emp_transactions) if emp_transactions else 0
                transactions_per_hour = emp_data["productivity_metrics"]["transactions_per_hour"]
                
                # Normalize efficiency score (0-100)
                # Base score on completion rate (0-70) + transaction speed (0-30)
                base_score = completion_rate * 70
                speed_score = min(transactions_per_hour * 5, 30)  # Cap speed component at 30
                emp_data["productivity_metrics"]["efficiency_score"] = base_score + speed_score
            
            # Round values for readability
            work_sessions["total_work_hours"] = round(work_sessions["total_work_hours"], 2)
            work_sessions["average_session_hours"] = round(work_sessions["average_session_hours"], 2)
            work_sessions["longest_session_hours"] = round(work_sessions["longest_session_hours"], 2)
            if work_sessions["shortest_session_hours"]:
                work_sessions["shortest_session_hours"] = round(work_sessions["shortest_session_hours"], 2)
            
            emp_data["productivity_metrics"]["transactions_per_hour"] = round(emp_data["productivity_metrics"]["transactions_per_hour"], 2)
            emp_data["productivity_metrics"]["revenue_per_hour"] = round(emp_data["productivity_metrics"]["revenue_per_hour"], 2)
            emp_data["productivity_metrics"]["items_per_hour"] = round(emp_data["productivity_metrics"]["items_per_hour"], 2)
            emp_data["productivity_metrics"]["efficiency_score"] = round(emp_data["productivity_metrics"]["efficiency_score"], 2)
            
            productivity_list.append(emp_data)
        
        # Sort by efficiency score (descending)
        productivity_list.sort(key=lambda x: x["productivity_metrics"]["efficiency_score"], reverse=True)
        
        # Calculate overall summary
        total_employees = len(productivity_list)
        total_work_hours = sum(emp["work_sessions"]["total_work_hours"] for emp in productivity_list)
        total_sessions = sum(emp["work_sessions"]["total_sessions"] for emp in productivity_list)
        total_transactions = len(transactions)
        
        average_efficiency = sum(emp["productivity_metrics"]["efficiency_score"] for emp in productivity_list) / total_employees if total_employees > 0 else 0.0
        average_work_hours_per_employee = total_work_hours / total_employees if total_employees > 0 else 0.0
        
        return {
            "report_type": "work_session_productivity",
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat()
            },
            "summary": {
                "total_employees": total_employees,
                "total_work_hours": round(total_work_hours, 2),
                "total_sessions": total_sessions,
                "total_transactions": total_transactions,
                "average_efficiency_score": round(average_efficiency, 2),
                "average_work_hours_per_employee": round(average_work_hours_per_employee, 2),
                "average_sessions_per_employee": round(total_sessions / total_employees, 2) if total_employees > 0 else 0.0
            },
            "employee_productivity": productivity_list,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }