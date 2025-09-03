#!/bin/bash
set -e

echo "🎨 Starting AI Log Analyzer Frontend - Multi-Tenant Edition..."

# Wait for backend to be ready
echo "⏳ Waiting for backend..."
while ! curl -f http://backend:8000/health; do
    echo "Backend is unavailable - sleeping"
    sleep 5
done
echo "✅ Backend is ready!"

# Start the frontend application
echo "🎯 Starting frontend server..."
cd /app/frontend
exec streamlit run app.py \
    --server.port=8501 \
    --server.address=0.0.0.0 \
    --server.headless=true \
    --server.enableCORS=false \
    --server.enableXsrfProtection=false