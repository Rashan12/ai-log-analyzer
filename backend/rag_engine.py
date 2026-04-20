# File: backend/rag_engine.py - FIXED Multi-Tenant RAG Engine
# FIXED: Event loop issue and enhanced for multi-tenant architecture

import numpy as np
import asyncio
import json
import os
from datetime import datetime
from typing import List, Dict, Any, Optional
import logging
import hashlib

# Configure logging
logger = logging.getLogger(__name__)

try:
    import faiss
    FAISS_AVAILABLE = True
    logger.info("[RAG] FAISS available for vector indexing")
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("[RAG] FAISS not available - install with: pip install faiss-cpu")

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
    logger.info("[RAG] Sentence Transformers available for embeddings")
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning("[RAG] Sentence Transformers not available - install with: pip install sentence-transformers")

# Import enterprise database for PostgreSQL storage
try:
    from database.models import enterprise_db
    DATABASE_AVAILABLE = True
    logger.info("[RAG] PostgreSQL database available for RAG storage")
except ImportError:
    DATABASE_AVAILABLE = False
    logger.warning("[RAG] PostgreSQL not available, using in-memory storage")

class LocalRAGEngine:
    """Fixed Multi-Tenant RAG Engine with proper event loop handling"""
    
    def __init__(self):
        self.embedding_model = None
        self.dimension = 384
        self._index = None  # Private attribute - FIXED to avoid setter error
        self._chunk_metadata = []  # Private attribute
        self.initialized = False
        self.database_initialized = False
        
        # Multi-tenant support
        self.user_indices = {}  # Store separate indices per user
        self.user_metadata = {}  # Store separate metadata per user
        
        # FIXED: Don't create async tasks during __init__ to avoid event loop issues
        logger.info("[RAG] RAG Engine instance created - initialization deferred")
    
    async def initialize(self):
        """FIXED: Async initialization to avoid event loop conflicts"""
        if self.initialized:
            logger.info("[RAG] Already initialized, skipping")
            return True
            
        try:
            logger.info("[RAG] Starting async initialization...")
            
            if not SENTENCE_TRANSFORMERS_AVAILABLE:
                logger.error("[RAG] ERROR: Sentence Transformers not available")
                logger.info("[RAG] Please install with: pip install sentence-transformers")
                return False
            
            if not FAISS_AVAILABLE:
                logger.error("[RAG] ERROR: FAISS not available") 
                logger.info("[RAG] Please install with: pip install faiss-cpu")
                return False
                
            # Load embedding model with better error handling
            logger.info("[RAG] Loading embedding model all-MiniLM-L6-v2...")
            
            # Try with explicit cache directory to avoid permission issues
            cache_folder = os.path.join(os.getcwd(), ".sentence_transformers_cache")
            os.makedirs(cache_folder, exist_ok=True)
            
            self.embedding_model = SentenceTransformer(
                'all-MiniLM-L6-v2',
                cache_folder=cache_folder,
                device='cpu'  # Force CPU to avoid CUDA issues
            )
            
            # Test the model to ensure it works
            test_embedding = self.embedding_model.encode(["test"])
            if test_embedding is not None and len(test_embedding) > 0:
                self.initialized = True
                logger.info("[RAG] ✅ Successfully loaded embedding model: all-MiniLM-L6-v2")
                
                # Initialize database tables if PostgreSQL is available
                if DATABASE_AVAILABLE:
                    await self._initialize_database_tables()
                    
                return True
            else:
                logger.error("[RAG] ❌ Model loaded but test embedding failed")
                return False
                
        except Exception as e:
            logger.error(f"[RAG] ❌ Failed to initialize: {e}")
            logger.error(f"[RAG] Error type: {type(e).__name__}")
            self.embedding_model = None
            self.initialized = False
            return False

    # FIXED: Proper property implementation to avoid setter error
    @property
    def index(self):
        """Backward compatibility: return default user's index"""
        return self.user_indices.get("default")

    @property
    def chunk_metadata(self):
        """Backward compatibility: return default user's metadata"""
        return self.user_metadata.get("default", [])

    async def _initialize_database_tables(self):
        """Initialize PostgreSQL tables for RAG storage with multi-tenant support - FIXED CONSTRAINT"""
        if not DATABASE_AVAILABLE:
            logger.warning("[RAG] Database not available, skipping table initialization")
            return
            
        try:
            async with enterprise_db.get_connection() as conn:
                # CRITICAL FIX: Create RAG knowledge table with proper hash-based unique constraint
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS rag_knowledge (
                        id SERIAL PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        chunk_text TEXT NOT NULL,
                        chunk_hash TEXT NOT NULL,
                        embedding BYTEA,
                        metadata JSONB,
                        created_at TIMESTAMP DEFAULT NOW(),
                        updated_at TIMESTAMP DEFAULT NOW(),
                        UNIQUE(user_id, chunk_hash)
                    )
                ''')
                
                # Create RAG index metadata table with user_id
                await conn.execute('''
                    CREATE TABLE IF NOT EXISTS rag_index_metadata (
                        id SERIAL PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        index_size INTEGER DEFAULT 0,
                        dimension INTEGER DEFAULT 384,
                        index_data BYTEA,
                        created_at TIMESTAMP DEFAULT NOW(),
                        updated_at TIMESTAMP DEFAULT NOW(),
                        UNIQUE(user_id)
                    )
                ''')
                
                # Create indexes for better performance with user isolation
                await conn.execute('''
                    CREATE INDEX IF NOT EXISTS idx_rag_knowledge_user_created 
                    ON rag_knowledge(user_id, created_at DESC)
                ''')
                
                await conn.execute('''
                    CREATE INDEX IF NOT EXISTS idx_rag_knowledge_hash 
                    ON rag_knowledge(user_id, chunk_hash)
                ''')
                
                await conn.execute('''
                    CREATE INDEX IF NOT EXISTS idx_rag_index_metadata_user 
                    ON rag_index_metadata(user_id)
                ''')
                
                logger.info("[RAG] ✅ PostgreSQL tables initialized successfully with multi-tenant support and fixed constraints")
                self.database_initialized = True
                
                # Load existing knowledge from database for all users
                await self._load_knowledge_from_database()
                
        except Exception as e:
            logger.warning(f"[RAG] ⚠️ Failed to initialize database tables: {e}")
            self.database_initialized = False
            # Continue with in-memory storage

    async def _load_knowledge_from_database(self):
        """Load existing RAG knowledge from PostgreSQL with user isolation"""
        if not DATABASE_AVAILABLE or not self.database_initialized:
            return
            
        try:
            async with enterprise_db.get_connection() as conn:
                # Get all knowledge entries grouped by user
                rows = await conn.fetch('''
                    SELECT user_id, chunk_text, embedding, metadata
                    FROM rag_knowledge
                    ORDER BY user_id, created_at DESC
                    LIMIT 1000
                ''')
                
                if rows:
                    user_data = {}
                    
                    # Group data by user_id
                    for row in rows:
                        user_id = row['user_id']
                        if user_id not in user_data:
                            user_data[user_id] = {
                                'chunks': [],
                                'metadata': [],
                                'embeddings': []
                            }
                        
                        user_data[user_id]['chunks'].append(row['chunk_text'])
                        user_data[user_id]['metadata'].append({
                            'text': row['chunk_text'],
                            'metadata': row['metadata'] or {}
                        })
                        
                        # Deserialize embedding if available
                        if row['embedding']:
                            try:
                                embedding = np.frombuffer(row['embedding'], dtype=np.float32)
                                user_data[user_id]['embeddings'].append(embedding)
                            except:
                                # Re-create embedding if deserialization fails
                                embedding = self.create_embeddings([row['chunk_text']])
                                if len(embedding) > 0:
                                    user_data[user_id]['embeddings'].append(embedding[0])
                    
                    # Rebuild FAISS indices for each user
                    for user_id, data in user_data.items():
                        chunks = data['chunks']
                        metadata_list = data['metadata']
                        embeddings_list = data['embeddings']
                        
                        if chunks and embeddings_list:
                            # Store user metadata
                            self.user_metadata[user_id] = metadata_list
                            
                            if len(embeddings_list) > 0:
                                embeddings_array = np.vstack(embeddings_list)
                                
                                # Create FAISS index for this user
                                user_index = faiss.IndexFlatIP(self.dimension)
                                faiss.normalize_L2(embeddings_array)
                                user_index.add(embeddings_array.astype('float32'))
                                
                                self.user_indices[user_id] = user_index
                                
                                logger.info(f"[RAG] ✅ Loaded {len(chunks)} knowledge entries for user {user_id}")
                        
        except Exception as e:
            logger.warning(f"[RAG] ⚠️ Failed to load knowledge from database: {e}")
            # Continue with empty knowledge base

    def create_embeddings(self, chunks: List[str]) -> np.ndarray:
        """Create embeddings for text chunks"""
        if not self.initialized or not self.embedding_model:
            logger.warning("[RAG] Engine not initialized, cannot create embeddings")
            return np.array([])
            
        try:
            logger.info(f"[RAG] Creating embeddings for {len(chunks)} chunks...")
            embeddings = self.embedding_model.encode(
                chunks, 
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=False  # We'll normalize manually
            )
            logger.info(f"[RAG] ✅ Successfully created embeddings with shape: {embeddings.shape}")
            return embeddings
        except Exception as e:
            logger.error(f"[RAG] ❌ Failed to create embeddings: {e}")
            return np.array([])

    async def build_index(self, chunks: List[str], metadata: List[Dict], user_id: str = "default"):
        """Build FAISS index from chunks with user isolation"""
        if not self.initialized:
            logger.warning("[RAG] Engine not initialized, cannot build index")
            return
            
        try:
            logger.info(f"[RAG] Building FAISS index with {len(chunks)} chunks for user {user_id}...")
            
            # Create embeddings
            embeddings = self.create_embeddings(chunks)
            if embeddings.size == 0:
                logger.warning("[RAG] No embeddings created, skipping index build")
                return

            # Create FAISS index for this user
            user_index = faiss.IndexFlatIP(self.dimension)  # Inner product for similarity

            # Normalize embeddings for cosine similarity
            faiss.normalize_L2(embeddings)

            # Add to index
            user_index.add(embeddings.astype('float32'))

            # Store user-specific data
            self.user_indices[user_id] = user_index
            self.user_metadata[user_id] = metadata

            logger.info(f"[RAG] ✅ Index built successfully with {user_index.ntotal} vectors for user {user_id}")
            
            # Save to database if available
            if DATABASE_AVAILABLE and self.database_initialized:
                await self._save_knowledge_to_database(chunks, embeddings, metadata, user_id)
            
        except Exception as e:
            logger.error(f"[RAG] ❌ Failed to build index: {e}")
            # Don't raise - continue without RAG
            if user_id in self.user_indices:
                del self.user_indices[user_id]
            if user_id in self.user_metadata:
                del self.user_metadata[user_id]

    async def _save_knowledge_to_database(self, chunks: List[str], embeddings: np.ndarray, metadata: List[Dict], user_id: str = "default"):
        """Save knowledge to PostgreSQL database with user isolation - FIXED CONSTRAINT"""
        if not DATABASE_AVAILABLE or not self.database_initialized:
            logger.warning("[RAG] Database not available for saving knowledge")
            return
            
        try:
            async with enterprise_db.get_connection() as conn:
                # Save each chunk with its embedding and user_id
                saved_count = 0
                for i, (chunk, embedding_vec, meta) in enumerate(zip(chunks, embeddings, metadata)):
                    try:
                        # Create hash for unique constraint
                        chunk_hash = hashlib.md5(f"{chunk}{user_id}".encode()).hexdigest()
                        
                        # Serialize embedding
                        embedding_bytes = embedding_vec.astype('float32').tobytes()
                        
                        # FIXED: Use hash-based ON CONFLICT with the actual unique constraint
                        await conn.execute('''
                            INSERT INTO rag_knowledge (user_id, chunk_text, chunk_hash, embedding, metadata)
                            VALUES ($1, $2, $3, $4, $5)
                            ON CONFLICT (user_id, chunk_hash) DO UPDATE SET
                                chunk_text = EXCLUDED.chunk_text,
                                embedding = EXCLUDED.embedding,
                                metadata = EXCLUDED.metadata,
                                updated_at = NOW()
                        ''', user_id, chunk, chunk_hash, embedding_bytes, json.dumps(meta.get('metadata', {})))
                        saved_count += 1
                    except Exception as chunk_error:
                        logger.warning(f"[RAG] Failed to save chunk {i}: {chunk_error}")
                        continue
                
                logger.info(f"[RAG] ✅ Saved {saved_count}/{len(chunks)} knowledge entries to database for user {user_id}")
                
        except Exception as e:
            logger.warning(f"[RAG] ⚠️ Failed to save knowledge to database: {e}")

    def search_similar(self, query: str, k: int = 5, user_id: str = "default") -> List[Dict]:
        """Search for similar chunks with user isolation"""
        if not self.initialized:
            logger.warning("[RAG] No engine available for search")
            return []
        
        # Check if user has an index
        if user_id not in self.user_indices or user_id not in self.user_metadata:
            logger.info(f"[RAG] No index available for user {user_id}")
            return []
        
        user_index = self.user_indices[user_id]
        user_metadata = self.user_metadata[user_id]
        
        if user_index.ntotal == 0 or len(user_metadata) == 0:
            logger.info(f"[RAG] Empty index for user {user_id}")
            return []

        try:
            # Create query embedding
            query_embedding = self.embedding_model.encode([query], convert_to_numpy=True)
            faiss.normalize_L2(query_embedding)

            # Ensure we don't search for more items than we have
            actual_k = min(k, user_index.ntotal)
            
            # Search
            scores, indices = user_index.search(query_embedding.astype('float32'), actual_k)

            results = []
            for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                if idx >= 0 and idx < len(user_metadata):  # Valid index check
                    result = {
                        'chunk': user_metadata[idx]['text'],
                        'metadata': user_metadata[idx]['metadata'],
                        'similarity_score': float(score),
                        'rank': i + 1,
                        'user_id': user_id
                    }
                    results.append(result)
                    logger.info(f"[RAG] Found similar chunk for user {user_id} (score: {score:.3f}): {user_metadata[idx]['text'][:50]}...")

            logger.info(f"[RAG] ✅ Search completed for user {user_id}, found {len(results)} similar chunks")
            return results
            
        except Exception as e:
            logger.error(f"[RAG] ❌ Search failed for user {user_id}: {e}")
            return []
    
    async def add_chunk(self, chunk_text: str, metadata: Dict, user_id: str = "default"):
        """Add a single chunk to existing index with user isolation - FIXED CONSTRAINT"""
        if not self.initialized:
            logger.warning("[RAG] Engine not initialized, cannot add chunk")
            return False
            
        try:
            # Create embedding for new chunk
            embedding = self.embedding_model.encode([chunk_text], convert_to_numpy=True)
            faiss.normalize_L2(embedding)
            
            # Initialize user index if it doesn't exist
            if user_id not in self.user_indices:
                self.user_indices[user_id] = faiss.IndexFlatIP(self.dimension)
                self.user_metadata[user_id] = []
            
            # Add to user's index
            self.user_indices[user_id].add(embedding.astype('float32'))
            
            # Add metadata for this user
            chunk_metadata = {
                'text': chunk_text,
                'metadata': metadata
            }
            self.user_metadata[user_id].append(chunk_metadata)
            
            logger.info(f"[RAG] ✅ Added new chunk to index for user {user_id}. Total chunks: {len(self.user_metadata[user_id])}")
            
            # Save to database if available
            if DATABASE_AVAILABLE and self.database_initialized:
                await self._save_single_chunk_to_database(chunk_text, embedding[0], metadata, user_id)
                
            return True
            
        except Exception as e:
            logger.error(f"[RAG] ❌ Failed to add chunk for user {user_id}: {e}")
            return False

    async def _save_single_chunk_to_database(self, chunk_text: str, embedding: np.ndarray, metadata: Dict, user_id: str = "default"):
        """Save a single chunk to database with user isolation - FIXED CONSTRAINT"""
        if not DATABASE_AVAILABLE or not self.database_initialized:
            return
            
        try:
            async with enterprise_db.get_connection() as conn:
                # Create hash for unique constraint
                chunk_hash = hashlib.md5(f"{chunk_text}{user_id}".encode()).hexdigest()
                
                embedding_bytes = embedding.astype('float32').tobytes()
                
                # FIXED: Use hash-based ON CONFLICT with the actual unique constraint
                await conn.execute('''
                    INSERT INTO rag_knowledge (user_id, chunk_text, chunk_hash, embedding, metadata)
                    VALUES ($1, $2, $3, $4, $5)
                    ON CONFLICT (user_id, chunk_hash) DO UPDATE SET
                        chunk_text = EXCLUDED.chunk_text,
                        embedding = EXCLUDED.embedding,
                        metadata = EXCLUDED.metadata,
                        updated_at = NOW()
                ''', user_id, chunk_text, chunk_hash, embedding_bytes, json.dumps(metadata))
                
                logger.info(f"[RAG] ✅ Saved single chunk to database for user {user_id}")
                
        except Exception as e:
            logger.warning(f"[RAG] ⚠️ Failed to save chunk to database for user {user_id}: {e}")
    
    def get_stats(self, user_id: str = None) -> Dict:
        """Get RAG engine statistics with optional user isolation"""
        if user_id:
            # Get stats for specific user
            user_chunks = len(self.user_metadata.get(user_id, []))
            user_index_size = self.user_indices[user_id].ntotal if user_id in self.user_indices else 0
            
            return {
                'rag_available': self.initialized,
                'initialized': self.initialized,
                'knowledge_chunks': user_chunks,
                'chunks_count': user_chunks,
                'index_size': user_index_size,
                'dimension': self.dimension,
                'model_name': 'all-MiniLM-L6-v2' if self.initialized else 'not_loaded',
                'index_available': user_id in self.user_indices,
                'database_available': DATABASE_AVAILABLE,
                'database_initialized': self.database_initialized,
                'faiss_available': FAISS_AVAILABLE,
                'sentence_transformers_available': SENTENCE_TRANSFORMERS_AVAILABLE,
                'user_id': user_id,
                'message': 'RAG engine operational' if self.initialized else 'RAG engine not initialized'
            }
        else:
            # Get global stats
            total_chunks = sum(len(metadata) for metadata in self.user_metadata.values())
            total_index_size = sum(index.ntotal for index in self.user_indices.values())
            
            return {
                'rag_available': self.initialized,
                'initialized': self.initialized,
                'knowledge_chunks': total_chunks,
                'chunks_count': total_chunks,
                'index_size': total_index_size,
                'dimension': self.dimension,
                'model_name': 'all-MiniLM-L6-v2' if self.initialized else 'not_loaded',
                'index_available': len(self.user_indices) > 0,
                'database_available': DATABASE_AVAILABLE,
                'database_initialized': self.database_initialized,
                'faiss_available': FAISS_AVAILABLE,
                'sentence_transformers_available': SENTENCE_TRANSFORMERS_AVAILABLE,
                'total_users': len(self.user_indices),
                'message': 'RAG engine operational' if self.initialized else 'RAG engine not initialized'
            }

    async def get_recent_knowledge(self, limit: int = 10, user_id: str = "default") -> List[Dict]:
        """Get recent knowledge entries from database with user isolation"""
        if not DATABASE_AVAILABLE or not self.database_initialized:
            # Return from memory if database not available
            user_metadata = self.user_metadata.get(user_id, [])
            recent = user_metadata[-limit:] if user_metadata else []
            return [
                {
                    'timestamp': meta.get('metadata', {}).get('timestamp', 'unknown'),
                    'type': meta.get('metadata', {}).get('type', 'unknown'),
                    'question': meta.get('metadata', {}).get('user_question', '')[:50] + '...',
                    'confidence': meta.get('metadata', {}).get('confidence', 0.0),
                    'user_id': user_id
                }
                for meta in recent
            ]
        
        try:
            async with enterprise_db.get_connection() as conn:
                rows = await conn.fetch('''
                    SELECT metadata, created_at
                    FROM rag_knowledge
                    WHERE user_id = $1
                    ORDER BY created_at DESC
                    LIMIT $2
                ''', user_id, limit)
                
                return [
                    {
                        'timestamp': row['created_at'].isoformat() if row['created_at'] else 'unknown',
                        'type': (row['metadata'] or {}).get('type', 'unknown'),
                         """Save a single chunk to database with user isolation - FIXED CONSTRAINT"""
        if not DATABASE_AVAILABLE or not self.database_initialized:
            return
            
        try:
            async with enterprise_db.get_connection() as conn:
                # Create hash for unique constraint
                chunk_hash = hashlib.md5(f"{chunk_text}{user_id}".encode()).hexdigest()
                
                embedding_bytes = embedding.astype('float32').tobytes()
                
                # FIXED: Use hash-based ON CONFLICT with the actual unique constraint
                await conn.execute('''
                    INSERT INTO rag_knowledge (user_id, chunk_text, chunk_hash, embedding, metadata)
                    VALUES ($1, $2, $3, $4, $5)
                    ON CONFLICT (user_id, chunk_hash) DO UPDATE SET
                        chunk_text = EXCLUDED.chunk_text,
                        embedding = EXCLUDED.embedding,
                        metadata = EXCLUDED.metadata,
                        updated_at = NOW()
                ''', user_id, chunk_text, chunk_hash, embedding_bytes, json.dumps(metadata))
                
                logger.info(f"[RAG] ✅ Saved single chunk to database for user {user_id}")
                
        except Exception as e:
            logger.warning(f"[RAG] ⚠️ Failed to save chunk to database for user {user_id}: {e}")
    
    def get_stats(self, user_id: str = None) -> Dict:
        """Get RAG engine statistics with optional user isolation"""
        if user_id:
            # Get stats for specific user
            user_chunks = len(self.user_metadata.get(user_id, []))
            user_index_size = self.user_indices[user_id].ntotal if user_id in self.user_indices else 0
            
            return {
                'rag_available': self.initialized,
                'initialized': self.initialized,
                'knowledge_chunks': user_chunks,
                'chunks_count': user_chunks,
                'index_size': user_index_size,
                'dimension': self.dimension,
                'model_name': 'all-MiniLM-L6-v2' if self.initialized else 'not_loaded',
                'index_available': user_id in self.user_indices,
                'database_available': DATABASE_AVAILABLE,
                'database_initialized': self.database_initialized,
                'faiss_available': FAISS_AVAILABLE,
                'sentence_transformers_available': SENTENCE_TRANSFORMERS_AVAILABLE,
                'user_id': user_id,
                'message': 'RAG engine operational' if self.initialized else 'RAG engine not initialized'
            }
        else:
                        'question': (row['metadata'] or {}).get('user_question', '')[:50] + '...',
                        'confidence': (row['metadata'] or {}).get('confidence', 0.0),
                        'user_id': user_id
                    }
                    for row in rows
                ]
                
        except Exception as e:
            logger.warning(f"[RAG] ⚠️ Failed to get recent knowledge for user {user_id}: {e}")
            return []

    def get_all_users(self) -> List[str]:
        """Get list of all users with RAG data"""
        return list(self.user_indices.keys())

    async def delete_user_knowledge(self, user_id: str) -> bool:
        """Delete all knowledge for a specific user"""
        try:
            # Remove from memory
            if user_id in self.user_indices:
                del self.user_indices[user_id]
            if user_id in self.user_metadata:
                del self.user_metadata[user_id]
            
            # Remove from database if available
            if DATABASE_AVAILABLE and self.database_initialized:
                async with enterprise_db.get_connection() as conn:
                    await conn.execute('''
                        DELETE FROM rag_knowledge WHERE user_id = $1
                    ''', user_id)
                    
                    await conn.execute('''
                        DELETE FROM rag_index_metadata WHERE user_id = $1
                    ''', user_id)
            
            logger.info(f"[RAG] ✅ Deleted all knowledge for user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"[RAG] ❌ Failed to delete knowledge for user {user_id}: {e}")
            return False

    # ========================================
    # FIXED: USER KNOWLEDGE MANAGEMENT METHODS
    # ========================================

    async def add_user_knowledge(self, user_id: str, question: str, answer: str) -> bool:
        """FIXED: Add user knowledge - the missing method that was causing AttributeError"""
        try:
            if not self.initialized:
                logger.warning(f"[RAG] Engine not initialized, cannot add user knowledge for {user_id}")
                return False

            # Create knowledge chunk from Q&A
            chunk_text = f"Question: {question}\nAnswer: {answer}"
            metadata = {
                'type': 'user_feedback',
                'user_question': question,
                'user_answer': answer,
                'timestamp': datetime.now().isoformat(),
                'confidence': 0.9,
                'user_id': user_id
            }

            # Add to user's knowledge
            result = await self.add_chunk(chunk_text, metadata, user_id)
            
            if result:
                logger.info(f"[RAG] ✅ Added user knowledge to knowledge base for user {user_id}")
                return True
            else:
                logger.error(f"[RAG] ❌ Failed to add user knowledge for user {user_id}")
                return False

        except Exception as e:
            logger.error(f"[RAG] ❌ Failed to add user knowledge for user {user_id}: {e}")
            return False
    async def process_log_entries_for_user(self, log_entries: List[Dict], user_id: str = "default") -> bool:
        """Process log entries and add them to user's RAG knowledge"""
        try:
            if not self.initialized:
                logger.warning(f"[RAG] Engine not initialized, skipping knowledge extraction for user {user_id}")
                return False

            # Extract meaningful chunks from log entries
            chunks = []
            metadata_list = []
            
            for entry in log_entries:
                # Create knowledge from error patterns
                if entry.get('severity') in ['ERROR', 'CRITICAL', 'FATAL']:
                    chunk_text = f"Error: {entry.get('message', '')}"
                    if entry.get('error_type'):
                        chunk_text += f" (Type: {entry['error_type']})"
                    
                    chunks.append(chunk_text)
                    metadata_list.append({
                        'text': chunk_text,
                        'metadata': {
                            'type': 'error_pattern',
                            'severity': entry.get('severity'),
                            'source': entry.get('source', ''),
                            'timestamp': entry.get('timestamp', ''),
                            'user_id': user_id
                        }
                    })
                
                # Create knowledge from warnings
                elif entry.get('severity') == 'WARNING':
                    chunk_text = f"Warning: {entry.get('message', '')}"
                    chunks.append(chunk_text)
                    metadata_list.append({
                        'text': chunk_text,
                        'metadata': {
                            'type': 'warning_pattern',
                            'severity': entry.get('severity'),
                            'source': entry.get('source', ''),
                            'timestamp': entry.get('timestamp', ''),
                            'user_id': user_id
                        }
                    })

            # Build or update user's index
            if chunks:
                await self.build_index(chunks, metadata_list, user_id)
                logger.info(f"[RAG] ✅ Processed {len(chunks)} log entries for user {user_id} RAG knowledge")
                return True
            else:
                logger.info(f"[RAG] No relevant entries found for user {user_id} RAG knowledge")
                return False

        except Exception as e:
            logger.error(f"[RAG] ❌ Failed to process log entries for user {user_id}: {e}")
            return False

    async def get_relevant_context_for_query(self, query: str, user_id: str = "default", max_context_length: int = 1000) -> str:
        """Get relevant context for a user query from their RAG knowledge"""
        try:
            if not self.initialized:
                return ""

            # Search for relevant chunks
            relevant_chunks = self.search_similar(query, k=3, user_id=user_id)
            
            if not relevant_chunks:
                return ""

            # Build context string
            context_parts = []
            current_length = 0
            
            for chunk in relevant_chunks:
                chunk_text = chunk['chunk']
                if current_length + len(chunk_text) > max_context_length:
                    break
                
                context_parts.append(f"[{chunk['similarity_score']:.2f}] {chunk_text}")
                current_length += len(chunk_text)

            context = "\n".join(context_parts)
            logger.info(f"[RAG] ✅ Retrieved {len(context_parts)} relevant chunks for user {user_id} query")
            
            return context

        except Exception as e:
            logger.error(f"[RAG] ❌ Failed to get context for user {user_id}: {e}")
            return ""

    async def add_user_feedback(self, question: str, answer: str, user_id: str = "default") -> bool:
        """Add user feedback as knowledge - alias for add_user_knowledge"""
        return await self.add_user_knowledge(user_id, question, answer)

# FIXED: Global instance with proper initialization
rag_engine = LocalRAGEngine()

# FIXED: Add initialization function to be called during app startup
async def initialize_rag_engine():
    """Initialize the RAG engine during application startup"""
    try:
        logger.info("[RAG] Initializing RAG engine during startup...")
        success = await rag_engine.initialize()
        if success:
            logger.info("[RAG] ✅ RAG engine initialized successfully")
        else:
            logger.warning("[RAG] ⚠️ RAG engine initialization failed")
        return success
    except Exception as e:
        logger.error(f"[RAG] ❌ Failed to initialize RAG engine during startup: {e}")
        return False
