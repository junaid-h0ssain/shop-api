"""
Inventory management service for product CRUD operations and stock management.
"""

from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, asc, func
from fastapi import HTTPException, status
from decimal import Decimal
import uuid

from app.models.product import Product
from app.models.stock_movement import StockMovement, MovementType
from app.schemas.product import (
    ProductCreate, 
    ProductUpdate, 
    ProductResponse, 
    ProductListResponse,
    ProductStockUpdate,
    ProductBarcodeSearch,
    ProductLowStockAlert
)
from app.schemas.stock_movement import StockMovementCreate
from app.core.exceptions import (
    DuplicateBarcodeError,
    ProductNotFoundError,
    BusinessLogicError
)
from app.core.validators import StockValidator


class InventoryService:
    """
    Service class for inventory management operations.
    
    Handles product CRUD operations, stock management, barcode scanning,
    and low stock alerts according to requirements 1.1-1.5, 2.1-2.5, 6.1-6.5.
    """
    
    def __init__(self, db: Session):
        """Initialize the inventory service with database session."""
        self.db = db
        self.stock_validator = StockValidator(db)
    
    # Product CRUD Operations (Requirement 6.1, 6.2, 6.4, 6.5)
    
    def create_product(self, product_data: ProductCreate, employee_id: Optional[uuid.UUID] = None) -> ProductResponse:
        """
        Create a new product in the inventory.
        
        Args:
            product_data: Product creation data
            employee_id: ID of employee creating the product
            
        Returns:
            ProductResponse: Created product details
            
        Raises:
            HTTPException: If barcode already exists or validation fails
        """
        # Check if barcode already exists (Requirement 6.5)
        existing_product = self.db.query(Product).filter(
            Product.barcode == product_data.barcode
        ).first()
        
        if existing_product:
            raise DuplicateBarcodeError(product_data.barcode)
        
        # Create new product
        db_product = Product(**product_data.model_dump())
        self.db.add(db_product)
        self.db.flush()  # Get the ID without committing
        
        # Create initial stock movement record if stock > 0
        if product_data.stock_quantity > 0:
            stock_movement = StockMovement(
                product_id=db_product.id,
                type=MovementType.RESTOCK,
                quantity=product_data.stock_quantity,
                previous_stock=0,
                new_stock=product_data.stock_quantity,
                employee_id=employee_id,
                reason="Initial stock on product creation"
            )
            self.db.add(stock_movement)
        
        self.db.commit()
        self.db.refresh(db_product)
        
        return ProductResponse.model_validate(db_product)
    
    def get_product(self, product_id: uuid.UUID) -> ProductResponse:
        """
        Retrieve a product by ID.
        
        Args:
            product_id: Product UUID
            
        Returns:
            ProductResponse: Product details
            
        Raises:
            ProductNotFoundError: If product not found
        """
        product = self.db.query(Product).filter(Product.id == product_id).first()
        
        if not product:
            raise ProductNotFoundError(str(product_id))
        
        return ProductResponse.model_validate(product)
    
    def get_product_by_barcode(self, barcode: str) -> ProductBarcodeSearch:
        """
        Retrieve a product by barcode for scanner integration.
        
        Args:
            barcode: Product barcode
            
        Returns:
            ProductBarcodeSearch: Search result with product details if found
        """
        product = self.db.query(Product).filter(
            and_(
                Product.barcode == barcode,
                Product.is_active == True
            )
        ).first()
        
        return ProductBarcodeSearch(
            barcode=barcode,
            found=product is not None,
            product=ProductResponse.model_validate(product) if product else None
        )
    
    def list_products(
        self,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        category: Optional[str] = None,
        active_only: bool = True,
        sort_by: str = "name",
        sort_order: str = "asc"
    ) -> ProductListResponse:
        """
        List products with filtering and pagination.
        
        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return
            search: Search term for name or barcode
            category: Filter by category
            active_only: Only return active products
            sort_by: Field to sort by (name, barcode, price, stock_quantity, created_at)
            sort_order: Sort order (asc, desc)
            
        Returns:
            ProductListResponse: Paginated list of products
        """
        query = self.db.query(Product)
        
        # Apply filters
        if active_only:
            query = query.filter(Product.is_active == True)
        
        if category:
            query = query.filter(Product.category == category)
        
        if search:
            search_term = f"%{search}%"
            query = query.filter(
                or_(
                    Product.name.ilike(search_term),
                    Product.barcode.ilike(search_term),
                    Product.description.ilike(search_term)
                )
            )
        
        # Apply sorting
        sort_column = getattr(Product, sort_by, Product.name)
        if sort_order.lower() == "desc":
            query = query.order_by(desc(sort_column))
        else:
            query = query.order_by(asc(sort_column))
        
        # Get total count
        total = query.count()
        
        # Apply pagination
        products = query.offset(skip).limit(limit).all()
        
        # Calculate pagination info
        pages = (total + limit - 1) // limit if limit > 0 else 1
        current_page = (skip // limit) + 1 if limit > 0 else 1
        
        return ProductListResponse(
            products=[ProductResponse.model_validate(p) for p in products],
            total=total,
            page=current_page,
            size=limit,
            pages=pages
        )
    
    def update_product(
        self, 
        product_id: uuid.UUID, 
        product_data: ProductUpdate,
        employee_id: Optional[uuid.UUID] = None
    ) -> ProductResponse:
        """
        Update an existing product.
        
        Args:
            product_id: Product UUID
            product_data: Product update data
            employee_id: ID of employee updating the product
            
        Returns:
            ProductResponse: Updated product details
            
        Raises:
            HTTPException: If product not found or barcode conflict
        """
        product = self.db.query(Product).filter(Product.id == product_id).first()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID '{product_id}' not found"
            )
        
        # Check barcode uniqueness if barcode is being updated (Requirement 6.5)
        if product_data.barcode and product_data.barcode != product.barcode:
            existing_product = self.db.query(Product).filter(
                and_(
                    Product.barcode == product_data.barcode,
                    Product.id != product_id
                )
            ).first()
            
            if existing_product:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Product with barcode '{product_data.barcode}' already exists"
                )
        
        # Track stock changes for audit trail
        old_stock = product.stock_quantity
        
        # Update product fields
        update_data = product_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(product, field, value)
        
        # Create stock movement record if stock quantity changed
        if product_data.stock_quantity is not None and product_data.stock_quantity != old_stock:
            quantity_change = product_data.stock_quantity - old_stock
            stock_movement = StockMovement(
                product_id=product.id,
                type=MovementType.ADJUSTMENT,
                quantity=quantity_change,
                previous_stock=old_stock,
                new_stock=product_data.stock_quantity,
                employee_id=employee_id,
                reason="Manual stock adjustment via product update"
            )
            self.db.add(stock_movement)
        
        self.db.commit()
        self.db.refresh(product)
        
        return ProductResponse.model_validate(product)
    
    def delete_product(self, product_id: uuid.UUID) -> bool:
        """
        Soft delete a product (mark as inactive).
        
        Args:
            product_id: Product UUID
            
        Returns:
            bool: True if product was deleted
            
        Raises:
            HTTPException: If product not found
        """
        product = self.db.query(Product).filter(Product.id == product_id).first()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID '{product_id}' not found"
            )
        
        # Soft delete by marking as inactive (Requirement 6.4)
        product.is_active = False
        self.db.commit()
        
        return True
    
    # Stock Management Operations (Requirements 1.1, 1.2, 1.3, 1.4, 1.5)
    
    def update_stock(
        self, 
        product_id: uuid.UUID, 
        stock_update: ProductStockUpdate,
        employee_id: Optional[uuid.UUID] = None,
        transaction_id: Optional[uuid.UUID] = None
    ) -> ProductResponse:
        """
        Update product stock level with validation and audit trail.
        
        Args:
            product_id: Product UUID
            stock_update: Stock update data
            employee_id: ID of employee making the change
            transaction_id: Associated transaction ID if applicable
            
        Returns:
            ProductResponse: Updated product details
            
        Raises:
            HTTPException: If product not found or insufficient stock
        """
        product = self.db.query(Product).filter(Product.id == product_id).first()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID '{product_id}' not found"
            )
        
        old_stock = product.stock_quantity
        new_stock = old_stock + stock_update.quantity_change
        
        # Validate stock adjustment using validator (Requirement 1.2)
        self.stock_validator.validate_stock_adjustment(
            product_id=product_id,
            quantity_change=stock_update.quantity_change,
            reason=stock_update.reason
        )
        
        # Update stock quantity (Requirement 1.1)
        product.stock_quantity = new_stock
        
        # Determine movement type based on quantity change
        if stock_update.quantity_change > 0:
            movement_type = MovementType.RESTOCK
        elif stock_update.quantity_change < 0:
            movement_type = MovementType.SALE if transaction_id else MovementType.ADJUSTMENT
        else:
            movement_type = MovementType.ADJUSTMENT
        
        # Create stock movement record for audit trail (Requirement 1.5)
        stock_movement = StockMovement(
            product_id=product.id,
            type=movement_type,
            quantity=stock_update.quantity_change,
            previous_stock=old_stock,
            new_stock=new_stock,
            employee_id=employee_id,
            transaction_id=transaction_id,
            reason=stock_update.reason or f"Stock {movement_type.value.lower()}"
        )
        self.db.add(stock_movement)
        
        self.db.commit()
        self.db.refresh(product)
        
        return ProductResponse.model_validate(product)
    
    def check_stock_availability(self, product_id: uuid.UUID, requested_quantity: int) -> Dict[str, Any]:
        """
        Check if requested quantity is available in stock.
        
        Args:
            product_id: Product UUID
            requested_quantity: Quantity to check
            
        Returns:
            Dict with availability info
            
        Raises:
            ProductNotFoundError: If product not found
            InsufficientStockError: If insufficient stock available
        """
        # Use the stock validator for comprehensive validation
        return self.stock_validator.validate_stock_availability(
            product_id=product_id,
            requested_quantity=requested_quantity
        )
    
    def get_low_stock_alerts(self, limit: int = 100) -> List[ProductLowStockAlert]:
        """
        Get products that are below minimum stock level.
        
        Args:
            limit: Maximum number of alerts to return
            
        Returns:
            List of low stock alerts (Requirement 1.3)
        """
        products = self.db.query(Product).filter(
            and_(
                Product.is_active == True,
                Product.stock_quantity <= Product.min_stock_level
            )
        ).order_by(
            # Sort by severity (lowest stock first)
            asc(Product.stock_quantity - Product.min_stock_level)
        ).limit(limit).all()
        
        alerts = []
        for product in products:
            shortage = max(0, product.min_stock_level - product.stock_quantity)
            alerts.append(ProductLowStockAlert(
                id=product.id,
                barcode=product.barcode,
                name=product.name,
                current_stock=product.stock_quantity,
                min_stock_level=product.min_stock_level,
                shortage=shortage
            ))
        
        return alerts
    
    # Barcode Scanning Integration (Requirements 2.1, 2.2, 2.3, 2.5)
    
    def process_barcode_scan(self, barcode: str) -> Dict[str, Any]:
        """
        Process barcode scan and return product information with stock validation.
        
        Args:
            barcode: Scanned barcode
            
        Returns:
            Dict with scan result and product info
        """
        # Search for product by barcode (Requirement 2.1)
        search_result = self.get_product_by_barcode(barcode)
        
        if not search_result.found:
            # Return error for unknown barcode (Requirement 2.3)
            return {
                "success": False,
                "barcode": barcode,
                "error": "Product not found",
                "error_code": "PRODUCT_NOT_FOUND",
                "product": None
            }
        
        product = search_result.product
        
        # Verify stock availability (Requirement 2.5)
        stock_check = self.check_stock_availability(product.id, 1)
        
        return {
            "success": True,
            "barcode": barcode,
            "product": product,
            "stock_available": stock_check["available"],
            "current_stock": stock_check["current_stock"],
            "is_low_stock": product.is_low_stock,
            "can_add_to_transaction": stock_check["available"] and product.is_active
        }
    
    def get_categories(self) -> List[str]:
        """
        Get list of all product categories.
        
        Returns:
            List of unique category names
        """
        categories = self.db.query(Product.category).filter(
            Product.is_active == True
        ).distinct().all()
        
        return [category[0] for category in categories if category[0]]