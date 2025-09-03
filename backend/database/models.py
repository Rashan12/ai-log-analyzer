# File: backend/database/models.py - Multi-Tenant Database Models
# FIXED: Enhanced for complete multi-tenant architecture with data isolation

import asyncpg
import os
import json
import logging
import uuid
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dotenv import load_dotenv
from contextlib import asynccontextmanager

# CRITICAL FIX: Force reload environment variables
load_dotenv(override=True)  # Force reload .env file

# Configure logging with safe format (no tenant_id during startup)
logger = logging.getLogger(__name__)

class MultiTenantDatabase:
    """Multi-tenant PostgreSQL database manager with complete data isolation"""
    
    def __init__(self):
        self.pool = None
        # FIXED: Use the correct database URL with proper fallback for local development
        self.database_url = os.getenv("DATABASE_URL", "postgresql://loganalyzer_user:Rashan12@localhost:5432/loganalyzer_mt")
        
        # CRITICAL DEBUG: Log what database URL is being used
        logger.info(f"🔗 MultiTenantDatabase initialized with URL: {self.database_url}")
        
        self.initialized = False
        
    async def initialize(self):
        """Initialize database connection pool and create all tables"""
        try:
            logger.info("Initializing multi-tenant database...")
            logger.info(f"🔗 Connecting to database: {self.database_url}")
            
            # Create connection pool
            self.pool = await asyncpg.create_pool(
                self.database_url,
                min_size=5,
                max_size=20,
                command_timeout=60,
                server_settings={
                    'jit': 'off'  # Disable JIT for better performance
                }
            )
            
            # Test connection
            async with self.pool.acquire() as conn:
                await conn.execute("SELECT 1")
            
            logger.info("✅ Database connection pool created successfully")
            
            # Create all tables with multi-tenant support
            await self.create_tables()
            self.initialized = True
            logger.info("✅ Multi-tenant database initialized successfully")
            
        except Exception as e:
            logger.error(f"❌ Database initialization failed: {e}")
            # Don't raise - allow system to start with limited functionality
            self.initialized = False
            
    async def create_tables(self):
        """Create all necessary database tables with multi-tenant architecture"""
        try:
            async with self.pool.acquire() as conn:
                # Enable UUID extension
                await conn.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
                
                # ========================================
                # USER AND TENANT MANAGEMENT TABLES
                # ========================================
                
                # Users table (enhanced for multi-tenancy)
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS users (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        email VARCHAR(500) UNIQUE NOT NULL,
                        username VARCHAR(200) UNIQUE NOT NULL,
                        password_hash VARCHAR(1000) NOT NULL,
                        full_name VARCHAR(500),
                        tenant_type VARCHAR(50) DEFAULT 'individual', -- 'individual' or 'organization'
                        subscription_plan VARCHAR(100) DEFAULT 'free', -- 'free', 'premium', 'enterprise'
                        is_active BOOLEAN DEFAULT TRUE,
                        is_admin BOOLEAN DEFAULT FALSE,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        last_login TIMESTAMP WITH TIME ZONE,
                        metadata JSONB DEFAULT '{}'
                    )
                ''')
                
                # Tenants table (for organizations)
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS tenants (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        name VARCHAR(500) NOT NULL,
                        tenant_type VARCHAR(50) DEFAULT 'organization', -- 'individual' or 'organization'
                        domain VARCHAR(200), -- organization domain if applicable
                        subscription_plan VARCHAR(100) DEFAULT 'enterprise',
                        is_active BOOLEAN DEFAULT TRUE,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        settings JSONB DEFAULT '{}',
                        billing_info JSONB DEFAULT '{}'
                    )
                ''')
                
                # User-Tenant mapping (many-to-many relationship)
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS user_tenant_mapping (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                        tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
                        role VARCHAR(100) DEFAULT 'member', -- 'owner', 'admin', 'member', 'viewer'
                        permissions JSONB DEFAULT '{}',
                        joined_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        is_active BOOLEAN DEFAULT TRUE,
                        UNIQUE(user_id, tenant_id)
                    )
                ''')
                
                # ========================================
                # ISOLATED LOG FILES TABLE
                # ========================================
                
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS log_files (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
                        filename VARCHAR(500) NOT NULL,
                        file_path TEXT NOT NULL,
                        file_size BIGINT NOT NULL,
                        file_type VARCHAR(100),
                        upload_date TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        processed_date TIMESTAMP WITH TIME ZONE,
                        processing_status VARCHAR(50) DEFAULT 'pending',
                        error_count INTEGER DEFAULT 0,
                        warning_count INTEGER DEFAULT 0,
                        metadata JSONB DEFAULT '{}',
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                    )
                ''')
                
                # ========================================
                # ISOLATED LOG ENTRIES TABLE
                # ========================================
                
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS log_entries (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
                        file_id UUID REFERENCES log_files(id) ON DELETE CASCADE,
                        line_number INTEGER,
                        timestamp TIMESTAMP WITH TIME ZONE,
                        log_level VARCHAR(50),
                        message TEXT,
                        error_type VARCHAR(100),
                        severity VARCHAR(50),
                        source VARCHAR(500),
                        anomaly_score FLOAT DEFAULT 0,
                        metadata JSONB DEFAULT '{}',
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                    )
                ''')
                
                # ========================================
                # ISOLATED CHAT SESSIONS TABLE
                # ========================================
                
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS chat_sessions (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
                        session_id VARCHAR(500) UNIQUE NOT NULL,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        last_activity TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        metadata JSONB DEFAULT '{}'
                    )
                ''')
                
                # ========================================
                # ISOLATED CHAT MESSAGES TABLE
                # ========================================
                
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS chat_messages (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
                        session_id VARCHAR(500) NOT NULL,
                        message_type VARCHAR(50) NOT NULL, -- 'user' or 'assistant'
                        content TEXT NOT NULL,
                        timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        metadata JSONB DEFAULT '{}',
                        file_references UUID[] DEFAULT ARRAY[]::UUID[]
                    )
                ''')
                
                # ========================================
                # ISOLATED RAG KNOWLEDGE TABLE - FIXED CONSTRAINT
                # ========================================
                
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS rag_knowledge (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
                        chunk_text TEXT NOT NULL,
                        embedding BYTEA,
                        chunk_hash VARCHAR(64), -- For deduplication within user scope
                        metadata JSONB DEFAULT '{}',
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        UNIQUE(user_id, chunk_text) -- FIXED: Add unique constraint for ON CONFLICT
                    )
                ''')
                
                # ========================================
                # ISOLATED ANALYTICS METRICS TABLE
                # ========================================
                
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS analytics_metrics (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
                        metric_name VARCHAR(100) NOT NULL,
                        metric_value FLOAT NOT NULL,
                        metric_type VARCHAR(50) NOT NULL, -- 'performance', 'usage', 'error', etc.
                        timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        metadata JSONB DEFAULT '{}'
                    )
                ''')
                
                # ========================================
                # ISOLATED SEARCH QUERIES TABLE
                # ========================================
                
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS search_queries (
                        id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
                        query TEXT NOT NULL,
                        filters JSONB DEFAULT '{}',
                        results_count INTEGER DEFAULT 0,
                        execution_time FLOAT DEFAULT 0,
                        timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                        session_id VARCHAR(500)
                    )
                ''')
                
                # ========================================
                # SAFELY CREATE INDEXES
                # ========================================
                
                # User-based indexes (with IF NOT EXISTS)
                indexes_to_create = [
                    'CREATE INDEX IF NOT EXISTS idx_log_files_user_id ON log_files(user_id)',
                    'CREATE INDEX IF NOT EXISTS idx_log_files_tenant_id ON log_files(tenant_id)',
                    'CREATE INDEX IF NOT EXISTS idx_log_files_user_upload_date ON log_files(user_id, upload_date)',
                    
                    'CREATE INDEX IF NOT EXISTS idx_log_entries_user_id ON log_entries(user_id)',
                    'CREATE INDEX IF NOT EXISTS idx_log_entries_tenant_id ON log_entries(tenant_id)',
                    'CREATE INDEX IF NOT EXISTS idx_log_entries_user_timestamp ON log_entries(user_id, timestamp)',
                    'CREATE INDEX IF NOT EXISTS idx_log_entries_user_file_id ON log_entries(user_id, file_id)',
                    
                    'CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_id ON chat_sessions(user_id)',
                    'CREATE INDEX IF NOT EXISTS idx_chat_sessions_tenant_id ON chat_sessions(tenant_id)',
                    'CREATE INDEX IF NOT EXISTS idx_chat_messages_user_id ON chat_messages(user_id)',
                    'CREATE INDEX IF NOT EXISTS idx_chat_messages_tenant_id ON chat_messages(tenant_id)',
                    'CREATE INDEX IF NOT EXISTS idx_chat_messages_user_session ON chat_messages(user_id, session_id)',
                    
                    'CREATE INDEX IF NOT EXISTS idx_rag_knowledge_user_id ON rag_knowledge(user_id)',
                    'CREATE INDEX IF NOT EXISTS idx_rag_knowledge_tenant_id ON rag_knowledge(tenant_id)',
                    'CREATE INDEX IF NOT EXISTS idx_rag_knowledge_user_created ON rag_knowledge(user_id, created_at DESC)',
                    
                    'CREATE INDEX IF NOT EXISTS idx_analytics_metrics_user_id ON analytics_metrics(user_id)',
                    'CREATE INDEX IF NOT EXISTS idx_analytics_metrics_tenant_id ON analytics_metrics(tenant_id)',
                    'CREATE INDEX IF NOT EXISTS idx_search_queries_user_id ON search_queries(user_id)',
                    'CREATE INDEX IF NOT EXISTS idx_search_queries_tenant_id ON search_queries(tenant_id)',
                    
                    # User management indexes
                    'CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)',
                    'CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)',
                    'CREATE INDEX IF NOT EXISTS idx_user_tenant_mapping_user_id ON user_tenant_mapping(user_id)',
                    'CREATE INDEX IF NOT EXISTS idx_user_tenant_mapping_tenant_id ON user_tenant_mapping(tenant_id)'
                ]
                
                # Create indexes one by one to avoid conflicts
                for index_sql in indexes_to_create:
                    try:
                        await conn.execute(index_sql)
                    except Exception as idx_error:
                        logger.warning(f"Index creation skipped (likely already exists): {idx_error}")
                
                logger.info("✅ Multi-tenant database tables and indexes created successfully")
                
        except Exception as e:
            logger.error(f"❌ Table creation failed: {e}")
            # Don't raise - allow system to continue with existing schema
    
    @asynccontextmanager
    async def get_connection(self):
        """Get database connection from pool"""
        if not self.pool:
            raise Exception("Database not initialized")
        
        async with self.pool.acquire() as conn:
            yield conn
    
    async def close(self):
        """Close database connection pool"""
        if self.pool:
            await self.pool.close()
            logger.info("Database connection pool closed")


class MultiTenantQueries:
    """Multi-tenant database queries with complete data isolation - FIXED DATE HANDLING"""
    
    def __init__(self, db: MultiTenantDatabase):
        self.db = db
    
    # ========================================
    # HELPER METHOD: SAFE DATE CONVERSION
    # ========================================
    
    def _convert_to_datetime(self, date_input: Any) -> datetime:
        """FIXED: Safely convert various date inputs to datetime objects"""
        try:
            if isinstance(date_input, datetime):
                return date_input
            elif isinstance(date_input, str):
                # Try multiple date formats
                formats = [
                    '%Y-%m-%d %H:%M:%S',    # 2025-04-30 00:00:00
                    '%Y-%m-%d',             # 2025-04-30
                    '%Y/%m/%d',             # 2025/04/30
                    '%m/%d/%Y',             # 04/30/2025
                    '%d-%m-%Y',             # 30-04-2025
                    '%Y-%m-%dT%H:%M:%S',    # 2025-04-30T00:00:00
                    '%Y-%m-%d %H:%M:%S.%f', # 2025-04-30 00:00:00.000
                ]
                
                for fmt in formats:
                    try:
                        return datetime.strptime(date_input, fmt)
                    except ValueError:
                        continue
                
                # If all formats fail, try parsing with dateutil if available
                try:
                    from dateutil.parser import parse
                    return parse(date_input)
                except:
                    pass
                
                # Last resort: assume it's a date and add time
                if len(date_input) == 10 and '-' in date_input:  # YYYY-MM-DD format
                    return datetime.strptime(f"{date_input} 00:00:00", '%Y-%m-%d %H:%M:%S')
                
                logger.warning(f"Could not parse date string: {date_input}")
                return datetime.now()
            else:
                logger.warning(f"Unexpected date type: {type(date_input)}")
                return datetime.now()
        except Exception as e:
            logger.error(f"Date conversion error: {e}")
            return datetime.now()
    
    # ========================================
    # USER AND TENANT MANAGEMENT
    # ========================================
    
    async def create_user_with_tenant(self, user_data: Dict[str, Any]) -> Dict[str, str]:
        """Create user and automatically create individual tenant"""
        try:
            async with self.db.get_connection() as conn:
                async with conn.transaction():
                    # Create user
                    user_id = await conn.fetchval('''
                        INSERT INTO users (email, username, password_hash, full_name, tenant_type)
                        VALUES ($1, $2, $3, $4, $5)
                        RETURNING id
                    ''', user_data['email'], user_data['username'], user_data['password_hash'], 
                        user_data['full_name'], 'individual')
                    
                    # Create individual tenant for this user
                    tenant_id = await conn.fetchval('''
                        INSERT INTO tenants (name, tenant_type, subscription_plan)
                        VALUES ($1, $2, $3)
                        RETURNING id
                    ''', f"{user_data['full_name']}'s Workspace", 'individual', 'free')
                    
                    # Map user to tenant as owner
                    await conn.execute('''
                        INSERT INTO user_tenant_mapping (user_id, tenant_id, role)
                        VALUES ($1, $2, $3)
                    ''', user_id, tenant_id, 'owner')
                    
                    return {
                        'user_id': str(user_id),
                        'tenant_id': str(tenant_id)
                    }
                    
        except Exception as e:
            logger.error(f"Failed to create user with tenant: {e}")
            raise
    
    async def get_user_context(self, user_id: str) -> Dict[str, Any]:
        """Get complete user context including tenants and permissions"""
        try:
            async with self.db.get_connection() as conn:
                # Get user info
                user = await conn.fetchrow('''
                    SELECT * FROM users WHERE id = $1 AND is_active = TRUE
                ''', user_id)
                
                if not user:
                    return None
                
                # Get user's tenants and roles
                tenants = await conn.fetch('''
                    SELECT t.*, utm.role, utm.permissions
                    FROM tenants t
                    JOIN user_tenant_mapping utm ON t.id = utm.tenant_id
                    WHERE utm.user_id = $1 AND utm.is_active = TRUE AND t.is_active = TRUE
                ''', user_id)
                
                return {
                    'user': dict(user),
                    'tenants': [dict(tenant) for tenant in tenants],
                    'primary_tenant_id': str(tenants[0]['id']) if tenants else None
                }
                
        except Exception as e:
            logger.error(f"Failed to get user context: {e}")
            return None
    
    # ========================================
    # ISOLATED LOG FILE OPERATIONS
    # ========================================
    
    async def insert_log_file(self, user_id: str, tenant_id: str, file_data: Dict[str, Any]) -> str:
        """Insert log file with user isolation"""
        try:
            async with self.db.get_connection() as conn:
                # Ensure metadata is properly handled
                metadata_str = json.dumps(file_data.get('metadata', {}))
                if len(metadata_str) > 50000:
                    essential_metadata = {
                        'original_filename': file_data['metadata'].get('original_filename', ''),
                        'upload_timestamp': file_data['metadata'].get('upload_timestamp', ''),
                        'content_type': file_data['metadata'].get('content_type', ''),
                        'uploaded_by': user_id
                    }
                    metadata_str = json.dumps(essential_metadata)
                
                file_id = await conn.fetchval('''
                    INSERT INTO log_files (user_id, tenant_id, filename, file_path, file_size, file_type, metadata)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    RETURNING id
                ''', user_id, tenant_id, file_data['filename'][:500], file_data['file_path'], 
                    file_data['file_size'], file_data['file_type'], metadata_str)
                
                return str(file_id)
                
        except Exception as e:
            logger.error(f"Failed to insert log file: {e}")
            raise
    
    async def get_user_log_files(self, user_id: str, tenant_id: str = None, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """Get user's log files with tenant isolation"""
        try:
            async with self.db.get_connection() as conn:
                if tenant_id:
                    # Get files for specific tenant
                    files = await conn.fetch('''
                        SELECT * FROM log_files 
                        WHERE user_id = $1 AND tenant_id = $2
                        ORDER BY upload_date DESC
                        LIMIT $3 OFFSET $4
                    ''', user_id, tenant_id, limit, offset)
                else:
                    # Get all files for user across all their tenants
                    files = await conn.fetch('''
                        SELECT lf.* FROM log_files lf
                        JOIN user_tenant_mapping utm ON lf.tenant_id = utm.tenant_id
                        WHERE utm.user_id = $1 AND utm.is_active = TRUE
                        ORDER BY lf.upload_date DESC
                        LIMIT $2 OFFSET $3
                    ''', user_id, limit, offset)
                
                return [dict(file) for file in files]
                
        except Exception as e:
            logger.error(f"Failed to get user log files: {e}")
            return []
    
    # ========================================
    # ISOLATED LOG ENTRIES OPERATIONS - FIXED DATE HANDLING
    # ========================================
    
    async def insert_log_entry(self, user_id: str, tenant_id: str, entry_data: Dict[str, Any]) -> str:
        """Insert log entry with user isolation"""
        try:
            async with self.db.get_connection() as conn:
                entry_id = await conn.fetchval('''
                    INSERT INTO log_entries (
                        user_id, tenant_id, file_id, line_number, timestamp, 
                        log_level, message, error_type, severity, source, metadata
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    RETURNING id
                ''', user_id, tenant_id, entry_data.get('file_id'),
                    entry_data.get('line_number', 0), entry_data.get('timestamp'),
                    entry_data.get('log_level', 'UNKNOWN'), entry_data.get('message', '')[:1000],
                    entry_data.get('error_type', 'UNKNOWN'), entry_data.get('severity', 'LOW'),
                    entry_data.get('source', ''), json.dumps(entry_data.get('metadata', {})))
                
                return str(entry_id)
                
        except Exception as e:
            logger.error(f"Failed to insert log entry: {e}")
            raise
    
    async def get_user_log_entries(self, user_id: str, tenant_id: str = None, 
                                 filters: Dict[str, Any] = None, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """FIXED: Get user's log entries with tenant isolation and proper date filtering"""
        try:
            async with self.db.get_connection() as conn:
                # Base query with user isolation
                base_query = '''
                    SELECT le.* FROM log_entries le
                    JOIN log_files lf ON le.file_id = lf.id
                    WHERE le.user_id = $1
                '''
                params = [user_id]
                param_count = 1
                
                # Add tenant filter if specified
                if tenant_id:
                    param_count += 1
                    base_query += f" AND le.tenant_id = ${param_count}"
                    params.append(tenant_id)
                
                # Add additional filters with PROPER DATE CONVERSION
                if filters:
                    if filters.get('severity'):
                        param_count += 1
                        base_query += f" AND le.severity = ${param_count}"
                        params.append(filters['severity'])
                    
                    # FIXED: Proper date handling for start_date
                    if filters.get('start_date'):
                        param_count += 1
                        # Convert string to proper datetime object
                        start_datetime = self._convert_to_datetime(filters['start_date'])
                        base_query += f" AND le.timestamp >= ${param_count}"
                        params.append(start_datetime)
                    
                    # FIXED: Proper date handling for end_date
                    if filters.get('end_date'):
                        param_count += 1
                        # Convert string to proper datetime object
                        end_datetime = self._convert_to_datetime(filters['end_date'])
                        base_query += f" AND le.timestamp <= ${param_count}"
                        params.append(end_datetime)
                
                # Add ordering, limit and offset
                param_count += 1
                base_query += f" ORDER BY le.timestamp DESC LIMIT ${param_count}"
                params.append(limit)
                
                if offset > 0:
                    param_count += 1
                    base_query += f" OFFSET ${param_count}"
                    params.append(offset)
                
                entries = await conn.fetch(base_query, *params)
                return [dict(entry) for entry in entries]
                
        except Exception as e:
            logger.error(f"Failed to get user log entries: {e}")
            return []
    
    # ========================================
    # ISOLATED CHAT OPERATIONS
    # ========================================
    
    async def insert_chat_message(self, user_id: str, tenant_id: str, session_id: str, 
                                message_type: str, content: str, metadata: Dict = None) -> str:
        """Insert chat message with user isolation"""
        try:
            async with self.db.get_connection() as conn:
                # Ensure session exists with user isolation
                await conn.execute('''
                    INSERT INTO chat_sessions (user_id, tenant_id, session_id)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (session_id) DO UPDATE SET last_activity = NOW()
                ''', user_id, tenant_id, session_id[:500])
                
                # Insert message
                metadata_str = json.dumps(metadata or {})
                if len(metadata_str) > 10000:
                    metadata_str = json.dumps({"truncated": True})
                
                message_id = await conn.fetchval('''
                    INSERT INTO chat_messages (user_id, tenant_id, session_id, message_type, content, metadata)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    RETURNING id
                ''', user_id, tenant_id, session_id[:500], message_type, content, metadata_str)
                
                return str(message_id)
                
        except Exception as e:
            logger.error(f"Failed to insert chat message: {e}")
            raise
    
    async def get_user_chat_history(self, user_id: str, session_id: str, tenant_id: str = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Get user's chat history with isolation"""
        try:
            async with self.db.get_connection() as conn:
                if tenant_id:
                    messages = await conn.fetch('''
                        SELECT message_type, content, timestamp, metadata
                        FROM chat_messages
                        WHERE user_id = $1 AND session_id = $2 AND tenant_id = $3
                        ORDER BY timestamp DESC
                        LIMIT $4
                    ''', user_id, session_id[:500], tenant_id, limit)
                else:
                    messages = await conn.fetch('''
                        SELECT message_type, content, timestamp, metadata
                        FROM chat_messages
                        WHERE user_id = $1 AND session_id = $2
                        ORDER BY timestamp DESC
                        LIMIT $3
                    ''', user_id, session_id[:500], limit)
                
                return [dict(msg) for msg in reversed(messages)]
                
        except Exception as e:
            logger.error(f"Failed to get user chat history: {e}")
            return []
    
    # ========================================
    # ISOLATED RAG OPERATIONS - FIXED CONSTRAINT
    # ========================================
    
    async def insert_rag_knowledge(self, user_id: str, tenant_id: str, chunk_text: str, 
                                 embedding: bytes, metadata: Dict = None) -> str:
        """FIXED: Insert RAG knowledge with user isolation and proper constraint handling"""
        try:
            async with self.db.get_connection() as conn:
                # Create unique hash for this user's knowledge
                import hashlib
                chunk_hash = hashlib.sha256(f"{user_id}_{chunk_text}".encode()).hexdigest()
                
                # FIXED: Use proper ON CONFLICT with the actual constraint
                knowledge_id = await conn.fetchval('''
                    INSERT INTO rag_knowledge (user_id, tenant_id, chunk_text, embedding, chunk_hash, metadata)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    ON CONFLICT (user_id, chunk_text) DO UPDATE SET 
                        embedding = EXCLUDED.embedding,
                        chunk_hash = EXCLUDED.chunk_hash,
                        metadata = EXCLUDED.metadata,
                        updated_at = NOW()
                    RETURNING id
                ''', user_id, tenant_id, chunk_text, embedding, chunk_hash, json.dumps(metadata or {}))
                
                return str(knowledge_id)
                
        except Exception as e:
            logger.error(f"Failed to insert RAG knowledge: {e}")
            raise
    
    async def get_user_rag_knowledge(self, user_id: str, tenant_id: str = None, limit: int = 1000) -> List[Dict[str, Any]]:
        """Get user's RAG knowledge with isolation"""
        try:
            async with self.db.get_connection() as conn:
                if tenant_id:
                    knowledge = await conn.fetch('''
                        SELECT chunk_text, embedding, metadata, created_at
                        FROM rag_knowledge
                        WHERE user_id = $1 AND tenant_id = $2
                        ORDER BY created_at DESC
                        LIMIT $3
                    ''', user_id, tenant_id, limit)
                else:
                    knowledge = await conn.fetch('''
                        SELECT chunk_text, embedding, metadata, created_at
                        FROM rag_knowledge
                        WHERE user_id = $1
                        ORDER BY created_at DESC
                        LIMIT $2
                    ''', user_id, limit)
                
                return [dict(item) for item in knowledge]
                
        except Exception as e:
            logger.error(f"Failed to get user RAG knowledge: {e}")
            return []
    
    # ========================================
    # ANALYTICS WITH USER ISOLATION - FIXED DATE HANDLING
    # ========================================
    
    async def get_user_analytics(self, user_id: str, tenant_id: str = None, 
                               start_date: datetime = None, end_date: datetime = None) -> Dict[str, Any]:
        """FIXED: Get analytics data for user with tenant isolation and proper date handling"""
        try:
            async with self.db.get_connection() as conn:
                # Build base conditions
                conditions = ["lf.user_id = $1"]
                params = [user_id]
                param_count = 1
                
                if tenant_id:
                    param_count += 1
                    conditions.append(f"lf.tenant_id = ${param_count}")
                    params.append(tenant_id)
                
                # FIXED: Proper date handling
                if start_date:
                    param_count += 1
                    conditions.append(f"lf.upload_date >= ${param_count}")
                    # Convert to proper datetime if needed
                    start_datetime = self._convert_to_datetime(start_date) if isinstance(start_date, str) else start_date
                    params.append(start_datetime)
                
                if end_date:
                    param_count += 1
                    conditions.append(f"lf.upload_date <= ${param_count}")
                    # Convert to proper datetime if needed
                    end_datetime = self._convert_to_datetime(end_date) if isinstance(end_date, str) else end_date
                    params.append(end_datetime)
                
                where_clause = " AND ".join(conditions)
                
                # File upload stats
                file_stats = await conn.fetchrow(f'''
                    SELECT 
                        COUNT(*) as total_files,
                        SUM(file_size) as total_size,
                        AVG(file_size) as avg_size,
                        COUNT(CASE WHEN processing_status = 'completed' THEN 1 END) as completed_files,
                        COUNT(CASE WHEN processing_status = 'failed' THEN 1 END) as failed_files
                    FROM log_files lf
                    WHERE {where_clause}
                ''', *params)
                
                # Error trends
                error_trends = await conn.fetch(f'''
                    SELECT 
                        DATE_TRUNC('hour', lf.upload_date) as hour,
                        SUM(lf.error_count) as errors,
                        SUM(lf.warning_count) as warnings
                    FROM log_files lf
                    WHERE {where_clause}
                    GROUP BY DATE_TRUNC('hour', lf.upload_date)
                    ORDER BY hour
                ''', *params)
                
                return {
                    'file_stats': dict(file_stats) if file_stats else {},
                    'error_trends': [dict(row) for row in error_trends],
                    'user_id': user_id,
                    'tenant_id': tenant_id
                }
                
        except Exception as e:
            logger.error(f"Failed to get user analytics: {e}")
            return {'error': str(e)}
    
    # ========================================
    # SEARCH AND QUERY LOGGING
    # ========================================
    
    async def log_search_query(self, user_id: str, tenant_id: str, query: str, 
                             filters: Dict = None, results_count: int = 0, 
                             execution_time: float = 0, session_id: str = None) -> str:
        """Log search query for analytics and optimization"""
        try:
            async with self.db.get_connection() as conn:
                query_id = await conn.fetchval('''
                    INSERT INTO search_queries (
                        user_id, tenant_id, query, filters, results_count, 
                        execution_time, session_id
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    RETURNING id
                ''', user_id, tenant_id, query[:1000], json.dumps(filters or {}),
                    results_count, execution_time, session_id)
                
                return str(query_id)
                
        except Exception as e:
            logger.error(f"Failed to log search query: {e}")
            return None
    
    # ========================================
    # BULK OPERATIONS
    # ========================================
    
    async def bulk_insert_log_entries(self, user_id: str, tenant_id: str, 
                                    file_id: str, entries: List[Dict[str, Any]]) -> int:
        """Bulk insert log entries for better performance"""
        try:
            async with self.db.get_connection() as conn:
                # Prepare data for bulk insert
                insert_data = []
                for entry in entries:
                    insert_data.append((
                        user_id, tenant_id, file_id,
                        entry.get('line_number', 0),
                        entry.get('timestamp'),
                        entry.get('log_level', 'UNKNOWN'),
                        entry.get('message', '')[:1000],
                        entry.get('error_type', 'UNKNOWN'),
                        entry.get('severity', 'LOW'),
                        entry.get('source', ''),
                        json.dumps(entry.get('metadata', {}))
                    ))
                
                # Bulk insert
                result = await conn.executemany('''
                    INSERT INTO log_entries (
                        user_id, tenant_id, file_id, line_number, timestamp,
                        log_level, message, error_type, severity, source, metadata
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ''', insert_data)
                
                # Return number of inserted rows
                return len(insert_data)
                
        except Exception as e:
            logger.error(f"Failed to bulk insert log entries: {e}")
            return 0
    
    # ========================================
    # DATA CLEANUP AND MAINTENANCE
    # ========================================
    
    async def cleanup_old_data(self, user_id: str, tenant_id: str = None, 
                             days_to_keep: int = 90) -> Dict[str, int]:
        """Clean up old data for a user/tenant (data retention)"""
        try:
            async with self.db.get_connection() as conn:
                cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
                cleanup_stats = {}
                
                # Clean up old log entries
                if tenant_id:
                    deleted_entries = await conn.execute('''
                        DELETE FROM log_entries 
                        WHERE user_id = $1 AND tenant_id = $2 AND created_at < $3
                    ''', user_id, tenant_id, cutoff_date)
                else:
                    deleted_entries = await conn.execute('''
                        DELETE FROM log_entries 
                        WHERE user_id = $1 AND created_at < $2
                    ''', user_id, cutoff_date)
                
                cleanup_stats['deleted_log_entries'] = int(deleted_entries.split()[-1])
                
                # Clean up old chat messages
                if tenant_id:
                    deleted_messages = await conn.execute('''
                        DELETE FROM chat_messages 
                        WHERE user_id = $1 AND tenant_id = $2 AND timestamp < $3
                    ''', user_id, tenant_id, cutoff_date)
                else:
                    deleted_messages = await conn.execute('''
                        DELETE FROM chat_messages 
                        WHERE user_id = $1 AND timestamp < $2
                    ''', user_id, cutoff_date)
                
                cleanup_stats['deleted_chat_messages'] = int(deleted_messages.split()[-1])
                
                # Clean up old search queries
                if tenant_id:
                    deleted_queries = await conn.execute('''
                        DELETE FROM search_queries 
                        WHERE user_id = $1 AND tenant_id = $2 AND timestamp < $3
                    ''', user_id, tenant_id, cutoff_date)
                else:
                    deleted_queries = await conn.execute('''
                        DELETE FROM search_queries 
                        WHERE user_id = $1 AND timestamp < $2
                    ''', user_id, cutoff_date)
                
                cleanup_stats['deleted_search_queries'] = int(deleted_queries.split()[-1])
                
                logger.info(f"Data cleanup completed for user {user_id}: {cleanup_stats}")
                return cleanup_stats
                
        except Exception as e:
            logger.error(f"Failed to cleanup old data: {e}")
            return {'error': str(e)}
    
    # ========================================
    # TENANT MANAGEMENT OPERATIONS
    # ========================================
    
    async def get_tenant_users(self, tenant_id: str) -> List[Dict[str, Any]]:
        """Get all users in a tenant"""
        try:
            async with self.db.get_connection() as conn:
                users = await conn.fetch('''
                    SELECT 
                        u.id, u.email, u.username, u.full_name, u.created_at,
                        utm.role, utm.joined_at, utm.is_active as mapping_active
                    FROM users u
                    JOIN user_tenant_mapping utm ON u.id = utm.user_id
                    WHERE utm.tenant_id = $1 AND u.is_active = TRUE
                    ORDER BY utm.joined_at ASC
                ''', tenant_id)
                
                return [dict(user) for user in users]
                
        except Exception as e:
            logger.error(f"Failed to get tenant users: {e}")
            return []
    
    async def update_user_tenant_role(self, user_id: str, tenant_id: str, new_role: str) -> bool:
        """Update user's role in a tenant"""
        try:
            async with self.db.get_connection() as conn:
                result = await conn.execute('''
                    UPDATE user_tenant_mapping 
                    SET role = $3
                    WHERE user_id = $1 AND tenant_id = $2
                ''', user_id, tenant_id, new_role)
                
                return "UPDATE 1" in str(result)
                
        except Exception as e:
            logger.error(f"Failed to update user tenant role: {e}")
            return False
    
    # ========================================
    # PERFORMANCE AND MONITORING
    # ========================================
    
    async def get_database_stats(self) -> Dict[str, Any]:
        """Get database performance statistics"""
        try:
            async with self.db.get_connection() as conn:
                # Table sizes
                table_stats = await conn.fetch('''
                    SELECT 
                        schemaname as schema,
                        tablename as table_name,
                        pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size,
                        pg_total_relation_size(schemaname||'.'||tablename) as size_bytes
                    FROM pg_tables 
                    WHERE schemaname = 'public'
                    ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
                ''')
                
                # Database size
                db_size = await conn.fetchrow('''
                    SELECT 
                        pg_size_pretty(pg_database_size(current_database())) as database_size,
                        pg_database_size(current_database()) as database_size_bytes
                ''')
                
                # Connection stats
                connection_stats = await conn.fetchrow('''
                    SELECT 
                        count(*) as total_connections,
                        count(*) FILTER (WHERE state = 'active') as active_connections,
                        count(*) FILTER (WHERE state = 'idle') as idle_connections
                    FROM pg_stat_activity
                    WHERE datname = current_database()
                ''')
                
                return {
                    'database_size': dict(db_size),
                    'table_stats': [dict(table) for table in table_stats],
                    'connection_stats': dict(connection_stats),
                    'timestamp': datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get database stats: {e}")
            return {'error': str(e)}
    
    async def optimize_database(self) -> Dict[str, Any]:
        """Run database optimization tasks"""
        try:
            async with self.db.get_connection() as conn:
                optimization_results = {}
                
                # Analyze tables for better query planning
                tables_to_analyze = [
                    'users', 'tenants', 'user_tenant_mapping',
                    'log_files', 'log_entries', 'chat_messages',
                    'rag_knowledge', 'search_queries'
                ]
                
                for table in tables_to_analyze:
                    try:
                        await conn.execute(f'ANALYZE {table}')
                        optimization_results[f'analyzed_{table}'] = True
                    except Exception as table_error:
                        optimization_results[f'analyzed_{table}'] = False
                        logger.warning(f"Failed to analyze table {table}: {table_error}")
                
                # Vacuum analyze (light cleanup)
                try:
                    await conn.execute('VACUUM ANALYZE')
                    optimization_results['vacuum_analyze'] = True
                except Exception as vacuum_error:
                    optimization_results['vacuum_analyze'] = False
                    logger.warning(f"Failed to vacuum analyze: {vacuum_error}")
                
                optimization_results['timestamp'] = datetime.utcnow().isoformat()
                logger.info(f"Database optimization completed: {optimization_results}")
                
                return optimization_results
                
        except Exception as e:
            logger.error(f"Failed to optimize database: {e}")
            return {'error': str(e)}


# ========================================
# INITIALIZE GLOBAL INSTANCES
# ========================================

# Initialize global instances for multi-tenant architecture
enterprise_db = MultiTenantDatabase()
enterprise_queries = MultiTenantQueries(enterprise_db)

# Export for easy importing
__all__ = [
    'MultiTenantDatabase',
    'MultiTenantQueries', 
    'enterprise_db',
    'enterprise_queries'
]