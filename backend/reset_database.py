#!/usr/bin/env python3
"""
COMPLETE Database Reset Script
Run this to fix all authentication issues permanently
"""

import asyncio
import asyncpg
import os
from dotenv import load_dotenv

load_dotenv()

async def reset_database():
    """Reset database with correct schema"""
    database_url = os.getenv('DATABASE_URL', 'postgresql://loganalyzer_user:LogAnalyzer2024!@localhost:5432/loganalyzer')
    
    print("🔄 Connecting to database...")
    conn = await asyncpg.connect(database_url)
    
    try:
        print("🗑️  Dropping all authentication tables...")
        
        # Drop all auth tables in correct order
        await conn.execute("DROP TABLE IF EXISTS login_attempts CASCADE")
        await conn.execute("DROP TABLE IF EXISTS user_sessions CASCADE") 
        await conn.execute("DROP TABLE IF EXISTS users CASCADE")
        
        print("✅ All authentication tables dropped")
        
        # Enable UUID extension
        await conn.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
        
        print("🔧 Creating users table with LARGE field sizes...")
        
        # Create users table with LARGE field sizes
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
        
        print("🔧 Creating user_sessions table...")
        
        # User sessions table with large field sizes
        await conn.execute('''
            CREATE TABLE user_sessions (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                session_token VARCHAR(1000) UNIQUE NOT NULL,
                ip_address INET,
                user_agent TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
                last_activity TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                is_active BOOLEAN DEFAULT TRUE
            )
        ''')
        
        print("🔧 Creating login_attempts table...")
        
        # Login attempts tracking with large field sizes
        await conn.execute('''
            CREATE TABLE login_attempts (
                id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                email VARCHAR(500),
                ip_address INET,
                user_agent TEXT,
                success BOOLEAN,
                attempt_time TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                failure_reason VARCHAR(200)
            )
        ''')
        
        print("🔧 Creating indexes...")
        
        # Create indexes
        await conn.execute('CREATE INDEX idx_users_email ON users(email)')
        await conn.execute('CREATE INDEX idx_users_username ON users(username)')
        await conn.execute('CREATE INDEX idx_user_sessions_user_id ON user_sessions(user_id)')
        await conn.execute('CREATE INDEX idx_login_attempts_email ON login_attempts(email)')
        
        print("✅ ALL AUTHENTICATION TABLES CREATED SUCCESSFULLY!")
        print("📊 Table field sizes:")
        
        # Verify field sizes
        result = await conn.fetchrow("""
            SELECT column_name, character_maximum_length 
            FROM information_schema.columns 
            WHERE table_name = 'users' AND column_name IN ('email', 'username', 'password_hash', 'full_name')
            ORDER BY column_name
        """)
        
        # Get all field sizes
        fields = await conn.fetch("""
            SELECT column_name, character_maximum_length, data_type
            FROM information_schema.columns 
            WHERE table_name IN ('users', 'user_sessions', 'login_attempts')
            ORDER BY table_name, column_name
        """)
        
        for field in fields:
            print(f"   {field['column_name']}: {field['character_maximum_length'] or field['data_type']}")
        
        print("\n🎉 DATABASE RESET COMPLETE!")
        print("✅ All field length issues fixed")
        print("✅ Missing columns added")
        print("✅ Ready for authentication")
        
    except Exception as e:
        print(f"❌ Database reset failed: {e}")
        raise
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(reset_database())