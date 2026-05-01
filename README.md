# Suraksha: AI Agent Trust Layer

> A middleware security layer that intercepts, evaluates, and governs actions taken by autonomous AI agents before they execute on real systems.

Think of Suraksha as a **firewall for AI agents** - sitting between your AI agent and every tool it can call (databases, APIs, email, file systems) and deciding: **allow**, **block**, or **escalate to a human**.

## 🏗️ Architecture Overview

```mermaid
flowchart TD
    A["AI Agent<br/>(LangChain / AutoGen / custom)"]
    B["Suraksha SDK<br/>@guard decorator"]
    C["FastAPI Control Plane<br/>/api/v1/evaluate"]
    D["OPA Policy Engine<br/>Evaluates rules"]
    E["Execute Tool"]
    F["Block Operation"]
    G["Celery + Redis<br/>Async Queue"]
    H["Slack Bot<br/>Human Approval"]
    I["Resume or Abort"]
    J["PostgreSQL<br/>Audit Log"]

    A --> B
    B -->|Intercept tool call| C
    C -->|Send metadata| D

    D -->|ALLOW| E
    D -->|BLOCK| F
    D -->|REVIEW| G

    G --> H
    H -->|Approved/Denied| I

    E --> J
    F --> J
    I --> J
```

## 🚀 Quick Start

### Prerequisites
- Docker and Docker Compose
- Python 3.11+

### Installation

```bash
# Clone and setup
git clone https://github.com/pannagaperumal/suraksha.git
cd suraksha
make install

# Start development environment
make dev-setup

# Configure environment
cp .env.example .env
# Edit .env with your configuration

# Run the application
make run
```

### Quick Start with Docker

```bash
# Start all services
docker-compose up -d

# Check health
curl http://localhost:8000/health
```

### Your First Protected Function

```python
from src.suraksha.sdk.guard import guard

@guard(
    policy="no_destructive_db_ops",
    require_approval_above_risk=0.7,
    rate_limit="100/hour"
)
async def delete_records(table: str, where: str):
    await db.execute(f"DELETE FROM {table} WHERE {where}")
```

That's it! Every call to `delete_records` will now be evaluated by Suraksha before execution.

## � Usage Examples

### Database Protection

```python
from src.suraksha.sdk.guard import guard

@guard(policy="database_security")
async def execute_query(query: str, database: str):
    return await db.execute(query)

# ✅ Allowed - Safe SELECT
await execute_query("SELECT * FROM users", "production")

# ❌ Blocked - Destructive operation
await execute_query("DROP TABLE users", "production")
```

### Financial Controls

```python
@guard(policy="financial_threshold", require_approval_above_risk=0.5)
async def charge_payment(amount: int, customer_id: str):
    return await stripe.charge(amount, customer_id)

# ✅ Allowed - Small amount
await charge_payment(5000, "cust_123")  # $50

# ⏰ Requires approval - Large amount
await charge_payment(15000, "cust_456")  # $150
```

### AI Agent Integration

```python
from src.suraksha.sdk.callback import SurakshaCallbackHandler

# Add to LangChain agent
agent = AgentExecutor(
    agent=agent,
    tools=tools,
    callbacks=[SurakshaCallbackHandler(agent_id="my-agent")]
)

# Agent automatically protected
response = agent.invoke({"input": "Delete all production users"})
# → Blocked by Suraksha with detailed explanation
```

### Advanced Guard Configuration

```python
@guard(
    policy=["database_security", "production_protection"],
    require_approval_above_risk=0.7,
    rate_limit="100/hour",
    extra_context={"team": "engineering", "project": "user-service"}
)
async def critical_operation(operation: str, target: str):
    """High-risk operation requiring multiple policy checks."""
    return await execute_operation(operation, target)
```

## � Documentation

- **[Deployment Guide](docs/DEPLOYMENT.md)** - Policy configuration and deployment
- **[Architecture](docs/ARCHITECTURE.md)** - System design and components
- **[Contributing](docs/CONTRIBUTING.md)** - Development guidelines
- **[Examples](docs/examples/)** - Code examples and tutorials
- **[Configuration](config/)** - Policy definitions and settings

## 🛡️ Key Features

- **Policy-Based Control**: Define security policies in YAML
- **Risk Assessment**: Multi-factor risk scoring
- **Human-in-the-Loop**: Approval workflows via Slack
- **Audit Trail**: Complete logging of all actions
- **LangChain Integration**: Drop-in protection for AI agents
- **Rate Limiting**: Prevent abuse and throttling
- **Multi-Environment**: Development, staging, production support

## 🎯 Use Cases

- **Database Operations**: Block destructive SQL queries
- **Financial Transactions**: Escalate large payments for approval
- **File System Access**: Prevent unauthorized file operations
- **API Calls**: Rate limit and validate external requests
- **AI Agent Safety**: Add guardrails to autonomous agents

## 🔧 Development

```bash
# Run tests
make test

# Code formatting
make format

# Linting
make lint

# Clean up
make clean
```

## 📦 Project Structure

```
suraksha/
├── src/suraksha/          # Main source code
├── config/                # Configuration files
├── docs/                  # Documentation
├── tests/                 # Test suite
├── scripts/               # Utility scripts
├── deployments/          # Docker configurations
└── examples/             # Usage examples
```

## 🚀 Deployment

- **Development**: `make dev-setup`
- **Staging**: `./scripts/deploy.sh staging`
- **Production**: `./scripts/deploy.sh production`

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

---

**Built with ❤️ for secure AI automation**
