#!/usr/bin/env python3
"""
Database Reset Script for Authentication Tables
Run this to fix the field length issues in the database
"""

import asyncio
import asyncpg
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

async def reset_auth_tables():
    """Reset authentication tables with correct field sizes"""
    
    database_url = os.getenv('DATABASE_URL', 'postgresql://loganalyzer_user:LogAnalyzer2024!@localhost:5432/loganalyzer')
    
    try:
        # Connect to database
        conn = await asyncpg.connect(database_url)
        
        print("🔄 Resetting authentication tables...")
        
        # Drop existing tables (if they exist)
        await conn.execute("DROP TABLE IF EXISTS login_attempts CASCADE")
        await conn.execute("DROP TABLE IF EXISTS user_sessions CASCADE") 
        await conn.execute("DROP TABLE IF EXISTS users CASCADE")
        
        print("✅ Dropped existing auth tables")
        
        # Create users table with CORRECT field sizes
        await conn.execute('''
            CREATE TABLE users (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                email VARCHAR(500) UNIQUE NOT NULL,
                username VARCHAR(200) UNIQUE NOT NULL,
                password_hash VARCHAR(1000) NOT NULL,
                full_name VARCHAR(500),
                is_active BOOLEAN DEFAULT TRUE,
                is_admin BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                last_login TIMESTAMP WITH TIME ZONE,
                email_verified BOOLEAN DEFAULT FALSE
            )
        ''')
        
        # Create user sessions table
        await conn.execute('''
            CREATE TABLE user_sessions (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                session_token VARCHAR(1000) UNIQUE NOT NULL,
                ip_address INET,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
                last_activity TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                is_active BOOLEAN DEFAULT TRUE
            )
        ''')
        
        # Create login attempts table
        await conn.execute('''
            CREATE TABLE login_attempts (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                email VARCHAR(500),
                ip_address INET,
                success BOOLEAN,
                attempt_time TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                failure_reason VARCHAR(200)
            )
        ''')
        
        # Create indexes
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id)')
        
        print("✅ Created new auth tables with correct field sizes")
        
        # Close connection
        await conn.close()
        
        print("🎉 Database reset completed successfully!")
        print("You can now register and login without field length errors.")
        
    except Exception as e:
        print(f"❌ Error resetting database: {e}")
        raise

if __name__ == "__main__":
    asyncio.run(reset_auth_tables())