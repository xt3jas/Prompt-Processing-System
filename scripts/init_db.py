#!/usr/bin/env python3
"""
Database Initialization Script.

This script:
1. Waits for PostgreSQL to be fully ready (retry loop)
2. Creates the pgvector extension
3. Creates all ORM-defined tables

Usage:
    python scripts/init_db.py
    
Note:
    Designed to be run either locally or inside a Docker container.
    Uses the DB_HOST environment variable for host resolution.
"""

import sys
import time

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

# Add project root to path for imports
sys.path.insert(0, "/app")  # Docker path
sys.path.insert(0, ".")      # Local path

from src.core.config import settings
from src.core.database import Base, engine

# Also import models to register them with Base.metadata
from src.models.prompt_log import PromptLog  # noqa: F401


def wait_for_postgres(max_retries: int = 30, retry_interval: int = 2) -> bool:
    """
    Wait for PostgreSQL to accept connections.
    
    Args:
        max_retries: Maximum number of connection attempts
        retry_interval: Seconds to wait between retries
        
    Returns:
        True if connection successful, False otherwise
    """
    print(f"[INFO] Attempting to connect to PostgreSQL at {settings.DB_HOST}:{settings.DB_PORT}")
    
    for attempt in range(1, max_retries + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                print(f"[SUCCESS] Connected to PostgreSQL on attempt {attempt}")
                return True
        except OperationalError as e:
            print(f"[RETRY] Attempt {attempt}/{max_retries}: {str(e)[:100]}...")
            time.sleep(retry_interval)
    
    print("[ERROR] Failed to connect to PostgreSQL after maximum retries")
    return False


def create_vector_extension() -> bool:
    """
    Create the pgvector extension if not exists.
    
    Returns:
        True if extension created/exists, False on error
    """
    print("[INFO] Creating pgvector extension...")
    
    try:
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
            print("[SUCCESS] pgvector extension ready")
            return True
    except Exception as e:
        print(f"[ERROR] Failed to create vector extension: {e}")
        return False


def create_tables() -> bool:
    """
    Create all tables defined in ORM models.
    
    Returns:
        True if tables created successfully, False on error
    """
    print("[INFO] Creating database tables...")
    
    try:
        Base.metadata.create_all(bind=engine)
        print("[SUCCESS] All tables created successfully")
        
        # List created tables
        for table_name in Base.metadata.tables.keys():
            print(f"  - Table: {table_name}")
            
        return True
    except Exception as e:
        print(f"[ERROR] Failed to create tables: {e}")
        return False


def verify_schema() -> bool:
    """
    Verify the schema was created correctly.
    
    Returns:
        True if verification passed, False otherwise
    """
    print("[INFO] Verifying schema...")
    
    try:
        with engine.connect() as conn:
            # Check prompt_logs table exists
            result = conn.execute(text("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'prompt_logs'
                ORDER BY ordinal_position
            """))
            
            columns = result.fetchall()
            if not columns:
                print("[ERROR] prompt_logs table not found")
                return False
            
            print("[SUCCESS] Schema verified. Columns:")
            for col_name, col_type in columns:
                print(f"  - {col_name}: {col_type}")
                
            return True
    except Exception as e:
        print(f"[ERROR] Schema verification failed: {e}")
        return False


def main() -> int:
    """
    Main initialization sequence.
    
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    print("=" * 60)
    print("  Prompt Processing System - Database Initialization")
    print("=" * 60)
    print()
    
    # Step 1: Wait for Postgres
    if not wait_for_postgres():
        return 1
    
    # Step 2: Create pgvector extension
    if not create_vector_extension():
        return 1
    
    # Step 3: Create tables
    if not create_tables():
        return 1
    
    # Step 4: Verify schema
    if not verify_schema():
        return 1
    
    print()
    print("=" * 60)
    print("  Database initialization completed successfully!")
    print("=" * 60)
    
    return 0


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
