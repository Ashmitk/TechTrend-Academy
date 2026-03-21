import os
from dotenv import load_dotenv
import pymysql
from database import engine, Base

# Load environment variables
load_dotenv()

DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "password")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "techtrend_db")

def init_database():
    """Create the database if it doesn't exist."""
    print(f"Connecting to MySQL server at {DB_HOST}:{DB_PORT} as {DB_USER}...")
    try:
        # Connect to MySQL server (without specifying database)
        connection = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            port=int(DB_PORT)
        )
        
        cursor = connection.cursor()
        
        # Create database if it doesn't exist
        print(f"Ensuring database '{DB_NAME}' exists...")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
        
        cursor.close()
        connection.close()
        print(f"Database '{DB_NAME}' is ready.")
        
    except pymysql.Error as e:
        print(f"Error connecting to MySQL: {e}")
        print("Please ensure MySQL is running and credentials in .env are correct.")
        return False
        
    return True

def create_tables():
    """Create all tables defined in models using SQLAlchemy."""
    print("Creating tables...")
    try:
        Base.metadata.create_all(bind=engine)
        print("Tables created successfully.")
        return True
    except Exception as e:
        print(f"Error creating tables: {e}")
        return False

if __name__ == "__main__":
    if init_database():
        create_tables()
        print("Database initialization complete.")
