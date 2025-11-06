# Database Configuration

This document describes the database configuration and setup for the Shop API.

## Overview

The Shop API uses SQLAlchemy as the ORM with support for PostgreSQL as the primary database. The configuration includes:

- **SQLAlchemy 2.0+** with modern async support
- **Alembic** for database migrations
- **Custom Base Model** with common fields and methods
- **Connection pooling** and optimization
- **Database utilities** for management and monitoring

## Database Models

### Base Model Classes

#### `BaseModel`
The main base class that all models should inherit from:

```python
from app.models.base import BaseModel

class MyModel(BaseModel):
    # Your model fields here
    pass
```

**Features:**
- Automatic UUID primary key
- Automatic table name generation (CamelCase → snake_case + pluralization)
- `to_dict()` method for serialization
- `update_from_dict()` method for updates
- Proper `__repr__` and `__str__` methods

#### `TimestampMixin`
Adds created_at and updated_at fields:

```python
from app.models.base import BaseModel, TimestampMixin

class MyModel(BaseModel, TimestampMixin):
    # Automatically includes created_at and updated_at
    pass
```

#### `SoftDeleteMixin`
Adds soft delete functionality:

```python
from app.models.base import BaseModel, SoftDeleteMixin

class MyModel(BaseModel, SoftDeleteMixin):
    pass

# Usage
instance.soft_delete()  # Mark as deleted
instance.restore()      # Restore deleted record
```

#### `AuditMixin`
Adds audit trail fields (created_by, updated_by):

```python
from app.models.base import BaseModel, AuditMixin

class MyModel(BaseModel, AuditMixin):
    pass

# Usage
instance.set_audit_fields(user_id, is_update=False)  # For creation
instance.set_audit_fields(user_id, is_update=True)   # For updates
```

## Database Configuration

### Connection Settings

The database connection is configured through environment variables:

```env
DATABASE_URL=postgresql://username:password@localhost:5432/shop_api
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=shop_api
DATABASE_USER=username
DATABASE_PASSWORD=password
```

### Engine Configuration

The SQLAlchemy engine is configured with:

- **Connection pooling** for PostgreSQL (pool_size=20, max_overflow=0)
- **Pool pre-ping** for connection health checks
- **StaticPool** for SQLite (development/testing)
- **Echo mode** controlled by DEBUG setting

### Session Management

Two ways to get database sessions:

#### 1. Dependency Injection (for FastAPI endpoints)
```python
from app.core.database import get_db
from sqlalchemy.orm import Session

@app.get("/example")
def example_endpoint(db: Session = Depends(get_db)):
    # Use db session here
    pass
```

#### 2. Context Manager (for service layer)
```python
from app.core.database import get_db_session

def some_service_function():
    with get_db_session() as db:
        # Use db session here
        # Automatically commits on success, rolls back on error
        pass
```

## Database Utilities

The `database_utils.py` module provides additional functionality:

### Health Checks
```python
from app.core.database_utils import check_database_connection, get_database_info

# Check if database is accessible
is_connected = check_database_connection()

# Get detailed database information
db_info = get_database_info()
```

### Table Management
```python
from app.core.database_utils import get_table_names, table_exists

# List all tables
tables = get_table_names()

# Check if specific table exists
exists = table_exists("products")
```

### Database Management
```python
from app.core.database_utils import DatabaseManager

manager = DatabaseManager()

# Backup table data
data = manager.backup_table_data("products")

# Get table schema
schema = manager.get_table_schema("products")

# Optimize database (PostgreSQL)
results = manager.optimize_database()
```

## Alembic Migrations

### Setup

Alembic is configured to work with the Shop API:

1. **Environment**: `alembic/env.py` automatically uses settings from `app.core.config`
2. **Models**: Import all models in `alembic/env.py` to ensure they're detected
3. **Database URL**: Automatically set from `DATABASE_URL` environment variable

### Common Commands

```bash
# Create a new migration
python -m alembic revision --autogenerate -m "Description of changes"

# Apply migrations
python -m alembic upgrade head

# Downgrade migrations
python -m alembic downgrade -1

# Show current revision
python -m alembic current

# Show migration history
python -m alembic history
```

### Adding New Models

When creating new models:

1. Create the model file in `app/models/`
2. Import the model in `alembic/env.py`
3. Generate migration: `python -m alembic revision --autogenerate -m "Add new model"`
4. Review the generated migration file
5. Apply migration: `python -m alembic upgrade head`

## Best Practices

### Model Definition
```python
from app.models.base import BaseModel, TimestampMixin
from sqlalchemy import Column, String, Integer, Boolean

class Product(BaseModel, TimestampMixin):
    """Product model with automatic table name 'products'."""
    
    name = Column(String(200), nullable=False, index=True)
    barcode = Column(String(50), unique=True, nullable=False, index=True)
    price = Column(Integer, nullable=False)  # Store as cents
    is_active = Column(Boolean, default=True)
    
    def __repr__(self):
        return f"<Product(name='{self.name}', barcode='{self.barcode}')>"
```

### Service Layer Usage
```python
from app.core.database import get_db_session
from app.models.product import Product

class ProductService:
    def create_product(self, product_data: dict) -> Product:
        with get_db_session() as db:
            product = Product(**product_data)
            db.add(product)
            db.flush()  # Get ID without committing
            return product
    
    def get_product_by_barcode(self, barcode: str) -> Product | None:
        with get_db_session() as db:
            return db.query(Product).filter(Product.barcode == barcode).first()
```

### Error Handling
```python
from sqlalchemy.exc import SQLAlchemyError
from app.core.database import get_db_session

def safe_database_operation():
    try:
        with get_db_session() as db:
            # Database operations here
            pass
    except SQLAlchemyError as e:
        logger.error(f"Database error: {e}")
        raise
```

## Testing

### Test Database Setup
```python
import pytest
from app.core.database import Base, engine

@pytest.fixture(scope="function")
def db_session():
    # Create test tables
    Base.metadata.create_all(bind=engine)
    
    with get_db_session() as session:
        yield session
    
    # Clean up
    Base.metadata.drop_all(bind=engine)
```

### Model Testing
```python
def test_product_creation(db_session):
    product = Product(name="Test Product", barcode="123456")
    db_session.add(product)
    db_session.commit()
    
    assert product.id is not None
    assert product.created_at is not None
    assert product.name == "Test Product"
```

## Troubleshooting

### Common Issues

1. **Import Errors**: Ensure all models are imported in `alembic/env.py`
2. **Migration Conflicts**: Use `alembic merge` to resolve conflicts
3. **Connection Issues**: Check `DATABASE_URL` and database server status
4. **Permission Errors**: Ensure database user has proper permissions

### Debugging

Enable SQL logging by setting `DEBUG=true` in environment variables to see all SQL queries.

### Performance

- Use connection pooling for production
- Add appropriate indexes to frequently queried columns
- Use `db.flush()` instead of `db.commit()` when you need the ID but want to continue the transaction
- Consider using `bulk_insert_mappings()` for large data imports