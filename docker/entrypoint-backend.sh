#!/bin/bash
set -e

echo "🚀 Starting AI Log Analyzer Backend - Multi-Tenant Edition..."

# Wait for database to be ready
echo "⏳ Waiting for PostgreSQL..."
while ! pg_isready -h postgres -p 5432 -U loganalyzer_user; do
    echo "PostgreSQL is unavailable - sleeping"
    sleep 2
done
echo "✅ PostgreSQL is ready!"

# Wait for Redis to be ready
echo "⏳ Waiting for Redis..."
while ! timeout 1 bash -c "</dev/tcp/redis/6379"; do
    echo "Redis is unavailable - sleeping"
    sleep 2
done
echo "✅ Redis is ready!"

# Wait for Ollama to be ready
echo "⏳ Waiting for Ollama..."
while ! timeout 1 bash -c "</dev/tcp/ollama/11434"; do
    echo "Ollama is unavailable - sleeping"
    sleep 5
done
echo "✅ Ollama is ready!"

# Download Ollama model if not exists
echo "📥 Checking Ollama model..."
sleep 10  # Give Ollama time to start
if ! curl -s http://ollama:11434/api/tags | grep -q "llama3.1:8b"; then
    echo "📥 Downloading Ollama model (this may take a while)..."
    curl -X POST http://ollama:11434/api/pull -d '{"name":"llama3.1:8b"}' || echo "⚠️ Could not download model, will retry later"
else
    echo "✅ Ollama model ready!"
fi

# Start the backend application
echo "🎯 Starting backend server..."
cd /app/backend
exec python main.py