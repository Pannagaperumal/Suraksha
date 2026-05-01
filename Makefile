# Suraksha Makefile

.PHONY: help install test lint format clean build run dev-setup prod-setup

# Default target
help:
	@echo "Suraksha - AI Agent Trust Layer"
	@echo ""
	@echo "Available commands:"
	@echo "  install      Install dependencies"
	@echo "  test         Run tests"
	@echo "  lint         Run linting"
	@echo "  format       Format code"
	@echo "  clean        Clean up"
	@echo "  build        Build Docker image"
	@echo "  run          Run application"
	@echo "  dev-setup    Setup development environment"
	@echo "  prod-setup   Setup production environment"

# Install dependencies
install:
	uv sync

# Run tests
test:
	pytest tests/ -v --cov=src/suraksha --cov-report=html

# Run linting
lint:
	mypy src/suraksha
	black --check src/suraksha tests/
	isort --check-only src/suraksha tests/

# Format code
format:
	black src/suraksha tests/
	isort src/suraksha tests/

# Clean up
clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	rm -rf .coverage htmlcov/ dist/ build/ *.egg-info/

# Build Docker image
build:
	docker build -t suraksha:latest .

# Run application
run:
	uvicorn src.suraksha.api.main:app --host 0.0.0.0 --port 8000 --reload

# Setup development environment
dev-setup:
	./scripts/setup.sh

# Setup production environment
prod-setup:
	./scripts/deploy.sh production
