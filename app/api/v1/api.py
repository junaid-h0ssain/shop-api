from fastapi import APIRouter

# Import endpoint routers
from app.api.v1.endpoints import auth, inventory, employees, transactions, reports, health

# Create main API router
api_router = APIRouter()

# Include authentication routes
api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])

# Include inventory routes
api_router.include_router(inventory.router, prefix="/inventory", tags=["inventory"])

# Include employee routes
api_router.include_router(employees.router, prefix="/employees", tags=["employees"])

# Include transaction routes
api_router.include_router(transactions.router, prefix="/transactions", tags=["transactions"])

# Include reports routes
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])

# Include health and monitoring routes
api_router.include_router(health.router, prefix="/health", tags=["health", "monitoring"])


@api_router.get("/")
async def api_root():
    """
    API root endpoint.
    """
    return {
        "message": "Shop API v1",
        "endpoints": {
            "auth": "/auth",
            "inventory": "/inventory",
            "employees": "/employees", 
            "transactions": "/transactions",
            "reports": "/reports",
            "health": "/health"
        }
    }