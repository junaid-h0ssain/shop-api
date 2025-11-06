# Shop API

A comprehensive backend API system for retail operations including inventory management, employee management, and billing processes.

## Features

- Real-time inventory tracking with barcode scanning
- Employee authentication and role-based access control
- Automated billing and invoice generation
- Sales reporting and analytics
- RESTful API with automatic documentation

## Technology Stack

- **Framework**: FastAPI
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Cache**: Redis
- **Authentication**: JWT tokens
- **Documentation**: Automatic OpenAPI/Swagger

## Setup

1. Install dependencies:
```bash
poetry install
```

2. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your configuration
```

3. Run database migrations:
```bash
poetry run alembic upgrade head
```

4. Start the development server:
```bash
poetry run uvicorn app.main:app --reload
```

## API Documentation

Once running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc