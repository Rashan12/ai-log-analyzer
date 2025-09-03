# File: backend/middleware/tenant_middleware.py - Multi-Tenant Request Context Middleware
# NEW: Middleware to handle tenant context for every request

import os
import logging
from typing import Optional, Dict, Any
from fastapi import Request, HTTPException, status
from fastapi.security.utils import get_authorization_scheme_param

logger = logging.getLogger(__name__)

class TenantContextMiddleware:
    """Middleware to extract and validate tenant context for every request"""
    
    def __init__(self):
        self.auth_manager = None
    
    def set_auth_manager(self, auth_manager):
        """Set the auth manager instance"""
        self.auth_manager = auth_manager
    
    async def __call__(self, request: Request, call_next):
        """Process request and add tenant context"""
        
        # Skip tenant context for public endpoints
        public_endpoints = [
            "/health", "/docs", "/redoc", "/openapi.json",
            "/auth/login", "/auth/register"
        ]
        
        if any(request.url.path.startswith(endpoint) for endpoint in public_endpoints):
            return await call_next(request)
        
        # Extract user and tenant context
        user_context = await self.extract_user_context(request)
        
        # Add context to request state
        request.state.user_context = user_context
        
        response = await call_next(request)
        return response
    
    async def extract_user_context(self, request: Request) -> Optional[Dict[str, Any]]:
        """Extract user and tenant context from request"""
        try:
            # Get authorization header
            authorization = request.headers.get("Authorization")
            if not authorization:
                return None
            
            scheme, token = get_authorization_scheme_param(authorization)
            if scheme.lower() != "bearer" or not token:
                return None
            
            if not self.auth_manager:
                return None
            
            # Get user context from auth manager
            user_context = await self.auth_manager.get_current_user(token)
            return user_context
            
        except HTTPException:
            # Authentication failed
            return None
        except Exception as e:
            logger.error(f"Error extracting user context: {e}")
            return None


def get_user_context(request: Request) -> Optional[Dict[str, Any]]:
    """Helper function to get user context from request state"""
    return getattr(request.state, 'user_context', None)


def require_user_context(request: Request) -> Dict[str, Any]:
    """Helper function to require user context (raises exception if not found)"""
    user_context = get_user_context(request)
    if not user_context:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required"
        )
    return user_context


def get_user_tenant_ids(request: Request) -> tuple[str, str]:
    """Helper function to extract user_id and tenant_id from request"""
    user_context = require_user_context(request)
    
    user_id = user_context.get("user_id")
    tenant_id = user_context.get("primary_tenant_id")
    
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user context"
        )
    
    return user_id, tenant_id


def require_tenant_access(request: Request, required_roles: list = None) -> Dict[str, Any]:
    """Helper function to require specific tenant access levels"""
    user_context = require_user_context(request)
    
    if required_roles:
        user_role = user_context.get("primary_tenant_role")
        if user_role not in required_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of these roles: {', '.join(required_roles)}"
            )
    
    return user_context


class TenantIsolationFilter:
    """Utility class to add tenant isolation filters to database queries"""
    
    @staticmethod
    def add_user_filter(base_query: str, user_id: str, param_count: int = 1) -> tuple[str, list, int]:
        """Add user_id filter to query"""
        filtered_query = f"{base_query} WHERE user_id = ${param_count}"
        params = [user_id]
        return filtered_query, params, param_count + 1
    
    @staticmethod
    def add_tenant_filter(base_query: str, user_id: str, tenant_id: str, param_count: int = 1) -> tuple[str, list, int]:
        """Add both user_id and tenant_id filters to query"""
        filtered_query = f"{base_query} WHERE user_id = ${param_count}"
        params = [user_id]
        param_count += 1
        
        if tenant_id:
            filtered_query += f" AND tenant_id = ${param_count}"
            params.append(tenant_id)
            param_count += 1
        
        return filtered_query, params, param_count
    
    @staticmethod
    def add_user_filter_with_existing_where(base_query: str, user_id: str, param_count: int) -> tuple[str, list, int]:
        """Add user_id filter to query that already has WHERE clause"""
        filtered_query = f"{base_query} AND user_id = ${param_count}"
        params = [user_id]
        return filtered_query, params, param_count + 1
    
    @staticmethod
    def add_tenant_filter_with_existing_where(base_query: str, user_id: str, tenant_id: str, param_count: int) -> tuple[str, list, int]:
        """Add user_id and tenant_id filters to query that already has WHERE clause"""
        filtered_query = f"{base_query} AND user_id = ${param_count}"
        params = [user_id]
        param_count += 1
        
        if tenant_id:
            filtered_query += f" AND tenant_id = ${param_count}"
            params.append(tenant_id)
            param_count += 1
        
        return filtered_query, params, param_count


class TenantDataValidator:
    """Utility class to validate data belongs to the correct tenant"""
    
    @staticmethod
    async def validate_file_access(conn, file_id: str, user_id: str, tenant_id: str = None) -> bool:
        """Validate user has access to specific file"""
        try:
            if tenant_id:
                file_owner = await conn.fetchrow('''
                    SELECT user_id, tenant_id FROM log_files 
                    WHERE id = $1 AND user_id = $2 AND tenant_id = $3
                ''', file_id, user_id, tenant_id)
            else:
                file_owner = await conn.fetchrow('''
                    SELECT user_id, tenant_id FROM log_files 
                    WHERE id = $1 AND user_id = $2
                ''', file_id, user_id)
            
            return file_owner is not None
            
        except Exception as e:
            logger.error(f"Error validating file access: {e}")
            return False
    
    @staticmethod
    async def validate_session_access(conn, session_id: str, user_id: str, tenant_id: str = None) -> bool:
        """Validate user has access to specific chat session"""
        try:
            if tenant_id:
                session_owner = await conn.fetchrow('''
                    SELECT user_id, tenant_id FROM chat_sessions 
                    WHERE session_id = $1 AND user_id = $2 AND tenant_id = $3
                ''', session_id, user_id, tenant_id)
            else:
                session_owner = await conn.fetchrow('''
                    SELECT user_id, tenant_id FROM chat_sessions 
                    WHERE session_id = $1 AND user_id = $2
                ''', session_id, user_id)
            
            return session_owner is not None
            
        except Exception as e:
            logger.error(f"Error validating session access: {e}")
            return False
    
    @staticmethod
    async def validate_tenant_membership(conn, user_id: str, tenant_id: str) -> Optional[str]:
        """Validate user is member of tenant and return their role"""
        try:
            membership = await conn.fetchrow('''
                SELECT role FROM user_tenant_mapping 
                WHERE user_id = $1 AND tenant_id = $2 AND is_active = TRUE
            ''', user_id, tenant_id)
            
            return membership['role'] if membership else None
            
        except Exception as e:
            logger.error(f"Error validating tenant membership: {e}")
            return None


def create_tenant_safe_query(base_query: str, user_id: str, tenant_id: str = None, 
                           existing_params: list = None, existing_where: bool = False) -> tuple[str, list]:
    """
    Create a tenant-safe query by adding user and tenant isolation filters
    
    Args:
        base_query: The base SQL query
        user_id: User ID for isolation
        tenant_id: Tenant ID for isolation (optional)
        existing_params: Existing query parameters
        existing_where: Whether the query already has a WHERE clause
    
    Returns:
        Tuple of (modified_query, parameters_list)
    """
    params = existing_params or []
    param_count = len(params) + 1
    
    # Add WHERE clause if needed
    if not existing_where:
        if tenant_id:
            query = f"{base_query} WHERE user_id = ${param_count} AND tenant_id = ${param_count + 1}"
            params.extend([user_id, tenant_id])
        else:
            query = f"{base_query} WHERE user_id = ${param_count}"
            params.append(user_id)
    else:
        if tenant_id:
            query = f"{base_query} AND user_id = ${param_count} AND tenant_id = ${param_count + 1}"
            params.extend([user_id, tenant_id])
        else:
            query = f"{base_query} AND user_id = ${param_count}"
            params.append(user_id)
    
    return query, params


# Global middleware instance
tenant_middleware = TenantContextMiddleware()