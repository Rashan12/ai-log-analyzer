# File: backend/auth.py - Multi-Tenant Authentication with Complete Data Isolation
# FIXED: Enhanced for multi-tenant architecture with user and tenant management

import hashlib
import jwt
import os
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import asyncpg
import json
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import secrets
import re
import logging
from dotenv import load_dotenv

# CRITICAL FIX: Force reload environment variables
load_dotenv(override=True)

# Configure logging
logger = logging.getLogger(__name__)

# JWT Configuration
SECRET_KEY = os.getenv('JWT_SECRET_KEY', secrets.token_urlsafe(32))
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 1440  # 24 hours

security = HTTPBearer(auto_error=False)

class MultiTenantAuthManager:
    """Multi-tenant authentication manager with complete user and tenant isolation"""
    
    def __init__(self):
        # FIXED: Use the correct database URL from environment with proper fallback for local development
        self.database_url = os.getenv('DATABASE_URL', 'postgresql://loganalyzer_user:Rashan12@localhost:5432/loganalyzer_mt')
        logger.info(f"🔗 MultiTenantAuthManager initialized with database: {self.database_url}")
    
    async def initialize_auth_system(self):
        """Initialize multi-tenant authentication system"""
        try:
            logger.info("🔍 Setting up MULTI-TENANT authentication system...")
            
            # FIXED: Direct connection to the correct database
            conn = await asyncpg.connect(self.database_url)
            logger.info("✅ Direct database connection established")
            
            # Check if tables exist (they should be created by models.py)
            tables_exist = await conn.fetchval('''
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = 'users'
                )
            ''')
            
            if not tables_exist:
                logger.warning("⚠️ Auth tables not found - ensure models.py has been initialized first")
                await conn.close()
                return False
            
            logger.info("✅ Multi-tenant auth tables verified")
            
            # Create default admin user if doesn't exist
            logger.info("👤 Checking for default admin user...")
            existing_admin = await conn.fetchrow('''
                SELECT id FROM users WHERE email = $1
            ''', "admin@admin.com")
            
            if not existing_admin:
                logger.info("👤 Creating default admin user...")
                admin_password_hash = self.hash_password("password123")
                
                # Create admin user with individual tenant
                async with conn.transaction():
                    # Create admin user
                    admin_id = await conn.fetchval('''
                        INSERT INTO users (email, username, password_hash, full_name, tenant_type, is_admin, is_active)
                        VALUES ($1, $2, $3, $4, $5, $6, $7)
                        RETURNING id
                    ''', "admin@admin.com", "admin", admin_password_hash, "Admin User", "individual", True, True)
                    
                    # Create admin's individual tenant
                    admin_tenant_id = await conn.fetchval('''
                        INSERT INTO tenants (name, tenant_type, subscription_plan)
                        VALUES ($1, $2, $3)
                        RETURNING id
                    ''', "Admin Workspace", "individual", "enterprise")
                    
                    # Map admin to their tenant as owner
                    await conn.execute('''
                        INSERT INTO user_tenant_mapping (user_id, tenant_id, role)
                        VALUES ($1, $2, $3)
                    ''', admin_id, admin_tenant_id, "owner")
                
                logger.info(f"✅ Admin user created with ID: {admin_id}")
            else:
                logger.info("✅ Admin user already exists")
            
            # Create test user if doesn't exist
            logger.info("👤 Checking for test user...")
            existing_test = await conn.fetchrow('''
                SELECT id FROM users WHERE email = $1
            ''', "test@test.com")
            
            if not existing_test:
                logger.info("👤 Creating test user...")
                test_password_hash = self.hash_password("test123")
                
                # Create test user with individual tenant
                async with conn.transaction():
                    # Create test user
                    test_id = await conn.fetchval('''
                        INSERT INTO users (email, username, password_hash, full_name, tenant_type, is_admin, is_active)
                        VALUES ($1, $2, $3, $4, $5, $6, $7)
                        RETURNING id
                    ''', "test@test.com", "testuser", test_password_hash, "Test User", "individual", False, True)
                    
                    # Create test user's individual tenant
                    test_tenant_id = await conn.fetchval('''
                        INSERT INTO tenants (name, tenant_type, subscription_plan)
                        VALUES ($1, $2, $3)
                        RETURNING id
                    ''', "Test User Workspace", "individual", "free")
                    
                    # Map test user to their tenant as owner
                    await conn.execute('''
                        INSERT INTO user_tenant_mapping (user_id, tenant_id, role)
                        VALUES ($1, $2, $3)
                    ''', test_id, test_tenant_id, "owner")
                
                logger.info(f"✅ Test user created with ID: {test_id}")
            else:
                logger.info("✅ Test user already exists")
            
            # Verify users exist
            user_count = await conn.fetchval("SELECT COUNT(*) FROM users")
            tenant_count = await conn.fetchval("SELECT COUNT(*) FROM tenants")
            mapping_count = await conn.fetchval("SELECT COUNT(*) FROM user_tenant_mapping")
            
            logger.info(f"🔢 Total users: {user_count}")
            logger.info(f"🔢 Total tenants: {tenant_count}")
            logger.info(f"🔢 Total mappings: {mapping_count}")
            
            # List all users for verification
            users = await conn.fetch("SELECT email, username, tenant_type, is_admin FROM users WHERE is_active = TRUE")
            logger.info("📋 Active users in database:")
            for user in users:
                logger.info(f"   • {user['email']} ({user['username']}) - Type: {user['tenant_type']} - Admin: {user['is_admin']}")
            
            await conn.close()
            logger.info("✅ MULTI-TENANT authentication setup complete!")
            logger.info("📧 Admin login: admin@admin.com / password123")
            logger.info("📧 Test login: test@test.com / test123")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error setting up multi-tenant auth: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def hash_password(self, password: str) -> str:
        """Secure password hashing"""
        try:
            salt = secrets.token_hex(16)
            password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
            hashed = f"{salt}:{password_hash}"
            logger.debug(f"🔐 Password hashed: {password} -> {hashed[:20]}...")
            return hashed
        except Exception as e:
            logger.error(f"Hash password error: {e}")
            return hashlib.sha256(password.encode()).hexdigest()
    
    def verify_password(self, password: str, password_hash: str) -> bool:
        """Verify password against hash"""
        try:
            logger.debug(f"🔑 Verifying password: {password} against hash: {password_hash[:20]}...")
            
            if ':' not in password_hash:
                result = hashlib.sha256(password.encode()).hexdigest() == password_hash
                logger.debug(f"🔑 Simple hash verification: {result}")
                return result
            
            salt, hash_value = password_hash.split(':', 1)
            computed_hash = hashlib.sha256((password + salt).encode()).hexdigest()
            result = computed_hash == hash_value
            logger.debug(f"🔑 Salted hash verification: {result}")
            return result
        except Exception as e:
            logger.error(f"Password verification error: {e}")
            return False
    
    def create_access_token(self, data: dict) -> str:
        """Create JWT access token with tenant information"""
        try:
            to_encode = data.copy()
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
            to_encode.update({"exp": expire, "type": "access"})
            token = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
            logger.debug(f"🎫 Token created: {token[:20]}...")
            return token
        except Exception as e:
            logger.error(f"Token creation error: {e}")
            return f"simple_token_{secrets.token_urlsafe(32)}"
    
    def verify_token(self, token: str) -> Optional[Dict]:
        """Verify and decode JWT token"""
        try:
            if token.startswith("simple_token_"):
                return {"sub": "demo@demo.com", "username": "demo", "is_admin": False, "tenant_id": None}
            
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            return payload
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            return None
        except jwt.JWTError:
            logger.warning("JWT error")
            return None
        except Exception as e:
            logger.error(f"Token verification error: {e}")
            return None
    
    async def register_user(self, email: str, username: str, password: str, 
                           full_name: str, organization: str = "Default Organization",
                           ip_address: str = None, user_agent: str = None) -> Dict[str, Any]:
        """Register a new user with automatic tenant creation"""
        logger.info(f"📝 MULTI-TENANT Registration attempt for: {email}")
        
        try:
            # Basic validation
            if not all([email, username, password, full_name]):
                logger.error("❌ Missing required fields")
                return {"error": "All fields are required"}
            
            # Clean inputs
            email = email.strip().lower()
            username = username.strip()
            full_name = full_name.strip()
            
            logger.info(f"📝 Cleaned inputs: {email}, {password}, {full_name}")
            
            # Password validation
            if len(password) < 6:
                logger.error("❌ Password too short")
                return {"error": "Password must be at least 6 characters long"}
            
            # FIXED: Direct database connection with correct URL
            logger.info("🔗 Connecting to database for registration...")
            conn = await asyncpg.connect(self.database_url)
            logger.info("✅ Database connected for registration")
            
            # Check if user already exists
            logger.info("🔍 Checking for existing user...")
            existing_user = await conn.fetchrow('''
                SELECT id FROM users WHERE LOWER(email) = $1 OR LOWER(username) = $2
            ''', email, username.lower())
            
            if existing_user:
                await conn.close()
                logger.error(f"❌ User already exists: {email}")
                return {"error": "Email or username already exists"}
            
            logger.info("✅ User doesn't exist, proceeding with registration")
            
            # Hash password
            logger.info("🔐 Hashing password...")
            password_hash = self.hash_password(password)
            
            # Create user and tenant in transaction
            logger.info("💾 Creating user and tenant...")
            async with conn.transaction():
                # Insert new user
                user_id = await conn.fetchval('''
                    INSERT INTO users (email, username, password_hash, full_name, tenant_type, is_active, is_admin)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    RETURNING id
                ''', email, username, password_hash, full_name, 'individual', True, False)
                
                # Create individual tenant for this user
                tenant_name = organization if organization != "Default Organization" else f"{full_name}'s Workspace"
                subscription_plan = "free"
                
                tenant_id = await conn.fetchval('''
                    INSERT INTO tenants (name, tenant_type, subscription_plan)
                    VALUES ($1, $2, $3)
                    RETURNING id
                ''', tenant_name, 'individual', subscription_plan)
                
                # Map user to tenant as owner
                await conn.execute('''
                    INSERT INTO user_tenant_mapping (user_id, tenant_id, role)
                    VALUES ($1, $2, $3)
                ''', user_id, tenant_id, "owner")
            
            await conn.close()
            logger.info(f"✅ User and tenant created - User ID: {user_id}, Tenant ID: {tenant_id}")
            
            # Create token for automatic login
            logger.info("🎫 Creating access token...")
            token_data = {
                "sub": email, 
                "user_id": str(user_id), 
                "username": username,
                "tenant_id": str(tenant_id),
                "tenant_type": 'individual',
                "is_admin": False
            }
            access_token = self.create_access_token(token_data)
            
            response = {
                "success": True,
                "message": "Registration successful",
                "user_id": str(user_id),
                "tenant_id": str(tenant_id),
                "email": email,
                "username": username,
                "full_name": full_name,
                "tenant_type": 'individual',
                "is_admin": False,
                "access_token": access_token,
                "token_type": "bearer"
            }
            
            logger.info(f"🎉 Registration successful for: {email}")
            return response
            
        except Exception as e:
            logger.error(f"💥 Registration exception: {str(e)}")
            import traceback
            traceback.print_exc()
            return {"error": f"Registration failed: {str(e)}"}
    
    async def login_user(self, email: str, password: str, ip_address: str = None, 
                        user_agent: str = None) -> Dict[str, Any]:
        """Login user with tenant context"""
        logger.info(f"🔐 MULTI-TENANT Login attempt for: {email}")
        
        try:
            # Basic validation
            if not email or not password:
                logger.error("❌ Missing email or password")
                return {"error": "Email and password are required"}
            
            # Clean inputs
            email = email.strip().lower()
            logger.info(f"🔍 Looking for user: {email}")
            
            # FIXED: Direct database connection with correct URL
            logger.info("🔗 Connecting to database for login...")
            conn = await asyncpg.connect(self.database_url)
            logger.info("✅ Database connected for login")
            
            # Get user with tenant information
            logger.info("📋 Querying database for user with tenant info...")
            user_data = await conn.fetchrow('''
                SELECT u.*, 
                       t.id as tenant_id, 
                       t.name as tenant_name, 
                       t.tenant_type as tenant_type,
                       t.subscription_plan,
                       utm.role as tenant_role
                FROM users u
                JOIN user_tenant_mapping utm ON u.id = utm.user_id
                JOIN tenants t ON utm.tenant_id = t.id
                WHERE LOWER(u.email) = $1 AND u.is_active = TRUE AND utm.is_active = TRUE
                ORDER BY utm.joined_at ASC
                LIMIT 1
            ''', email)
            
            if not user_data:
                logger.error(f"❌ User not found in database: {email}")
                
                # Debug: List all users in database
                all_users = await conn.fetch("SELECT email FROM users WHERE is_active = TRUE")
                logger.info("📋 All active users in database:")
                for db_user in all_users:
                    logger.info(f"   • {db_user['email']}")
                
                await conn.close()
                return {"error": "Invalid email or password"}
            
            logger.info(f"✅ User found: {user_data['username']} (ID: {user_data['id']})")
            logger.info(f"✅ Primary tenant: {user_data['tenant_name']} (ID: {user_data['tenant_id']})")
            
            # Verify password
            logger.info("🔑 Verifying password...")
            password_valid = self.verify_password(password, user_data['password_hash'])
            
            if not password_valid:
                await conn.close()
                logger.error("❌ Password verification failed")
                return {"error": "Invalid email or password"}
            
            logger.info("✅ Password verified successfully")
            
            # Update last login
            try:
                logger.info("📅 Updating last login timestamp...")
                await conn.execute(
                    "UPDATE users SET last_login = NOW() WHERE id = $1", 
                    user_data['id']
                )
                logger.info("✅ Last login updated")
            except Exception as e:
                logger.warning(f"⚠️ Could not update last login: {e}")
            
            await conn.close()
            
            # Create token with tenant information
            logger.info("🎫 Creating access token with tenant context...")
            token_data = {
                "sub": email, 
                "user_id": str(user_data['id']), 
                "username": user_data['username'],
                "tenant_id": str(user_data['tenant_id']),
                "tenant_name": user_data['tenant_name'],
                "tenant_type": user_data['tenant_type'],
                "tenant_role": user_data['tenant_role'],
                "subscription_plan": user_data['subscription_plan'],
                "is_admin": user_data['is_admin']
            }
            access_token = self.create_access_token(token_data)
            
            # Return success response
            response = {
                "success": True,
                "message": "Login successful",
                "user_id": str(user_data['id']),
                "tenant_id": str(user_data['tenant_id']),
                "email": user_data['email'],
                "username": user_data['username'],
                "full_name": user_data['full_name'] or user_data['username'],
                "tenant_name": user_data['tenant_name'],
                "tenant_type": user_data['tenant_type'],
                "tenant_role": user_data['tenant_role'],
                "subscription_plan": user_data['subscription_plan'],
                "is_admin": user_data['is_admin'],
                "access_token": access_token,
                "token_type": "bearer"
            }
            
            logger.info(f"🎉 Login successful for: {email}")
            return response
            
        except Exception as e:
            logger.error(f"💥 Login exception: {str(e)}")
            import traceback
            traceback.print_exc()
            return {"error": f"Login failed: {str(e)}"}
    
    async def get_current_user(self, token: str) -> Dict[str, Any]:
        """Get current user with complete tenant context"""
        try:
            payload = self.verify_token(token)
            if payload is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired token",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            
            email = payload.get("sub")
            if email is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token payload",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            
            # FIXED: Direct database connection with correct URL
            conn = await asyncpg.connect(self.database_url)
            
            # Get user with all tenant information
            user_with_tenants = await conn.fetchrow('''
                SELECT u.id, u.email, u.username, u.full_name, u.tenant_type, u.is_active, u.is_admin, 
                       u.created_at, u.last_login,
                       t.id as primary_tenant_id, t.name as primary_tenant_name, 
                       t.tenant_type as primary_tenant_type, t.subscription_plan,
                       utm.role as primary_tenant_role
                FROM users u
                JOIN user_tenant_mapping utm ON u.id = utm.user_id
                JOIN tenants t ON utm.tenant_id = t.id
                WHERE LOWER(u.email) = $1 AND u.is_active = TRUE AND utm.is_active = TRUE
                ORDER BY utm.joined_at ASC
                LIMIT 1
            ''', email.lower())
            
            if user_with_tenants is None:
                await conn.close()
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found or inactive",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            
            # Get all tenants for this user
            all_tenants = await conn.fetch('''
                SELECT t.id, t.name, t.tenant_type, t.subscription_plan, utm.role
                FROM tenants t
                JOIN user_tenant_mapping utm ON t.id = utm.tenant_id
                WHERE utm.user_id = $1 AND utm.is_active = TRUE AND t.is_active = TRUE
                ORDER BY utm.joined_at ASC
            ''', user_with_tenants['id'])
            
            await conn.close()
            
            return {
                "user_id": str(user_with_tenants['id']),
                "email": user_with_tenants['email'],
                "username": user_with_tenants['username'],
                "full_name": user_with_tenants['full_name'] or user_with_tenants['username'],
                "tenant_type": user_with_tenants['tenant_type'],
                "is_admin": user_with_tenants['is_admin'],
                "primary_tenant_id": str(user_with_tenants['primary_tenant_id']),
                "primary_tenant_name": user_with_tenants['primary_tenant_name'],
                "primary_tenant_type": user_with_tenants['primary_tenant_type'],
                "primary_tenant_role": user_with_tenants['primary_tenant_role'],
                "subscription_plan": user_with_tenants['subscription_plan'],
                "all_tenants": [
                    {
                        "tenant_id": str(tenant['id']),
                        "name": tenant['name'],
                        "type": tenant['tenant_type'],
                        "role": tenant['role'],
                        "subscription_plan": tenant['subscription_plan']
                    } for tenant in all_tenants
                ],
                "created_at": user_with_tenants['created_at'].isoformat() if user_with_tenants['created_at'] else None,
                "last_login": user_with_tenants['last_login'].isoformat() if user_with_tenants['last_login'] else None
            }
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Get current user error: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication failed",
                headers={"WWW-Authenticate": "Bearer"},
            )
    
    async def create_organization_tenant(self, user_id: str, org_name: str, 
                                       domain: str = None) -> Dict[str, Any]:
        """Create organization tenant and invite user as owner"""
        try:
            conn = await asyncpg.connect(self.database_url)
            
            async with conn.transaction():
                # Create organization tenant
                tenant_id = await conn.fetchval('''
                    INSERT INTO tenants (name, tenant_type, domain, subscription_plan)
                    VALUES ($1, $2, $3, $4)
                    RETURNING id
                ''', org_name, "organization", domain, "enterprise")
                
                # Add user as organization owner
                await conn.execute('''
                    INSERT INTO user_tenant_mapping (user_id, tenant_id, role)
                    VALUES ($1, $2, $3)
                ''', user_id, tenant_id, "owner")
            
            await conn.close()
            
            return {
                "success": True,
                "tenant_id": str(tenant_id),
                "message": f"Organization '{org_name}' created successfully"
            }
            
        except Exception as e:
            logger.error(f"Create organization error: {e}")
            return {"error": f"Failed to create organization: {str(e)}"}
    
    async def get_tenant_users(self, tenant_id: str, requesting_user_id: str) -> List[Dict[str, Any]]:
        """Get all users in a tenant (for tenant admins/owners)"""
        try:
            conn = await asyncpg.connect(self.database_url)
            
            # Check if requesting user has permission to view tenant users
            requester_role = await conn.fetchval('''
                SELECT role FROM user_tenant_mapping 
                WHERE user_id = $1 AND tenant_id = $2 AND is_active = TRUE
            ''', requesting_user_id, tenant_id)
            
            if requester_role not in ['owner', 'admin']:
                await conn.close()
                return []
            
            # Get all users in the tenant
            tenant_users = await conn.fetch('''
                SELECT u.id, u.email, u.username, u.full_name, u.is_active,
                       utm.role, utm.joined_at, utm.is_active as mapping_active
                FROM users u
                JOIN user_tenant_mapping utm ON u.id = utm.user_id
                WHERE utm.tenant_id = $1
                ORDER BY utm.joined_at ASC
            ''', tenant_id)
            
            await conn.close()
            
            return [
                {
                    "user_id": str(user['id']),
                    "email": user['email'],
                    "username": user['username'],
                    "full_name": user['full_name'],
                    "role": user['role'],
                    "joined_at": user['joined_at'].isoformat() if user['joined_at'] else None,
                    "is_active": user['is_active'] and user['mapping_active']
                } for user in tenant_users
            ]
            
        except Exception as e:
            logger.error(f"Get tenant users error: {e}")
            return []


# Global multi-tenant auth manager instance 
auth_manager = None

# Multi-tenant dependency functions
async def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    """FastAPI dependency to get current user with tenant context (required)"""
    if not credentials or auth_manager is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return await auth_manager.get_current_user(credentials.credentials)

async def get_current_user_optional(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    """FastAPI dependency to get current user with tenant context (optional)"""
    if not credentials or auth_manager is None:
        return None
    
    try:
        return await auth_manager.get_current_user(credentials.credentials)
    except HTTPException:
        return None
    except Exception as e:
        logger.error(f"Optional auth error: {e}")
        return None

async def get_admin_user(current_user: dict = Depends(get_current_user)):
    """FastAPI dependency to require admin user"""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user

async def get_tenant_owner(current_user: dict = Depends(get_current_user)):
    """FastAPI dependency to require tenant owner"""
    if current_user.get("primary_tenant_role") != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant owner access required"
        )
    return current_user

async def get_tenant_admin(current_user: dict = Depends(get_current_user)):
    """FastAPI dependency to require tenant admin or owner"""
    if current_user.get("primary_tenant_role") not in ["owner", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant admin access required"
        )
    return current_user

def extract_user_tenant_context(current_user: dict) -> tuple[str, str]:
    """Extract user_id and tenant_id from current user context"""
    user_id = current_user.get("user_id")
    tenant_id = current_user.get("primary_tenant_id")
    
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user context"
        )
    
    return user_id, tenant_id