# Suraksha: AI Agent Trust Layer

> A middleware security layer that intercepts, evaluates, and governs actions taken by autonomous AI agents before they execute on real systems.

Think of Suraksha as a **firewall for AI agents** - sitting between your AI agent and every tool it can call (databases, APIs, email, file systems) and deciding: **allow**, **block**, or **escalate to a human**.

---

## 🏗️ Architecture Overview

```
AI Agent (LangChain / AutoGen / custom)
    │
    ▼
[Suraksha SDK] ← Python decorator / callback hook
    │  intercepts every tool call before execution
    ▼
[FastAPI control plane] — /api/v1/evaluate
    │  receives: agent_id, tool_name, args, session_id
    ▼
[OPA policy engine] — evaluates rules against action
    │  returns: ALLOW / BLOCK / REVIEW + risk_score
    ▼
  ALLOW ──────────────────────────────► execute tool
  BLOCK ──────────────────────────────► raise PolicyViolationError
  REVIEW ─► [Celery + Redis async queue]
              │
              ▼
          [Slack Bot] ── approval message ──► human
              │
         approved / denied
              │
              ▼
         resume or abort agent action
    │
    ▼
[PostgreSQL] — audit log (every action, every decision, always)
```

---

## 🚀 Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.8+
- Node.js 18+ (for dashboard)

### Installation

1. **Clone and setup**:
```bash
git clone <repository-url>
cd suraksha
uv sync  # or pip install -e .
```

2. **Start the control plane**:
```bash
docker-compose up -d
```

3. **Install the SDK**:
```bash
pip install suraksha-sdk
```

4. **Configure environment**:
```bash
export SURAKSHA_API_URL="http://localhost:8000"
export SURAKSHA_API_KEY="dev-key"
export OPENAI_API_KEY="your-openai-key"  # for LangChain examples
```

### Your First Protected Function

```python
from suraksha.sdk.guard import guard

@guard(
    policy="no_destructive_db_ops",
    require_approval_above_risk=0.7,
    rate_limit="100/hour"
)
async def delete_records(table: str, where: str):
    await db.execute(f"DELETE FROM {table} WHERE {where}")
```

That's it! Every call to `delete_records` will now be evaluated by Suraksha before execution.

---

## 📁 Project Structure

```
suraksha/
├── sdk/                        # Python package customers install
│   ├── __init__.py
│   ├── guard.py                # @guard decorator + core intercept logic
│   ├── callback.py             # LangChain BaseCallbackHandler subclass
│   ├── client.py               # HTTP client to call control plane
│   └── exceptions.py           # PolicyViolationError, TimeoutError
│
├── api/                        # FastAPI control plane
│   ├── main.py                 # App entrypoint
│   ├── routers/
│   │   ├── evaluate.py         # POST /api/v1/evaluate
│   │   ├── policies.py         # CRUD for policies
│   │   └── audit.py            # GET audit log
│   ├── services/
│   │   ├── opa.py              # OPA HTTP client
│   │   ├── risk.py             # Risk scoring logic
│   │   └── approval.py         # Celery task + Slack notify
│   ├── models/
│   │   ├── action.py           # ActionEvent Pydantic model
│   │   └── policy.py           # Policy Pydantic model
│   └── db/
│       ├── database.py         # Async SQLAlchemy engine
│       └── schema.py           # Table definitions
│
├── policy-engine/
│   ├── policies/
│   │   └── default.yaml        # Starter policy library
│   └── compiler/
│       └── yaml_to_rego.py     # YAML → Rego compiler
│
├── slack-bot/
│   ├── bot.py                  # Bolt app + approval handlers
│   └── messages.py             # Message templates
│
├── examples/                   # Usage examples and demos
│   ├── basic/                  # Core Suraksha examples
│   ├── security/               # Security-focused examples
│   └── langchain/              # LangChain integration
│
├── docker-compose.yml
├── Dockerfile
└── README.md
```

---

## 🛡️ Security Policies

### Policy Definition (YAML)

```yaml
policies:
  - name: no_destructive_db_ops
    description: Block DELETE/DROP/TRUNCATE on production tables
    rules:
      - if:
          tool: database_query
          args_match:
            query_pattern: "^(DELETE|DROP|TRUNCATE)"
            table_prefix: "prod_"
        action: BLOCK
        reason: "Destructive ops on production tables are not allowed"

  - name: financial_threshold
    description: Escalate large financial transactions for human approval
    rules:
      - if:
          tool: stripe_charge
          args_match:
            amount_gt: 500
        action: REVIEW
        notify_channel: "#finance-approvals"
        timeout_seconds: 300
        reason: "Transactions above $500 require human approval"
```

### Built-in Policy Types

| Policy Type | Use Case | Default Action |
|-------------|----------|----------------|
| `database_security` | SQL injection, destructive ops | BLOCK |
| `financial_threshold` | Payment amount limits | REVIEW |
| `mass_communication` | Bulk email prevention | REVIEW |
| `rate_limiting` | API call frequency | BLOCK |
| `production_protection` | Production environment safeguards | BLOCK |

---

## 🎯 Use Cases

### 1. Database Operations

```python
@guard(policy="database_security")
async def execute_query(query: str, database: str):
    return await db.execute(query)

# ✅ Allowed
await execute_query("SELECT * FROM users", "production")

# ❌ Blocked
await execute_query("DROP TABLE users", "production")
```

### 2. Financial Transactions

```python
@guard(policy="financial_threshold", require_approval_above_risk=0.5)
async def charge_payment(amount: int, customer_id: str):
    return await stripe.charge(amount, customer_id)

# ✅ Allowed (small amount)
await charge_payment(5000, "cust_123")  # $50

# ⏰ Requires approval (large amount)
await charge_payment(15000, "cust_456")  # $150
```

### 3. AI Agent Integration

```python
from suraksha.sdk.callback import SurakshaCallbackHandler

# Add to LangChain agent
agent = AgentExecutor(
    agent=agent,
    tools=tools,
    callbacks=[SurakshaCallbackHandler()]
)

# Agent automatically protected
response = agent.invoke({"input": "Delete all production users"})
# → Blocked by Suraksha with detailed explanation
```

---

## 📊 Risk Scoring

Suraksha evaluates risk using multiple signals:

| Signal | Low Risk (→ 0) | High Risk (→ 1) |
|--------|---------------|-----------------|
| **Reversibility** | Read, SELECT | DELETE, DROP, TRUNCATE |
| **Blast Radius** | Single record | All records / bulk |
| **Environment** | dev / staging | production |
| **Tool Category** | read-only API | write / destructive API |
| **Rate** | First call | Rate limit threshold |
| **Time** | Business hours | Off-hours / weekend |

**Risk Score Formula:**
```python
score = (
    reversibility_score * 0.35 +
    blast_radius_score * 0.25 +
    environment_score * 0.20 +
    tool_category_score * 0.15 +
    time_score * 0.05
)
```

---

## 🔧 Configuration

### Environment Variables

```bash
# Required
SURAKSHA_API_URL=http://localhost:8000
SURAKSHA_API_KEY=your-api-key

# Optional
OPENAI_API_KEY=your-openai-key          # For LangChain examples
SLACK_BOT_TOKEN=xoxb-your-slack-token   # For approval workflows
LOG_LEVEL=INFO                          # DEBUG, INFO, WARNING, ERROR
REDIS_URL=redis://localhost:6379        # Custom Redis URL
DATABASE_URL=postgresql://user:pass@localhost/suraksha
```

### Docker Compose Services

```yaml
services:
  api:        # FastAPI on port 8000
  opa:        # OPA on port 8181  
  postgres:   # PostgreSQL on port 5432
  redis:      # Redis on port 6379
  celery:     # Celery worker
  slack-bot:  # Bolt app for approvals
```

---

## 📈 Monitoring & Auditing

### Audit Trail

Every action is logged with complete context including agent ID, tool used, decision made, risk score, and timestamp. All data is stored in PostgreSQL with full audit history.

### Key Metrics

- **Security Events**: Blocked vs allowed operations
- **Risk Scores**: Distribution by policy and agent
- **Approval Workflows**: Pending/approved/denied requests
- **Performance**: Decision latency and throughput

---

## 🚨 Approval Workflows

When an action requires human review:

### Slack Integration

```
🔍 Action requires approval

Agent:    agent-abc123
Tool:     stripe_charge
Args:     amount=750, customer=cus_xyz, description="Refund"
Risk:     0.81 / 1.0
Reason:   Transaction above $500 threshold
Session:  sess-xyz
Time:     2026-04-29 14:32 UTC

[  ✅ Approve  ]   [  ❌ Deny  ]

Timeout: auto-denied in 5 minutes
```

### Approval Process Flow

1. **REVIEW Decision** → Slack notification sent
2. **Human Review** → Approve or deny via Slack buttons
3. **Agent Resumes** → Continues or aborts based on decision
4. **Audit Log** → Complete record stored in database

---

## 🧪 Examples

### Basic Usage

```bash
cd examples/basic
uv run test_guard.py
```

### Security-Enhanced LangChain Agent

```bash
cd examples/security
uv run security_langchain_agent.py
```

### LangChain Integration

```bash
cd examples/langchain
uv run langchain_agent_example.py
```

See [examples/README.md](examples/README.md) for detailed examples.

---

## 🔧 Development

### Local Development Setup

```bash
# Clone repository
git clone <repository-url>
cd suraksha

# Install dependencies
uv sync

# Start services
docker-compose up -d

# Run tests
pytest

# Run with coverage
pytest --cov=suraksha --cov-report=html
```

### Code Quality

- **Python**: async/await throughout, Pydantic v2, type hints
- **FastAPI**: dependency injection, background tasks
- **Tests**: pytest + pytest-asyncio, 80%+ coverage target
- **Error Handling**: fail open with logging if control plane unreachable
- **Latency**: ALLOW decisions < 20ms P99, Redis caching enabled

### Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

---

## 📚 API Reference

### SDK Methods

#### `@guard` Decorator

```python
@guard(
    policy: str | List[str],
    require_approval_above_risk: float = 0.5,
    rate_limit: str = "100/hour",
    timeout: int = 300,
    fallback_action: str = "block"
)
async def protected_function(*args, **kwargs):
    pass
```

#### Control Plane API

**POST /api/v1/evaluate**
```json
{
  "agent_id": "agent-abc123",
  "session_id": "sess-xyz", 
  "tool_name": "database_query",
  "args": { "query": "SELECT * FROM users" },
  "context": { "environment": "production" }
}
```

**Response:**
```json
{
  "decision": "allow",
  "reason": "Safe SELECT operation",
  "risk_score": 0.2,
  "policy_matched": "database_security",
  "latency_ms": 8
}
```

---

## 🚀 Deployment

### Railway (Recommended for POC)

```bash
# Install Railway CLI
npm install -g @railway/cli

# Login and deploy
railway login
railway up
```

### Docker

```bash
# Build image
docker build -t suraksha .

# Run with docker-compose
docker-compose up -d
```

## 🛠️ Troubleshooting

### Common Issues

**Connection Errors**
```bash
# Check if control plane is running
curl http://localhost:8000/health

# Verify API key
curl -H "X-API-Key: dev-key" http://localhost:8000/api/v1/policies
```

**Policy Violations**
- Review policy definitions in `policy-engine/policies/`
- Check risk thresholds in guard configuration
- Verify agent context and arguments

**Approval Timeouts**
- Increase timeout in guard configuration
- Check Slack bot connectivity
- Verify approver availability

### Debug Mode

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# Enable verbose agent execution
agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True
)
```
**Built with ❤️ for secure AI automation**# Suraksha
