"""
Inventory management API endpoints.
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
import uuid

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_permission
from app.models.employee import Permission
from app.services.inventory import InventoryService
from app.schemas.product import (
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    ProductListResponse,
    ProductStockUpdate,
    ProductBarcodeSearch,
    ProductLowStockAlert
)

router = APIRouter()


def get_inventory_service(db: Session = Depends(get_db)) -> InventoryService:
    """Dependency to get inventory service instance."""
    return InventoryService(db)


# Product CRUD Endpoints

@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    product_data: ProductCreate,
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.WRITE_PRODUCTS))
):
    """
    Create a new product in the inventory.
    
    Requires WRITE_PRODUCTS permission.
    """
    return inventory_service.create_product(product_data, current_user.id)


@router.get("/products/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: uuid.UUID,
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.READ_PRODUCTS))
):
    """
    Get a product by ID.
    
    Requires READ_PRODUCTS permission.
    """
    return inventory_service.get_product(product_id)


@router.get("/products", response_model=ProductListResponse)
async def list_products(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    search: Optional[str] = Query(None, description="Search term for name or barcode"),
    category: Optional[str] = Query(None, description="Filter by category"),
    active_only: bool = Query(True, description="Only return active products"),
    sort_by: str = Query("name", pattern="^(name|barcode|price|stock_quantity|created_at)$"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.READ_PRODUCTS))
):
    """
    List products with filtering and pagination.
    
    Requires READ_PRODUCTS permission.
    """
    return inventory_service.list_products(
        skip=skip,
        limit=limit,
        search=search,
        category=category,
        active_only=active_only,
        sort_by=sort_by,
        sort_order=sort_order
    )


@router.put("/products/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: uuid.UUID,
    product_data: ProductUpdate,
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.WRITE_PRODUCTS))
):
    """
    Update an existing product.
    
    Requires WRITE_PRODUCTS permission.
    """
    return inventory_service.update_product(product_id, product_data, current_user.id)


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: uuid.UUID,
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.WRITE_PRODUCTS))
):
    """
    Soft delete a product (mark as inactive).
    
    Requires WRITE_PRODUCTS permission.
    """
    inventory_service.delete_product(product_id)


# Barcode Scanning Endpoints

@router.get("/products/barcode/{barcode}", response_model=ProductBarcodeSearch)
async def get_product_by_barcode(
    barcode: str,
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.READ_PRODUCTS))
):
    """
    Get a product by barcode for scanner integration.
    
    Requires READ_PRODUCTS permission.
    """
    return inventory_service.get_product_by_barcode(barcode)


@router.post("/scan")
async def process_barcode_scan(
    barcode: str = Query(..., description="Barcode to scan"),
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.PROCESS_TRANSACTIONS))
):
    """
    Process barcode scan and return product information with stock validation.
    
    Requires PROCESS_TRANSACTIONS permission.
    """
    return inventory_service.process_barcode_scan(barcode)


# Stock Management Endpoints

@router.put("/products/{product_id}/stock", response_model=ProductResponse)
async def update_product_stock(
    product_id: uuid.UUID,
    stock_update: ProductStockUpdate,
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.WRITE_PRODUCTS))
):
    """
    Update product stock level with validation and audit trail.
    
    Requires WRITE_PRODUCTS permission.
    """
    return inventory_service.update_stock(
        product_id, 
        stock_update, 
        current_user.id
    )


@router.get("/products/{product_id}/stock/availability")
async def check_stock_availability(
    product_id: uuid.UUID,
    quantity: int = Query(..., ge=1, description="Quantity to check availability for"),
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.READ_PRODUCTS))
):
    """
    Check if requested quantity is available in stock.
    
    Requires READ_PRODUCTS permission.
    """
    return inventory_service.check_stock_availability(product_id, quantity)


@router.get("/low-stock", response_model=List[ProductLowStockAlert])
async def get_low_stock_alerts(
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of alerts to return"),
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.READ_PRODUCTS))
):
    """
    Get products that are below minimum stock level.
    
    Requires READ_PRODUCTS permission.
    """
    return inventory_service.get_low_stock_alerts(limit)


# Utility Endpoints

@router.get("/categories")
async def get_categories(
    inventory_service: InventoryService = Depends(get_inventory_service),
    current_user = Depends(require_permission(Permission.READ_PRODUCTS))
):
    """
    Get list of all product categories.
    
    Requires READ_PRODUCTS permission.
    """
    return {"categories": inventory_service.get_categories()}


# Health Check Endpoint

@router.get("/health")
async def inventory_health_check(
    inventory_service: InventoryService = Depends(get_inventory_service)
):
    """
    Health check endpoint for inventory service.
    """
    try:
        # Simple database connectivity check
        categories = inventory_service.get_categories()
        return {
            "status": "healthy",
            "service": "inventory",
            "database": "connected",
            "categories_count": len(categories)
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Inventory service unhealthy: {str(e)}"
        )