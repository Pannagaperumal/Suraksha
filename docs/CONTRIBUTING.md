# Contributing to Suraksha

Thank you for your interest in contributing to Suraksha! This document provides guidelines for contributors.

## Getting Started

### Prerequisites
- Python 3.11+
- Docker and Docker Compose
- Git

### Setup
1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/your-username/suraksha.git
   cd suraksha
   ```
3. Install dependencies:
   ```bash
   make install
   ```
4. Set up development environment:
   ```bash
   make dev-setup
   ```

## Development Workflow

### 1. Create a Feature Branch
```bash
git checkout -b feature/your-feature-name
```

### 2. Make Your Changes
- Follow the existing code style
- Add tests for new functionality
- Update documentation as needed

### 3. Run Tests
```bash
make test
```

### 4. Code Quality Checks
```bash
make lint
make format
```

### 5. Commit Your Changes
```bash
git add .
git commit -m "feat: add your feature description"
```

### 6. Push and Create Pull Request
```bash
git push origin feature/your-feature-name
```

## Code Style

### Python
- Use Black for formatting (line length: 88)
- Use isort for import sorting
- Follow PEP 8 guidelines
- Add type hints for all functions
- Use async/await for I/O operations

### Documentation
- Use docstrings for all public functions
- Follow Google-style docstrings
- Update README.md for user-facing changes
- Add inline comments for complex logic

## Testing

### Test Structure
- Unit tests in `tests/unit/`
- Integration tests in `tests/integration/`
- End-to-end tests in `tests/e2e/`

### Writing Tests
- Use pytest fixtures for setup
- Mock external dependencies
- Test both success and failure cases
- Aim for >80% code coverage

### Running Tests
```bash
# Run all tests
make test

# Run specific test file
pytest tests/unit/test_api.py

# Run with coverage
pytest --cov=src/suraksha --cov-report=html
```

## Pull Request Guidelines

### PR Title Format
- `feat:` for new features
- `fix:` for bug fixes
- `docs:` for documentation changes
- `style:` for code style changes
- `refactor:` for refactoring
- `test:` for test changes
- `chore:` for maintenance tasks

### PR Description
- Describe the change and why it's needed
- List any breaking changes
- Include screenshots if applicable
- Reference relevant issues

### Review Process
1. Automated checks must pass
2. Code review by maintainers
3. Approval required for merge
4. Squash and merge to main

## Architecture Guidelines

### Component Design
- Keep components loosely coupled
- Use dependency injection
- Follow SOLID principles
- Design for testability

### API Design
- Use FastAPI for REST endpoints
- Follow RESTful conventions
- Include proper error handling
- Add OpenAPI documentation

### Database
- Use SQLAlchemy for ORM
- Write migrations for schema changes
- Use connection pooling
- Consider data privacy

## Security Considerations

### Code Security
- Validate all inputs
- Sanitize outputs
- Use parameterized queries
- Follow OWASP guidelines

### Dependencies
- Keep dependencies updated
- Use pinned versions in production
- Review security advisories
- Use security scanning tools

## Performance

### Guidelines
- Profile before optimizing
- Use caching appropriately
- Consider database query performance
- Monitor memory usage

### Monitoring
- Add logging for important events
- Include performance metrics
- Use structured logging
- Set up alerting

## Release Process

### Versioning
- Follow Semantic Versioning
- Update version in pyproject.toml
- Create git tags
- Update CHANGELOG.md

### Deployment
- Test in staging first
- Use blue-green deployment
- Monitor for issues
- Have rollback plan

## Getting Help

### Communication
- Use GitHub issues for bugs
- Use discussions for questions
- Join our Slack community
- Check documentation first

### Resources
- [API Documentation](https://suraksha.readthedocs.io)
- [Architecture Guide](docs/ARCHITECTURE.md)
- [Examples](docs/examples/)
- [Troubleshooting](README.md#troubleshooting)

## License

By contributing to Suraksha, you agree that your contributions will be licensed under the MIT License.
