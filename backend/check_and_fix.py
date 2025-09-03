#!/usr/bin/env python3
"""
Check and Fix Database Schema
"""

import asyncio
import asyncpg
import os
from dotenv import load_dotenv

async def check_and_fix_database():
    """Check database schema and fix missing columns"""
    load_dotenv()
    database_url = os.getenv('DATABASE_URL', 'postgresql://loganalyzer_user:LogAnalyzer2024!@localhost:5432/loganalyzer')
    
    print("🔍 Connecting to database...")
    conn = await asyncpg.connect(database_url)
    
    try:
        print("\n📊 Current user_sessions table columns:")
        cols = await conn.fetch("""
            SELECT column_name, data_type, character_maximum_length 
            FROM information_schema.columns 
            WHERE table_name = 'user_sessions'
            ORDER BY ordinal_position
        """)
        
        column_names = []
        for col in cols:
            column_names.append(col['column_name'])
            max_length = col['character_maximum_length'] or 'unlimited'
            print(f"   {col['column_name']}: {col['data_type']} ({max_length})")
        
        print(f"\n📋 Found {len(column_names)} columns: {', '.join(column_names)}")
        
        # Check for missing columns and add them
        missing_columns = []
        
        if 'refresh_token' not in column_names:
            missing_columns.append('refresh_token')
            
        if 'user_agent' not in column_names:
            missing_columns.append('user_agent')
            
        if missing_columns:
            print(f"\n🔧 Adding missing columns: {', '.join(missing_columns)}")
            
            for column in missing_columns:
                if column == 'refresh_token':
                    await conn.execute('ALTER TABLE user_sessions ADD COLUMN refresh_token VARCHAR(1000)')
                    print(f"   ✅ Added {column}")
                elif column == 'user_agent':
                    await conn.execute('ALTER TABLE user_sessions ADD COLUMN user_agent TEXT')
                    print(f"   ✅ Added {column}")
        else:
            print("\n✅ All required columns exist")
        
        # Check login_attempts table
        print("\n📊 Current login_attempts table columns:")
        login_cols = await conn.fetch("""
            SELECT column_name, data_type, character_maximum_length 
            FROM information_schema.columns 
            WHERE table_name = 'login_attempts'
            ORDER BY ordinal_position
        """)
        
        login_column_names = []
        for col in login_cols:
            login_column_names.append(col['column_name'])
            max_length = col['character_maximum_length'] or 'unlimited'
            print(f"   {col['column_name']}: {col['data_type']} ({max_length})")
        
        # Add user_agent to login_attempts if missing
        if 'user_agent' not in login_column_names:
            await conn.execute('ALTER TABLE login_attempts ADD COLUMN user_agent TEXT')
            print("   ✅ Added user_agent to login_attempts")
        
        print("\n🎉 Database schema check and fix completed!")
        print("✅ All authentication tables should now work properly")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(check_and_fix_database())