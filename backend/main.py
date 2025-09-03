# CRITICAL FIX: Load environment variables FIRST before ANY other imports
import os
import sys

# FORCE: Load .env file BEFORE importing any modules that might use DATABASE_URL
from dotenv import load_dotenv
load_dotenv(override=True)  # Force reload and override existing env vars

# Verify the DATABASE_URL is loaded correctly
database_url = os.getenv("DATABASE_URL")
print(f"🔍 Main.py loaded DATABASE_URL: {database_url}")

# ONLY NOW import FastAPI and other modules
from fastapi import FastAPI, File, UploadFile, HTTPException, Query, BackgroundTasks, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from contextlib import asynccontextmanager
from pydantic import BaseModel
import uvicorn
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import logging
import uuid
import re

# CRITICAL FIX: Load environment again to be absolutely sure
if not os.getenv("DATABASE_URL"):
    load_dotenv(override=True)
    print("🔄 Reloaded .env file because DATABASE_URL was missing")

print("✅ Environment variables loaded from .env file")

# FIXED: Configure logging WITHOUT tenant_id field during startup to avoid formatting errors
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',  # Removed tenant_id field
    handlers=[
        logging.FileHandler('logs/multi_tenant_application.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# NOW import multi-tenant modules with proper error handling
try:
    from database.models import enterprise_db, enterprise_queries
    logger.info("[SUCCESS] Multi-tenant database imported successfully")
    DATABASE_AVAILABLE = True
except ImportError as e:
    logger.error(f"[ERROR] Multi-tenant database models not found: {e}")
    DATABASE_AVAILABLE = False

# Import multi-tenant authentication with proper error handling
try:
    from auth import MultiTenantAuthManager, auth_manager, get_current_user, get_current_user_optional, get_admin_user, get_tenant_admin, extract_user_tenant_context
    logger.info("[SUCCESS] Multi-tenant authentication module imported successfully")
    AUTH_AVAILABLE = True
    auth_manager = None  # Initialize later
except ImportError as e:
    logger.error(f"[ERROR] Multi-tenant authentication module not found: {e}")
    AUTH_AVAILABLE = False
    auth_manager = None

# Import tenant middleware with proper error handling
try:
    from middleware.tenant_middleware import tenant_middleware, get_user_context, require_user_context, get_user_tenant_ids, create_tenant_safe_query
    logger.info("[SUCCESS] Tenant middleware imported successfully")
    MIDDLEWARE_AVAILABLE = True
except ImportError as e:
    logger.error(f"[ERROR] Tenant middleware not found: {e}")
    MIDDLEWARE_AVAILABLE = False

print("✅ Enterprise database imported successfully")

# Add this import for advanced analytics
try:
    from analytics.advanced_analytics import AdvancedLogAnalytics
    from analytics.chart_generators import AdvancedChartGenerator
    ANALYTICS_AVAILABLE = True
    logger.info("[SUCCESS] Advanced analytics module imported successfully")
except ImportError as e:
    logger.warning(f"[WARNING] Advanced analytics not available: {e}")
    ANALYTICS_AVAILABLE = False

# Import existing modules (with fallback)
try:
    from log_processor import LogProcessor
    from chat_manager import ChatManager
    logger.info("[SUCCESS] Log processor and chat manager imported successfully")
    MODULES_AVAILABLE = True
except ImportError as e:
    logger.warning(f"[WARNING] Using basic log processing - some features may be limited: {e}")
    LogProcessor = None
    ChatManager = None
    MODULES_AVAILABLE = False

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)
os.makedirs("data/uploads", exist_ok=True)
os.makedirs("backend/middleware", exist_ok=True)

# Global instances - Initialize later to avoid startup errors
log_processor = None
chat_manager = None
active_streams = {}
advanced_analytics = None
chart_generator = None

def format_timestamp(timestamp):
    """Format timestamp for export"""
    try:
        if hasattr(timestamp, 'strftime'):
            return timestamp.strftime("%Y-%m-%d %H:%M:%S")
        elif isinstance(timestamp, str):
            return timestamp
        else:
            return str(timestamp)
    except:
        return str(timestamp) if timestamp else ""


# Pydantic models for multi-tenant authentication
class UserRegistration(BaseModel):
    email: str
    username: str
    password: str
    full_name: str
    organization: str = "Default Organization"

class UserLogin(BaseModel):
    email: str
    password: str

class OrganizationCreation(BaseModel):
    name: str
    domain: Optional[str] = None

# CRITICAL FIX: Proper user context extraction function
def get_current_user_context(request: Request):
    """FIXED: Extract authenticated user context from request - NO DEMO MODE FALLBACK"""
    try:
        # Get Authorization header
        authorization = request.headers.get("authorization")
        if not authorization:
            logger.warning("No Authorization header found in request")
            return None, None
        
        # Extract Bearer token
        if not authorization.startswith("Bearer "):
            logger.warning("Invalid Authorization header format")
            return None, None
        
        token = authorization.split(" ")[1]
        if not token:
            logger.warning("No token found in Authorization header")
            return None, None
        
        # Verify token using auth manager
        if not auth_manager:
            logger.warning("Auth manager not available")
            return None, None
        
        try:
            # Decode token payload
            payload = auth_manager.verify_token(token)
            if not payload:
                logger.warning("Token verification failed")
                return None, None
            
            # Extract user_id and tenant_id from payload
            user_id = payload.get("user_id")
            tenant_id = payload.get("tenant_id")
            
            if not user_id:
                logger.warning("No user_id found in token payload")
                return None, None
            
            logger.info(f"✅ Authenticated user context: user_id={user_id}, tenant_id={tenant_id}")
            return user_id, tenant_id
            
        except Exception as token_error:
            logger.error(f"Token processing error: {token_error}")
            return None, None
        
    except Exception as e:
        logger.error(f"Error extracting user context: {e}")
        return None, None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan management for multi-tenant environment"""
    # Startup
    logger.info("Starting AI Log Analyzer - Multi-Tenant Edition...")
    
    # Global variables to store initialized components
    global auth_manager, log_processor, chat_manager
    
    try:
        # Initialize multi-tenant database
        if DATABASE_AVAILABLE:
            logger.info("Initializing multi-tenant database...")
            await enterprise_db.initialize()
            logger.info("Multi-tenant database initialized successfully")
        else:
            logger.warning("Database not available, running in limited mode")
        
        # Initialize multi-tenant authentication
        if AUTH_AVAILABLE and DATABASE_AVAILABLE:
            logger.info("Initializing multi-tenant authentication...")
            auth_manager = MultiTenantAuthManager()  
            await auth_manager.initialize_auth_system()
            logger.info("Multi-tenant authentication system initialized")
            
            # Set auth manager in middleware if available
            if MIDDLEWARE_AVAILABLE:
                tenant_middleware.set_auth_manager(auth_manager)
                logger.info("Tenant middleware configured")
        else:
            logger.warning("Authentication not available, running in demo mode")
        
        # Initialize components
        if MODULES_AVAILABLE:
            log_processor = LogProcessor()
            chat_manager = ChatManager()

        # Initialize advanced analytics
            if ANALYTICS_AVAILABLE:
                advanced_analytics = AdvancedLogAnalytics()
                chart_generator = AdvancedChartGenerator()
                logger.info("✅ Advanced analytics engine initialized")
            
            # FIXED: Initialize RAG engine properly
            try:
                logger.info("🔄 Initializing RAG engine during startup...")
                from rag_engine import initialize_rag_engine
                await initialize_rag_engine()
                logger.info("✅ RAG engine initialized during startup")
                
                # Initialize chat manager with RAG support
                if hasattr(chat_manager, 'initialize'):
                    await chat_manager.initialize()
                    logger.info("✅ Chat manager with RAG initialized successfully")
                
                # Verify RAG is working
                if hasattr(chat_manager, 'rag_engine') and chat_manager.rag_engine:
                    logger.info("✅ RAG engine connected to chat manager")
                else:
                    logger.warning("⚠️ RAG engine not connected to chat manager")   

            except Exception as e:
                logger.error(f"⚠️ RAG engine initialization failed: {e}")
                # Don't stop startup, continue with limited functionality
            
            # Initialize chat manager with multi-tenant support
            if chat_manager and auth_manager:
                chat_manager.auth_manager = auth_manager
                logger.info("Chat manager enhanced with multi-tenant support")
        else:
            logger.warning("Modules not available, using basic functionality")
        
        logger.info("✅ Multi-tenant system startup completed successfully")
        yield
        
    except Exception as e:
        logger.error(f"Startup failed: {e}")
        # Don't exit - try to run with limited features
        logger.warning("Running with limited functionality due to startup errors")
        yield
    finally:
        # Shutdown
        logger.info("Shutting down AI Log Analyzer - Multi-Tenant Edition...")
        try:
            if DATABASE_AVAILABLE:
                await enterprise_db.close()
        except:
            pass

# Create FastAPI app with multi-tenant configuration
app = FastAPI(
    title="AI Log Analyzer - Multi-Tenant Edition",
    description="Enterprise-grade multi-tenant log analysis with complete data isolation",
    version="3.0.0",
    lifespan=lifespan
)

# Configure CORS for multi-tenant environment
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "https://your-domain.com", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add tenant context middleware (only if available)
if MIDDLEWARE_AVAILABLE:
    @app.middleware("http")
    async def add_tenant_context_middleware(request: Request, call_next):
        """Add tenant context to all requests"""
        return await tenant_middleware(request, call_next)

# ============================================
# MULTI-TENANT AUTHENTICATION ENDPOINTS
# ============================================

@app.post("/auth/register")
async def register(user_data: UserRegistration, request: Request):
    """Register a new user with automatic tenant creation"""
    try:
        if not auth_manager or not AUTH_AVAILABLE:
            raise HTTPException(status_code=503, detail="Authentication service not available")
        
        client_ip = request.client.host
        user_agent = request.headers.get("user-agent", "")
        
        result = await auth_manager.register_user(
            user_data.email, 
            user_data.username, 
            user_data.password, 
            user_data.full_name,
            user_data.organization,
            client_ip,
            user_agent
        )
        
        # Check if registration failed
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
        
        logger.info(f"New user registered: {user_data.email} with organization: {user_data.organization}")
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(status_code=400, detail=f"Registration failed: {str(e)}")

@app.post("/auth/login")
async def login(user_data: UserLogin, request: Request):
    """Login user with tenant context"""
    try:
        if not auth_manager or not AUTH_AVAILABLE:
            raise HTTPException(status_code=503, detail="Authentication service not available")
        
        client_ip = request.client.host
        user_agent = request.headers.get("user-agent", "")
        
        result = await auth_manager.login_user(
            user_data.email, 
            user_data.password,
            client_ip,
            user_agent
        )
        
        # Check if login failed
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
        
        logger.info(f"User logged in: {user_data.email} to tenant: {result.get('organization')}")
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(status_code=400, detail=f"Login failed: {str(e)}")

@app.post("/auth/logout")
async def logout(current_user: dict = Depends(get_current_user_optional) if AUTH_AVAILABLE else None):
    """Logout user"""
    try:
        if current_user:
            logger.info(f"User logged out: {current_user.get('email')}")
        return {"message": "Logout successful"}
    except Exception as e:
        logger.error(f"Logout error: {e}")
        return {"message": "Logout successful"}  # Always return success

@app.get("/auth/me")
async def get_current_user_info(current_user: dict = Depends(get_current_user_optional) if AUTH_AVAILABLE else None):
    """Get current user information with tenant context"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user

# ============================================
# HEALTH AND MONITORING ENDPOINTS
# ============================================

@app.get("/health")
async def health_check():
    """Enhanced health check with multi-tenant database connectivity"""
    try:
        # Check database connectivity
        db_status = "disconnected"
        if DATABASE_AVAILABLE:
            try:
                async with enterprise_db.get_connection() as conn:
                    await conn.execute("SELECT 1")
                db_status = "connected"
            except:
                db_status = "disconnected"
        
        # Check authentication status
        auth_status = "available" if auth_manager and AUTH_AVAILABLE else "unavailable"
        
        # Check data directory status
        data_dir_status = "exists" if os.path.exists("data") else "missing"
        uploads_dir_status = "exists" if os.path.exists("data/uploads") else "missing"
        
        # Count available JSON files
        json_files = []
        if os.path.exists("data"):
            json_files = [f for f in os.listdir("data") if f.endswith("_log_data.json")]
        
        # Check Ollama connection
        ollama_status = "unknown"
        available_models = []
        try:
            import ollama
            models = ollama.list()
            ollama_status = "connected"
            available_models = [m['name'] for m in models.get('models', [])]
        except Exception as e:
            ollama_status = f"error: {str(e)}"
        
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "database": db_status,
            "authentication": auth_status,
            "data_directory": data_dir_status,
            "uploads_directory": uploads_dir_status,
            "available_json_files": len(json_files),
            "json_files": json_files[:5],  # Show first 5 files
            "ollama_status": ollama_status,
            "available_models": available_models,
            "version": "3.0.0",
            "multi_tenant": True,
            "components": {
                "database": DATABASE_AVAILABLE,
                "auth": AUTH_AVAILABLE,
                "middleware": MIDDLEWARE_AVAILABLE,
                "modules": MODULES_AVAILABLE
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "degraded",
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e),
            "multi_tenant": True
        }

# ============================================
# MULTI-TENANT FILE MANAGEMENT ENDPOINTS
# ============================================

@app.post("/upload-log")
async def upload_log_file(
    background_tasks: BackgroundTasks,  
    file: UploadFile = File(...),
    request: Request = None
):
    """FIXED: Enhanced file upload with proper authentication context extraction"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if user_id:
            logger.info(f"📁 File upload by authenticated user: {user_id} (tenant: {tenant_id})")
        else:
            logger.warning("⚠️ File upload attempted without proper authentication - REJECTING")
            raise HTTPException(status_code=401, detail="Authentication required for file upload")
        
        # Validate file
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")
        
        max_size = int(os.getenv("MAX_UPLOAD_SIZE", "471859200"))  # 450MB default 
        if file.size and file.size > max_size:
            raise HTTPException(status_code=413, detail=f"File too large. Max size: {max_size} bytes")
        
        # CRITICAL FIX: Define upload_dir FIRST before using it anywhere
        if tenant_id:
            upload_dir = f"data/uploads/{tenant_id}"
        else:
            upload_dir = f"data/uploads/{user_id}"
        
        os.makedirs(upload_dir, exist_ok=True)
        
        # Create unique filename with tenant isolation and milliseconds for duplicates
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")[:19]  # Include microseconds
        safe_filename = f"{user_id}_{timestamp}_{file.filename}"

        # Check for existing files and append counter if needed
        counter = 1
        original_safe_filename = safe_filename
        while os.path.exists(os.path.join(upload_dir, safe_filename)):
            name_parts = original_safe_filename.rsplit('.', 1)
            if len(name_parts) == 2:
                safe_filename = f"{name_parts[0]}_v{counter}.{name_parts[1]}"
            else:
                safe_filename = f"{original_safe_filename}_v{counter}"
            counter += 1
        
        file_path = os.path.join(upload_dir, safe_filename)
        
        # Save file
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Create file record with tenant isolation
        file_data = {
            "filename": file.filename,
            "file_path": file_path,
            "file_size": len(content),
            "file_type": file.content_type or "text/plain",
            "metadata": {
                "original_filename": file.filename,
                "upload_timestamp": datetime.utcnow().isoformat(),
                "content_type": file.content_type,
                "uploaded_by": user_id,
                "tenant_id": tenant_id
            }
        }
        
        # Try to insert into database
        file_id = None
        user_file_count = 0
        
        if DATABASE_AVAILABLE:
            try:
                file_id = await enterprise_queries.insert_log_file(user_id, tenant_id, file_data)
                logger.info(f"✅ File uploaded with tenant isolation: {file.filename} -> {file_id} by user {user_id}")
                
                # Get user's file count
                user_files = await enterprise_queries.get_user_log_files(user_id, tenant_id, limit=1000)
                user_file_count = len(user_files)
                
                # Process file in background with tenant context
                background_tasks.add_task(process_uploaded_file_multi_tenant, file_id, file_path, user_id, tenant_id)
                
            except Exception as db_error:
                logger.warning(f"Database insert failed, using basic processing: {db_error}")
                file_id = str(uuid.uuid4())
                user_file_count = 1
                
                # Process file in background without database
                background_tasks.add_task(process_file_basic_multi_tenant, file.filename, file_path, len(content), user_id, tenant_id)
        else:
            file_id = str(uuid.uuid4())
            user_file_count = 1
            background_tasks.add_task(process_file_basic_multi_tenant, file.filename, file_path, len(content), user_id, tenant_id)
        
        # Clear chat cache when new file is uploaded
        if chat_manager and hasattr(chat_manager, 'response_cache'):
            chat_manager.response_cache.clear()
            logger.info("🗑️ Cleared chat cache after new file upload")
        
        return {
            "message": "File uploaded successfully with tenant isolation",
            "file_id": file_id,
            "filename": file.filename,
            "file_size": len(content),
            "processing": "started",
            "user_id": user_id,
            "tenant_id": tenant_id,
            "user_file_count": user_file_count,
            "tenant_isolation": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Multi-tenant file upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def process_uploaded_file_multi_tenant(file_id: str, file_path: str, user_id: str, tenant_id: str):
    """Background task to process uploaded file with multi-tenant isolation"""
    try:
        logger.info(f"Processing file with tenant isolation: {file_id} for user: {user_id}")
        
        # Update file status if database available
        if DATABASE_AVAILABLE:
            try:
                async with enterprise_db.get_connection() as conn:
                    await conn.execute("""
                        UPDATE log_files SET processing_status = 'processing' 
                        WHERE id = $1 AND user_id = $2
                    """, file_id, user_id)
            except:
                pass
        
        # Use multi-tenant log processing if available
        result = {"errors_found": 0, "warnings_found": 0, "processing_time": 0}
        processed_date = datetime.now().strftime("%Y-%m-%d")
        
        if log_processor and MODULES_AVAILABLE:
            logger.info(f"Using multi-tenant log processor for file: {file_id}")
            try:
                # FIXED: Use the correct async method with proper await
                result = await log_processor.process_log_file_enterprise(file_path, file_id, user_id, tenant_id)
                
                # Extract processed date
                if result and 'dates_found' in result:
                    dates_found = result['dates_found']
                    if dates_found:
                        processed_date = dates_found[0] if isinstance(dates_found, list) else dates_found
                
                logger.info(f"Multi-tenant file processing completed: {file_id} - Found {result.get('errors_count', 0)} errors for date {processed_date}")
            except Exception as proc_error:
                logger.error(f"Log processor failed: {proc_error}")
        else:
            logger.warning(f"No log processor available, using basic processing for file: {file_id}")
        
        # Update file record with tenant isolation
        if DATABASE_AVAILABLE:
            try:
                async with enterprise_db.get_connection() as conn:
                    await conn.execute("""
                        UPDATE log_files 
                        SET processing_status = 'completed',
                            processed_date = NOW(),
                            error_count = $3,
                            warning_count = $4,
                            metadata = metadata || $5
                        WHERE id = $1 AND user_id = $2
                    """, file_id, user_id, result.get('errors_count', 0), result.get('warnings_found', 0),
                        json.dumps({
                            "processing_result": result,
                            "actual_processed_date": processed_date,
                            "processing_completed": datetime.utcnow().isoformat(),
                            "tenant_id_isolation": True
                        }))
            except Exception as update_error:
                logger.error(f"Failed to update file record: {update_error}")
        
        logger.info(f"Multi-tenant file processing completed: {file_id} - Found {result.get('errors_count', 0)} errors")
        
    except Exception as e:
        logger.error(f"Multi-tenant file processing failed for {file_id}: {e}")
        # Update status to failed
        if DATABASE_AVAILABLE:
            try:
                async with enterprise_db.get_connection() as conn:
                    await conn.execute("""
                        UPDATE log_files 
                        SET processing_status = 'failed',
                            metadata = metadata || $3
                        WHERE id = $1 AND user_id = $2
                    """, file_id, user_id, json.dumps({"error": str(e)}))
            except:
                pass

async def process_file_basic_multi_tenant(filename: str, file_path: str, file_size: int, user_id: str, tenant_id: str):
    """Basic file processing fallback with tenant isolation"""
    logger.info(f"Basic file processing for {filename} by user {user_id}")
    return {
        "message": "File uploaded successfully with tenant isolation (basic mode)",
        "filename": filename,
        "file_size": file_size,
        "processing": "completed",
        "errors_found": 0,
        "user_id": user_id,
        "tenant_id": tenant_id,
        "tenant_isolation": True
    }

# ============================================
# MULTI-TENANT COMPATIBILITY ENDPOINTS
# ============================================

@app.get("/available-dates")
async def get_available_dates(request: Request):
    """FIXED: Get available dates with proper authentication context and file detection"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("Available dates requested without authentication - returning empty")
            return {
                "dates": [],
                "tenant_isolation": True,
                "user_id": None,
                "tenant_id": None,
                "total_files": 0,
                "message": "Authentication required"
            }
        
        dates = set()
        user_file_count = 0
        
        # CRITICAL FIX: First check JSON files (most reliable for dates)
        if log_processor and MODULES_AVAILABLE:
            try:
                # FIXED: Corrected method name from available_dates_json to get_available_dates
                available_dates_from_json = log_processor.get_available_dates(user_id)
                if available_dates_from_json:
                    dates.update(available_dates_from_json)
                    logger.info(f"✅ Found dates from JSON files for user {user_id}: {available_dates_from_json}")
            except Exception as json_error:
                logger.error(f"JSON file date detection failed: {json_error}")

        # CRITICAL FIX: Always prioritize dates from actual log content over current date
        actual_log_dates = set()

        if log_processor and MODULES_AVAILABLE:
            try:
                # Get the most recent log date from actual content
                most_recent_log_date = log_processor.get_most_recent_log_date(user_id)
                if most_recent_log_date:
                    actual_log_dates.add(most_recent_log_date)
                    logger.info(f"✅ Found most recent log date from content: {most_recent_log_date}")
            except Exception as e:
                logger.error(f"Error getting log dates from content: {e}")

        # FORCE: Add actual log dates to main dates set
        if actual_log_dates:
            dates.update(actual_log_dates)
            logger.info(f"✅ Added actual log dates to available dates: {actual_log_dates}")
        
        # SECONDARY: Try database for additional dates (if available)
        if DATABASE_AVAILABLE:
            try:
                user_files = await enterprise_queries.get_user_log_files(user_id, tenant_id, limit=1000)
                user_file_count = len(user_files)
                
                # FIXED: Handle file objects properly - check if it's a dict or has .get method
                for file in user_files:
                    try:
                        # Convert to dict if it's a database record object
                        if hasattr(file, '_asdict'):
                            file_dict = dict(file._asdict())
                        elif hasattr(file, 'keys'):
                            file_dict = dict(file)
                        else:
                            file_dict = file
                        
                        # Extract upload date safely
                        upload_date = file_dict.get('upload_date')
                        if upload_date:
                            if hasattr(upload_date, 'strftime'):
                                date_str = upload_date.strftime("%Y-%m-%d")
                            else:
                                date_str = str(upload_date)[:10]  # Extract YYYY-MM-DD part
                            dates.add(date_str)
                            
                        # Also check metadata for processed dates
                        metadata = file_dict.get('metadata', {})
                        if isinstance(metadata, str):
                            try:
                                metadata = json.loads(metadata)
                            except:
                                pass
                        
                        # FIXED: Check for actual processed date in metadata
                        if isinstance(metadata, dict):
                            actual_processed_date = metadata.get('actual_processed_date')
                            if actual_processed_date:
                                dates.add(actual_processed_date)

                    except Exception as file_error:
                        logger.warning(f"Error processing file record: {file_error}")
                        continue
                        
                logger.info(f"✅ Found {len(user_files)} files for user {user_id}, extracted dates: {list(dates)}")
                        
            except Exception as db_error:
                logger.error(f"Database query failed: {db_error}")
        
        # FALLBACK: Check data directory directly for user files
        if not dates:
            try:
                data_dir = "data"
                if os.path.exists(data_dir):
                    for filename in os.listdir(data_dir):
                        if filename.endswith('_log_data.json'):
                            # Check if file belongs to this user
                            if user_id and filename.startswith(f"{user_id}_"):
                                # Extract date from filename: user_id_YYYY-MM-DD_log_data.json
                                parts = filename.split('_')
                                if len(parts) >= 4:  # user_id, YYYY-MM-DD, log, data.json
                                    date_part = parts[1]  # Should be YYYY-MM-DD
                                    if re.match(r'\d{4}-\d{2}-\d{2}', date_part):
                                        dates.add(date_part)
                                        logger.info(f"✅ Found date from filename: {date_part}")
                
                if dates:
                    logger.info(f"✅ Found dates from direct file scan for user {user_id}: {list(dates)}")
                        
            except Exception as file_scan_error:
                logger.error(f"Direct file scan failed: {file_scan_error}")
        
        # LAST RESORT: If still no dates and user has files, add current date
        if not dates and user_file_count > 0:
            today = datetime.now().strftime("%Y-%m-%d")
            dates.add(today)
            logger.info(f"No specific dates found, using current date: {today}")
        
        # Sort dates in descending order (newest first)
        sorted_dates = sorted(list(dates), reverse=True)
        
        logger.info(f"Final available dates for user {user_id}: {sorted_dates}")
        
        return {
            "dates": sorted_dates,
            "tenant_isolation": True,
            "user_id": user_id,
            "tenant_id": tenant_id,
            "user_file_count": user_file_count,
            "source": "json_files_and_database"
        }
        
    except Exception as e:
        logger.error(f"Multi-tenant available dates endpoint failed: {str(e)}")
        return {
            "dates": [],
            "tenant_isolation": True,
            "error": str(e),
        }

@app.get("/files")
async def list_files(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    request: Request = None
):
    """FIXED: List uploaded files with proper authentication context"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("File listing requested without authentication")
            raise HTTPException(status_code=401, detail="Authentication required")
        
        offset = (page - 1) * size
        
        # Get user's files with tenant isolation
        user_files = []
        total = 0
        
        if DATABASE_AVAILABLE:
            try:
                user_files = await enterprise_queries.get_user_log_files(user_id, tenant_id, limit=size, offset=offset)
                all_user_files = await enterprise_queries.get_user_log_files(user_id, tenant_id, limit=10000)
                total = len(all_user_files) 
            except Exception as db_error:
                logger.error(f"Database query failed: {db_error}")
        
        # Enhance files with additional info
        enhanced_files = []
        for file in user_files:
            file_dict = dict(file) if hasattr(file, 'keys') else file
            
            # Check if corresponding JSON file exists
            upload_date = file_dict.get('upload_date')
            if upload_date:
                upload_date_formatted = upload_date.strftime("%Y-%m-%d") if hasattr(upload_date, 'strftime') else str(upload_date)
            else:
                upload_date_formatted = "unknown"
            
            # Add tenant isolation info
            file_dict['tenant_isolation'] = True
            file_dict['user_id'] = user_id
            file_dict['tenant_id'] = tenant_id
            file_dict['upload_date_formatted'] = upload_date_formatted
            
            enhanced_files.append(file_dict)
        
        return {
            "files": enhanced_files,
            "pagination": {
                "page": page,
                "size": size,
                "total": total,
                "pages": (total + size - 1) // size
            },
            "tenant_isolation": True,
            "user_id": user_id,
            "tenant_id": tenant_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Multi-tenant file listing endpoint failed: {str(e)}")
        return {
            "files": [], 
            "pagination": {"page": 1, "size": size, "total": 0, "pages": 0},
            "error": str(e),
            "tenant_isolation": True
        }

# ============================================
# BASIC CHAT ENDPOINT FOR COMPATIBILITY MODE
# ============================================

@app.get("/chat-stream")
async def stream_chat_response(
    message: str = Query(...),
    session_id: str = Query(...),
    date_filter: str = Query(...),
    request: Request = None
):
    """FIXED: Basic streaming chat response with proper authentication context"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("Chat stream requested without authentication")
            raise HTTPException(status_code=401, detail="Authentication required for chat")
        
        logger.info(f"💬 Chat manager started by user: {user_id} (tenant: {tenant_id})")
        
        stream_id = str(uuid.uuid4())
        active_streams[stream_id] = True
        
        async def generate_multi_tenant_stream():
            try:
                # Send initial metadata with tenant info
                yield f"data: {json.dumps({'type': 'metadata', 'stream_id': stream_id, 'tenant_isolation': True, 'user_id': user_id, 'tenant_id': tenant_id})}\n\n"
                
                # Use chat manager if available
                if chat_manager and MODULES_AVAILABLE:
                    # Enhance chat manager with tenant context
                    chat_manager.current_user_id = user_id
                    chat_manager.current_tenant_id = tenant_id
                    
                    # Try to stream AI response
                    try:
                        async for chunk in chat_manager.stream_ai_response_multi_tenant(
                            message, session_id, date_filter, stream_id, active_streams, user_id, tenant_id
                        ):
                            if not active_streams.get(stream_id, True):
                                break
                                
                            yield f"data: {json.dumps(chunk)}\n\n"
                            await asyncio.sleep(0.01)
                    except Exception as chat_error:
                        logger.error(f"Chat manager error: {chat_error}")
                        # Fallback to basic response
                        fallback_response = f"I received your message about {date_filter}: '{message}'. The AI assistant is analyzing your data. User: {user_id}, Tenant: {tenant_id or 'individual'}"
                        yield f"data: {json.dumps({'type': 'content', 'text': fallback_response, 'tenant_isolation': True})}\n\n"
                else:
                    # Fallback response
                    fallback_response = f"I received your message about {date_filter}: '{message}'. Multi-tenant chat manager features are initializing. User: {user_id}, Tenant: {tenant_id or 'individual'}."
                    logger.info(f"Multi-tenant chat stream fallback for user: {user_id}")
                    
                    # Stream the response
                    words = fallback_response.split()
                    current_text = ""
                    
                    for word in words:
                        if not active_streams.get(stream_id, True):
                            break
                        
                        current_text += word + " "
                        yield f"data: {json.dumps({'type': 'content', 'text': word + ' ', 'full_text': current_text.strip(), 'tenant_isolation': True})}\n\n"
                        await asyncio.sleep(0.05)
                
                yield f"data: {json.dumps({'type': 'complete', 'tenant_isolation': True})}\n\n"
                
            except Exception as e:
                logger.error(f"Multi-tenant stream generation failed: {e}")
                yield f"data: {json.dumps({'type': 'error', 'message': str(e), 'tenant_isolation': True})}\n\n"
            finally:
                active_streams.pop(stream_id, None)
        
        return StreamingResponse(
            generate_multi_tenant_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "X-Tenant-Isolation": "enabled"
            }
        )        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Multi-tenant chat stream setup failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/cancel-stream")
async def cancel_stream(request_data: dict, request: Request = None):
    """Cancel active stream with authentication context"""
    try:
        # FIXED: Extract user context for security
        user_id, tenant_id = get_current_user_context(request)
        
        stream_id = request_data.get("stream_id")
        if stream_id in active_streams:
            active_streams[stream_id] = False
            logger.info(f"Stream cancelled by user {user_id}: {stream_id}")
            return {"message": "Stream cancelled successfully", "tenant_isolation": True}
        else:
            return {"message": "Stream not found or already completed", "tenant_isolation": True}
    except Exception as e:
        logger.error(f"Stream cancellation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ============================================
# ANALYSIS ENDPOINTS WITH FIXED DATA LOADING
# ============================================

@app.get("/analysis/summary")
async def get_analysis_summary(
    date_filter: str = Query(...),
    analysis_type: str = Query("comprehensive"),
    request: Request = None
):
    """FIXED: Get analysis summary with proper data detection from JSON files and database"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("Analysis summary requested without authentication")
            raise HTTPException(status_code=401, detail="Authentication required")
        
        logger.info(f"📊 Analysis summary requested by user {user_id} for date {date_filter}")
        
        # Initialize summary with default values
        summary = {
            "success": True,
            "date": date_filter,
            "analysis_type": analysis_type,
            "total_entries": 0,
            "severity_distribution": {},
            "hourly_distribution": {},
            "top_messages": [],
            "critical_issues": 0,
            "error_rate": 0.0,
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "tenant_isolation": True,
            "user_id": user_id,
            "tenant_id": tenant_id,
            "data_sources": [],
            "message": "No data found for this date"
        }
        
        log_entries = []
        
        # PRIMARY: Try to load from JSON files (most reliable)
        if log_processor and MODULES_AVAILABLE:
            try:
                logger.info(f"🔍 Trying to load JSON data for user {user_id}, date {date_filter}")
                
                # Use log processor to load user's data for specific date
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
                    summary["data_sources"].append("json_files")
                    logger.info(f"✅ Loaded {len(log_entries)} entries from JSON for user {user_id}")
                
                # If no exact date match, try alternative date formats
                if not log_entries:
                    available_dates_from_json = log_processor.get_available_dates(user_id)
                    logger.info(f"📅 Available dates for user {user_id}: {available_dates_from_json}")
                    
                    for available_date in available_dates_from_json:
                        json_data = log_processor.load_log_data(user_id, available_date)
                        if json_data and 'entries' in json_data:
                            # Filter entries by the requested date
                            date_filtered_entries = []
                            for entry in json_data['entries']:
                                entry_date = entry.get('timestamp', '')[:10]  # Extract YYYY-MM-DD
                                if entry_date == date_filter:
                                    date_filtered_entries.append(entry)
                            
                            if date_filtered_entries:
                                log_entries = date_filtered_entries
                                summary["data_sources"].append(f"json_files_filtered_{available_date}")
                                logger.info(f"✅ Found {len(log_entries)} entries after filtering by date {date_filter}")
                                break
                
            except Exception as json_error:
                logger.error(f"JSON data loading failed: {json_error}")
        
        # SECONDARY: Try database if JSON didn't work
        if not log_entries and DATABASE_AVAILABLE:
            try:
                logger.info(f"🔍 Trying to load database data for user {user_id}, date {date_filter}")
                
                user_log_entries = await enterprise_queries.get_user_log_entries(
                    user_id, tenant_id, 
                    filters={
                        "start_date": f"{date_filter} 00:00:00", 
                        "end_date": f"{date_filter} 23:59:59"
                    },
                    limit=10000
                )
                
                if user_log_entries:
                    # Convert database entries to standard format
                    log_entries = []
                    for entry in user_log_entries:
                        if hasattr(entry, '_asdict'):
                            entry_dict = entry._asdict()
                        elif hasattr(entry, 'keys'):
                            entry_dict = dict(entry)
                        else:
                            entry_dict = entry
                        
                        log_entries.append({
                            'timestamp': entry_dict.get('timestamp', ''),
                            'severity': entry_dict.get('severity', 'UNKNOWN'),
                            'message': entry_dict.get('message', ''),
                            'source': entry_dict.get('source', 'Unknown'),
                            'line_number': entry_dict.get('line_number'),
                            'error_type': entry_dict.get('error_type', 'Unknown')
                        })
                    
                    summary["data_sources"].append("database")
                    logger.info(f"✅ Loaded {len(log_entries)} entries from database for user {user_id}")
                
            except Exception as db_error:
                logger.error(f"Database query failed: {db_error}")
        
        # PROCESS THE DATA IF WE FOUND ANY
        if log_entries:
            summary["total_entries"] = len(log_entries)
            summary["message"] = f"Found {len(log_entries)} log entries for analysis"
            
            # Calculate severity distribution
            severity_counts = {}
            hourly_counts = {}
            error_messages = []
            
            for entry in log_entries:
                # Severity distribution
                severity = entry.get('severity', 'UNKNOWN').upper()
                severity_counts[severity] = severity_counts.get(severity, 0) + 1
                
                # Hourly distribution
                try:
                    timestamp = entry.get('timestamp', '')
                    if timestamp:
                        if hasattr(timestamp, 'hour'):
                            hour = timestamp.hour
                        else:
                            # Parse timestamp string
                            hour = int(str(timestamp)[11:13]) if len(str(timestamp)) > 13 else 0
                        hourly_counts[hour] = hourly_counts.get(hour, 0) + 1
                except:
                    pass
                
                # Collect error messages for top issues
                if severity in ['ERROR', 'CRITICAL', 'FATAL', 'EXCEPTION']:
                    error_messages.append(entry.get('message', ''))
            
            summary["severity_distribution"] = severity_counts
            summary["hourly_distribution"] = hourly_counts
            
            # Calculate critical issues and error rate
            critical_severities = ['CRITICAL', 'FATAL', 'EXCEPTION']
            error_severities = ['ERROR', 'CRITICAL', 'FATAL', 'EXCEPTION']
            
            summary["critical_issues"] = sum(severity_counts.get(sev, 0) for sev in critical_severities)
            total_errors = sum(severity_counts.get(sev, 0) for sev in error_severities)
            summary["error_rate"] = round((total_errors / len(log_entries)) * 100, 2) if log_entries else 0.0
            
            # Top error messages (simplified)
            from collections import Counter
            if error_messages:
                message_counts = Counter(error_messages)
                summary["top_messages"] = [
                    {"message": msg, "count": count} 
                    for msg, count in message_counts.most_common(10)
                ]
            
            logger.info(f"✅ Analysis summary completed for user {user_id}: {len(log_entries)} entries, {summary['critical_issues']} critical issues")
        
        return summary
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Analysis summary error: {e}")
        return {
            "success": False,
            "message": f"Analysis failed: {str(e)}",
            "error": "analysis_failed",
            "tenant_isolation": True,
            "user_id": user_id if 'user_id' in locals() else None,
            "tenant_id": tenant_id if 'tenant_id' in locals() else None
        }

@app.get("/analysis/charts")
async def get_analysis_charts(
    date_filter: str = Query(...),
    chart_type: str = Query("severity_distribution"),
    request: Request = None
):
    """FIXED: Get analysis charts with proper data detection from JSON files and database"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("Analysis charts requested without authentication")
            raise HTTPException(status_code=401, detail="Authentication required")
        
        logger.info(f"📊 Analysis charts requested by user {user_id} for date {date_filter}, chart type {chart_type}")
        
        # Initialize chart data
        chart_data = {
            "success": True,
            "chart_type": chart_type,
            "date": date_filter,
            "chart_data": [],
            "tenant_isolation": True,
            "user_id": user_id,
            "tenant_id": tenant_id,
            "data_sources": []
        }
        
        log_entries = []
        
        # PRIMARY: Try to load from JSON files
        if log_processor and MODULES_AVAILABLE:
            try:
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
                    chart_data["data_sources"].append("json_files")
                    logger.info(f"✅ Loaded {len(log_entries)} entries from JSON for charts")
                
                # Try alternative dates if no exact match
                if not log_entries:
                    available_dates_from_json = log_processor.get_available_dates(user_id)
                    for available_date in available_dates_from_json:
                        json_data = log_processor.load_log_data(user_id, available_date)
                        if json_data and 'entries' in json_data:
                            # Filter by requested date
                            date_filtered_entries = []
                            for entry in json_data['entries']:
                                entry_date = entry.get('timestamp', '')[:10]  # Extract YYYY-MM-DD
                                if entry_date == date_filter:
                                    date_filtered_entries.append(entry)
                            
                            if date_filtered_entries:
                                log_entries = date_filtered_entries
                                chart_data["data_sources"].append(f"json_files_filtered_{available_date}")
                                break
                
            except Exception as json_error:
                logger.error(f"JSON data loading for charts failed: {json_error}")
        
        # SECONDARY: Try database
        if not log_entries and DATABASE_AVAILABLE:
            try:
                user_log_entries = await enterprise_queries.get_user_log_entries(
                    user_id, tenant_id,
                    filters={
                        "start_date": f"{date_filter} 00:00:00", 
                        "end_date": f"{date_filter} 23:59:59"
                    },
                    limit=10000
                )
                
                if user_log_entries:
                    log_entries = [dict(entry) if hasattr(entry, 'keys') else entry for entry in user_log_entries]
                    chart_data["data_sources"].append("database")
                
            except Exception as db_error:
                logger.error(f"Database query for export failed: {db_error}")
        
        # GENERATE CHART DATA BASED ON TYPE
        if log_entries:
            if chart_type == "severity_distribution":
                severity_counts = {}
                for entry in log_entries:
                    severity = entry.get('severity', 'UNKNOWN').upper()
                    severity_counts[severity] = severity_counts.get(severity, 0) + 1
                
                chart_data["chart_data"] = [
                    {"name": severity, "value": count} 
                    for severity, count in severity_counts.items()
                ]
                
            elif chart_type == "hourly_distribution" or chart_type == "hourly_trend":
                hourly_counts = {}
                for entry in log_entries:
                    try:
                        timestamp = entry.get('timestamp', '')
                        if timestamp:
                            if hasattr(timestamp, 'hour'):
                                hour = timestamp.hour
                            else:
                                # Parse timestamp string
                                hour = int(str(timestamp)[11:13]) if len(str(timestamp)) > 13 else 0
                            hourly_counts[hour] = hourly_counts.get(hour, 0) + 1
                    except:
                        pass
                
                chart_data["chart_data"] = [
                    {"hour": hour, "count": count} 
                    for hour, count in sorted(hourly_counts.items())
                ]
                
            elif chart_type == "timeline":
                # Group by date
                date_counts = {}
                for entry in log_entries:
                    timestamp = entry.get('timestamp', '')
                    if timestamp:
                        date_str = str(timestamp)[:10]  # YYYY-MM-DD
                        date_counts[date_str] = date_counts.get(date_str, 0) + 1
                
                chart_data["chart_data"] = [
                    {"date": date, "count": count} 
                    for date, count in sorted(date_counts.items())
                ]
            
            chart_data["total_entries"] = len(log_entries)
            logger.info(f"✅ Chart data generated for user {user_id}: {len(chart_data['chart_data'])} data points")
        
        return chart_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Analysis export error: {e}")
        return {
            "success": False,
            "message": f"Export failed: {str(e)}",
            "error": "export_failed",
            "tenant_isolation": True
        }
    
@app.get("/analysis/detailed")
async def get_detailed_analysis(
    date_filter: str = Query(...),
    severity_filter: str = Query("ALL"),
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    request: Request = None
):
    """FIXED: Get detailed analysis with pagination and filtering"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("Detailed analysis requested without authentication")
            raise HTTPException(status_code=401, detail="Authentication required")
        
        logger.info(f"📊 Detailed analysis requested by user {user_id} for date {date_filter}, severity {severity_filter}")
        
        # Initialize response
        response = {
            "success": True,
            "date": date_filter,
            "severity_filter": severity_filter,
            "entries": [],
            "total_count": 0,
            "filtered_count": 0,
            "pagination": {
                "limit": limit,
                "offset": offset,
                "has_more": False
            },
            "tenant_isolation": True,
            "user_id": user_id,
            "tenant_id": tenant_id,
            "data_sources": []
        }
        
        log_entries = []
        
        # PRIMARY: Try to load from JSON files
        if log_processor and MODULES_AVAILABLE:
            try:
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
                    response["data_sources"].append("json_files")
                    logger.info(f"✅ Loaded {len(log_entries)} entries from JSON for detailed analysis")
                
                # Try alternative dates if no exact match
                if not log_entries:
                    available_dates_from_json = log_processor.get_available_dates(user_id)
                    for available_date in available_dates_from_json:
                        json_data = log_processor.load_log_data(user_id, available_date)
                        if json_data and 'entries' in json_data:
                            # Filter by requested date
                            date_filtered_entries = []
                            for entry in json_data['entries']:
                                entry_date = entry.get('timestamp', '')[:10]  # Extract YYYY-MM-DD
                                if entry_date == date_filter:
                                    date_filtered_entries.append(entry)
                            
                            if date_filtered_entries:
                                log_entries = date_filtered_entries
                                response["data_sources"].append(f"json_files_filtered_{available_date}")
                                break
                
            except Exception as json_error:
                logger.error(f"JSON data loading for detailed analysis failed: {json_error}")
        
        # SECONDARY: Try database
        if not log_entries and DATABASE_AVAILABLE:
            try:
                user_log_entries = await enterprise_queries.get_user_log_entries(
                    user_id, tenant_id,
                    filters={
                        "start_date": f"{date_filter} 00:00:00", 
                        "end_date": f"{date_filter} 23:59:59"
                    },
                    limit=10000
                )
                
                if user_log_entries:
                    # Convert database entries to standard format
                    log_entries = []
                    for entry in user_log_entries:
                        if hasattr(entry, '_asdict'):
                            entry_dict = entry._asdict()
                        elif hasattr(entry, 'keys'):
                            entry_dict = dict(entry)
                        else:
                            entry_dict = entry
                        
                        log_entries.append({
                            'timestamp': entry_dict.get('timestamp', ''),
                            'severity': entry_dict.get('severity', 'UNKNOWN'),
                            'message': entry_dict.get('message', ''),
                            'source': entry_dict.get('source', 'Unknown'),
                            'line_number': entry_dict.get('line_number'),
                            'error_type': entry_dict.get('error_type', 'Unknown')
                        })
                    
                    response["data_sources"].append("database")
                    logger.info(f"✅ Loaded {len(log_entries)} entries from database for detailed analysis")
                
            except Exception as db_error:
                logger.error(f"Database query for detailed analysis failed: {db_error}")
        
        # PROCESS AND FILTER THE DATA
        if log_entries:
            response["total_count"] = len(log_entries)
            
            # Apply severity filter - FIXED case sensitivity
            filtered_entries = log_entries
            if severity_filter and severity_filter.upper() not in ["ALL", "ALL"]:
                filtered_entries = [
                    entry for entry in log_entries 
                    if entry.get('severity', '').upper() == severity_filter.upper()
                ]
            
            response["filtered_count"] = len(filtered_entries)
            
            # Apply pagination
            start_idx = offset
            end_idx = offset + limit
            paginated_entries = filtered_entries[start_idx:end_idx]
            
            # Format entries for response
            response["entries"] = [
                {
                    "timestamp": format_timestamp(entry.get('timestamp')),
                    "severity": entry.get('severity', 'UNKNOWN'),
                    "message": entry.get('message', ''),
                    "source": entry.get('source', 'Unknown'),
                    "line_number": entry.get('line_number'),
                    "error_type": entry.get('error_type', 'Unknown')
                } for entry in paginated_entries
            ]
            
            # Set pagination info
            response["pagination"]["has_more"] = end_idx < len(filtered_entries)
            
            logger.info(f"✅ Detailed analysis completed for user {user_id}: {len(paginated_entries)} entries returned (filtered: {len(filtered_entries)}, total: {len(log_entries)})")
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Detailed analysis error: {e}")
        return {
            "success": False,
            "message": f"Detailed analysis failed: {str(e)}",
            "entries": [],
            "total_count": 0,
            "filtered_count": 0,
            "error": "analysis_failed",
            "tenant_isolation": True
        }


@app.get("/analysis/summary-table")
async def get_enhanced_summary_table(
    date_filter: str = Query(...),
    limit: int = Query(20, ge=1, le=100),
    request: Request = None
):
    """ENHANCED: Get intelligent summary table with error analysis and solutions"""
    try:
        # Get user context
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        logger.info(f"📊 Enhanced summary table requested by user {user_id} for date {date_filter}")
        
        # Load log data
        log_entries = []
        if log_processor and MODULES_AVAILABLE:
            try:
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
            except Exception as e:
                logger.error(f"Error loading log data: {e}")
        
        # Create intelligent summary
        summary_entries = []
        error_counts = {}
        
        for entry in log_entries:
            severity = entry.get('severity', 'UNKNOWN').upper()
            
            # Only include error-level entries
            if severity in ['ERROR', 'CRITICAL', 'FATAL', 'EXCEPTION']:
                message = entry.get('message', '')
                timestamp = entry.get('timestamp', '')
                
                # Intelligent error categorization
                error_type = "Unknown Error"
                solution = "Check logs for more details"
                location = entry.get('source', 'Unknown')
                
                # Pattern matching for common errors
                message_lower = message.lower()
                
                if 'connection' in message_lower or 'timeout' in message_lower:
                    error_type = "Connection Issue"
                    solution = "Check network connectivity and server availability"
                elif 'database' in message_lower or 'sql' in message_lower:
                    error_type = "Database Error"
                    solution = "Verify database connection and query syntax"
                elif 'permission' in message_lower or 'access' in message_lower:
                    error_type = "Permission Error"
                    solution = "Check file/directory permissions and user access rights"
                elif 'memory' in message_lower or 'heap' in message_lower:
                    error_type = "Memory Issue"
                    solution = "Monitor memory usage and consider increasing allocation"
                elif 'file not found' in message_lower or 'no such file' in message_lower:
                    error_type = "File Missing"
                    solution = "Verify file path and ensure file exists"
                elif 'authentication' in message_lower or 'login' in message_lower:
                    error_type = "Authentication Error"
                    solution = "Check credentials and authentication configuration"
                elif 'null' in message_lower or 'undefined' in message_lower:
                    error_type = "Data Error"
                    solution = "Validate input data and handle null values"
                elif 'http' in message_lower and any(code in message_lower for code in ['404', '500', '503', '502']):
                    error_type = "HTTP Error"
                    solution = "Check API endpoints and server status"
                
                # Count similar errors
                error_key = f"{error_type}_{severity}"
                error_counts[error_key] = error_counts.get(error_key, 0) + 1
                
                # Clean and truncate message
                clean_message = message.replace('\n', ' ').replace('\r', '')[:200]
                if len(message) > 200:
                    clean_message += "..."
                
                summary_entries.append({
                    "timestamp": timestamp[:19] if timestamp else "Unknown",  # Remove microseconds
                    "error_description": clean_message,
                    "error_type": error_type,
                    "severity": severity,
                    "location": location,
                    "suggested_solution": solution,
                    "count": error_counts[error_key]
                })
        
        # Sort by timestamp (newest first) and limit
        summary_entries.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        limited_entries = summary_entries[:limit]
        
        return {
            "success": True,
            "date": date_filter,
            "entries": limited_entries,
            "total_errors": len(summary_entries),
            "critical_errors": len([e for e in summary_entries if e['severity'] == 'CRITICAL']),
            "user_id": user_id,
            "tenant_isolation": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Enhanced summary table error: {e}")
        return {
            "success": False,
            "message": f"Summary table failed: {str(e)}",
            "entries": [],
            "total_errors": 0
        }
    
# ============================================
# ADVANCED ANALYTICS ENDPOINTS
# ============================================

@app.get("/analytics/advanced-summary")
async def get_advanced_analytics_summary(
    date_filter: str = Query(...),
    request: Request = None
):
    """Get advanced analytics summary with error patterns and trends"""
    try:
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        if not ANALYTICS_AVAILABLE or not advanced_analytics:
            raise HTTPException(status_code=503, detail="Advanced analytics not available")
        
        # Load log data
        log_entries = []
        if log_processor and MODULES_AVAILABLE:
            try:
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
            except Exception as e:
                logger.error(f"Error loading log data for advanced analytics: {e}")
        
        # Perform advanced analysis
        error_analysis = advanced_analytics.analyze_error_patterns(log_entries)
        performance_metrics = advanced_analytics.generate_performance_metrics(log_entries)
        service_dependencies = advanced_analytics.analyze_service_dependencies(log_entries)
        
        return {
            "success": True,
            "date": date_filter,
            "user_id": user_id,
            "error_analysis": error_analysis,
            "performance_metrics": performance_metrics,
            "service_dependencies": service_dependencies,
            "total_entries_analyzed": len(log_entries)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Advanced analytics error: {e}")
        return {
            "success": False,
            "message": f"Advanced analytics failed: {str(e)}",
            "error": "analytics_failed"
        }

@app.get("/analytics/heatmap")
async def get_error_heatmap(
    date_filter: str = Query(...),
    request: Request = None
):
    """Get error intensity heatmap data"""
    try:
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        if not ANALYTICS_AVAILABLE or not chart_generator:
            raise HTTPException(status_code=503, detail="Chart generator not available")
        
        # Load log data
        log_entries = []
        if log_processor and MODULES_AVAILABLE:
            try:
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
            except Exception as e:
                logger.error(f"Error loading log data for heatmap: {e}")
        
        heatmap_data = chart_generator.generate_error_heatmap_data(log_entries)
        
        return {
            "success": True,
            "chart_type": "heatmap",
            "date": date_filter,
            "user_id": user_id,
            **heatmap_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Heatmap generation error: {e}")
        return {
            "success": False,
            "message": f"Heatmap generation failed: {str(e)}",
            "error": "heatmap_failed"
        }

@app.get("/analytics/network-graph")
async def get_service_network_graph(
    date_filter: str = Query(...),
    request: Request = None
):
    """Get service dependency network graph data"""
    try:
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        if not ANALYTICS_AVAILABLE or not advanced_analytics or not chart_generator:
            raise HTTPException(status_code=503, detail="Network analysis not available")
        
        # Load log data
        log_entries = []
        if log_processor and MODULES_AVAILABLE:
            try:
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
            except Exception as e:
                logger.error(f"Error loading log data for network graph: {e}")
        
        # Analyze service dependencies
        dependencies = advanced_analytics.analyze_service_dependencies(log_entries)
        network_data = chart_generator.generate_service_network_data(dependencies)
        
        return {
            "success": True,
            "chart_type": "network",
            "date": date_filter,
            "user_id": user_id,
            **network_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Network graph generation error: {e}")
        return {
            "success": False,
            "message": f"Network graph generation failed: {str(e)}",
            "error": "network_failed"
        }

@app.get("/analytics/multi-timeline")
async def get_multi_metric_timeline(
    date_filter: str = Query(...),
    request: Request = None
):
    """Get multi-metric timeline data"""
    try:
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        if not ANALYTICS_AVAILABLE or not advanced_analytics or not chart_generator:
            raise HTTPException(status_code=503, detail="Timeline analysis not available")
        
        # Load log data
        log_entries = []
        if log_processor and MODULES_AVAILABLE:
            try:
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
            except Exception as e:
                logger.error(f"Error loading log data for timeline: {e}")
        
        # Generate performance metrics and timeline
        performance_metrics = advanced_analytics.generate_performance_metrics(log_entries)
        timeline_data = chart_generator.generate_multi_metric_timeline(log_entries, performance_metrics)
        
        return {
            "success": True,
            "chart_type": "timeline",
            "date": date_filter,
            "user_id": user_id,
            **timeline_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Timeline generation error: {e}")
        return {
            "success": False,
            "message": f"Timeline generation failed: {str(e)}",
            "error": "timeline_failed"
        }

@app.get("/analytics/error-flow")
async def get_error_flow_analysis(
    date_filter: str = Query(...),
    request: Request = None
):
    """Get error flow analysis data for Sankey diagram"""
    try:
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        if not ANALYTICS_AVAILABLE or not chart_generator:
            raise HTTPException(status_code=503, detail="Flow analysis not available")
        
        # Load log data
        log_entries = []
        if log_processor and MODULES_AVAILABLE:
            try:
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
            except Exception as e:
                logger.error(f"Error loading log data for flow analysis: {e}")
        
        flow_data = chart_generator.generate_error_flow_data(log_entries)
        
        return {
            "success": True,
            "chart_type": "flow",
            "date": date_filter,
            "user_id": user_id,
            **flow_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Flow analysis error: {e}")
        return {
            "success": False,
            "message": f"Flow analysis failed: {str(e)}",
            "error": "flow_failed"
        }

@app.get("/analytics/correlation-matrix")
async def get_correlation_analysis(
    date_filter: str = Query(...),
    request: Request = None
):
    """Get correlation matrix analysis"""
    try:
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        if not ANALYTICS_AVAILABLE or not chart_generator:
            raise HTTPException(status_code=503, detail="Correlation analysis not available")
        
        # Load log data
        log_entries = []
        if log_processor and MODULES_AVAILABLE:
            try:
                json_data = log_processor.load_log_data(user_id, date_filter)
                if json_data and 'entries' in json_data:
                    log_entries = json_data['entries']
            except Exception as e:
                logger.error(f"Error loading log data for correlation: {e}")
        
        correlation_data = chart_generator.generate_correlation_matrix(log_entries)
        
        return {
            "success": True,
            "chart_type": "correlation",
            "date": date_filter,
            "user_id": user_id,
            **correlation_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Correlation analysis error: {e}")
        return {
            "success": False,
            "message": f"Correlation analysis failed: {str(e)}",
            "error": "correlation_failed"
        }


# ============================================
# RAG ENGINE ENDPOINTS
# ============================================

@app.get("/rag/stats")
async def get_rag_stats(request: Request = None):
    """FIXED: Get RAG engine statistics with proper authentication context"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("RAG stats requested without authentication")
            # Return basic stats without user context
            return {
                "rag_available": False,
                "message": "Authentication required for personalized RAG stats",
                "knowledge_chunks": 0,
                "index_size": 0,
                "tenant_isolation": True,
                "user_id": None,
                "tenant_id": None
            }
        
        # Basic RAG stats
        stats = {
            "rag_available": False,
            "message": "RAG engine initializing",
            "knowledge_chunks": 0,
            "index_size": 0,
            "tenant_isolation": True,
            "user_id": user_id,
            "tenant_id": tenant_id
        }
        
        # Try to get real RAG stats if chat manager available
        if chat_manager and MODULES_AVAILABLE:
            try:
                if hasattr(chat_manager, 'rag_engine') and chat_manager.rag_engine:
                    rag_stats = chat_manager.rag_engine.get_stats(user_id)
                    stats.update(rag_stats)
                    stats["rag_available"] = True
                    stats["message"] = "RAG engine operational"
            except Exception as rag_error:
                logger.error(f"RAG stats error: {rag_error}")
                stats["message"] = f"RAG stats error: {str(rag_error)}"
        
        return stats
        
    except Exception as e:
        logger.error(f"RAG stats error: {e}")
        return {
            "rag_available": False,
            "message": f"Error getting RAG stats: {str(e)}",
            "knowledge_chunks": 0,
            "index_size": 0,
            "tenant_isolation": True,
            "error": str(e)
        }

@app.post("/rag/add-knowledge")
async def add_rag_knowledge(
    knowledge_data: dict,
    request: Request = None
):
    """FIXED: Add RAG knowledge with proper authentication context"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("RAG knowledge addition requested without authentication")
            raise HTTPException(status_code=401, detail="Authentication required")
        
        question = knowledge_data.get("question", "").strip()
        answer = knowledge_data.get("answer", "").strip()
        
        if not question or not answer:
            raise HTTPException(status_code=400, detail="Both question and answer are required")
        
        # Try to add knowledge if chat manager available
        if chat_manager and MODULES_AVAILABLE:
            try:
                if hasattr(chat_manager, 'rag_engine') and chat_manager.rag_engine:
                    result = await chat_manager.rag_engine.add_user_knowledge(user_id, question, answer)
                    return {
                        "success": True,
                        "message": "Knowledge added to your personal RAG",
                        "user_id": user_id,
                        "tenant_id": tenant_id,
                        "tenant_isolation": True
                    }
            except Exception as rag_error:
                logger.error(f"RAG knowledge addition error: {rag_error}")
                return {
                    "success": False,
                    "message": f"Failed to add knowledge: {str(rag_error)}",
                    "tenant_isolation": True
                }
        
        return {
            "success": False,
            "message": "RAG engine not available",
            "tenant_isolation": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"RAG knowledge addition error: {e}")
        return {
            "success": False,
            "message": f"Error adding knowledge: {str(e)}",
            "tenant_isolation": True
        }

# ============================================
# MISSING STATS ENDPOINT (CRITICAL FIX)
# ============================================

@app.get("/stats")
async def get_stats(request: Request = None):
    """FIXED: Missing stats endpoint that frontend expects"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("Stats requested without authentication")
            return {
                "success": False,
                "message": "Authentication required",
                "tenant_isolation": True,
                "user_id": None,
                "tenant_id": None,
                "total_entries": 0,
                "error_entries": 0,
                "files_processed": 0,
                "rag_available": False
            }
        
        # Basic user stats
        stats = {
            "success": True,
            "user_id": user_id,
            "tenant_id": tenant_id,
            "total_entries": 0,
            "error_entries": 0,
            "files_processed": 0,
            "analysis_count": 0,
            "daily_activity": [],
            "tenant_isolation": True,
            "rag_available": False,
            "knowledge_chunks": 0
        }
        
        # Try to get real user stats if database available
        if DATABASE_AVAILABLE:
            try:
                # Get user's log files count
                user_files = await enterprise_queries.get_user_log_files(user_id, tenant_id, limit=10000)
                stats["files_processed"] = len(user_files)
                
                # Get user's log entries count
                user_log_entries = await enterprise_queries.get_user_log_entries(user_id, tenant_id, limit=10000)
                stats["total_entries"] = len(user_log_entries)
                
                # Count error entries
                error_entries = [entry for entry in user_log_entries if entry.get('severity') in ['ERROR', 'CRITICAL', 'FATAL']]
                stats["error_entries"] = len(error_entries)
                
                # Basic daily activity (simplified)
                if user_log_entries:
                    activity_by_date = {}
                    for entry in user_log_entries:
                        timestamp = entry.get('timestamp')
                        if timestamp:
                            date_str = timestamp.strftime("%Y-%m-%d") if hasattr(timestamp, 'strftime') else str(timestamp)[:10]
                            activity_by_date[date_str] = activity_by_date.get(date_str, 0) + 1
                    
                    stats["daily_activity"] = [
                        {"date": date, "entries": count} for date, count in activity_by_date.items()
                    ]
                
            except Exception as db_error:
                logger.error(f"User stats query failed: {db_error}")
        
        # Check RAG availability
        if chat_manager and MODULES_AVAILABLE:
            try:
                if hasattr(chat_manager, 'rag_engine') and chat_manager.rag_engine:
                    stats["rag_available"] = True
                    rag_stats = chat_manager.rag_engine.get_stats(user_id)
                    stats["knowledge_chunks"] = rag_stats.get("knowledge_chunks", 0)
            except Exception as rag_error:
                logger.error(f"RAG stats error: {rag_error}")
        
        return stats
        
    except Exception as e:
        logger.error(f"Stats error: {e}")
        return {
            "success": False,
            "message": f"Error getting stats: {str(e)}",
            "tenant_isolation": True,
            "total_entries": 0,
            "error_entries": 0,
            "files_processed": 0,
            "rag_available": False
        }

@app.get("/user/stats")
async def get_user_stats(request: Request = None):
    """FIXED: Get user statistics with proper authentication context"""
    try:
        # CRITICAL FIX: Use proper user context extraction from request
        user_id, tenant_id = get_current_user_context(request)
        
        if not user_id:
            logger.warning("User stats requested without authentication")
            raise HTTPException(status_code=401, detail="Authentication required")
        
        # Basic user stats
        stats = {
            "success": True,
            "user_id": user_id,
            "tenant_id": tenant_id,
            "total_entries": 0,
            "error_entries": 0,
            "files_processed": 0,
            "analysis_count": 0,
            "daily_activity": [],
            "tenant_isolation": True
        }
        
        # Try to get real user stats if database available
        if DATABASE_AVAILABLE:
            try:
                # Get user's log files count
                user_files = await enterprise_queries.get_user_log_files(user_id, tenant_id, limit=10000)
                stats["files_processed"] = len(user_files)
                
                # Get user's log entries count
                user_log_entries = await enterprise_queries.get_user_log_entries(user_id, tenant_id, limit=10000)
                stats["total_entries"] = len(user_log_entries)
                
                # Count error entries
                error_entries = [entry for entry in user_log_entries if entry.get('severity') in ['ERROR', 'CRITICAL', 'FATAL']]
                stats["error_entries"] = len(error_entries)
                
                # Basic daily activity (simplified)
                if user_log_entries:
                    activity_by_date = {}
                    for entry in user_log_entries:
                        timestamp = entry.get('timestamp')
                        if timestamp:
                            date_str = timestamp.strftime("%Y-%m-%d") if hasattr(timestamp, 'strftime') else str(timestamp)[:10]
                            activity_by_date[date_str] = activity_by_date.get(date_str, 0) + 1
                    
                    stats["daily_activity"] = [
                        {"date": date, "entries": count} for date, count in activity_by_date.items()
                    ]
                
            except Exception as db_error:
                logger.error(f"User stats query failed: {db_error}")
        
        return stats
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"User stats error: {e}")
        return {
            "success": False,
            "message": f"Error getting user stats: {str(e)}",
            "tenant_isolation": True
        }

# ============================================
# DEPLOYMENT AND SYSTEM INFO ENDPOINTS
# ============================================

@app.get("/deployment/info")
async def get_deployment_info():
    """Get deployment information"""
    return {
        "deployment_type": os.getenv("DEPLOYMENT_TYPE", "standalone"),
        "version": "3.0.0",
        "multi_tenant": True,
        "database_type": "postgresql",
        "features": [
            "multi_tenant_isolation",
            "user_authentication", 
            "tenant_management",
            "data_isolation",
            "rag_per_user",
            "analytics_per_tenant"
        ],
        "components": {
            "database": DATABASE_AVAILABLE,
            "auth": AUTH_AVAILABLE,
            "middleware": MIDDLEWARE_AVAILABLE,
            "modules": MODULES_AVAILABLE
        },
        "docker_ready": True,
        "web_app_ready": True
    }

@app.get("/deployment/health")
async def deployment_health_check():
    """Comprehensive health check for deployment"""
    health_status = {
        "overall": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "checks": {}
    }
    
    # Database check
    try:
        if DATABASE_AVAILABLE:
            async with enterprise_db.get_connection() as conn:
                await conn.execute("SELECT 1")
            health_status["checks"]["database"] = {"status": "healthy", "message": "Connected"}
        else:
            health_status["checks"]["database"] = {"status": "unavailable", "message": "Not configured"}
    except Exception as e:
        health_status["checks"]["database"] = {"status": "unhealthy", "message": str(e)}
        health_status["overall"] = "degraded"
    
    # Auth check
    try:
        if auth_manager and AUTH_AVAILABLE:
            health_status["checks"]["authentication"] = {"status": "healthy", "message": "Available"}
        else:
            health_status["checks"]["authentication"] = {"status": "unavailable", "message": "Not configured"}
    except Exception as e:
        health_status["checks"]["authentication"] = {"status": "unhealthy", "message": str(e)}
        health_status["overall"] = "degraded"
    
    # File system check
    try:
        os.makedirs("data/uploads", exist_ok=True)
        health_status["checks"]["filesystem"] = {"status": "healthy", "message": "Writable"}
    except Exception as e:
        health_status["checks"]["filesystem"] = {"status": "unhealthy", "message": str(e)}
        health_status["overall"] = "degraded"
    
    # Components check
    health_status["checks"]["components"] = {
        "database": DATABASE_AVAILABLE,
        "auth": AUTH_AVAILABLE,
        "middleware": MIDDLEWARE_AVAILABLE,
        "modules": MODULES_AVAILABLE
    }
    
    return health_status

# ============================================
# STARTUP AND CONFIGURATION
# ============================================

if __name__ == "__main__":
    # Ensure required directories exist
    os.makedirs("data", exist_ok=True)
    os.makedirs("data/uploads", exist_ok=True)
    os.makedirs("data/backups", exist_ok=True) 
    os.makedirs("logs", exist_ok=True)
    os.makedirs("backend/middleware", exist_ok=True)
    
    # Log startup info
    print("[STARTUP] Starting AI Log Analyzer - Multi-Tenant Edition...")
    print(f"[DATA] Data directory: {os.path.abspath('data')}")
    print(f"[UPLOADS] Uploads directory: {os.path.abspath('data/uploads')}")
    print(f"[VERSION] Multi-Tenant Version: 3.0.0")
    print(f"[COMPONENTS] Database: {DATABASE_AVAILABLE}, Auth: {AUTH_AVAILABLE}, Middleware: {MIDDLEWARE_AVAILABLE}, Modules: {MODULES_AVAILABLE}")
    
    # Check for existing files
    if os.path.exists("data"):
        json_files = [f for f in os.listdir("data") if f.endswith("_log_data.json")]
        print(f"[FILES] Found {len(json_files)} existing JSON log files")
        for json_file in json_files[:5]:  # Show first 5
            print(f"   [FILE] {json_file}")
    
    # Start the multi-tenant server
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,  # Disable in production
        workers=1,
        log_level="info"
    )
                  