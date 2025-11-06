"""
Database utility functions for the Shop API.
"""

from sqlalchemy import text, inspect
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.core.database import engine, get_db_session, Base
from app.core.logging import logger
from typing import List, Dict, Any, Optional
import asyncio


def check_database_connection() -> bool:
    """
    Check if the database connection is working.
    
    Returns:
        True if connection is successful, False otherwise
    """
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        logger.info("Database connection successful")
        return True
    except SQLAlchemyError as e:
        logger.error(f"Database connection failed: {e}")
        return False


def get_database_info() -> Dict[str, Any]:
    """
    Get information about the database.
    
    Returns:
        Dictionary containing database information
    """
    try:
        with engine.connect() as connection:
            # Get database version
            result = connection.execute(text("SELECT version()"))
            version = result.scalar()
            
            # Get database name
            result = connection.execute(text("SELECT current_database()"))
            database_name = result.scalar()
            
            return {
                "version": version,
                "database_name": database_name,
                "url": str(engine.url).replace(engine.url.password or "", "***"),
                "driver": engine.dialect.name,
                "pool_size": engine.pool.size() if hasattr(engine.pool, 'size') else None,
                "checked_out_connections": engine.pool.checkedout() if hasattr(engine.pool, 'checkedout') else None
            }
    except SQLAlchemyError as e:
        logger.error(f"Failed to get database info: {e}")
        return {"error": str(e)}


def get_table_names() -> List[str]:
    """
    Get list of all table names in the database.
    
    Returns:
        List of table names
    """
    try:
        inspector = inspect(engine)
        return inspector.get_table_names()
    except SQLAlchemyError as e:
        logger.error(f"Failed to get table names: {e}")
        return []


def table_exists(table_name: str) -> bool:
    """
    Check if a table exists in the database.
    
    Args:
        table_name: Name of the table to check
        
    Returns:
        True if table exists, False otherwise
    """
    try:
        inspector = inspect(engine)
        return table_name in inspector.get_table_names()
    except SQLAlchemyError as e:
        logger.error(f"Failed to check if table exists: {e}")
        return False


def reset_database() -> bool:
    """
    Reset the database by dropping and recreating all tables.
    WARNING: This will delete all data!
    
    Returns:
        True if successful, False otherwise
    """
    try:
        logger.warning("Resetting database - all data will be lost!")
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        logger.info("Database reset completed successfully")
        return True
    except SQLAlchemyError as e:
        logger.error(f"Failed to reset database: {e}")
        return False


def execute_raw_sql(sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Execute raw SQL query and return results.
    
    Args:
        sql: SQL query to execute
        params: Optional parameters for the query
        
    Returns:
        List of dictionaries containing query results
    """
    try:
        with engine.connect() as connection:
            result = connection.execute(text(sql), params or {})
            if result.returns_rows:
                columns = result.keys()
                return [dict(zip(columns, row)) for row in result.fetchall()]
            else:
                return [{"affected_rows": result.rowcount}]
    except SQLAlchemyError as e:
        logger.error(f"Failed to execute SQL: {e}")
        raise


def get_database_stats() -> Dict[str, Any]:
    """
    Get database statistics and health information.
    
    Returns:
        Dictionary containing database statistics
    """
    stats = {
        "connection_status": check_database_connection(),
        "table_count": len(get_table_names()),
        "tables": get_table_names()
    }
    
    # Add database-specific stats
    db_info = get_database_info()
    stats.update(db_info)
    
    return stats


class DatabaseManager:
    """
    Database management class for advanced operations.
    """
    
    def __init__(self):
        self.engine = engine
    
    def backup_table_data(self, table_name: str) -> List[Dict[str, Any]]:
        """
        Backup all data from a specific table.
        
        Args:
            table_name: Name of the table to backup
            
        Returns:
            List of dictionaries containing table data
        """
        if not table_exists(table_name):
            raise ValueError(f"Table '{table_name}' does not exist")
        
        return execute_raw_sql(f"SELECT * FROM {table_name}")
    
    def get_table_schema(self, table_name: str) -> List[Dict[str, Any]]:
        """
        Get schema information for a specific table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            List of dictionaries containing column information
        """
        try:
            inspector = inspect(self.engine)
            columns = inspector.get_columns(table_name)
            return [
                {
                    "name": col["name"],
                    "type": str(col["type"]),
                    "nullable": col["nullable"],
                    "default": col.get("default"),
                    "primary_key": col.get("primary_key", False)
                }
                for col in columns
            ]
        except SQLAlchemyError as e:
            logger.error(f"Failed to get table schema: {e}")
            raise
    
    def optimize_database(self) -> Dict[str, Any]:
        """
        Perform database optimization operations.
        
        Returns:
            Dictionary containing optimization results
        """
        results = {}
        
        try:
            # PostgreSQL specific optimizations
            if "postgresql" in str(self.engine.url):
                with self.engine.connect() as connection:
                    # Analyze tables for better query planning
                    connection.execute(text("ANALYZE"))
                    results["analyze"] = "completed"
                    
                    # Vacuum to reclaim space
                    connection.execute(text("VACUUM"))
                    results["vacuum"] = "completed"
            
            results["status"] = "success"
            logger.info("Database optimization completed")
            
        except SQLAlchemyError as e:
            results["status"] = "failed"
            results["error"] = str(e)
            logger.error(f"Database optimization failed: {e}")
        
        return results