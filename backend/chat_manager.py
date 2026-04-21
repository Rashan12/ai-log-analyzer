import json
import sqlite3
import os
from datetime import datetime, date
from typing import Dict, List, Any, Optional, AsyncGenerator
import ollama
import asyncio
import hashlib
from functools import lru_cache
import re
import time
import html
import logging

logger = logging.getLogger(__name__)

from log_processor import LogProcessor

# RAG Implementation - SAFE with fallback and better initialization
try:
    from rag_engine import LocalRAGEngine, rag_engine
    RAG_AVAILABLE = True
    logger.info("[SUCCESS] RAG engine imported successfully")
except ImportError as e:
    RAG_AVAILABLE = False
    logger.warning(f"[WARNING] RAG engine not available: {e}")

# Import enterprise database
try:
    from database.models import enterprise_db, enterprise_queries
    ENTERPRISE_MODE = True
    logger.info("[SUCCESS] Enterprise database imported in ChatManager")
except ImportError:
    ENTERPRISE_MODE = False
    logger.warning("[WARNING] Enterprise database not available in ChatManager, using fallback mode")

class ChatManager:
    def __init__(self):
        # Ensure data directory exists
        os.makedirs("data", exist_ok=True)
        
        self.log_processor = LogProcessor()
        self.model_name = "llama3.1:8b"
        # RAG Implementation - SAFE with fallback and better initialization
try:
    from rag_engine import LocalRAGEngine, rag_engine
    RAG_AVAILABLE = True
    logger.info("[SUCCESS] RAG engine imported successfully")
except ImportError as e:
    RAG_AVAILABLE = False
    logger.warning(f"[WARNING] RAG engine not available: {e}")

# Import enterprise database
try:
    from database.models import enterprise_db, enterprise_queries
    ENTERPRISE_MODE = True
    logger.info("[SUCCESS] Enterprise database imported in ChatManager")
except ImportError:
    ENTERPRISE_MODE = False
    logger.warning("[WARNING] Enterprise database not available in ChatManager, using fallback mode")

        self.db_path = "data/chat_history.db"
        self.response_cache = {}  # Response caching
        self.processed_messages = set()  # Track processed messages to prevent duplicates
        self._init_chat_db()
        
        # Initialize RAG engine with BETTER error handling and retry logic
        self.rag_engine = None
        self.rag_enabled = False
        # FIXED: Don't initialize RAG with async during __init__
        self._rag_initialization_attempted = False
        
        # Multi-tenant support
        self.current_user_id = None
        self.current_tenant_id = None
        self.auth_manager = None  # Will be set from main.py

    def create_dynamic_system_prompt(self, user_question, log_entries):
        """Create intelligent system prompt based on user's actual question"""
        
        # Analyze user intent
        question_lower = user_question.lower()
        
        if any(word in question_lower for word in ['error', 'exception', 'fail', 'bug', 'critical', 'fatal']):
            focus = "errors and critical issues"
            response_type = "Error Analysis Report"
        elif any(word in question_lower for word in ['performance', 'slow', 'speed', 'time', 'latency', 'response']):
            focus = "performance metrics and timing"
            response_type = "Performance Analysis Report"
        elif any(word in question_lower for word in ['summary', 'overview', 'what happened', 'timeline', 'events']):
            focus = "comprehensive system overview"
            response_type = "System Summary Report"
        else:
            focus = "the specific aspects mentioned in the user's question"
            response_type = "Analysis Report"
        
        return f"""You are a professional log analysis expert. Provide a well-structured {response_type}.

    ANALYSIS FOCUS: {focus}
    TOTAL LOG ENTRIES: {len(log_entries)}

    REQUIRED OUTPUT FORMAT:
    ## {response_type}

    ### Executive Summary
    - Brief overview of key findings (2-3 sentences)

    ### Key Findings
    - Most critical issues discovered
    - Patterns and trends identified
    - Impact assessment

    ### Detailed Analysis
    - Specific examples with timestamps
    - Root cause analysis where possible
    - Technical details and context

    ### Recommendations
    - Immediate actions required
    - Long-term improvements
    - Monitoring suggestions

    FORMATTING REQUIREMENTS:
    - Use clear headings and subheadings
    - Present information in logical order
    - Include specific timestamps and details
    - Provide actionable recommendations
    - Keep response professional and concise
    - NO excessive error prefixes or formatting clutter"""

    def create_enhanced_user_prompt(self, user_question, log_entries, date_filter):
        """Create detailed user prompt with log context and smart sampling"""
    
        # Intelligently sample entries based on question type
        question_lower = user_question.lower()
        sample_entries = []
    
        if any(word in question_lower for word in ['error', 'exception', 'fail', 'critical']):
            # Prioritize error entries
            error_entries = [entry for entry in log_entries if entry.get('severity', '').upper() in ['ERROR', 'CRITICAL', 'FATAL', 'EXCEPTION']]
            sample_entries = error_entries[:15] if error_entries else log_entries[:10]
        elif any(word in question_lower for word in ['performance', 'slow', 'time']):
        # Look for performance-related entries
            perf_entries = [entry for entry in log_entries if any(perf_word in entry.get('message', '').lower() 
                        for perf_word in ['slow', 'timeout', 'latency', 'performance', 'response time'])]
            sample_entries = perf_entries[:15] if perf_entries else log_entries[:10]
        else:
            # General sampling - take from different time periods
            total_entries = len(log_entries)
            if total_entries > 20:
                # Sample from beginning, middle, and end
                sample_entries = (log_entries[:7] + 
                               log_entries[total_entries//2:total_entries//2+6] + 
                               log_entries[-7:])
            else:
                sample_entries = log_entries[:15]
    
        # Create formatted log context
        log_context = ""
        for i, entry in enumerate(sample_entries, 1):
            timestamp = entry.get('timestamp', 'N/A')
            severity = entry.get('severity', 'INFO')
            message = entry.get('message', '')[:150]
            source = entry.get('source', 'Unknown')
        
            log_context += f"\n{i}. [{timestamp}] {severity}: {message}..."
            if source != 'Unknown':
                log_context += f" (Source: {source})"
    
        return f"""**USER QUESTION:** {user_question}

**LOG FILE INFORMATION:**
- Date: {date_filter}
- Total Entries: {len(log_entries)}
- Sample Entries Shown: {len(sample_entries)}

**RELEVANT LOG ENTRIES:**
{log_context}

**ANALYSIS REQUEST:**
Please analyze the complete log data (all {len(log_entries)} entries) and answer the user's specific question: "{user_question}"

Focus on providing insights that directly address what the user is asking about. Use the sample entries shown above as context, but base your analysis on the complete dataset available to you."""
    
    def detect_log_structure(self, log_entries):
        """Detect and adapt to various log structures and formats"""
    
        if not log_entries:
            return "unknown"
    
        # Analyze first few entries to determine structure
        sample_entries = log_entries[:10]
        
        structures_detected = {
            'apache': 0,
            'nginx': 0, 
            'application': 0,
            'system': 0,
            'json': 0,
            'custom': 0
        }
    
        for entry in sample_entries:
            message = entry.get('message', '').lower()
            
            # Apache log patterns
            if any(pattern in message for pattern in ['get ', 'post ', 'http/', 'mozilla', 'user-agent']):
                structures_detected['apache'] += 1
            
            # Nginx log patterns  
            elif any(pattern in message for pattern in ['nginx', 'upstream', 'proxy_pass', 'fastcgi']):
                structures_detected['nginx'] += 1
            
            # Application log patterns
            elif any(pattern in message for pattern in ['exception', 'stack trace', 'error:', 'debug:', 'info:']):
                structures_detected['application'] += 1
            
            # System log patterns
            elif any(pattern in message for pattern in ['kernel', 'systemd', 'cron', 'ssh', 'sudo']):
                structures_detected['system'] += 1
            
            # JSON log patterns
            elif message.strip().startswith('{') and message.strip().endswith('}'):
                structures_detected['json'] += 1
            
            else:
                structures_detected['custom'] += 1
    
        # Return most common structure
        detected_structure = max(structures_detected, key=structures_detected.get)
        
        return detected_structure

    def adapt_analysis_for_structure(self, user_question, log_structure, log_entries):
        """Adapt analysis approach based on detected log structure"""
    
        structure_specific_guidance = {
            'apache': "Focus on HTTP requests, response codes, client IPs, and request patterns. Look for 4xx/5xx errors, unusual request volumes, and potential security issues.",
            
            'nginx': "Analyze proxy performance, upstream connections, request routing, and server performance. Check for backend connection issues and load balancing problems.",
            
            'application': "Examine application exceptions, error traces, performance bottlenecks, and business logic issues. Track error patterns and code execution paths.",
            
            'system': "Review system events, service status, resource usage, and security events. Monitor for service failures, authentication issues, and system health.",
            
            'json': "Parse structured JSON data to extract meaningful metrics, error codes, transaction details, and performance indicators.",
            
            'custom': "Analyze the custom log format to identify patterns, anomalies, and relevant information based on the user's specific question."
        }
        
        guidance = structure_specific_guidance.get(log_structure, structure_specific_guidance['custom'])
        
        return f"\n**LOG STRUCTURE DETECTED:** {log_structure.upper()}\n**ANALYSIS APPROACH:** {guidance}\n"

    async def initialize(self):
        """FIXED: Initialize chat manager with RAG engine properly"""
        try:
            logger.info("[ChatManager] Starting async initialization...")

            # FIXED: Use the global rag_engine instance instead of creating new one
            if RAG_AVAILABLE:
                logger.info("[ChatManager] Setting up RAG engine...")
                self.rag_engine = rag_engine  # Use global instance
                
                # Check if already initialized
                if not self.rag_engine.initialized:
                    logger.info("[ChatManager] Initializing RAG engine...")
                    success = await self.rag_engine.initialize()
                    if success:
                        self.rag_enabled = True
                        logger.info("✅ RAG engine initialized in chat manager")
                    else:
                        logger.warning("⚠️ RAG engine initialization failed")
                        self.rag_enabled = False
                else:
                    self.rag_enabled = True
                    logger.info("✅ RAG engine already initialized, enabling in chat manager")

                # Test RAG functionality
                if self.rag_enabled:
                    stats = self.rag_engine.get_stats("test_user")
                    logger.info(f"✅ RAG engine stats: {stats}")
                    
                    # Verify RAG is working
                    if stats.get('rag_available', False):
                        logger.info("✅ RAG engine is fully operational")
                    else:
                        logger.warning("⚠️ RAG engine not fully operational")
                        self.rag_enabled = False
            else:
                logger.warning("[ChatManager] RAG not available, continuing without RAG")
                
            return True
        
        except Exception as e:
            logger.error(f"[ChatManager] ❌ Initialization failed: {e}")
            self.rag_engine = None
            self.rag_enabled = False
            return False
    
    def _init_chat_db(self):
        """Initialize chat database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    user_id TEXT,
                    message_type TEXT CHECK(message_type IN ('user', 'assistant')),
                    content TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    metadata TEXT,
                    FOREIGN KEY (session_id) REFERENCES chat_sessions(id)
                )
            ''')
            
            conn.commit()
            conn.close()
            logger.info("Chat database initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing chat database: {e}")
            raise
    
    def _store_conversation_knowledge(self, user_message: str, ai_response: str, 
                                    log_analysis: str = "", confidence: float = 0.8, 
                                    user_id: str = None):
        """Store conversation as RAG knowledge with user isolation (SAFE - won't break if RAG fails)"""
        try:
            if not self.rag_enabled or not self.rag_engine:
                logger.debug("[RAG] RAG not enabled, skipping knowledge storage")
                return
            
            # Create comprehensive knowledge chunk
            knowledge_text = f"User Question: {user_message}\n\nAI Response: {ai_response}"
            
            if log_analysis:
                knowledge_text += f"\n\nLog Analysis Context: {log_analysis[:500]}..."
            
            # Create metadata with user isolation
            metadata = {
                "type": "conversation",
                "timestamp": datetime.now().isoformat(),
                "confidence": confidence,
                "user_question": user_message[:100],
                "response_length": len(ai_response),
                "has_log_context": bool(log_analysis),
                "user_id": user_id or "default"  # User isolation
            }
            
            # Add to RAG if we have enough content
            if len(knowledge_text) > 50:
                logger.info(f"[RAG] Storing knowledge for user {user_id}: {user_message[:50]}...")
                
                # Use async method properly
                asyncio.create_task(self._store_knowledge_async(knowledge_text, metadata, user_id))
                
                logger.info(f"[RAG] ✅ Queued knowledge storage for user {user_id}")
            
        except Exception as e:
            logger.warning(f"[WARNING] Failed to store RAG knowledge: {e}")
            # Continue normally - this won't break the chat
    
    async def _store_knowledge_async(self, knowledge_text: str, metadata: dict, user_id: str):
        """FIXED: Async helper to store knowledge properly"""
        try:
            if not self.rag_engine or not self.rag_enabled:
                return
                
            # FIXED: Use the add_chunk method properly with user isolation
            await self.rag_engine.add_chunk(knowledge_text, metadata, user_id or "default")
            logger.info(f"[RAG] ✅ Stored knowledge successfully for user {user_id}")
            
        except Exception as e:
            logger.warning(f"[WARNING] Async knowledge storage failed: {e}")
    
    def _get_rag_context(self, user_message: str, user_id: str = None, max_chunks: int = 3) -> str:
        """FIXED: Get relevant context from RAG with user isolation (SAFE - returns empty string if fails)"""
        try:
            if not self.rag_enabled or not self.rag_engine:
                return ""
            
            if not hasattr(self.rag_engine, 'user_indices') or user_id not in self.rag_engine.user_indices:
                return ""
            
            user_index = self.rag_engine.user_indices.get(user_id or "default")
            if not user_index or user_index.ntotal == 0:
                return ""
            
            # Search for relevant chunks with user isolation
            similar_chunks = self.rag_engine.search_similar(user_message, max_chunks, user_id or "default")
            
            if not similar_chunks:
                return ""
            
            # Build context from relevant chunks with user isolation
            context_parts = []
            for chunk in similar_chunks:
                chunk_user_id = chunk.get('metadata', {}).get('user_id', 'default')
                
                # Only use chunks from the same user (multi-tenant isolation)
                if chunk_user_id == (user_id or 'default') and chunk['similarity_score'] > 0.7:
                    context_parts.append(f"Previous Context: {chunk['chunk'][:200]}...")
            
            if context_parts:
                context = "\n\n".join(context_parts)
                logger.info(f"[RAG] ✅ Found {len(context_parts)} relevant contexts for user {user_id}")
                return f"\n\nRelevant Previous Context:\n{context}\n"
            
            return ""
            
        except Exception as e:
            logger.warning(f"[WARNING] RAG context retrieval failed: {e}")
            return ""
    
    def _create_enhanced_log_analysis_prompt(self, user_message: str, errors: List[Dict], 
                                            full_content: str, chat_history: List[Dict], 
                                            target_date: str, rag_context: str) -> str:
        """Enhanced log analysis prompt with dynamic context-aware prompting"""
    
        # CREATE DYNAMIC SYSTEM PROMPT based on user intent
        system_prompt = self.create_dynamic_system_prompt(user_message, errors)
    
        # CREATE ENHANCED USER PROMPT with smart log sampling
        user_prompt = self.create_enhanced_user_prompt(user_message, errors, target_date)
    
        # Build conversation context
        conversation_context = ""
        if chat_history and len(chat_history) > 0:
            last_message = chat_history[-1]
            role = last_message.get('message_type', 'unknown')
            content = last_message.get('content', '')[:100]
            conversation_context = f"\n**CONVERSATION CONTEXT:**\nPrevious {role}: {content}...\n"
    
        # Combine all context
        complete_prompt = f"""{system_prompt}

    {conversation_context}

    {rag_context}

    {user_prompt}

    **IMPORTANT FORMATTING REQUIREMENTS:**
    - Use **bold** for important keywords (ERROR, WARNING, CRITICAL, etc.)
    - Use bullet points (•) for lists
    - Use clear section headings
    - Provide specific examples with timestamps
    - End with actionable recommendations
    - Keep response focused and relevant to the user's question"""
    
        return complete_prompt
    
    def _create_enhanced_universal_prompt(self, user_message: str, chat_history: List[Dict], rag_context: str) -> str:
        """Enhanced universal AI prompt with RAG context"""
        
        # Build conversation context
        conversation_context = ""
        if chat_history and len(chat_history) > 0:
            last_message = chat_history[-1]
            role = last_message.get('message_type', 'unknown')
            content = last_message.get('content', '')[:100]
            conversation_context = f"Previous {role}: {content}...\n\n"
        
        # Create enhanced universal AI prompt with RAG context
        prompt = f"""You are a helpful AI assistant. Provide a clear, readable response in PLAIN TEXT format only.

{conversation_context}{rag_context}USER QUESTION: "{user_message}"

Please provide a helpful response in PLAIN TEXT format with clear explanations and practical advice when appropriate.

CRITICAL REQUIREMENTS: 
- Use ONLY plain text - NO HTML tags, NO markdown, NO special formatting
- Do not use any emojis, symbols, or special characters
- Make your response clear and easy to read
- Provide practical, useful information
- Be concise but helpful
- Do not use asterisks, hash symbols, or any special formatting
- Write in simple sentences and paragraphs
- Never output HTML or any markup language"""
        
        return prompt
    
    def _clean_ai_response(self, response: str) -> str:
        """PERFECT CLEAN: Remove ALL HTML formatting and make text perfectly readable"""
        if not response:
            return response
        
        # Step 1: Remove ALL HTML tags completely
        clean_response = re.sub(r'<[^>]*>', '', response)
        
        # Step 2: Decode ALL HTML entities (&#x27; becomes ', &lt; becomes <, etc.)
        clean_response = html.unescape(clean_response)
        
        # Step 3: Remove ALL emojis and special formatting characters
        clean_response = re.sub(r'[⚠️✅💡🔹🔴📊📅🎯⭐🤖🔍📁📈📖🚀⏰❌💬🛑🔄]', '', clean_response)
        
        # Step 4: Remove ALL formatting symbols and markdown
        # Step 4: CONVERT formatting symbols instead of removing them
        clean_response = re.sub(r'\*\*(.*?)\*\*', r'\1', clean_response)  # Convert bold to plain
        clean_response = re.sub(r'\*(.*?)\*', r'\1', clean_response)      # Convert italic to plain
        clean_response = re.sub(r'#{1,6}\s*(.*)', r'\n\1\n', clean_response)  # Convert headers
        clean_response = re.sub(r'`(.*?)`', r'\1', clean_response)        # Convert code to plain
        clean_response = re.sub(r'\[.*?\]\(.*?\)', '', clean_response)    # Remove links but keep text
        clean_response = re.sub(r'^\s*[-*+]\s+', '• ', clean_response, flags=re.MULTILINE)  # Convert to bullets
        
        # Step 5: Remove any remaining HTML-like patterns
        clean_response = re.sub(r'&[a-zA-Z0-9#]+;', '', clean_response)  # Remove HTML entities
        clean_response = re.sub(r'\\[a-zA-Z]', '', clean_response)       # Remove escape sequences
        
        # Step 6: Clean up excessive whitespace
        clean_response = re.sub(r'\n\s*\n\s*\n+', '\n\n', clean_response)  # Max 2 line breaks
        clean_response = re.sub(r'[ \t]+', ' ', clean_response)  # Multiple spaces to single
        clean_response = clean_response.strip()
        
        # Step 7: Structure for better readability with proper sections
        lines = clean_response.split('\n')
        formatted_lines = []

        for line in lines:
            line = line.strip()
            if not line:
                formatted_lines.append('')  # Keep empty lines for spacing
                continue
            
            # Better formatting with structure
            if re.match(r'^\d+\.', line):
                # Numbered lists with proper indentation
                formatted_lines.append(f"{line}")
            elif line.startswith('-') or line.startswith('•'):
                # Bullet points with consistent format
                formatted_lines.append(f"• {line[1:].strip()}")
            elif any(keyword in line.lower() for keyword in ['summary', 'analysis', 'findings', 'recommendations']):
                # Section headers
                formatted_lines.append(f"\n{line.upper()}:")
                formatted_lines.append('')
            elif line.endswith(':') and len(line) < 50:
                # Subsection headers
                formatted_lines.append(f"\n{line}")
            elif any(keyword in line.lower() for keyword in ['error', 'critical', 'warning', 'issue', 'problem']):
                # Don't add ERROR prefix if line already contains error keywords
                if not any(prefix in line.upper() for prefix in ['ERROR:', 'CRITICAL:', 'WARNING:']):
                    formatted_lines.append(line)
                else:
                    formatted_lines.append(line)
            elif any(keyword in line.lower() for keyword in ['recommend', 'suggestion', 'should', 'action', 'fix']):
                # Clean recommendations without prefix clutter
                formatted_lines.append(line)
            elif 'success' in line.lower() and 'response' in line.lower():
                # Clean success messages
                formatted_lines.append(line)
            else:
                # Regular text - completely clean
                formatted_lines.append(line)
        
        # Join with proper spacing
        result = '\n'.join(formatted_lines)
        
        # Step 8: Final cleanup - remove ANY remaining special characters except basic punctuation
        result = re.sub(r'[^\w\s\n.,!?;:()\-"\'\/]', '', result)
        
        # Step 9: Remove any double HTML decoding issues
        result = result.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
        
        # Apply enhanced formatting
        try:
            result = self.format_response_with_highlights(result)
        except:
            pass  # If highlighting fails, continue with clean text


        # Step 10: Additional cleaning for perfect output
        result = re.sub(r'(ERROR|WARNING|CRITICAL|INFO|DEBUG)[:]\s*', r'\1: ', result)  # Clean log level formatting
        result = re.sub(r'\s+([.,!?;:])', r'\1', result)  # Fix spacing before punctuation
        result = re.sub(r'([.,!?;:])\s*([a-zA-Z])', r'\1 \2', result)  # Fix spacing after punctuation
        result = re.sub(r'(\d+)\s*-\s*(\d+)', r'\1-\2', result)  # Fix number ranges
    
        return result.strip()
        
    def format_response_with_highlights(self, response_text):
        """Add bullet points and highlighting to model responses"""
    
        if not response_text:
            return response_text
    
        # Keywords to highlight
        keywords_to_highlight = [
            'ERROR', 'WARNING', 'CRITICAL', 'SUCCESS', 'FAILED', 'TIMEOUT', 
            'DATABASE', 'USER', 'LOGIN', 'API', 'NETWORK', 'CONNECTION',
            'PERFORMANCE', 'SLOW', 'FAST', 'HIGH', 'LOW', 'SECURITY'
        ]
    
        formatted_response = response_text
    
        # Highlight important keywords
        for keyword in keywords_to_highlight:
            # Case-insensitive highlighting with better patterns
            pattern = re.compile(rf'\b{re.escape(keyword)}\b', re.IGNORECASE)
            # Use actual matched text to preserve case
            def replace_func(match):
                return f"**{match.group().upper()}**"
            formatted_response = pattern.sub(replace_func, formatted_response)

        # Ensure proper bullet points for lists
        lines = formatted_response.split('\n')
        formatted_lines = []
    
        for line in lines:
            line = line.strip()
            if not line:
                formatted_lines.append('')
                continue
        
            # Convert numbered lists to bullet points
            if re.match(r'^\d+[\.\)]\s+', line):
                content = re.sub(r'^\d+[\.\)]\s+', '', line)
                formatted_lines.append(f"• {content}")
            # Convert dash lists to bullet points
            elif line.startswith('- ') or line.startswith('* '):
                content = line[2:].strip()
                formatted_lines.append(f"• {content}")
            # Convert recommendations to bullet points
            elif any(word in line.lower() for word in ['recommend', 'suggest', 'should', 'consider', 'try']):
                if not line.startswith('•') and not line.startswith('**'):
                    formatted_lines.append(f"• {line}")
                else:
                    formatted_lines.append(line)
            # Convert findings to bullet points
            elif any(word in line.lower() for word in ['found', 'detected', 'identified', 'discovered']):
                if not line.startswith('•') and not line.startswith('**'):
                    formatted_lines.append(f"• {line}")
                else:
                    formatted_lines.append(line)
            # Add bullet points to lines that look like list items
            elif (any(line.lower().startswith(word) for word in ['found', 'detected', 'identified', 'recommendation', 'suggestion']) 
                and not line.startswith('•') and not line.startswith('**')):
                formatted_lines.append(f"• {line}")
            else:
                formatted_lines.append(line)
    
        # Join with proper spacing
        result = '\n'.join(formatted_lines)
    
        # Add structure for better readability
        result = self._add_structure_to_response(result)
    
        return result.strip()

    def _add_structure_to_response(self, response):
        """Add clear structure to the response"""
    
        lines = response.split('\n')
        structured_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                structured_lines.append('')
                continue
        
            # Detect section headers and make them bold
            if (any(keyword in line.lower() for keyword in ['summary', 'analysis', 'findings', 'recommendations', 'issues', 'patterns'])
                and len(line) < 100 and not line.startswith('•') and not line.startswith('**')):
                structured_lines.append(f"\n**{line.upper()}:**")
            
            # Detect timestamps and highlight them
            elif re.search(r'\d{4}-\d{2}-\d{2}|\d{2}:\d{2}:\d{2}', line):
                # Highlight timestamps
                line = re.sub(r'(\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2})', r'**\1**', line)
                structured_lines.append(line)
            
            else:
                structured_lines.append(line)
    
        return '\n'.join(structured_lines)

    # ✅ CRITICAL FIX: Add the missing multi-tenant streaming method
    async def stream_ai_response_multi_tenant(self, message: str, session_id: str, target_date: str, 
                                            stream_id: str, active_streams: Dict, user_id: str = None, tenant_id: str = None) -> AsyncGenerator[Dict, None]:
        """Multi-tenant streaming AI response with user isolation"""
        try:
            # Set current context
            self.current_user_id = user_id
            self.current_tenant_id = tenant_id
            
            # Call the existing stream method with user context
            async for chunk in self.stream_ai_response(message, session_id, target_date, stream_id, active_streams, user_id):
                yield chunk
                
        except Exception as e:
            logger.error(f"Multi-tenant streaming error: {e}")
            yield {'type': 'error', 'message': f'Multi-tenant streaming error: {str(e)}'}

    async def stream_ai_response(self, message: str, session_id: str, target_date: str, 
                                stream_id: str, active_streams: Dict, user_id: str = None) -> AsyncGenerator[Dict, None]:
        """FIXED Stream AI response - ULTRA CLEAN TEXT OUTPUT with RAG enhancement and user isolation"""
        try:
            logger.info(f"ChatManager: Starting UNIVERSAL AI stream for message '{message}' on date {target_date} for user {user_id}")
            
            # ENHANCED DUPLICATION PREVENTION: Check multiple factors
            message_content_hash = hashlib.md5(message.encode()).hexdigest()
            message_key = f"{session_id}_{message_content_hash}_{target_date}_{user_id}"
            time_key = f"{session_id}_{user_id}_{int(time.time() // 60)}"  # Per-minute deduplication

            if message_key in self.processed_messages:
                logger.info(f"ChatManager: Exact message already processed, skipping: {message_key}")
                return

            # Also check for rapid successive identical requests
            if hasattr(self, 'recent_requests'):
                if time_key in self.recent_requests and (time.time() - self.recent_requests[time_key]) < 10:
                    logger.info(f"ChatManager: Too rapid successive request, skipping")
                    return
            else:
                self.recent_requests = {}

            # Mark as processed
            self.processed_messages.add(message_key)
            self.recent_requests[time_key] = time.time()

            # Clean old processed messages every 100 requests
            if len(self.processed_messages) > 100:
                # Keep only recent messages (last 50)
                recent_messages = list(self.processed_messages)[-50:]
                self.processed_messages = set(recent_messages)
            
            # Save user message - ENTERPRISE or SQLite with user_id
            await self._save_message_enterprise(session_id, 'user', message, user_id=user_id)
            
            # Get RAG context with user isolation (SAFE - won't break if RAG fails)
            rag_context = ""
            try:
                rag_context = self._get_rag_context(message, user_id)
                if rag_context:
                    logger.info(f"[RAG] Found relevant context for user {user_id}: {message[:50]}...")
            except Exception as e:
                logger.warning(f"[WARNING] RAG context failed: {e}")
                # Continue without RAG context
            
            # CRITICAL FIX: Clear old cache and check for fresh data
            cache_key = f"{message.lower()}_{target_date}_{user_id or 'default'}"

            # Clear cache if data is older than 5 minutes
            current_time = time.time()
            if hasattr(self, '_last_cache_clear'):
                if current_time - self._last_cache_clear > 300:  # 5 minutes
                    self.response_cache.clear()
                    self._last_cache_clear = current_time
            else:
                self.response_cache.clear()
                self._last_cache_clear = current_time

            # Only use cache for repeated identical queries
            if cache_key in self.response_cache:
                logger.info("ChatManager: Using cached response")
                yield {'type': 'progress', 'message': 'Loading cached response...'}
                await asyncio.sleep(0.05)
                
                cached_response = self.response_cache[cache_key]
                # PERFECT CLEAN: Clean cached response before streaming
                clean_response = self._clean_ai_response(cached_response['response'])
                
                # Stream cached response FASTER - 3 words at a time
                words = clean_response.split()
                current_text = ""
                
                logger.info(f"ChatManager: Streaming {len(words)} cached words in optimized chunks")
                
                for i in range(0, len(words), 5):  # 5 words per chunk for cached responses
                    if not active_streams.get(stream_id, True):
                        return
                    
                    chunk_words = words[i:i+5]
                    chunk_text = " ".join(chunk_words) + " "
                    current_text += chunk_text
                    
                    yield {'type': 'content', 'text': chunk_text, 'full_text': current_text.strip()}
                    await asyncio.sleep(0.005)  # Ultra-fast cached streaming
                
                yield {'type': 'metadata', 'confidence_score': cached_response.get('confidence_score', 0.8)}
                yield {'type': 'complete', 'session_id': session_id}
                return
            
            # Progress update: Loading data
            yield {'type': 'progress', 'message': 'Loading data...'}
            await asyncio.sleep(0.05)
            
            if not active_streams.get(stream_id, True):
                return
            
            # ✅ CRITICAL FIX: Get actual available dates using the log processor with user isolation
            available_dates = self._get_available_dates_safe(user_id)
            actual_target_date = target_date
            
            # FIXED: Always use the ACTUAL FILE DATE with most data
            if available_dates:
                best_date = None
                max_errors = 0
                
                for date_to_check in available_dates:
                    try:
                        # ✅ FIXED: Use log processor method with user isolation
                        test_data = self.log_processor.load_log_data(user_id, date_to_check)
                        if test_data and test_data.get('entries'):
                            error_count = len(test_data.get('entries', []))
                            if error_count > max_errors:
                                max_errors = error_count
                                best_date = date_to_check
                    except:
                        continue
                
                if best_date and best_date != target_date:
                    actual_target_date = best_date
                    logger.info(f"Using ACTUAL file date {actual_target_date} with {max_errors} entries instead of requested {target_date}")
                    yield {'type': 'progress', 'message': f'Found data for {actual_target_date} ({max_errors} entries)'}
                    await asyncio.sleep(0.05)
            
            # ✅ CRITICAL FIX: Load log data using ACTUAL file date with user isolation
            log_data = await self._get_log_data_safe(actual_target_date, user_id)
            
            # UNIVERSAL AI: Handle any type of query
            is_log_specific = any(keyword in message.lower() for keyword in 
                                ['error', 'log', 'issue', 'problem', 'failure', 'exception', 'debug', 'analyze', 'show'])
            
            if not log_data or not log_data.get('entries') or not is_log_specific:
                # For non-log queries or when no log data available
                if is_log_specific and not log_data:
                    # Try other available dates
                    if available_dates and len(available_dates) > 1:
                        for date_to_try in available_dates[1:3]:
                            logger.info(f"Trying alternate date: {date_to_try}")
                            yield {'type': 'progress', 'message': f'Checking {date_to_try}...'}
                            log_data = await self._get_log_data_safe(date_to_try, user_id)
                            if log_data and log_data.get('entries'):
                                actual_target_date = date_to_try
                                break
                            await asyncio.sleep(0.05)
                
                # If still no log data but it's a log-specific query
                if is_log_specific and (not log_data or not log_data.get('entries')):
                    error_msg = f"I don't have any log data to analyze for your query. Available dates: {', '.join(available_dates[:3]) if available_dates else 'None'}. Please upload a log file first."
                    logger.info(f"ChatManager: No log data found for log-specific query")
                    
                    # Stream error message FAST
                    words = error_msg.split()
                    current_text = ""
                    for i in range(0, len(words), 4):  # 4 words at a time for speed
                        if not active_streams.get(stream_id, True):
                            return
                        chunk_words = words[i:i+4]
                        chunk_text = " ".join(chunk_words) + " "
                        current_text += chunk_text
                        yield {'type': 'content', 'text': chunk_text, 'full_text': current_text.strip()}
                        await asyncio.sleep(0.01)
                    yield {'type': 'complete', 'session_id': session_id}
                    return
                
                # UNIVERSAL AI: Handle general queries without log data
                if not is_log_specific:
                    logger.info(f"ChatManager: Processing general AI query (not log-specific)")
                    yield {'type': 'progress', 'message': 'AI is thinking...'}
                    await asyncio.sleep(0.1)
                    
                    # Get chat history for context with user isolation
                    chat_history = await self._get_chat_history_enterprise(session_id, limit=3, user_id=user_id)
                    
                    # Create enhanced universal AI prompt with RAG context
                    prompt = self._create_enhanced_universal_prompt(message, chat_history, rag_context)
                    
                    if not active_streams.get(stream_id, True):
                        return
                    
                    # Get AI response and stream it
                    full_response = ""
                    
                    logger.info("ChatManager: Starting UNIVERSAL AI streaming")
                    async for chunk in self._stream_ollama_response_clean(prompt, stream_id, active_streams):
                        if not active_streams.get(stream_id, True):
                            return
                        
                        if chunk['type'] == 'content':
                            full_response += chunk['text']
                            yield chunk
                        elif chunk['type'] == 'progress':
                            yield chunk
                        elif chunk['type'] == 'error':
                            yield chunk
                            return
                    
                    # PERFECT CLEAN: Final cleaning of response
                    full_response = self._clean_ai_response(full_response)
                    
                    # Calculate confidence and metadata
                    confidence_score = self._calculate_confidence_fast(full_response, message)
                    structured_data = self._extract_structured_data_fast(full_response)
                    
                    # Store conversation knowledge with user isolation (SAFE - won't break if RAG fails)
                    try:
                        if self.rag_engine and self.rag_enabled:
                            self._store_conversation_knowledge(message, full_response, "", confidence_score, user_id)
                    except Exception as e:
                        logger.warning(f"[WARNING] Failed to store knowledge: {e}")
                        # Continue normally - this won't break the chat
                    
                    # Cache the response with user isolation
                    response_data = {
                        'response': full_response,
                        'confidence_score': confidence_score,
                        'structured_data': structured_data
                    }
                    self.response_cache[cache_key] = response_data
                    
                    # Save assistant response with user_id
                    await self._save_message_enterprise(
                        session_id, 
                        'assistant', 
                        full_response,
                        metadata=json.dumps({
                            'confidence_score': confidence_score,
                            'query_type': 'general',
                            'cached': False,
                            'streamed': True,
                            'rag_used': bool(rag_context)
                        }),
                        user_id=user_id
                    )
                    
                    # Send final metadata
                    yield {
                        'type': 'metadata', 
                        'confidence_score': confidence_score,
                        'structured_data': structured_data,
                        'session_id': session_id
                    }
                    
                    # Send completion signal
                    yield {'type': 'complete', 'session_id': session_id}
                    return
            
            # LOG-SPECIFIC PROCESSING with ACTUAL DATA
            entries = log_data.get('entries', [])
            full_content = log_data.get('full_content', '')
            
            logger.info(f"ChatManager: Found {len(entries)} entries to analyze for ACTUAL date {actual_target_date}")
            yield {'type': 'progress', 'message': f'Analyzing {len(entries)} log entries from {actual_target_date}...'}
            await asyncio.sleep(0.05)
            
            if not active_streams.get(stream_id, True):
                return
            
            # Get chat history for context with user isolation
            chat_history = await self._get_chat_history_enterprise(session_id, limit=2, user_id=user_id)
            
            # Create enhanced prompt with RAG context
            prompt = self._create_enhanced_log_analysis_prompt(message, entries, full_content, chat_history, actual_target_date, rag_context)
            
            # Progress update: AI analyzing
            yield {'type': 'progress', 'message': 'AI is analyzing your logs...'}
            await asyncio.sleep(0.1)
            
            if not active_streams.get(stream_id, True):
                return
            
            # Update cache key to use ACTUAL target date and user_id
            cache_key = f"{message.lower()}_{actual_target_date}_{user_id or 'default'}"
            
            # Get AI response and stream it
            full_response = ""
            
            logger.info("ChatManager: Starting LOG ANALYSIS streaming")
            async for chunk in self._stream_ollama_response_clean(prompt, stream_id, active_streams):
                if not active_streams.get(stream_id, True):
                    return
                
                if chunk['type'] == 'content':
                    full_response += chunk['text']
                    yield chunk
                elif chunk['type'] == 'progress':
                    yield chunk
                elif chunk['type'] == 'error':
                    yield chunk
                    return
            
            # PERFECT CLEAN: Final cleaning of response
            full_response = self._clean_ai_response(full_response)
            
            # Calculate confidence and metadata
            confidence_score = self._calculate_confidence_fast(full_response, message)
            structured_data = self._extract_structured_data_fast(full_response)
            
            # Store conversation knowledge with user isolation (SAFE - won't break if RAG fails)
            try:
                if self.rag_engine and self.rag_enabled:
                    log_analysis_text = full_content if full_content else ""
                    self._store_conversation_knowledge(message, full_response, log_analysis_text, confidence_score, user_id)
            except Exception as e:
                logger.warning(f"[WARNING] Failed to store knowledge: {e}")
                # Continue normally - this won't break the chat
            
            # Cache the response with user isolation
            response_data = {
                'response': full_response,
                'confidence_score': confidence_score,
                'structured_data': structured_data
            }
            self.response_cache[cache_key] = response_data
            
            # Save assistant response with user_id
            await self._save_message_enterprise(
                session_id, 
                'assistant', 
                full_response,
                metadata=json.dumps({
                    'confidence_score': confidence_score,
                    'errors_used': len(entries),
                    'content_length': len(full_content),
                    'cached': False,
                    'streamed': True,
                    'source': log_data.get('source', 'unknown'),
                    'actual_date_used': actual_target_date,
                    'original_date_requested': target_date,
                    'query_type': 'log_analysis',
                    'rag_used': bool(rag_context)
                }),
                user_id=user_id
            )
            
            # Send final metadata
            yield {
                'type': 'metadata', 
                'confidence_score': confidence_score,
                'structured_data': structured_data,
                'session_id': session_id,
                'actual_date_used': actual_target_date
            }
            
            # Send completion signal
            yield {'type': 'complete', 'session_id': session_id}
            
        except Exception as e:
            logger.error(f"ChatManager: Stream error: {str(e)}")
            yield {'type': 'error', 'message': f'Stream error: {str(e)}'}
        finally:
            # Clean up processed message after completion
            message_key = f"{session_id}_{message}_{target_date}_{user_id}"
            self.processed_messages.discard(message_key)

    def _check_ollama_connection(self) -> bool:
        """Check if Ollama is running and accessible"""
        try:
            models = ollama.list()
            logger.info(f"Ollama connection successful. Available models: {[m['name'] for m in models.get('models', [])]}")
            return True
        except Exception as e:
            logger.error(f"Ollama connection failed: {e}")
            return False

    async def _stream_ollama_response_clean(self, prompt: str, stream_id: str, active_streams: Dict) -> AsyncGenerator[Dict, None]:
        """FIXED: Robust Ollama streaming with connection check and fallback"""
        
        # CRITICAL FIX: Check Ollama connection first
        if not self._check_ollama_connection():
            logger.error("Ollama is not running or not accessible")
            fallback_response = "I'm currently unable to process your request because the AI service is not available. Please ensure Ollama is running by executing 'ollama serve' in your terminal, then try again."
            
            words = fallback_response.split()
            current_text = ""
            
            for i in range(0, len(words), 4):
                if not active_streams.get(stream_id, True):
                    return
                
                chunk_words = words[i:i+4]
                chunk_text = " ".join(chunk_words) + " "
                current_text += chunk_text
                
                yield {
                    'type': 'content', 
                    'text': chunk_text,
                    'full_text': current_text.strip()
                }
                
                await asyncio.sleep(0.02)
            return
        
        max_retries = 2  # Reduced retries for faster fallback
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                logger.info(f"ChatManager: Calling Ollama generate (attempt {retry_count + 1})...")
                
                # CRITICAL FIX: Drastically simplify and shorten the prompt
                simplified_prompt = self._simplify_prompt(prompt)
                
                logger.info(f"Simplified prompt length: {len(simplified_prompt)}")
                
                # FIXED: More conservative settings with shorter timeout
                response = ollama.generate(
                    model=self.model_name,
                    prompt=simplified_prompt,
                    options={
                        "temperature": 0.2,      # Slightly higher for faster generation
                        "top_p": 0.6,           # More balanced
                        "num_predict": 200,     # Much shorter for speed
                        "repeat_penalty": 1.0,
                        "num_thread": 2,        # Fewer threads to avoid overload
                        "num_ctx": 512,         # Smaller context for speed
                        "timeout": 15,          # Shorter timeout for faster fallback
                        "stop": ["END_ANALYSIS", "###", "---"],
                        "num_gpu": 0,           # Disable GPU to avoid issues
                        "low_vram": True        # Optimize for lower VRAM
                    }
                )
                
                ai_response = response.get('response', '').strip()
                logger.info(f"ChatManager: Got Ollama response, length: {len(ai_response)}")
                
                # Check if we got a valid response
                if not ai_response or len(ai_response) < 10:
                    if retry_count < max_retries - 1:
                        retry_count += 1
                        logger.info(f"Empty/short response, retrying ({retry_count}/{max_retries})...")
                        await asyncio.sleep(1)
                        continue
                    else:
                        # FALLBACK: Use a simple predetermined response
                        logger.warning("All retries failed, using fallback response")
                        ai_response = self._get_fallback_response(prompt)
                
                # PERFECT CLEAN: Clean the response
                clean_response = self._clean_ai_response(ai_response)
                
                # Stream in simple chunks
                words = clean_response.split()
                current_text = ""
                
                logger.info(f"ChatManager: Streaming {len(words)} words in chunks")
                
                # ULTRA-FAST streaming for 15-second responses
                for i in range(0, len(words), 4):  # 4 words per chunk for speed
                    if not active_streams.get(stream_id, True):
                        logger.info("ChatManager: Stream cancelled")
                        return
                    
                    chunk_words = words[i:i+4]
                    chunk_text = " ".join(chunk_words) + " "
                    current_text += chunk_text
                    
                    yield {
                        'type': 'content', 
                        'text': chunk_text,
                        'full_text': current_text.strip()
                    }
                    
                    await asyncio.sleep(0.01)  # Ultra-fast streaming
                                
                logger.info("ChatManager: Streaming completed successfully")
                return  # Success
                            
            except Exception as e:
                logger.error(f"ChatManager: Ollama error (attempt {retry_count + 1}): {str(e)}")
                
                if retry_count < max_retries - 1:
                    retry_count += 1
                    logger.info(f"Retrying in 2 seconds ({retry_count}/{max_retries})...")
                    await asyncio.sleep(2)
                    continue
                else:
                    # FINAL FALLBACK: Return a helpful error response
                    logger.error("All retries exhausted, using final fallback")
                    fallback_response = "I'm having trouble processing your request right now. This could be due to high system load or a temporary issue with the AI service. Please try rephrasing your question or try again in a few moments."
                    
                    words = fallback_response.split()
                    current_text = ""
                    
                    for i in range(0, len(words), 4):
                        if not active_streams.get(stream_id, True):
                            return
                        
                        chunk_words = words[i:i+4]
                        chunk_text = " ".join(chunk_words) + " "
                        current_text += chunk_text
                        
                        yield {
                            'type': 'content', 
                            'text': chunk_text,
                            'full_text': current_text.strip()
                        }
                        
                        await asyncio.sleep(0.02)
                    
                    return
                
    def _simplify_prompt(self, prompt: str) -> str:
        """FIXED: Include actual log data while keeping prompts manageable"""
        
        # Extract the core question
        user_question = ""
        if "USER QUESTION:" in prompt:
            try:
                user_question = prompt.split("USER QUESTION:")[1].split("\n")[0].strip()
                user_question = user_question.replace('"', '').strip()
            except:
                user_question = "analyze the logs"
        
        # FIXED: Extract log data using the ACTUAL patterns from your prompt builder
        log_data = ""
        
        # Try multiple patterns that your code actually uses
        patterns_to_try = [
            "**RELEVANT LOG ENTRIES:**",
            "RELEVANT LOG ENTRIES:",
            "LOG ENTRIES:",
            "**LOG FILE INFORMATION:**",
            "LOG DATA:",
            "Log Data Sample:",
            "Error Entries:"
        ]
        
        for pattern in patterns_to_try:
            if pattern in prompt:
                try:
                    log_section = prompt.split(pattern)[1]
                    # Take first 1500 characters of log data to include more entries
                    log_data = log_section[:1500].strip()
                    break
                except:
                    continue
        
        # If no structured log data found, try to extract any log-like content
        if not log_data:
            # Look for timestamp patterns to identify log entries
            lines = prompt.split('\n')
            log_lines = []
            for line in lines:
                # Look for log entry patterns: timestamps, severity levels, etc.
                if any(pattern in line for pattern in ['[2025-', '[2024-', 'ERROR:', 'WARNING:', 'INFO:', 'CRITICAL:', 'DEBUG:']):
                    log_lines.append(line.strip())
                    if len(log_lines) >= 10:  # Limit to first 10 log lines
                        break
            
            if log_lines:
                log_data = '\n'.join(log_lines)
        
        # Build the simplified prompt with actual data
        simple_prompt = f"""Question: {user_question}

    """
        
        # Add log data if we have it
        if log_data:
            simple_prompt += f"Log Data:\n{log_data}\n\n"
        
        # Add analysis instructions
        simple_prompt += """Analyze the provided log data and answer the question directly.

        ANALYSIS REQUIREMENTS:
        1. Base findings ONLY on actual log entries shown
        2. Quote specific timestamps and error messages
        3. Identify patterns in the actual data
        4. Provide evidence-based conclusions
        5. Avoid speculation without supporting evidence

        RESPONSE STRUCTURE:
        ## Analysis Summary
        [Brief overview of findings]

        ## Key Issues Found
        [List actual issues with evidence]

        ## Specific Evidence
        [Quote relevant log entries with timestamps]

        ## Recommendations
        [Actionable fixes based on evidence]

        Keep response factual and evidence-based. Limit to 400 words."""
        
        return simple_prompt

    def _get_fallback_response(self, original_prompt: str) -> str:
        """Generate a helpful fallback response when Ollama fails"""
        
        # Extract user question for context
        user_question = "your query"
        if "USER QUESTION:" in original_prompt:
            try:
                user_question = original_prompt.split("USER QUESTION:")[1].split("\n")[0].strip()
                user_question = user_question.replace('"', '').strip()
            except:
                pass
        
        # Check what type of query this might be
        if any(keyword in original_prompt.lower() for keyword in ['error', 'exception', 'critical', 'failure']):
            return f"""I understand you're asking about errors or issues in your logs. While I'm having trouble with the detailed analysis right now, here are some general recommendations:

    - Check for ERROR or CRITICAL level messages in your logs
    - Look for any exception stack traces or error codes
    - Review timestamps to identify when issues occurred
    - Check for patterns in recurring errors
    - Verify system resources and connectivity

    For your specific question about "{user_question}", I recommend uploading a fresh log file or trying again in a moment when the system is more responsive."""

        elif any(keyword in original_prompt.lower() for keyword in ['performance', 'slow', 'speed']):
            return f"""For performance analysis questions like "{user_question}", I typically look for:

    - Response time metrics and latency issues
    - Database query performance and slow queries
    - Memory usage and resource consumption patterns
    - Network connectivity and timeout issues
    - System load and processing bottlenecks

    Please try your question again, or upload a fresh log file for better analysis."""

        else:
            return f"""I'm currently having difficulty processing your request about "{user_question}". This could be due to system load or a temporary service issue.

    Please try:
    - Rephrasing your question more simply
    - Uploading a fresh log file if this is log-related
    - Waiting a moment and trying again
    - Checking that your log files are properly formatted

    I'll do my best to help once the system is more responsive."""
    
    
    # ✅ CRITICAL FIX: Get available dates using log processor with user isolation
    def _get_available_dates_safe(self, user_id: str = None) -> List[str]:
        """Get available dates with user isolation - JSON ONLY for reliability"""
        try:
            # CRITICAL FIX: Clear cache to ensure fresh data
            self.response_cache.clear()
        
            # Use the log processor method for consistency
            dates = self.log_processor.get_available_dates(user_id)
        
            # Force refresh by checking actual files
            import os
            data_dir = "data"
            actual_dates = set()
        
            if os.path.exists(data_dir):
                for filename in os.listdir(data_dir):
                    if filename.endswith('_log_data.json'):
                        if user_id and filename.startswith(f"{user_id}_"):
                            # Extract date from filename
                            parts = filename.split('_')
                            if len(parts) >= 2:
                                date_part = parts[1]
                                if re.match(r'\d{4}-\d{2}-\d{2}', date_part):
                                    actual_dates.add(date_part)
            
            # Combine and sort
            all_dates = set(dates) | actual_dates
            return sorted(list(all_dates), reverse=True)
        
        except Exception as e:
            logger.error(f"Error getting available dates for user {user_id}: {e}")
            return []
    
    # ✅ CRITICAL FIX: Get log data using log processor with user isolation  
    async def _get_log_data_safe(self, target_date: str, user_id: str = None) -> Dict[str, Any]:
        """SAFE method to get log data with user isolation - Use log processor methods"""
        try:
            # Use the log processor method for consistency and user isolation
            return self.log_processor.load_log_data(user_id, target_date)
        except Exception as e:
            logger.error(f"Error in _get_log_data_safe for user {user_id}: {e}")
            return {}
    
    def _calculate_confidence_fast(self, response: str, question: str) -> float:
        """FAST confidence calculation"""
        confidence = 0.75
        
        # Quick checks for confidence
        if any(term in response.lower() for term in ["error", "critical", "warning", "issue", "problem"]):
            confidence += 0.15
        if any(term in response.lower() for term in ["2025", "timestamp", "line", "severity"]):
            confidence += 0.1
        if len(response) > 200:
            confidence += 0.1
        if any(term in response.lower() for term in ["recommend", "suggest", "should", "solution"]):
            confidence += 0.05
        
        # Penalty for uncertainty
        if any(term in response.lower() for term in ["no data", "not sure", "unclear", "unknown"]):
            confidence -= 0.3
        
        return min(max(confidence, 0.0), 1.0)
    
    def _extract_structured_data_fast(self, response: str) -> Optional[Dict]:
        """FAST structured data extraction"""
        try:
            # Quick check for lists
            if any(marker in response for marker in ["1.", "2.", "3.", "•", "-", "*"]):
                return {"type": "list", "content": response}
            # Check for sections
            if any(marker in response for marker in ["##", "**", "###", "CRITICAL", "HIGH", "MEDIUM", "LOW"]):
                return {"type": "structured", "content": response}
            return None
        except:
            return None
    
    async def _save_message_enterprise(self, session_id: str, message_type: str, content: str, metadata: str = None, user_id: str = None):
        """Save message to ENTERPRISE database with user isolation or fallback to SQLite"""
        if ENTERPRISE_MODE:
            try:
                # Save to PostgreSQL with user isolation
                metadata_dict = json.loads(metadata) if metadata else {}
                await enterprise_queries.insert_chat_message(user_id or "default", None, session_id, message_type, content, metadata_dict)
                return
            except Exception as e:
                logger.warning(f"Enterprise save failed, using SQLite fallback: {e}")
        
        # Fallback to SQLite with user isolation
        self._save_message(session_id, message_type, content, metadata, user_id)
    
    async def _get_chat_history_enterprise(self, session_id: str, limit: int = 50, user_id: str = None) -> List[Dict]:
        """Get chat history from ENTERPRISE database with user isolation or fallback to SQLite"""
        if ENTERPRISE_MODE:
            try:
                # Get from PostgreSQL with user isolation
                return await enterprise_queries.get_user_chat_history(user_id or "default", session_id, None, limit)
            except Exception as e:
                logger.warning(f"Enterprise get history failed, using SQLite fallback: {e}")
        
        # Fallback to SQLite with user isolation
        return self.get_chat_history(session_id, limit, user_id)
    
    def _save_message(self, session_id: str, message_type: str, content: str, metadata: str = None, user_id: str = None):
        """Save message to SQLite database with duplicate prevention and user isolation"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Check for duplicate messages
            cursor.execute(
                "SELECT COUNT(*) FROM chat_messages WHERE session_id = ? AND message_type = ? AND content = ? AND user_id = ? AND datetime(timestamp) > datetime('now', '-1 second')",
                (session_id, message_type, content, user_id or 'default')
            )
            count = cursor.fetchone()[0]
            
            if count > 0:
                logger.info(f"Duplicate message detected, skipping save: {message_type} - {content[:50]}...")
                conn.close()
                return
            
            cursor.execute("INSERT OR IGNORE INTO chat_sessions (id, user_id) VALUES (?, ?)", (session_id, user_id or 'default'))
            cursor.execute("UPDATE chat_sessions SET last_activity = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?", (session_id, user_id or 'default'))
            cursor.execute(
                "INSERT INTO chat_messages (session_id, user_id, message_type, content, metadata) VALUES (?, ?, ?, ?, ?)",
                (session_id, user_id or 'default', message_type, content, metadata)
            )
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Error saving message to SQLite: {e}")
    
    def get_chat_history(self, session_id: str, limit: int = 50, user_id: str = None) -> List[Dict]:
        """Get chat history from SQLite for session with user isolation"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT message_type, content, timestamp, metadata
                FROM chat_messages
                WHERE session_id = ? AND user_id = ?
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (session_id, user_id or 'default', limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            history = []
            for row in rows:
                history.append({
                    'message_type': row[0],
                    'content': row[1],
                    'timestamp': row[2],
                    'metadata': json.loads(row[3]) if row[3] else None
                })
            
            return list(reversed(history))
            
        except Exception as e:
            logger.error(f"Error getting chat history from SQLite: {e}")
            return []
    
    async def get_ai_response(self, message: str, session_id: str, target_date: str, user_id: str = None) -> Dict[str, Any]:
        """PERFECT CLEAN: Get AI response with perfectly readable text output (Fallback method) with RAG enhancement and user isolation"""
        try:
            # DUPLICATION PREVENTION
            message_key = f"{session_id}_{message}_{target_date}_{user_id}"
            if message_key in self.processed_messages:
                logger.info(f"ChatManager: Message already processed in fallback, skipping: {message_key}")
                return {"response": "This message is already being processed.", "confidence_score": 0.5, "structured_data": None}
            
            # Mark as processed
            self.processed_messages.add(message_key)
            
            # Save user message with user isolation
            await self._save_message_enterprise(session_id, 'user', message, user_id=user_id)
            
            logger.info(f"Processing UNIVERSAL AI message: '{message}' for date: {target_date} (user: {user_id})")
            
            # Get RAG context with user isolation (SAFE - won't break if RAG fails)
            rag_context = ""
            try:
                rag_context = self._get_rag_context(message, user_id)
                if rag_context:
                    logger.info(f"[RAG] Found relevant context for user {user_id}: {message[:50]}...")
            except Exception as e:
                logger.warning(f"[WARNING] RAG context failed: {e}")
                # Continue without RAG context
            
            # Get actual available dates with user isolation
            available_dates = self._get_available_dates_safe(user_id)
            actual_target_date = target_date
            
            if available_dates:
                # Use the most recent actual file date
                actual_target_date = available_dates[0]
                if actual_target_date != target_date:
                    logger.info(f"Using actual file date {actual_target_date} instead of {target_date}")
            
            # Check cache first with user isolation
            cache_key = f"{message.lower()}_{actual_target_date}_{user_id or 'default'}"
            if cache_key in self.response_cache:
                logger.info("Using cached response in fallback")
                cached_response = self.response_cache[cache_key]
                # PERFECT CLEAN: Clean cached response
                clean_response = self._clean_ai_response(cached_response['response'])
                cleaned_cache = {
                    'response': clean_response,
                    'confidence_score': cached_response.get('confidence_score', 0.8),
                    'structured_data': cached_response.get('structured_data')
                }
                await self._save_message_enterprise(session_id, 'assistant', clean_response, user_id=user_id)
                return cleaned_cache
            
            # UNIVERSAL AI: Handle any type of query
            is_log_specific = any(keyword in message.lower() for keyword in 
                                ['error', 'log', 'issue', 'problem', 'failure', 'exception', 'debug'])
            
            if is_log_specific:
                # Load data using actual date with user isolation
                log_data = await self._get_log_data_safe(actual_target_date, user_id)
                
                if not log_data or not log_data.get('entries'):
                    # Try other available dates
                    if available_dates and len(available_dates) > 1:
                        for date_to_try in available_dates[1:3]:
                            logger.info(f"No data for {actual_target_date}, trying {date_to_try}")
                            log_data = await self._get_log_data_safe(date_to_try, user_id)
                            if log_data and log_data.get('entries'):
                                actual_target_date = date_to_try
                                break
                    
                    if not log_data or not log_data.get('entries'):
                        return {
                            "response": f"I don't have any log data to analyze for your question. Available dates: {', '.join(available_dates[:2]) if available_dates else 'None'}. Please upload a log file first.",
                            "confidence_score": 0.5,
                            "structured_data": None
                        }
                
                entries = log_data.get('entries', [])
                full_content = log_data.get('full_content', '')
                
                logger.info(f"Loaded {len(entries)} entries and {len(full_content)} characters for date {actual_target_date}")
                
                # Get chat history with user isolation
                chat_history = await self._get_chat_history_enterprise(session_id, limit=2, user_id=user_id)
                
                # Create enhanced prompt with RAG context
                prompt = self._create_enhanced_log_analysis_prompt(message, entries, full_content, chat_history, actual_target_date, rag_context)
            else:
                # Handle general queries
                logger.info(f"Processing general AI query (not log-specific)")
                
                # Get chat history for context with user isolation
                chat_history = await self._get_chat_history_enterprise(session_id, limit=3, user_id=user_id)
                
                # Create enhanced universal AI prompt with RAG context
                prompt = self._create_enhanced_universal_prompt(message, chat_history, rag_context)
            
            # Get AI response
            ai_response = await self._get_stable_ollama_response_clean(prompt)
            
            # Process response
            structured_response = await self._process_ai_response_fast_clean(ai_response, message)
            
            # Store conversation knowledge with user isolation (SAFE - won't break if RAG fails)
            try:
                if self.rag_engine and self.rag_enabled:
                    log_analysis_text = log_data.get('full_content', '') if is_log_specific and 'log_data' in locals() else ""
                    self._store_conversation_knowledge(message, structured_response['response'], log_analysis_text, structured_response.get('confidence_score', 0.8), user_id)
            except Exception as e:
                logger.warning(f"[WARNING] Failed to store knowledge: {e}")
                # Continue normally - this won't break the chat
            
            # Cache the response with user isolation
            self.response_cache[cache_key] = structured_response
            
            # Save assistant response with user isolation
            await self._save_message_enterprise(
                session_id, 
                'assistant', 
                structured_response['response'],
                metadata=json.dumps({
                    'confidence_score': structured_response.get('confidence_score', 0.8),
                    'errors_used': len(log_data.get('entries', [])) if is_log_specific and 'log_data' in locals() else 0,
                    'content_length': len(log_data.get('full_content', '')) if is_log_specific and 'log_data' in locals() else 0,
                    'cached': False,
                    'source': log_data.get('source', 'unknown') if is_log_specific and 'log_data' in locals() else 'general',
                    'actual_date_used': actual_target_date,
                    'original_date_requested': target_date,
                    'query_type': 'log_analysis' if is_log_specific else 'general',
                    'rag_used': bool(rag_context)
                }),
                user_id=user_id
            )
            
            return structured_response
            
        except Exception as e:
            logger.error(f"Error in UNIVERSAL get_ai_response: {e}")
            error_response = {
                "response": f"I apologize, but I encountered an error while processing your request: {str(e)}. Please try asking your question again, and I'll do my best to help.",
                "confidence_score": 0.0,
                "structured_data": None
            }
            await self._save_message_enterprise(session_id, 'assistant', error_response['response'], user_id=user_id)
            return error_response
        finally:
            # Clean up processed message
            message_key = f"{session_id}_{message}_{target_date}_{user_id}"
            self.processed_messages.discard(message_key)
    
    async def _get_stable_ollama_response_clean(self, prompt: str) -> str:
        """PERFECT CLEAN: Ollama response with perfectly readable text output"""
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                # Shorten prompt if too long
                if len(prompt) > 3000:
                    prompt = prompt[:3000] + "\n\nProvide a clear analysis based on the above information."
                
                response = ollama.generate(
                    model=self.model_name,
                    prompt=prompt,
                    options={
                        "temperature": 0.1,
                        "top_p": 0.5,
                        "num_predict": 200,
                        "repeat_penalty": 1.0,
                        "num_thread": 4,
                        "num_ctx": 1024,
                        "timeout": 25,
                        "num_gpu": 1,
                        "low_vram": True
                    }
                )
                
                ai_response = response['response']
                if ai_response and len(ai_response.strip()) > 0:
                    # PERFECT CLEAN: Clean the response before returning
                    return self._clean_ai_response(ai_response)
                
                # Empty response, retry
                if retry_count < max_retries - 1:
                    retry_count += 1
                    logger.info(f"Empty response, retrying ({retry_count}/{max_retries})...")
                    await asyncio.sleep(2)
                    continue
                else:
                    return "I apologize, but I'm having trouble generating a response right now. Please try asking your question again."
                
            except Exception as e:
                error_msg = str(e).lower()
                logger.error(f"Ollama error (attempt {retry_count + 1}): {str(e)}")
                
                # Check if it's a recoverable error
                if any(recoverable in error_msg for recoverable in ['connection', 'timeout', 'forcibly closed', 'remote host']):
                    if retry_count < max_retries - 1:
                        retry_count += 1
                        logger.info(f"Recoverable error, retrying in 3 seconds ({retry_count}/{max_retries})...")
                        await asyncio.sleep(3)
                        continue
                
                # Non-recoverable error or max retries reached
                return f"I apologize, but I'm having trouble connecting to the AI engine right now. Please try asking your question again in a moment."
        
        return "I apologize, but the AI service is temporarily unavailable after multiple attempts. Please try again later."
    
    async def _process_ai_response_fast_clean(self, ai_response: str, original_question: str) -> Dict[str, Any]:
        """PERFECT CLEAN: Process AI response with perfectly readable output"""
        
        # Ensure response is perfectly clean
        clean_response = self._clean_ai_response(ai_response)
        
        # Fast confidence calculation
        confidence_score = self._calculate_confidence_fast(clean_response, original_question)
        
        # Fast structured data extraction
        structured_data = self._extract_structured_data_fast(clean_response)
        
        return {
            "response": clean_response,
            "confidence_score": confidence_score,
            "structured_data": structured_data
        }
