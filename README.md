# 🔍 AI Log Analyzer - Multi-Tenant Edition

A powerful AI-driven log analysis platform with multi-tenant support, intelligent RAG (Retrieval Augmented Generation), and real-time chat capabilities.

## 🚀 Quick Start

### Prerequisites
- Docker and Docker Compose installed
- At least 8GB RAM available
- 20GB free disk space

### Installation

1. **Download the required files:**
   - `docker-compose.production.yml`
   - `init.sql`
   - `README.md` (this file)

2. **Start the application:**
   ```bash
   docker-compose -f docker-compose.production.yml up -d
   ```

3. **Download AI model (first time only):**
   ```bash
   # This downloads the 4.9GB AI model (takes 10-15 minutes)
   docker exec -it ai_log_analyzer_ollama ollama pull llama3.1:8b
   ```

4. **Access the application:**
   - **Frontend**: http://localhost:8501
   - **Backend API**: http://localhost:8000
   - **API Documentation**: http://localhost:8000/docs

### First Time Setup

1. Open http://localhost:8501
2. Click "Register" to create your workspace
3. Fill in your details and create account
4. Upload your first log file
5. Start asking questions about your logs!

## 📊 Features

- **Multi-Tenant Architecture**: Secure workspaces for different users/organizations
- **AI-Powered Analysis**: Advanced log analysis using Llama 3.1 8B model
- **RAG System**: Learns from your specific log patterns
- **Real-time Chat**: Ask questions about your logs in natural language
- **File Support**: LOG, TXT, JSON, CSV, XML files up to 200MB
- **Visual Analytics**: Charts and detailed analysis reports
- **Secure**: JWT authentication and tenant isolation

## 🛠 Management Commands

### View Logs
```bash
# Backend logs
docker-compose -f docker-compose.production.yml logs backend

# Frontend logs  
docker-compose -f docker-compose.production.yml logs frontend

# All services
docker-compose -f docker-compose.production.yml logs
```

### Stop/Start Services
```bash
# Stop all services
docker-compose -f docker-compose.production.yml down

# Start services
docker-compose -f docker-compose.production.yml up -d

# Restart specific service
docker-compose -f docker-compose.production.yml restart backend
```

### Update Application
```bash
# Pull latest images
docker-compose -f docker-compose.production.yml pull

# Restart with new images
docker-compose -f docker-compose.production.yml up -d
```

### Backup Data
```bash
# Backup database
docker exec ai_log_analyzer_postgres pg_dump -U loganalyzer_user loganalyzer_mt > backup.sql

# Backup uploaded files
docker cp ai_log_analyzer_backend:/app/data ./data_backup
```

## 🔧 Troubleshooting

### Application won't start
```bash
# Check if ports are available
netstat -an | findstr ":8501 :8000 :5432"

# Check Docker status
docker-compose -f docker-compose.production.yml ps
```

### AI model not responding
```bash
# Check if model is loaded
docker exec -it ai_log_analyzer_ollama ollama list

# Test model directly
docker exec -it ai_log_analyzer_ollama ollama run llama3.1:8b "Hello"
```

### Reset Everything
```bash
# WARNING: This deletes all data
docker-compose -f docker-compose.production.yml down -v
docker-compose -f docker-compose.production.yml up -d
```

## 📞 Support

For issues or questions, please check the logs first:
```bash
docker-compose -f docker-compose.production.yml logs
```

## 🎯 What You Can Do

- **Upload log files** and get instant AI analysis
- **Ask natural language questions** like "What errors occurred today?"
- **Get detailed insights** about your application performance
- **Track patterns** across multiple log files
- **Generate reports** and visual analytics
- **Secure multi-user access** for your team

---

**Built with**: FastAPI, Streamlit, PostgreSQL, Redis, Ollama (Llama 3.1), Docker

**Version**: 1.0.0