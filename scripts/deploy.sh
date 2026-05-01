#!/bin/bash

# Suraksha Deployment Script
set -e

ENVIRONMENT=${1:-development}
echo "🚀 Deploying Suraksha to $ENVIRONMENT..."

case $ENVIRONMENT in
    "development")
        echo "🔧 Setting up development environment..."
        docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d
        ;;
    "staging")
        echo "🧪 Setting up staging environment..."
        docker-compose -f docker-compose.yml -f docker-compose.staging.yml up -d
        ;;
    "production")
        echo "🏭 Setting up production environment..."
        docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
        ;;
    *)
        echo "❌ Unknown environment: $ENVIRONMENT"
        echo "Usage: $0 [development|staging|production]"
        exit 1
        ;;
esac

echo "✅ Deployment complete!"
