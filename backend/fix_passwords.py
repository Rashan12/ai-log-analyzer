import asyncio
import asyncpg
import os
import hashlib
import secrets
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def hash_password(password: str) -> str:
    """Hash password using the same method as auth.py"""
    salt = secrets.token_hex(16)
    password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    return f"{salt}:{password_hash}"

async def fix_passwords():
    """Fix passwords in database"""
    try:
        # Get database URL
        database_url = os.getenv('DATABASE_URL', 'postgresql://loganalyzer_user:LogAnalyzer2024!@localhost:5432/loganalyzer')
        print(f"🔗 Connecting to database...")
        
        # Connect to database
        conn = await asyncpg.connect(database_url)
        print("✅ Connected to database")
        
        # Fix admin password
        print("🔧 Fixing admin password...")
        admin_password_hash = hash_password("password123")
        await conn.execute(
            "UPDATE users SET password_hash = $1 WHERE email = 'admin@admin.com'",
            admin_password_hash
        )
        print(f"✅ Admin password updated: password123 -> {admin_password_hash[:20]}...")
        
        # Fix test password  
        # Load environment variables
        print("🔧 Fixing test password...")
        test_password_hash = hash_password("test123")
        await conn.execute(
            "UPDATE users SET password_hash = $1 WHERE email = 'test@test.com'",
            test_password_hash
        )
        print(f"✅ Test password updated: test123 -> {test_password_hash[:20]}...")
        
        # Verify users
        print("🔍 Verifying users...")
        users = await conn.fetch("SELECT email, username, password_hash FROM users")
        for user in users:
            print(f"   • {user['email']} ({user['username']}) - Hash: {user['password_hash'][:30]}...")
        
        # Close connection
        await conn.close()
        print("🎉 Password fix complete!")
        print("📧 Login credentials:")
        print("   • admin@admin.com / password123")
        print("   • test@test.com / test123")
        
    except Exception as e:
        print(f"❌ Error fixing passwords: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("🚀 Starting password fix script...")
    asyncio.run(fix_passwords())
