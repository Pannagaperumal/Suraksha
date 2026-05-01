#!/bin/bash

# Suraksha Setup Script
set -e

echo "🚀 Setting up Suraksha..."

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

# Create virtual environment
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
source .venv/bin/activate

# Install dependencies
echo "📦 Installing dependencies..."
uv sync

# Start services
echo "🚀 Starting services with Docker Compose..."
docker-compose up -d

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 10

# Run database migrations
echo "🗄️ Running database migrations..."
python -m src.suraksha.db.migrate

# Run tests
echo "🧪 Running tests..."
pytest

echo "✅ Setup complete! Suraksha is ready to use."
echo ""
echo "📖 Quick start:"
echo "  export SURAKSHA_API_URL=http://localhost:8000"
echo "  export SURAKSHA_API_KEY=dev-key"
echo "  python -m examples.basic.test_guard"
