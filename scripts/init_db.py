# script to initizalize the db and create the reqd ORM defined tables


import sys
import time

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

# project root to path for imports
sys.path.insert(0, "/app")  # Docker path
sys.path.insert(0, ".")      # Local path

from src.core.config import settings
from src.core.database import Base, engine

from src.models.prompt_log import PromptLog 


def wait_for_postgres(max_retries: int = 30, retry_interval: int = 2) -> bool:
    # waits for postgres to accept connections. 
    # max_retries is the max number of connection attempts allowed
    # retry interval is the wait between retries
  
    print(f"[INFO] Connecting to PostgreSQL at {settings.DB_HOST}:{settings.DB_PORT}")
    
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
    # creaes the pgvector extension if its not available otherwise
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
    # function to create all orm defined tables
    print("[INFO] Creating database tables...")
    
    try:
        Base.metadata.create_all(bind=engine)
        print("[SUCCESS] All tables created successfully")
        for table_name in Base.metadata.tables.keys():
            print(f"  - Table: {table_name}")
            
        return True
    except Exception as e:
        print(f"[ERROR] Failed to create tables: {e}")
        return False


def verify_schema() -> bool:
    #to verify if the schema was create correctly
    print("[INFO] Verifying schema...")
    
    try:
        with engine.connect() as conn:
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


# main function that initializes the db
# returns 0 if successful and 1 if not
def main() -> int:

    print("  Prompt Processing System - Database Initialization")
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
    print("  Database initialization completed successfully!")
  
    
    return 0


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
