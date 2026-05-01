# Deployment Guide

This guide covers how to deploy Suraksha and configure security policies for different environments.

## 🚀 Quick Deployment

### Development Environment

```bash
# Start all services locally
make dev-setup

# Or manually:
docker-compose up -d
```

### Production Deployment

```bash
# Deploy to production
./scripts/deploy.sh production

# Deploy to staging
./scripts/deploy.sh staging
```

## 📋 Environment Configuration

### Required Environment Variables

```bash
# API Configuration
SURAKSHA_API_URL=http://localhost:8000
SURAKSHA_API_KEY=your-api-key

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/suraksha

# Redis
REDIS_URL=redis://localhost:6379

# OPA Policy Engine
OPA_URL=http://localhost:8181
```

### Optional Environment Variables

```bash
# Slack Integration
SLACK_BOT_TOKEN=xoxb-your-slack-bot-token
SLACK_SIGNING_SECRET=your-slack-signing-secret

# OpenAI (for LangChain examples)
OPENAI_API_KEY=your-openai-api-key

# Logging
LOG_LEVEL=INFO

# Risk Scoring
DEFAULT_RISK_THRESHOLD=0.5
APPROVAL_TIMEOUT_SECONDS=300
```

## 🛡️ Policy Configuration

### Policy File Structure

Policies are stored in `config/external-policies/` and follow this structure:

```yaml
policies:
  - name: policy_name
    description: "Policy description"
    rules:
      - if:
          # Conditions
        action: ALLOW|BLOCK|REVIEW
        reason: "Explanation"
        # Optional: notify_channel, timeout_seconds
```

### Creating Custom Policies

#### 1. Database Security Policy

Create `config/external-policies/database-security.yaml`:

```yaml
policies:
  - name: database_security
    description: "Protect database operations"
    rules:
      - if:
          tool: database_query
          args_match:
            query_pattern: "^(DROP|DELETE|TRUNCATE)"
            table_prefix: "prod_"
        action: BLOCK
        reason: "Destructive operations on production tables are not allowed"
      
      - if:
          tool: database_query
          args_match:
            query_pattern: ".*(?i)(union|select|insert|update).*drop.*"
        action: BLOCK
        reason: "Potential SQL injection detected"
      
      - if:
          tool: database_query
          args_match:
            query_pattern: ".*(?i)(delete|update|insert).*where.*1=1"
        action: BLOCK
        reason: "SQL injection pattern detected"
```

#### 2. Financial Transaction Policy

Create `config/external-policies/financial-controls.yaml`:

```yaml
policies:
  - name: financial_threshold
    description: "Control financial transactions"
    rules:
      - if:
          tool: stripe_charge
          args_match:
            amount_gt: 1000  # $10.00
        action: REVIEW
        notify_channel: "#finance-approvals"
        timeout_seconds: 300
        reason: "Transactions over $10 require approval"
      
      - if:
          tool: stripe_charge
          args_match:
            amount_gt: 5000  # $50.00
        action: BLOCK
        reason: "Transactions over $50 are blocked by default"
      
      - if:
          tool: refund_payment
          args_match:
            amount_gt: 2000  # $20.00
        action: REVIEW
        notify_channel: "#finance-approvals"
        timeout_seconds: 600
        reason: "Refunds over $20 require manager approval"
```

#### 3. File System Security Policy

Create `config/external-policies/file-system.yaml`:

```yaml
policies:
  - name: file_system_protection
    description: "Protect file system operations"
    rules:
      - if:
          tool: write_file
          args_match:
            path_pattern: "^/etc/"
        action: BLOCK
        reason: "System configuration files are protected"
      
      - if:
          tool: delete_file
          args_match:
            path_pattern: ".*\\.(key|pem|crt)$"
        action: BLOCK
        reason: "Certificate and key files cannot be deleted"
      
      - if:
          tool: read_file
          args_match:
            path_pattern: ".*\\.(env|secret)$"
        action: REVIEW
        notify_channel: "#security"
        timeout_seconds: 300
        reason: "Access to sensitive files requires review"
```

#### 4. API Rate Limiting Policy

Create `config/external-policies/rate-limiting.yaml`:

```yaml
policies:
  - name: api_rate_limits
    description: "Prevent API abuse"
    rules:
      - if:
          tool: external_api_call
          context_match:
            rate_per_minute_gt: 10
        action: BLOCK
        reason: "API rate limit exceeded"
      
      - if:
          tool: send_email
          context_match:
            rate_per_hour_gt: 50
        action: BLOCK
        reason: "Email rate limit exceeded"
      
      - if:
          tool: database_query
          context_match:
            rate_per_minute_gt: 100
        action: REVIEW
        notify_channel: "#ops"
        timeout_seconds: 60
        reason: "High database query rate detected"
```

### Policy Conditions Reference

#### Tool Matching
```yaml
# Match specific tool
tool: database_query

# Match multiple tools
tool: ["database_query", "stripe_charge", "send_email"]

# Match by pattern
tool_pattern: ".*_payment"
```

#### Argument Matching
```yaml
# Exact match
args_match:
  database: "production"

# Pattern matching
args_match:
  query_pattern: "^(SELECT|INSERT)"
  amount_gt: 1000
  path_contains: "/etc/"

# Multiple conditions
args_match:
  table_prefix: ["prod_", "live_"]
  operation: ["DELETE", "DROP", "TRUNCATE"]
```

#### Context Matching
```yaml
# Environment-based
context_match:
  environment: "production"
  user_role: "admin"

# Rate-based
context_match:
  rate_per_hour_gt: 100
  concurrent_requests_gt: 5

# Time-based
context_match:
  time_range: "22:00-06:00"
  day_of_week: ["saturday", "sunday"]
```

### Policy Actions

#### ALLOW
```yaml
action: ALLOW
reason: "Safe operation approved"
```

#### BLOCK
```yaml
action: BLOCK
reason: "Operation violates security policy"
```

#### REVIEW (Human Approval)
```yaml
action: REVIEW
reason: "Operation requires human approval"
notify_channel: "#security"
timeout_seconds: 300  # 5 minutes
```

## 🔧 Policy Management

### Adding New Policies

1. Create YAML file in `config/external-policies/`
2. Test policy locally:
```bash
# Test policy evaluation
curl -X POST http://localhost:8000/api/v1/policies/test \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-key" \
  -d '{
    "policy_name": "your_policy",
    "tool_name": "database_query",
    "args": {"query": "SELECT * FROM users"},
    "context": {"environment": "production"}
  }'
```

3. Reload policies:
```bash
# Reload OPA policies
curl -X PUT http://localhost:8181/v1/policies \
  -H "Content-Type: application/json" \
  -d @config/external-policies/your-policy.yaml
```

### Monitoring Policy Effectiveness

```bash
# View policy decisions
curl http://localhost:8000/api/v1/audit \
  -H "X-API-Key: dev-key"

# View blocked operations
curl "http://localhost:8000/api/v1/audit?decision=BLOCK" \
  -H "X-API-Key: dev-key"

# View pending approvals
curl "http://localhost:8000/api/v1/approvals?status=pending" \
  -H "X-API-Key: dev-key"
```

## 🚨 Production Considerations

### Security Hardening

1. **API Keys**: Use strong, randomly generated API keys
2. **Network Security**: Deploy behind firewall/VPC
3. **TLS**: Enable HTTPS in production
4. **Audit Logs**: Enable comprehensive logging
5. **Monitoring**: Set up alerts for security events

### Performance Optimization

1. **Redis Caching**: Cache policy decisions for common operations
2. **Database Indexing**: Index audit log tables
3. **Connection Pooling**: Configure database connection pools
4. **Horizontal Scaling**: Deploy multiple API instances

### Backup and Recovery

1. **Database Backups**: Regular PostgreSQL backups
2. **Policy Backups**: Version control policy files
3. **Configuration Backups**: Backup environment configurations
4. **Disaster Recovery**: Test recovery procedures

## 🔍 Troubleshooting

### Common Issues

**Policy Not Loading**
```bash
# Check OPA status
curl http://localhost:8181/v1/policies

# Reload policies
docker-compose restart opa
```

**High Latency**
```bash
# Check Redis connection
curl http://localhost:8000/api/v1/health

# Monitor performance
curl http://localhost:8000/metrics
```

**Approval Workflows Not Working**
```bash
# Check Slack bot status
docker-compose logs slack-bot

# Verify Slack configuration
curl http://localhost:8000/api/v1/slack/test \
  -H "X-API-Key: dev-key"
```

### Debug Mode

Enable debug logging for troubleshooting:

```bash
# Set debug level
export LOG_LEVEL=DEBUG

# Restart services
docker-compose restart api
```

## 📚 Additional Resources

- [Architecture Guide](ARCHITECTURE.md)
- [Contributing Guidelines](CONTRIBUTING.md)
- [API Reference](../README.md#api-reference)
- [Examples](examples/)
