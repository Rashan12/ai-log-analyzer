import sqlite3
import os
from datetime import datetime
from typing import Optional

# Database file path
DB_PATH = "data/app_database.db"

def init_db():
    """Initialize the main application database"""
    try:
        # Ensure data directory exists
        os.makedirs("data", exist_ok=True)
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Create logs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                upload_date TEXT NOT NULL,
                file_path TEXT NOT NULL,
                processed_date TEXT,
                errors_count INTEGER DEFAULT 0,
                file_size INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create analysis table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS analysis_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                log_id INTEGER,
                analysis_type TEXT NOT NULL,
                result_data TEXT,
                confidence_score REAL DEFAULT 0.0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (log_id) REFERENCES logs(id)
            )
        ''')
        
        conn.commit()
        conn.close()
        
        print(f"Database initialized successfully at {DB_PATH}")
        
    except Exception as e:
        print(f"Error initializing database: {e}")
        raise

def get_db_connection() -> sqlite3.Connection:
    """Get database connection"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        return conn
    except Exception as e:
        print(f"Error connecting to database: {e}")
        raise

def save_log_info(filename: str, upload_date: str, file_path: str, 
                  processed_date: str = None, errors_count: int = 0, 
                  file_size: int = 0) -> Optional[int]:
    """Save log file information to database"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO logs (filename, upload_date, file_path, processed_date, errors_count, file_size)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (filename, upload_date, file_path, processed_date, errors_count, file_size))
        
        log_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        print(f"Saved log info with ID: {log_id}")
        return log_id
        
    except Exception as e:
        print(f"Error saving log info: {e}")
        return None

def get_log_info(log_id: int) -> Optional[dict]:
    """Get log information by ID"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM logs WHERE id = ?', (log_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None
        
    except Exception as e:
        print(f"Error getting log info: {e}")
        return None

def save_analysis_result(log_id: int, analysis_type: str, 
                        result_data: str, confidence_score: float = 0.0) -> Optional[int]:
    """Save analysis result to database"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO analysis_results (log_id, analysis_type, result_data, confidence_score)
            VALUES (?, ?, ?, ?)
        ''', (log_id, analysis_type, result_data, confidence_score))
        
        result_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        print(f"Saved analysis result with ID: {result_id}")
        return result_id
        
    except Exception as e:
        print(f"Error saving analysis result: {e}")
        return None

def get_all_logs() -> list:
    """Get all log entries"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM logs ORDER BY created_at DESC')
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
        
    except Exception as e:
        print(f"Error getting all logs: {e}")
        return []