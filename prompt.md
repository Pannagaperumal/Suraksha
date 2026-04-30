# Coding assistant prompt — AI agent trust layer (POC)

## What we are building

A middleware security layer called **Suraksha** that intercepts, evaluates, and governs actions taken by autonomous AI agents before they execute on real systems.

Think of it as a firewall that sits between an AI agent and every tool it can call — databases, APIs, email, file systems — and decides: allow, block, or escalate to a human.

---

## Core architecture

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

## Tech stack

| Layer | Technology |
|-------|------------|
| SDK / interception | Python, LangChain `BaseCallbackHandler` |
| Control plane API | FastAPI (async) |
| Policy engine | OPA (Open Policy Agent) running as sidecar |
| Policy language | YAML (compiled to Rego by us) |
| Rate limiting | Redis (token bucket per agent + tool) |
| Approval queue | Celery + Redis |
| Approval UI | Slack Bot (Bolt SDK) |
| Audit log + config | PostgreSQL (SQLAlchemy async) |
| Dashboard (later) | Next.js + shadcn/ui |
| Local dev | Docker + docker-compose |
| Deployment (POC) | Railway |

---

## Project structure

```
Suraksha/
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
├── docker-compose.yml
├── Dockerfile
└── README.md
```

---

## Key interfaces to implement

### 1. The `@guard` decorator (sdk/guard.py)

```python
from Suraksha import guard

@guard(
    policy="no_destructive_db_ops",
    require_approval_above_risk=0.7,
    rate_limit="100/hour"
)
async def delete_records(table: str, where: str):
    await db.execute(f"DELETE FROM {table} WHERE {where}")
```

The decorator must:
- Capture: `tool_name`, `args`, `agent_id` (from context), `session_id`, `timestamp`
- POST to `/api/v1/evaluate` asynchronously
- On `ALLOW` → call the wrapped function and return result
- On `BLOCK` → raise `PolicyViolationError(reason=..., risk_score=...)`
- On `REVIEW` → poll for approval result (max 5 min), then allow or abort
- Always be non-blocking on the happy path (ALLOW in < 20ms P99)

### 2. The evaluate endpoint (api/routers/evaluate.py)

```
POST /api/v1/evaluate
Content-Type: application/json

{
  "agent_id": "agent-abc123",
  "session_id": "sess-xyz",
  "tool_name": "database_query",
  "args": { "query": "DELETE FROM prod_users WHERE id = 42" },
  "context": { "triggered_by": "user-request", "environment": "production" }
}

Response:
{
  "decision": "BLOCK",
  "reason": "Destructive operation on production table",
  "risk_score": 0.92,
  "policy_matched": "no_destructive_db_ops",
  "latency_ms": 8
}
```

### 3. Policy YAML format (policy-engine/policies/default.yaml)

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

  - name: mass_communication
    description: Block bulk email sends without approval
    rules:
      - if:
          tool: send_email
          args_match:
            recipient_count_gt: 10
        action: REVIEW
        notify_channel: "#comms-approvals"
        reason: "Bulk email requires human sign-off"

  - name: rate_limit_api_calls
    description: Rate limit external API calls per agent
    rules:
      - if:
          tool: http_request
        rate_limit:
          max: 100
          window: "1h"
          per: "agent_id"
        action: BLOCK
        reason: "API rate limit exceeded"
```

### 4. Audit log schema (api/db/schema.py)

```sql
CREATE TABLE action_events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id        TEXT NOT NULL,
    session_id      TEXT NOT NULL,
    tool_name       TEXT NOT NULL,
    args_hash       TEXT NOT NULL,
    args_safe       JSONB,
    policy_name     TEXT,
    decision        TEXT CHECK (decision IN ('allow', 'block', 'review')),
    risk_score      FLOAT,
    latency_ms      INT,
    reviewer_id     TEXT,
    reviewer_action TEXT CHECK (reviewer_action IN ('approved', 'denied', 'timeout')),
    reason          TEXT,
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_action_events_agent ON action_events (agent_id, created_at DESC);
CREATE INDEX idx_action_events_decision ON action_events (decision, created_at DESC);
```

---

## Risk scoring logic (api/services/risk.py)

Build a scoring function that combines these signals into a 0.0–1.0 score:

| Signal | Low risk (→ 0) | High risk (→ 1) |
|--------|---------------|-----------------|
| Reversibility | Read, SELECT | DELETE, DROP, TRUNCATE |
| Blast radius | Single record | All records / bulk |
| Target environment | dev / staging | production |
| Tool category | read-only API | write / destructive API |
| Rate | First call | Rate limit threshold approaching |
| Time of day | Business hours | Off-hours / weekend |

Example scoring pseudocode:
```python
def score_action(tool_name, args, context) -> float:
    score = 0.0
    score += reversibility_score(tool_name, args) * 0.35
    score += blast_radius_score(args) * 0.25
    score += environment_score(context) * 0.20
    score += tool_category_score(tool_name) * 0.15
    score += time_score() * 0.05
    return min(score, 1.0)
```

---

## Slack approval message format

When decision is `REVIEW`, the bot posts to the configured channel:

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

---

## Docker-compose setup

All services should start with `docker-compose up`:

```yaml
services:
  api:        # FastAPI on port 8000
  opa:        # OPA on port 8181
  postgres:   # PostgreSQL on port 5432
  redis:      # Redis on port 6379
  celery:     # Celery worker (same image as api)
  slack-bot:  # Bolt app (same image as api, different entrypoint)
```

---

## Sprint milestones

### Week 1 — interception core
- [ ] docker-compose with all services running
- [ ] `@guard` decorator intercepts a tool call and POSTs to evaluate
- [ ] `/api/v1/evaluate` returns ALLOW/BLOCK from a hardcoded policy
- [ ] Audit log row written to Postgres on every call
- [ ] Demo: agent tries DELETE → gets blocked → logged

### Week 2 — policy engine
- [ ] OPA integrated as sidecar, evaluate endpoint calls OPA API
- [ ] YAML → Rego compiler for the 4 rule types above
- [ ] Risk scoring function implemented and tested
- [ ] Redis rate limiting working (token bucket)
- [ ] 5 canonical policies written and unit tested

### Week 3 — human-in-the-loop
- [ ] Slack bot posts approval message on REVIEW decision
- [ ] Agent pauses async, waits for Slack response (max 5 min)
- [ ] Timeout → auto-deny, logs `reviewer_action = 'timeout'`
- [ ] Approved / denied flows working end-to-end

### Week 4 — dashboard + demo
- [ ] Next.js dashboard: action log, policy editor, metrics cards
- [ ] Deployed on Railway with public URL
- [ ] 3-minute demo video recorded
- [ ] SDK published to PyPI as `pip install Suraksha-sdk`

---

## Coding standards

- **Python**: async/await throughout, Pydantic v2 for all models, type hints everywhere
- **FastAPI**: use dependency injection for DB sessions, background tasks for audit logging (don't block the response)
- **Tests**: pytest + pytest-asyncio, aim for 80%+ coverage on the evaluate endpoint and policy engine
- **Error handling**: never let an exception in the middleware crash the agent — fail open with a logged warning if the control plane is unreachable (configurable)
- **Latency budget**: ALLOW decisions must return in < 20ms P99. Cache OPA policy decisions in Redis with a 30s TTL.
- **Security**: never log raw args — log a SHA-256 hash of the full args payload, and a PII-stripped `args_safe` copy

---

## What not to build yet

- Multi-tenant auth (use a single API key in env vars for now)
- Complex dashboard analytics
- AutoGen or CrewAI support (LangChain first, expand later)
- Kubernetes / AWS deployment (Railway for POC)
- Billing or usage metering

---

## How to use this file

Paste this prompt at the start of any coding session. Then ask for specific components:

- *"Build the `@guard` decorator in sdk/guard.py"*
- *"Build the `/api/v1/evaluate` FastAPI endpoint"*
- *"Write the YAML to Rego compiler"*
- *"Set up the docker-compose file"*
- *"Write the Slack bot approval handler"*
- *"Write pytest tests for the risk scoring function"*