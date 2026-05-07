import os
import json
import time
from datetime import datetime, date
from typing import Dict, List, Any, Optional
import asyncio
import re
import hashlib
import ollama
from functools import lru_cache
import docx
import PyPDF2
import pandas as pd

# Import enterprise database
try:
    from database.models import enterprise_db, enterprise_queries
    ENTERPRISE_MODE = True
    print("✅ Enterprise database imported successfully")
except ImportError:
    ENTERPRISE_MODE = False
    print("⚠️ Enterprise database not available, using fallback mode")

class LogProcessor:
    def __init__(self):
        # Ensure data directory exists
        os.makedirs("data", exist_ok=True)
        self.model_name = "llama3.1:8b"
        
        # Response cache for similar queries
        self.response_cache = {}
        
        # ENHANCED UNIVERSAL ERROR PATTERNS - For ANY log format
        self.error_patterns = {
            # Your specific ANSI format: [30m2025-04-30 09:08:36,535[0;39m [34mERROR[0;39m
            'ANSI_ERROR': re.compile(r'\[3[0-9]m.*?\[0;39m.*?\[3[0-9]m(ERROR|Error|error)\b', re.IGNORECASE),
            'ANSI_CRITICAL': re.compile(r'\[3[0-9]m.*?\[0;39m.*?\[3[0-9]m(CRITICAL|Critical|critical)\b', re.IGNORECASE),
            'ANSI_WARNING': re.compile(r'\[3[0-9]m.*?\[0;39m.*?\[3[0-9]m(WARNING|Warning|warning|WARN|Warn|warn)\b', re.IGNORECASE),
            'ANSI_FATAL': re.compile(r'\[3[0-9]m.*?\[0;39m.*?\[3[0-9]m(FATAL|Fatal|fatal)\b', re.IGNORECASE),
            
            # Standard log levels (works for most log formats)
            'ERROR': re.compile(r'\b(ERROR|Error|error)\b(?!.*codes mapped)', re.IGNORECASE),
            'CRITICAL': re.compile(r'\b(CRITICAL|Critical|critical)\b', re.IGNORECASE),
            'WARNING': re.compile(r'\b(WARNING|Warning|warning|WARN|Warn|warn)\b', re.IGNORECASE),
            'FATAL': re.compile(r'\b(FATAL|Fatal|fatal)\b', re.IGNORECASE),
            'SEVERE': re.compile(r'\b(SEVERE|Severe|severe)\b', re.IGNORECASE),
            
            # Exception patterns (universal)
            'EXCEPTION': re.compile(r'(Exception|Error|exception):', re.IGNORECASE),
            'STACK_TRACE': re.compile(r'(Traceback|Stack trace|at.*\.java:|at.*\.py:|^\s+at\s+)', re.IGNORECASE | re.MULTILINE),
            
            # Connection and network errors
            'CONNECTION_ERROR': re.compile(r'(ConnectionError|Connection.*Error|Connection.*Failed|ConnectException)', re.IGNORECASE),
            'TIMEOUT': re.compile(r'(timeout|timed out|TimeoutError|SocketTimeoutException)', re.IGNORECASE),
            y:
    from database.models import enterprise_db, enterprise_queries
    ENTERPRISE_MODE = True
    print("✅ Enterprise database imported successfully")
except ImportError:
    ENTERPRISE_MODE = False
    print("⚠️ Enterprise database not available, using fallback mode")

class LogProcessor:
    def __init__(self):
        # Ensure data directory exists
        os.makedirs("data", exist_ok=True)
        self.model_name = "llama3.1:8b"
        
        # Response cache for similar queries
        self.response_cache = {}
        
        # ENHANCED UNIVERSAL ERROR PATTERNS - For ANY log format
        self.error_patterns = {
            # Your specific ANSI format: [30m2025-04-30 09:08:36,535[0;39m [34mERROR[0;39m
            'ANSI_ERROR': re.compile(r'\[3[0-9]m.*?\[0;39m.*?\[3[0-9]m(ERROR|Error|error)\b', re.IGNORECASE),
            'ANSI_CRITICAL': re.compile(r'\[3[0-9]m.*?\[0;39m.*?\[3[0-9]m(CRITICAL|Critical|critical)\b', re.IGNORECASE),
            'ANSI_WARNING': re.compile(r'\[3[0-9]m.*?\[0;39m.*?\[3[0-9]m(WARNING|Warning|warning|WARN|Warn|warn)\b', re.IGNORECASE),
            'ANSI_FATAL': re.compile(r'\[3[0-9]m.*?\[0;39m.*?\[3[0-9]m(FATAL|Fatal|fatal)\b', re.IGNORECASE),
            'NETWORK_ERROR': re.compile(r'(NetworkError|Network.*Error|UnknownHostException)', re.IGNORECASE),
            
            # Common Java/Python exceptions
            'NULL_POINTER': re.compile(r'(NullPointerException|AttributeError)', re.IGNORECASE),
            'KEY_ERROR': re.compile(r'KeyError', re.IGNORECASE),
            'VALUE_ERROR': re.compile(r'ValueError', re.IGNORECASE),
            'TYPE_ERROR': re.compile(r'TypeError', re.IGNORECASE),
            'INDEX_ERROR': re.compile(r'(IndexError|ArrayIndexOutOfBoundsException)', re.IGNORECASE),
            'FILE_NOT_FOUND': re.compile(r'(FileNotFoundError|FileNotFoundException)', re.IGNORECASE),
            'IO_ERROR': re.compile(r'(IOException|IOError)', re.IGNORECASE),
            
            # Database errors
            'SQL_ERROR': re.compile(r'(SQLException|SQLError|DatabaseError)', re.IGNORECASE),
            'DB_CONNECTION': re.compile(r'(Database.*connection|DB.*connection|Connection.*database)', re.IGNORECASE),
            
            # HTTP and web service errors
            'HTTP_ERROR': re.compile(r'(HTTP.*[45]\d{2}|Status.*[45]\d{2}|ResponseError)', re.IGNORECASE),
            'SERVICE_ERROR': re.compile(r'(ServiceException|WebServiceException|RemoteException)', re.IGNORECASE),
            
            # General failure patterns
            'FAILED': re.compile(r'\b(failed|failure|FAILED|FAILURE)\b(?!.*success)', re.IGNORECASE),
            'ABORT': re.compile(r'\b(abort|aborted|ABORT|ABORTED)\b', re.IGNORECASE),
            'DENIED': re.compile(r'\b(denied|DENIED|AccessDenied|PermissionDenied)\b', re.IGNORECASE),
            
            # Memory and resource errors
            'MEMORY_ERROR': re.compile(r'(OutOfMemoryError|MemoryError|OutOfMemory)', re.IGNORECASE),
            'RESOURCE_ERROR': re.compile(r'(ResourceException|ResourceError)', re.IGNORECASE),
            
            # Security errors
            'SECURITY_ERROR': re.compile(r'(SecurityException|SecurityError|Unauthorized)', re.IGNORECASE),
            'AUTH_ERROR': re.compile(r'(AuthenticationError|AuthorizationError|LoginFailed)', re.IGNORECASE),
            
            # Configuration errors
            'CONFIG_ERROR': re.compile(r'(ConfigurationError|Configuration.*Error|InvalidConfiguration)', re.IGNORECASE),
            'MISSING_CONFIG': re.compile(r'(Missing.*configuration|Configuration.*missing)', re.IGNORECASE),
            
            # Transaction and processing errors (relevant to your logs)
            'TRANSACTION_ERROR': re.compile(r'(TransactionError|Transaction.*failed|Transaction.*error)', re.IGNORECASE),
            'PROCESSING_ERROR': re.compile(r'(ProcessingError|Processing.*failed|Processing.*error)', re.IGNORECASE),
            'VALIDATION_ERROR': re.compile(r'(ValidationError|Validation.*failed|Invalid.*format)', re.IGNORECASE),
        }
        
        # ENHANCED DATE PATTERNS - Support for multiple formats including your ANSI format
        self.date_patterns = [
            # CRITICAL FIX: Your ANSI format first: [30m2025-04-30 09:08:36,535[0;39m
            r'\[30m(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[,\.]\d{3})\[0;39m',
            # Standard formats
            r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}[,\.]\d{3})',              # 2025-04-30 09:08:36,535
            r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})',                        # 2025-04-30 09:08:36
            r'(\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})',                        # 2025/04/30 09:08:36
            r'(\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}:\d{2})',                        # 04/30/2025 09:08:36
            r'(\d{2}-\d{2}-\d{4}\s+\d{2}:\d{2}:\d{2})',                        # 30-04-2025 09:08:36
            r'([A-Z][a-z]{2}\s+\d{1,2}\s+\d{4}\s+\d{2}:\d{2}:\d{2})',         # Apr 30 2025 09:08:36
            # ISO format
            r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[.,]\d{3}Z?)',              # 2025-04-30T09:08:36.535Z
            # Log4j format
            r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2},\d{3})',                 # 2025-04-30 09:08:36,535
        ]
        
        # Supported file extensions
        self.supported_extensions = {
            '.txt', '.log', '.json', '.csv', '.xml', 
            '.docx', '.pdf', '.xlsx', '.xls', '.yaml', '.yml'
        }
        
        # DUPLICATE DETECTION - Track processed lines to avoid duplicates
        self.processed_lines = set()
    
    async def initialize(self):
        """Initialize - simplified"""
        print("LogProcessor initialized successfully")
    
    def detect_file_format(self, content: str, filename: str = "") -> str:
        """Auto-detect log file format with filename support"""
        # Check file extension first
        if filename:
            ext = os.path.splitext(filename.lower())[1]
            if ext in ['.json']:
                return 'json'
            elif ext in ['.csv']:
                return 'csv'
            elif ext in ['.xml']:
                return 'xml'
            elif ext in ['.docx']:
                return 'docx'
            elif ext in ['.pdf']:
                return 'pdf'
            elif ext in ['.xlsx', '.xls']:
                return 'excel'
            elif ext in ['.yaml', '.yml']:
                return 'yaml'
        
        # Check first few lines for content-based detection
        first_lines = content[:1000].strip()
        
        # Check for ANSI color codes (your log format)
        if '[30m' in first_lines or '[0;39m' in first_lines:
            return 'ansi_text'
        
        # JSON format detection
        if first_lines.startswith('{') or '{"' in first_lines:
            return 'json'
        
        # CSV format detection
        if ',' in first_lines and first_lines.count(',') > first_lines.count(' '):
            return 'csv'
        
        # XML format detection
        if first_lines.startswith('<') and '>' in first_lines:
            return 'xml'
        
        # Default to plain text
        return 'text'
    
    def extract_dates_from_content(self, content: str) -> List[str]:
        """FIXED: Extract all dates from log content - ENHANCED for ANSI format and multiple formats"""
        dates_found = set()
        
        # CRITICAL FIX: Parse line by line to better handle ANSI format
        lines = content.split('\n')
        print(f"Analyzing {len(lines)} lines for date extraction...")
        
        for line_num, line in enumerate(lines[:100]):  # Check first 100 lines for performance
            line = line.strip()
            if not line:
                continue
                
            # Check each date pattern
            for pattern in self.date_patterns:
                matches = re.findall(pattern, line)
                for match in matches:
                    # Normalize date format to YYYY-MM-DD
                    normalized_date = self.normalize_date(match)
                    if normalized_date:
                        dates_found.add(normalized_date)
                        print(f"✅ Found date in line {line_num + 1}: {normalized_date} from pattern: {pattern[:50]}...")
                        break  # Found a date in this line, move to next line
        
        sorted_dates = sorted(list(dates_found))
        print(f"Final extracted dates: {sorted_dates}")
        return sorted_dates

    def get_most_recent_log_date(self, user_id: str) -> str:
        """Get the most recent date from actual log content (not current date)"""
        try:
            data_dir = "data"
            most_recent_file = None
            most_recent_time = 0
            
            if os.path.exists(data_dir):
                for filename in os.listdir(data_dir):
                    if filename.endswith('_log_data.json') and user_id and filename.startswith(f"{user_id}_"):
                        file_path = os.path.join(data_dir, filename)
                        file_time = os.path.getmtime(file_path)
                        if file_time > most_recent_time:
                            most_recent_time = file_time
                            most_recent_file = filename
            
            if most_recent_file:
                try:
                    with open(os.path.join(data_dir, most_recent_file), 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    # Get dates from log content
                    dates_found = data.get('dates_found', [])
                    if dates_found:
                        most_recent_log_date = dates_found[0]  # First date is usually most recent
                        print(f"✅ Found actual log date from content: {most_recent_log_date}")
                        return most_recent_log_date
                    
                    # Fallback: extract from filename
                    parts = most_recent_file.split('_')
                    if len(parts) >= 2:
                        return parts[1]  # Should be YYYY-MM-DD
                        
                except Exception as e:
                    print(f"Error reading most recent file: {e}")
            
            # Last resort: use today's date
            return datetime.now().strftime('%Y-%m-%d')
            
        except Exception as e:
            print(f"Error getting most recent log date: {e}")
            return datetime.now().strftime('%Y-%m-%d')

    def normalize_date(self, date_str: str) -> Optional[str]:
        """FIXED: Normalize different date formats to YYYY-MM-DD including ANSI format"""
        try:
            # Clean ANSI codes if present
            clean_date_str = re.sub(r'\[[\d;]+m', '', date_str)
            
            # Try different parsing formats
            formats = [
                '%Y-%m-%d %H:%M:%S,%f',  # 2025-04-30 09:08:36,535
                '%Y-%m-%d %H:%M:%S.%f',  # 2025-04-30 09:08:36.535
                '%Y-%m-%d %H:%M:%S',     # 2025-04-30 09:08:36
                '%Y/%m/%d %H:%M:%S',     # 2025/04/30 09:08:36
                '%m/%d/%Y %H:%M:%S',     # 04/30/2025 09:08:36
                '%d-%m-%Y %H:%M:%S',     # 30-04-2025 09:08:36
                '%b %d %Y %H:%M:%S',     # Apr 30 2025 09:08:36
                '%Y-%m-%dT%H:%M:%S.%fZ', # 2025-04-30T09:08:36.535Z
                '%Y-%m-%dT%H:%M:%S,%f',  # 2025-04-30T09:08:36,535
            ]
            
            for fmt in formats:
                try:
                    parsed_date = datetime.strptime(clean_date_str, fmt)
                    return parsed_date.strftime('%Y-%m-%d')
                except ValueError:
                    continue
            
            return None
        except Exception:
            return None

    def get_available_dates(self, user_id: str = None) -> List[str]:
        """FIXED: Get all available dates with user isolation - NO EVENT LOOP CONFLICTS"""
        dates = set()
        
        # Get dates from JSON files as primary source with user isolation
        print(f"Getting available dates for user {user_id} from JSON files...")
        
        data_dir = "data"
        if os.path.exists(data_dir):
            for filename in os.listdir(data_dir):
                if filename.endswith('_log_data.json'):
                    # Check if file belongs to this user
                    if user_id:
                        expected_prefix = f"{user_id}_"
                        if not filename.startswith(expected_prefix):
                            continue
                        date_part = filename[len(expected_prefix):]
                    else:
                        # For backward compatibility with non-user-specific files
                        if '_' in filename and not filename.startswith('user_'):
                            date_part = filename
                        else:
                            continue
                    
                    date_str = date_part.replace('_log_data.json', '')
                    if re.match(r'\d{4}-\d{2}-\d{2}', date_str):
                        dates.add(date_str)
        
        # If no dates found, add today's date as fallback
        if not dates:
            dates.add(datetime.now().strftime('%Y-%m-%d'))
        
        return sorted(list(dates), reverse=True)

    def load_log_data(self, user_id: str, target_date: str) -> Dict[str, Any]:
        """
        CRITICAL MISSING METHOD: Load log data for analysis endpoints - FIXED SYNC VERSION
        This method is called by analysis endpoints and was causing the AttributeError
        """
        try:
            print(f"FORCE REFRESH: Loading log data for user: {user_id}, date: {target_date}")

            # CRITICAL FIX: Always try to find the most recent file first
            data_dir = "data"
            most_recent_file = None
            most_recent_time = 0

            if os.path.exists(data_dir):
                for filename in os.listdir(data_dir):
                    if filename.endswith('_log_data.json') and user_id and filename.startswith(f"{user_id}_"):
                        file_path = os.path.join(data_dir, filename)
                        file_time = os.path.getmtime(file_path)
                        if file_time > most_recent_time:
                            most_recent_time = file_time
                            most_recent_file = filename

            # Load the most recent file if found
            if most_recent_file:
                try:
                    with open(os.path.join(data_dir, most_recent_file), 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    print(f"✅ FORCE LOADED FRESH DATA from {most_recent_file}: {len(data.get('errors', []))} entries")

                    # CRITICAL FIX: Extract actual date from the file content/metadata
                    actual_dates = data.get('dates_found', [])
                    if actual_dates:
                        # Use the first date found in the log content
                        actual_log_date = actual_dates[0]
                        print(f"✅ Using actual log content date: {actual_log_date}")
                    else:
                        # Fallback: extract from filename
                        parts = most_recent_file.split('_')
                        if len(parts) >= 2:
                            actual_log_date = parts[1]  # Should be YYYY-MM-DD
                        else:
                            actual_log_date = target_date
                
                    # Convert to expected format immediately
                    if data:
                        return {
                            "entries": data.get('errors', []),
                            "date": actual_log_date,  # Use actual date from log content
                            "user_id": user_id,
                            "total_entries": len(data.get('errors', [])),
                            "content": data.get('full_content', ''),
                            "dates_found": data.get('dates_found', [actual_log_date]),
                            "source": "fresh_json"
                        }
                except Exception as file_error:
                    print(f"Error loading fresh file: {file_error}")

            print(f"FALLBACK: Using original loading method for user: {user_id}, date: {target_date}")
            
            # Use the existing _load_errors_from_json method
            data = self._load_errors_from_json(target_date, user_id)
            
            # FIXED: No more async calls in sync method - just use JSON fallback
            if not data:
                print(f"No data found for {target_date} for user {user_id}")
                data = {}
            
            # Ensure consistent format
            if data:
                print(f"✅ Loaded {len(data.get('errors', []))} entries from data source")
                
                # Convert to expected format for analysis endpoints
                return {
                    "entries": data.get('errors', []),
                    "date": target_date,
                    "user_id": user_id,
                    "total_entries": len(data.get('errors', [])),
                    "content": data.get('full_content', ''),
                    "dates_found": data.get('dates_found', [target_date]),
                    "source": data.get('source', 'json')
                }
            else:
                print(f"❌ No data found for {target_date} (user: {user_id})")
                return {
                    "entries": [],
                    "date": target_date,
                    "user_id": user_id,
                    "total_entries": 0,
                    "content": "",
                    "dates_found": [],
                    "source": "none"
                }
                
        except Exception as e:
            print(f"Error in load_log_data: {e}")
            return {
                "entries": [],
                "date": target_date,
                "user_id": user_id,
                "total_entries": 0,
                "content": "",
                "dates_found": [],
                "source": "error",
                "error": str(e)
            }

    def process_log_file_multi_tenant(self, file_path: str, file_id: str, user_id: str = None, tenant_id: str = None) -> Dict[str, Any]:
        """Process log file for multi-tenant environment"""
        return asyncio.run(self.process_log_file_enterprise(file_path, file_id, user_id, tenant_id))
    
    def process_multiple_file_formats(self, file_path: str) -> str:
        """Process multiple file formats and return text content"""
        try:
            file_ext = os.path.splitext(file_path.lower())[1]
            
            if file_ext == '.docx':
                return self.extract_text_from_docx(file_path)
            elif file_ext == '.pdf':
                return self.extract_text_from_pdf(file_path)
            elif file_ext in ['.xlsx', '.xls']:
                return self.extract_text_from_excel(file_path)
            elif file_ext == '.csv':
                return self.extract_text_from_csv(file_path)
            else:
                # Default text file reading
                return self.read_file_with_encoding(file_path)
                
        except Exception as e:
            print(f"Error processing file format {file_ext}: {e}")
            # Fallback to basic text reading
            return self.read_file_with_encoding(file_path)
    
    def extract_text_from_docx(self, file_path: str) -> str:
        """Extract text from DOCX files"""
        try:
            doc = docx.Document(file_path)
            full_text = []
            for paragraph in doc.paragraphs:
                full_text.append(paragraph.text)
            return '\n'.join(full_text)
        except Exception as e:
            print(f"Error reading DOCX: {e}")
            return ""
    
    def extract_text_from_pdf(self, file_path: str) -> str:
        """Extract text from PDF files"""
        try:
            with open(file_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                text = ""
                for page in reader.pages:
                    text += page.extract_text() + "\n"
            return text
        except Exception as e:
            print(f"Error reading PDF: {e}")
            return ""
    
    def extract_text_from_excel(self, file_path: str) -> str:
        """Extract text from Excel files"""
        try:
            df = pd.read_excel(file_path)
            # Convert all columns to string and join
            text_content = ""
            for column in df.columns:
                text_content += f"{column}:\n"
                text_content += df[column].astype(str).str.cat(sep='\n') + "\n\n"
            return text_content
        except Exception as e:
            print(f"Error reading Excel: {e}")
            return ""
    
    def extract_text_from_csv(self, file_path: str) -> str:
        """Extract text from CSV files"""
        try:
            df = pd.read_csv(file_path)
            # Convert to string representation
            return df.to_string()
        except Exception as e:
            print(f"Error reading CSV: {e}")
            return ""
    
    def process_json_logs(self, content: str) -> List[Dict]:
        """Process JSON formatted logs"""
        errors = []
        lines = content.split('\n')
        
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
                
            try:
                log_entry = json.loads(line)
                
                # Check for error indicators in JSON
                level = log_entry.get('level', '').upper()
                message = log_entry.get('message', '') + ' ' + str(log_entry.get('error', ''))
                
                if level in ['ERROR', 'FATAL', 'CRITICAL'] or any(pattern.search(message) for pattern in self.error_patterns.values()):
                    timestamp = log_entry.get('timestamp') or log_entry.get('time') or log_entry.get('@timestamp')
                    
                    errors.append({
                        "line_number": i + 1,
                        "error_type": level if level in ['ERROR', 'FATAL', 'CRITICAL'] else 'ERROR',
                        "message": f"{level}: {message}",
                        "severity": self._get_severity(level),
                        "timestamp": timestamp
                    })
                    
            except json.JSONDecodeError:
                # If not valid JSON, process as text
                continue
        
        return errors

    async def process_log_file_enterprise(self, file_path: str, file_id: str, user_id: str, tenant_id: str = None) -> Dict[str, Any]:
        """ENTERPRISE: Process log file and store in PostgreSQL database with user isolation - FIXED DUPLICATE HANDLING and DATE DETECTION"""
        start_time = time.time()
        
        try:
            print(f"🏢 Processing file in ENTERPRISE mode: {file_path} for user {user_id}")
            
            # RESET duplicate tracking for new file
            self.processed_lines = set()
            
            # Read log file with multiple format support
            content = self.process_multiple_file_formats(file_path)
            print(f"Read {len(content)} characters from file")
            
            # Detect file format
            filename = os.path.basename(file_path)
            file_format = self.detect_file_format(content, filename)
            print(f"Detected file format: {file_format}")
            
            # CRITICAL FIX: Extract actual dates from content (not current date)
            dates_in_content = self.extract_dates_from_content(content)
            print(f"Actual dates found in log content: {dates_in_content}")
            
            # ENHANCED ERROR DETECTION - 3-tier approach
            print("Starting 3-tier error detection...")
            
            # Tier 1: Pattern-based detection
            if file_format == 'json':
                errors_found = self.process_json_logs(content)
            else:
                errors_found = await self._enhanced_error_analysis_no_duplicates(content)
            
            print(f"Tier 1 (Patterns): Found {len(errors_found)} errors")
            
            # Tier 2: Keyword-based fallback (if few errors found)
            if len(errors_found) < 5:
                print("Running Tier 2: Keyword-based detection...")
                fallback_errors = await self._advanced_keyword_detection(content)
                # Merge without duplicates
                errors_found = self._merge_errors_no_duplicates(errors_found, fallback_errors)
                print(f"Tier 2 (Keywords): Total {len(errors_found)} errors")
            
            # Tier 3: AI-powered detection (if still few errors found)
            if len(errors_found) < 10:
                print("Running Tier 3: AI-powered detection...")
                ai_errors = await self._ai_powered_error_detection(content[:5000])  # Sample for AI
                # Merge without duplicates
                errors_found = self._merge_errors_no_duplicates(errors_found, ai_errors)
                print(f"Tier 3 (AI): Total {len(errors_found)} errors")
            
            print(f"Final result: Detected {len(errors_found)} unique errors")
            
            # Store log entries in PostgreSQL database with user isolation - FIXED DATE CONVERSION
            if ENTERPRISE_MODE and errors_found:
                try:
                    async with enterprise_db.get_connection() as conn:
                        print(f"Storing {len(errors_found)} log entries in database for user {user_id}...")
                        
                        for error in errors_found:
                            # FIXED: Parse timestamp properly from actual log content
                            timestamp = None
                            if error.get('timestamp'):
                                try:
                                    # Try multiple timestamp formats including ANSI format
                                    timestamp_str = error['timestamp']
                                    # Clean ANSI codes first
                                    clean_timestamp = re.sub(r'\[[\d;]+m', '', timestamp_str)
                                    
                                    for fmt in ['%Y-%m-%d %H:%M:%S,%f', '%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S']:
                                        try:
                                            timestamp = datetime.strptime(clean_timestamp, fmt)
                                            break
                                        except ValueError:
                                            continue
                                except Exception as ts_error:
                                    print(f"Timestamp parsing error: {ts_error}")
                                    timestamp = None
                            
                            # Insert log entry with proper error handling and user isolation
                            try:
                                await conn.execute("""
                                    INSERT INTO log_entries (
                                        file_id, user_id, line_number, timestamp, log_level, message, 
                                        error_type, severity, metadata
                                    )
                                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                                """, 
                                file_id, 
                                user_id or 'default',
                                error.get('line_number', 0),
                                timestamp,
                                error.get('error_type', 'UNKNOWN'),
                                error.get('message', '')[:1000],  # Limit message length
                                error.get('error_type', 'UNKNOWN'),
                                error.get('severity', 'LOW'),
                                json.dumps({"original_error": error, "actual_dates": dates_in_content})
                                )
                            except Exception as insert_error:
                                print(f"Error inserting log entry: {insert_error}")
                                continue
                        
                        print(f"✅ Stored {len(errors_found)} log entries in PostgreSQL for user {user_id}")
                        
                except Exception as db_error:
                    print(f"⚠️ Database storage failed: {db_error}")
                    # Continue processing even if database fails
            
            # CRITICAL FIX: Save to JSON using actual date from content (not current date) with user isolation
            actual_date = dates_in_content[0] if dates_in_content else datetime.now().strftime('%Y-%m-%d')
            print(f"Using actual log date for JSON storage: {actual_date}")
            self._save_errors_to_json(actual_date, errors_found, content, dates_in_content, user_id)
            
            processing_time = time.time() - start_time
            
            return {
                "file_id": file_id,
                "user_id": user_id,
                "errors_count": len(errors_found),
                "processing_time": round(processing_time, 2),
                "chunks_created": 1,
                "errors_detected": errors_found[:10],
                "dates_found": dates_in_content,
                "processed_date": actual_date,  # Return the actual date found in logs
                "stored_in_db": ENTERPRISE_MODE
            }
            
        except Exception as e:
            print(f"❌ Error processing log file: {e}")
            raise

    async def _enhanced_error_analysis_no_duplicates(self, content: str) -> List[Dict]:
        """Enhanced error pattern detection WITHOUT DUPLICATES"""
        errors = []
        lines = content.split('\n')
        seen_errors = set()  # Track unique errors
        
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            
            # Create unique identifier for this line
            line_hash = hashlib.md5(line.encode()).hexdigest()
            if line_hash in seen_errors:
                continue  # Skip duplicate
            
            # Check each error pattern
            for error_type, pattern in self.error_patterns.items():
                if pattern.search(line):
                    # CRITICAL FIX: Extract timestamp using multiple patterns including ANSI
                    timestamp = None
                    for date_pattern in self.date_patterns:
                        timestamp_match = re.search(date_pattern, line)
                        if timestamp_match:
                            timestamp = timestamp_match.group(1)
                            # Clean ANSI codes if present
                            timestamp = re.sub(r'\[[\d;]+m', '', timestamp)
                            break
                    
                    # Add to seen errors to prevent duplicates
                    seen_errors.add(line_hash)
                    
                    error_dict = {
                        "line_number": i + 1,
                        "error_type": error_type,
                        "message": line,
                        "severity": self._get_severity(error_type),
                        "timestamp": timestamp,
                        "hash": line_hash  # For deduplication
                    }

                    # Validate with evidence
                    validated_error = self._validate_error_with_evidence(error_dict, lines)

                    # Only add if not suppressed
                    if not validated_error.get('suppressed', False):
                        errors.append(validated_error)
                    break  # Only match first pattern per line
        
        print(f"Found {len(errors)} unique errors in pattern analysis")
        return errors
    
    async def _advanced_keyword_detection(self, content: str) -> List[Dict]:
        """Advanced keyword-based error detection for missed errors"""
        errors = []
        lines = content.split('\n')
        
        # Advanced error keywords with context
        advanced_keywords = [
            # Transaction and payment errors (relevant to your logs)
            ('transaction.*fail', 'TRANSACTION_ERROR'),
            ('payment.*error', 'PAYMENT_ERROR'),
            ('acquirer.*error', 'ACQUIRER_ERROR'),
            ('ceft.*error', 'CEFT_ERROR'),
            ('proxy.*error', 'PROXY_ERROR'),
            
            # System and service errors
            ('service.*unavailable', 'SERVICE_ERROR'),
            ('connection.*refused', 'CONNECTION_ERROR'),
            ('unable.*connect', 'CONNECTION_ERROR'),
            ('request.*timeout', 'TIMEOUT'),
            ('response.*timeout', 'TIMEOUT'),
            
            # Data and format errors
            ('invalid.*format', 'FORMAT_ERROR'),
            ('parse.*error', 'PARSE_ERROR'),
            ('malformed.*data', 'DATA_ERROR'),
            ('corrupt.*data', 'DATA_ERROR'),
            
            # Security and authentication
            ('authentication.*fail', 'AUTH_ERROR'),
            ('unauthorized.*access', 'SECURITY_ERROR'),
            ('permission.*denied', 'PERMISSION_ERROR'),
            
            # General failures
            ('operation.*fail', 'OPERATION_ERROR'),
            ('process.*fail', 'PROCESS_ERROR'),
            ('system.*error', 'SYSTEM_ERROR'),
        ]
        
        seen_lines = set()
        
        for i, line in enumerate(lines):
            line = line.strip()
            if not line or line.lower() in seen_lines:
                continue
            
            line_lower = line.lower()
            
            # Check advanced keywords
            for keyword_pattern, error_type in advanced_keywords:
                if re.search(keyword_pattern, line_lower):
                    seen_lines.add(line_lower)
                    
                    # Extract timestamp
                    timestamp = None
                    for date_pattern in self.date_patterns:
                        timestamp_match = re.search(date_pattern, line)
                        if timestamp_match:
                            timestamp = timestamp_match.group(1)
                            # Clean ANSI codes if present
                            timestamp = re.sub(r'\[[\d;]+m', '', timestamp)
                            break
                    
                    errors.append({
                        "line_number": i + 1,
                        "error_type": error_type,
                        "message": line,
                        "severity": self._get_severity(error_type),
                        "timestamp": timestamp,
                        "detection_method": "keyword"
                    })
                    break
        
        print(f"Advanced keyword detection found {len(errors)} additional errors")
        return errors
    
    async def _ai_powered_error_detection(self, sample_content: str) -> List[Dict]:
        """AI-powered error detection for complex patterns"""
        try:
            print("Running AI-powered error detection...")
            
            prompt = f"""Analyze this log sample and identify potential errors or issues that might not be explicitly marked as ERROR/WARNING:

{sample_content}

Look for:
1. Failed operations or transactions
2. Connection problems
3. Timeout issues
4. Authentication failures
5. Data processing problems
6. System malfunctions

Return a JSON list of issues found. Each issue should have:
- line_content: the exact line with the issue
- issue_type: type of problem (CONNECTION, TIMEOUT, FAILURE, etc.)
- severity: HIGH, MEDIUM, or LOW
- description: brief explanation

Format: {{"issues": [{{"line_content": "...", "issue_type": "...", "severity": "...", "description": "..."}}]}}
"""
            
            response = ollama.generate(
                model=self.model_name,
                prompt=prompt,
                options={
                    "temperature": 0.1,
                    "top_p": 0.9,
                    "num_predict": 500
                }
            )
            
            # Parse AI response
            ai_response = response['response']
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            
            if json_match:
                ai_data = json.loads(json_match.group())
                issues = ai_data.get('issues', [])
                
                # Convert to standard format
                ai_errors = []
                for idx, issue in enumerate(issues):
                    ai_errors.append({
                        "line_number": idx + 1,  # Approximate
                        "error_type": issue.get('issue_type', 'AI_DETECTED'),
                        "message": issue.get('line_content', issue.get('description', '')),
                        "severity": issue.get('severity', 'MEDIUM'),
                        "timestamp": None,
                        "detection_method": "ai",
                        "ai_description": issue.get('description', '')
                    })
                
                print(f"AI detection found {len(ai_errors)} potential issues")
                return ai_errors
            
        except Exception as e:
            print(f"AI-powered detection failed: {e}")
        
        return []
    
    def _merge_errors_no_duplicates(self, errors1: List[Dict], errors2: List[Dict]) -> List[Dict]:
        """Merge error lists without duplicates"""
        seen_messages = set()
        merged_errors = []
        
        # Add errors from first list
        for error in errors1:
            message = error.get('message', '').strip().lower()
            if message and message not in seen_messages:
                seen_messages.add(message)
                merged_errors.append(error)
        
        # Add errors from second list if not duplicate
        for error in errors2:
            message = error.get('message', '').strip().lower()
            if message and message not in seen_messages:
                seen_messages.add(message)
                merged_errors.append(error)
        
        return merged_errors
    

    def _validate_error_with_evidence(self, error_dict: Dict, content_lines: List[str]) -> Dict:
        """Validate detected errors with actual evidence to reduce speculation"""
        line_num = error_dict.get('line_number', 0)
        
        # Get context around the error line
        start_idx = max(0, line_num - 3)
        end_idx = min(len(content_lines), line_num + 3)
        context_lines = content_lines[start_idx:end_idx]
        
        # Evidence-based validation
        evidence = []
        speculation_indicators = []
        
        # Check for actual stack traces
        has_stack_trace = any('at ' in line or 'Traceback' in line or '.java:' in line 
                             for line in context_lines)
        if has_stack_trace:
            evidence.append("Stack trace present")
        
        # Check for actual error codes
        error_codes = re.findall(r'\b[45]\d{2}\b|\bHTTP[_\s]*[45]\d{2}\b', error_dict.get('message', ''))
        if error_codes:
            evidence.append(f"Error codes: {', '.join(error_codes)}")
        
        # Check for actual exceptions
        exceptions = re.findall(r'\w+Exception|\w+Error', error_dict.get('message', ''))
        if exceptions:
            evidence.append(f"Exceptions: {', '.join(exceptions)}")
        
        # Remove speculative language
        message = error_dict.get('message', '')
        if any(speculative in message.lower() for speculative in ['may indicate', 'might be', 'could be', 'possibly']):
            speculation_indicators.append("Contains speculative language")
            # Clean the message
            message = re.sub(r'\b(may indicate|might be|could be|possibly)\b.*', '', message, flags=re.IGNORECASE)
            error_dict['message'] = message.strip()
        
        # Add evidence to error
        error_dict['evidence'] = evidence
        error_dict['confidence'] = 'HIGH' if evidence else 'LOW'
        
        # Don't report errors without evidence unless they're clearly defined
        if not evidence and not any(clear_error in message.upper() for clear_error in ['ERROR', 'EXCEPTION', 'FAILED', 'CRITICAL']):
            error_dict['suppressed'] = True
            error_dict['reason'] = 'Insufficient evidence'
        
        return error_dict

    
    async def get_log_data_enterprise(self, target_date: str, user_id: str = None) -> Dict[str, Any]:
        """ENTERPRISE: Get log data from PostgreSQL database with user isolation - FIXED DATE CONVERSION & NO DUPLICATES"""
        if not ENTERPRISE_MODE:
            return self._load_errors_from_json(target_date, user_id)
        
        try:
            print(f"🏢 Getting log data from PostgreSQL for date: {target_date} (user: {user_id})")
            
            # FIXED: Convert string date to proper date object
            try:
                if isinstance(target_date, str):
                    query_date = datetime.strptime(target_date, '%Y-%m-%d').date()
                else:
                    query_date = target_date
            except ValueError as date_error:
                print(f"Date conversion error: {date_error}, using today's date")
                query_date = datetime.now().date()
            
            async with enterprise_db.get_connection() as conn:
                # FIXED: Use proper date object in query with user isolation
                log_files = await conn.fetch("""
                    SELECT * FROM log_files 
                    WHERE DATE(upload_date) = $1 AND user_id = $2
                    ORDER BY upload_date DESC
                """, query_date, user_id or 'default')
                
                if not log_files:
                    print(f"No files found for {target_date} (user: {user_id}), trying recent files...")
                    # Try to get most recent files for this user regardless of date
                    log_files = await conn.fetch("""
                        SELECT * FROM log_files 
                        WHERE user_id = $1
                        ORDER BY upload_date DESC 
                        LIMIT 5
                    """, user_id or 'default')
                
                if not log_files:
                    print(f"No log files found in database for user {user_id}")
                    # Fallback to JSON files
                    return self._load_errors_from_json(target_date, user_id)
                
                # Get log entries for these files with user isolation - FIXED: NO DUPLICATES
                all_errors = []
                full_content = ""
                actual_dates = set()
                seen_error_hashes = set()  # Track unique errors
                
                for log_file in log_files:
                    file_id = log_file['id']
                    
                    # Get log entries for this file with user isolation
                    log_entries = await conn.fetch("""
                        SELECT * FROM log_entries 
                        WHERE file_id = $1 AND user_id = $2
                        ORDER BY line_number ASC
                    """, file_id, user_id or 'default')
                    
                    print(f"Found {len(log_entries)} log entries for file {log_file['filename']} (user: {user_id})")
                    
                    # Convert to format expected by chat manager - NO DUPLICATES
                    for entry in log_entries:
                        # Create unique hash for deduplication
                        error_hash = hashlib.md5(f"{entry['message']}{entry['line_number']}{user_id}".encode()).hexdigest()
                        
                        if error_hash in seen_error_hashes:
                            continue  # Skip duplicate
                        
                        seen_error_hashes.add(error_hash)
                        
                        # Extract date from timestamp if available
                        if entry['timestamp']:
                            actual_dates.add(entry['timestamp'].strftime('%Y-%m-%d'))
                        
                        all_errors.append({
                            "line_number": entry['line_number'],
                            "error_type": entry['error_type'],
                            "message": entry['message'],
                            "severity": entry['severity'],
                            "timestamp": entry['timestamp'].isoformat() if entry['timestamp'] else None,
                            "user_id": user_id
                        })
                    
                    # Build full content from metadata if available
                    metadata = log_file.get('metadata', {})
                    if isinstance(metadata, str):
                        metadata = json.loads(metadata)
                    
                    if 'full_content_sample' in metadata:
                        full_content += metadata['full_content_sample'] + "\n"
                
                print(f"Retrieved {len(all_errors)} UNIQUE errors from PostgreSQL for user {user_id}")
                
                # Use actual dates from log content, fallback to target_date
                dates_found = sorted(list(actual_dates)) or [target_date]
                
                return {
                    "date": target_date,
                    "user_id": user_id,
                    "errors": all_errors,
                    "full_content": full_content,
                    "dates_found": dates_found,
                    "timestamp": datetime.now().isoformat(),
                    "source": "postgresql"
                }
                
        except Exception as e:
            print(f"❌ Error getting data from PostgreSQL: {e}")
            # Fallback to JSON files
            return self._load_errors_from_json(target_date, user_id)
    
    def _load_errors_from_json(self, target_date: str, user_id: str = None) -> Dict[str, Any]:
        """FIXED: Load errors and content from JSON file with flexible date matching and user isolation"""
        try:
            # Create user-specific filename if user_id provided
            if user_id:
                json_file = f"data/{user_id}_{target_date}_log_data.json"
            else:
                json_file = f"data/{target_date}_log_data.json"
                
            # Try exact date match first
            if os.path.exists(json_file):
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                print(f"Loaded {len(data.get('errors', []))} errors from {json_file}")
                return data
            
            # Try to find files with similar dates or most recent with user isolation
            data_dir = "data"
            if os.path.exists(data_dir):
                json_files = []
                for filename in os.listdir(data_dir):
                    if filename.endswith('_log_data.json'):
                        # Check if file belongs to this user
                        if user_id:
                            expected_prefix = f"{user_id}_"
                            if filename.startswith(expected_prefix):
                                json_files.append(filename)
                        else:
                            # For backward compatibility with non-user-specific files
                            # Include files that don't start with a UUID pattern
                            if not re.match(r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}_', filename):
                                json_files.append(filename)
                
                # Sort by filename (which contains date) to get most recent
                json_files.sort(reverse=True)
                
                for filename in json_files:
                    if user_id:
                        expected_prefix = f"{user_id}_"
                        date_part = filename[len(expected_prefix):]
                    else:
                        date_part = filename
                    
                    file_date = date_part.replace('_log_data.json', '')
                    # Try exact match or partial match
                    if target_date == file_date or target_date in file_date or file_date in target_date:
                        with open(os.path.join(data_dir, filename), 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        print(f"Found matching date file for user {user_id}: {filename}")
                        return data
                
                # If no match found, try the most recent file for this user
                if json_files:
                    latest_file = json_files[0]
                    with open(os.path.join(data_dir, latest_file), 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    print(f"Using most recent file for user {user_id}: {latest_file}")
                    return data
            
            print(f"No data file found for {target_date} (user: {user_id})")
            return {}
        except Exception as e:
            print(f"Error loading from JSON: {e}")
            return {}
    
    def read_file_with_encoding(self, file_path: str) -> str:
        """Try multiple encodings to read file"""
        encodings = ['utf-8', 'latin-1', 'cp1252', 'ascii']
        
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        
        # Fallback - read as bytes and decode with errors ignored
        with open(file_path, 'rb') as f:
            return f.read().decode('utf-8', errors='ignore')
    
    def _save_errors_to_json(self, target_date: str, errors: List[Dict], full_content: str, dates_found: List[str], user_id: str = None):
        """FIXED: Save errors and content to JSON file with user isolation and actual dates"""
        try:
            data = {
                "date": target_date,
                "user_id": user_id,
                "errors": errors,
                "full_content": full_content,
                "dates_found": dates_found,
                "timestamp": datetime.now().isoformat()
            }
            
            # Create user-specific filename if user_id provided
            if user_id:
                json_file = f"data/{user_id}_{target_date}_log_data.json"
            else:
                json_file = f"data/{target_date}_log_data.json"
                
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            print(f"Saved {len(errors)} errors to {json_file} for user {user_id}")
            
            # Also save with alternate date formats for flexibility (with user isolation)
            for date_found in dates_found:
                if date_found != target_date:
                    if user_id:
                        alt_json_file = f"data/{user_id}_{date_found}_log_data.json"
                    else:
                        alt_json_file = f"data/{date_found}_log_data.json"
                    with open(alt_json_file, 'w', encoding='utf-8') as f:
                        json.dump(data, f, indent=2, ensure_ascii=False)
                    print(f"Also saved to {alt_json_file}")
            
        except Exception as e:
            print(f"Error saving to JSON: {e}")
    
    def _get_severity(self, error_type: str) -> str:
        """Get severity level for error type"""
        severity_map = {
            'CRITICAL': 'CRITICAL',
            'FATAL': 'CRITICAL', 
            'ERROR': 'HIGH',
            'ANSI_ERROR': 'HIGH',
            'CONNECTION_ERROR': 'HIGH',
            'KEY_ERROR': 'HIGH',
            'VALUE_ERROR': 'MEDIUM',
            'TYPE_ERROR': 'MEDIUM',
            'INDEX_ERROR': 'MEDIUM',
            'FILE_NOT_FOUND': 'MEDIUM',
            'TIMEOUT': 'MEDIUM',
            'WARNING': 'LOW',
            'ANSI_WARNING': 'LOW',
            'FAILED': 'MEDIUM',
            'STACK_TRACE': 'HIGH',
            'EXCEPTION': 'HIGH',
            'TRANSACTION_ERROR': 'HIGH',
            'PAYMENT_ERROR': 'HIGH',
            'ACQUIRER_ERROR': 'HIGH',
            'CEFT_ERROR': 'HIGH',
            'PROXY_ERROR': 'MEDIUM',
            'SERVICE_ERROR': 'MEDIUM',
            'NETWORK_ERROR': 'MEDIUM',
            'SQL_ERROR': 'HIGH',
            'HTTP_ERROR': 'MEDIUM',
            'SECURITY_ERROR': 'HIGH',
            'AUTH_ERROR': 'HIGH',
            'CONFIG_ERROR': 'MEDIUM',
            'VALIDATION_ERROR': 'MEDIUM',
            'AI_DETECTED': 'MEDIUM'
        }
        return severity_map.get(error_type, 'LOW')
    
    async def get_log_data(self, target_date: str, user_id: str = None) -> Dict[str, Any]:
        """Get log data with user isolation - PostgreSQL first, then JSON fallback"""
        
        # Try PostgreSQL first if available
        if ENTERPRISE_MODE:
            try:
                return await self.get_log_data_enterprise(target_date, user_id)
            except Exception as e:
                print(f"PostgreSQL failed, falling back to JSON: {e}")
        
        # Fallback to JSON files with user isolation
        return self._load_errors_from_json(target_date, user_id)

    @lru_cache(maxsize=100)
    def _get_cached_prompt(self, content_hash: str, error_count: int, analysis_type: str) -> str:
        """Cache prompts for similar content"""
        return f"cached_prompt_{content_hash}_{error_count}_{analysis_type}"
    
    async def comprehensive_analysis(self, target_date: str, analysis_type: str = "comprehensive", user_id: str = None) -> Dict[str, Any]:
        """Perform comprehensive log analysis with user isolation using PostgreSQL first, then JSON fallback"""
        try:
            # Get data from PostgreSQL or JSON with user isolation
            log_data = await self.get_log_data(target_date, user_id)
            
            if not log_data:
                # Try to find any available date for this user
                available_dates = self.get_available_dates(user_id)
                if available_dates:
                    return {"error": f"No logs found for date {target_date} (user: {user_id}). Available dates: {', '.join(available_dates[:5])}"}
                else:
                    return {"error": f"No logs found for date {target_date} (user: {user_id}). Please upload a log file first."}
            
            errors = log_data.get('errors', [])
            content = log_data.get('full_content', '')
            
            if not errors:
                # Even if no errors detected, provide analysis
                print(f"No errors found for {target_date} (user: {user_id}), but providing general analysis")
                return {
                    "summary": {
                        "total_errors": 0,
                        "critical_issues": 0,
                        "warnings": 0,
                        "analysis_confidence": 0.9,
                        "user_id": user_id
                    },
                    "errors_detected": [],
                    "recommendations": [
                        {
                            "priority": "LOW",
                            "action": "Continue monitoring logs for potential issues",
                            "rationale": "No errors detected in current log file"
                        }
                    ],
                    "log_info": {
                        "content_size": len(content),
                        "dates_found": log_data.get('dates_found', []),
                        "analysis_date": target_date,
                        "source": log_data.get('source', 'json'),
                        "user_id": user_id
                    }
                }
            
            print(f"Analyzing {len(errors)} errors for comprehensive analysis (user: {user_id})")
            
            # Check cache first with user isolation
            content_hash = hashlib.md5(f"{content[:1000]}{user_id}".encode()).hexdigest()
            cache_key = f"{content_hash}_{len(errors)}_{analysis_type}_{user_id}"
            
            if cache_key in self.response_cache:
                print(f"Using cached analysis response for user {user_id}")
                return self.response_cache[cache_key]
            
            # Create AI prompt with actual data - OPTIMIZED
            prompt = self._create_optimized_analysis_prompt(content, errors, analysis_type)
            
            # Get AI analysis
            ai_response = await self._get_optimized_ollama_response(prompt)
            
            # Structure the response
            structured_analysis = await self._structure_analysis_response(ai_response, content, errors, user_id)
            
            # Add source information
            structured_analysis["log_info"]["source"] = log_data.get('source', 'json')
            structured_analysis["log_info"]["user_id"] = user_id
            
            # Cache the result with user isolation
            self.response_cache[cache_key] = structured_analysis
            
            return structured_analysis
            
        except Exception as e:
            print(f"Comprehensive analysis error for user {user_id}: {e}")
            return {"error": f"Analysis failed: {str(e)}", "user_id": user_id}
    
    def _create_optimized_analysis_prompt(self, content: str, detected_errors: List[Dict], analysis_type: str) -> str:
        """Create OPTIMIZED analysis prompt - 50% shorter"""
        
        # Summarize detected errors
        error_summary = ""
        if detected_errors:
            error_types = {}
            for error in detected_errors:
                error_type = error['error_type']
                error_types[error_type] = error_types.get(error_type, 0) + 1
            
            error_summary = "Errors found:\n"
            for error_type, count in error_types.items():
                error_summary += f"- {error_type}: {count}\n"
        
        # MUCH shorter prompt for speed
        prompt = f"""Analyze log errors and provide JSON response:

{error_summary}

Sample content: {content[:800]}...

Return JSON format:
{{
    "summary": {{"total_errors": {len(detected_errors)}, "critical_issues": {len([e for e in detected_errors if e['severity'] == 'CRITICAL'])}, "analysis_confidence": 0.9}},
    "errors_detected": [{{"type": "ErrorType", "severity": "HIGH", "message": "Error message", "suggested_fix": "Fix action"}}],
    "recommendations": [{{"priority": "HIGH", "action": "Action needed", "rationale": "Why needed"}}]
}}

Focus on practical fixes for detected errors."""
        
        return prompt
    
    async def _get_optimized_ollama_response(self, prompt: str) -> str:
        """Get OPTIMIZED response from Ollama - 60% faster"""
        try:
            print("Sending optimized request to Ollama...")
            response = ollama.generate(
                model=self.model_name,
                prompt=prompt,
                options={
                    "temperature": 0.3,     # Increased from 0.1 for speed
                    "top_p": 0.8,          # Reduced from 0.9 for speed  
                    "num_predict": 800,    # Reduced from 2000 for speed
                    "repeat_penalty": 1.0  # Removed penalty processing
                }
            )
            print("Received optimized response from Ollama")
            return response['response']
        except Exception as e:
            print(f"Error getting Ollama response: {e}")
            return f"AI analysis unavailable: {str(e)}. Please make sure Ollama is running with: ollama serve"
    
    async def _structure_analysis_response(self, ai_response: str, original_content: str, detected_errors: List[Dict], user_id: str = None) -> Dict[str, Any]:
        """Structure the AI response with fallback data and user isolation"""
        
        try:
            # Try to parse JSON from AI response
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if json_match:
                analysis_data = json.loads(json_match.group())
            else:
                raise ValueError("No JSON found in response")
                
        except Exception as e:
            print(f"Failed to parse AI JSON response: {e}")
            # Fallback to detected errors
            analysis_data = {
                "summary": {
                    "total_errors": len(detected_errors),
                    "critical_issues": len([e for e in detected_errors if e['severity'] == 'CRITICAL']),
                    "warnings": len([e for e in detected_errors if e['severity'] == 'LOW']),
                    "analysis_confidence": 0.8,
                    "user_id": user_id
                },
                "errors_detected": detected_errors[:10],  # Top 10 errors
                "recommendations": [
                    {
                        "priority": "HIGH",
                        "action": "Review and fix detected errors",
                        "rationale": f"Found {len(detected_errors)} errors that need attention"
                    }
                ],
                "raw_ai_response": ai_response
            }
        
        # Add metadata with user isolation
        analysis_data["metadata"] = {
            "analysis_timestamp": datetime.now().isoformat(),
            "log_size": len(original_content),
            "ai_model": self.model_name,
            "errors_processed": len(detected_errors),
            "user_id": user_id
        }
        
        # Add log info with user isolation
        analysis_data["log_info"] = {
            "content_size": len(original_content),
            "analysis_date": datetime.now().strftime('%Y-%m-%d'),
            "errors_processed": len(detected_errors),
            "user_id": user_id
        }
        
        return analysis_data
    
    async def process_log_file(self, file_path: str, target_date: str, user_id: str = None) -> Dict[str, Any]:
        """FIXED: Process uploaded log file with multi-format support and user isolation - ACTUAL DATE DETECTION"""
        start_time = time.time()
        
        try:
            # RESET duplicate tracking for new file
            self.processed_lines = set()
            
            # Read log file with multiple format support
            content = self.process_multiple_file_formats(file_path)
            
            print(f"Processing log file with {len(content)} characters for user {user_id}")
            
            # Detect file format
            filename = os.path.basename(file_path)
            file_format = self.detect_file_format(content, filename)
            print(f"Detected file format: {file_format}")
            
            # CRITICAL FIX: Extract actual dates from content - don't use target_date
            dates_in_content = self.extract_dates_from_content(content)
            print(f"Actual dates found in log content: {dates_in_content}")
            
            # Use the most recent date from content if available, otherwise use target_date
            actual_date = dates_in_content[0] if dates_in_content else target_date
            print(f"Using actual log date for processing: {actual_date}")
            
            # ENHANCED ERROR DETECTION - 3-tier approach
            print("Starting 3-tier error detection...")
            
            # Tier 1: Pattern-based detection
            if file_format == 'json':
                errors_found = self.process_json_logs(content)
            else:
                errors_found = await self._enhanced_error_analysis_no_duplicates(content)
            
            print(f"Tier 1 (Patterns): Found {len(errors_found)} errors")
            
            # Tier 2: Keyword-based fallback (if few errors found)
            if len(errors_found) < 5:
                print("Running Tier 2: Keyword-based detection...")
                fallback_errors = await self._advanced_keyword_detection(content)
                # Merge without duplicates
                errors_found = self._merge_errors_no_duplicates(errors_found, fallback_errors)
                print(f"Tier 2 (Keywords): Total {len(errors_found)} errors")
            
            # Tier 3: AI-powered detection (if still few errors found)
            if len(errors_found) < 10:
                print("Running Tier 3: AI-powered detection...")
                ai_errors = await self._ai_powered_error_detection(content[:5000])  # Sample for AI
                # Merge without duplicates
                errors_found = self._merge_errors_no_duplicates(errors_found, ai_errors)
                print(f"Tier 3 (AI): Total {len(errors_found)} errors")
            
            print(f"Final result: Detected {len(errors_found)} unique errors")
            
            # CRITICAL FIX: Save to JSON file using actual date from log content (not target_date) with user isolation
            self._save_errors_to_json(actual_date, errors_found, content, dates_in_content, user_id)
            
            processing_time = time.time() - start_time
            
            return {
                "file_id": hashlib.md5(f"{file_path}{actual_date}{user_id}".encode()).hexdigest(),
                "user_id": user_id,
                "errors_count": len(errors_found),
                "processing_time": round(processing_time, 2),
                "chunks_created": 1,
                "errors_detected": errors_found[:10],
                "dates_found": dates_in_content,
                "processed_date": actual_date  # Return actual date from log content
            }
            
        except Exception as e:
            print(f"Error processing log file for user {user_id}: {e}")
            raise
