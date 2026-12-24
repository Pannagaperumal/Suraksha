# Suraksha

**A trust layer between AI agents and the tools they call. If it can't say yes, the action doesn't run.**

[![Suraksha launch video: an AI agent tries to delete every customer, and is blocked](docs/launch.jpg)](docs/launch.mp4)

*Click the picture to watch the video, about 30 seconds with sound.*

## About

AI agents can query databases, send email and move money. Suraksha checks each of those actions first and answers **allow**, **block** or **ask a person**. Every answer is recorded before the agent receives it.

- **It fails closed.** If Suraksha, its database or its policy engine is down, or a policy file is broken, the action does not run.
- **Agents can't approve themselves.** Agents and approvers use different keys, and policies can't be changed through the API.
- **Easy to add.** One decorator on an async Python function, or one LangChain callback.

**Status:** alpha. See [Limits](#limits).

## How it works

```mermaid
flowchart LR
    A["AI agent"] -->|"@guard or LangChain"| S["Suraksha SDK"]
    S -->|"may this run?"| API["Control plane<br/>FastAPI"]
    API --> Y["YAML policies"]
    API --> O["Rego policies<br/>OPA, optional"]
    API --> R["Risk score"]
    API --> DB[("PostgreSQL<br/>audit log and reviews")]
    API -.->|"ask a person"| P["Slack or email"]
    P -->|"approver key or signed link"| API
    S -->|"only if allowed"| T["The real tool"]
```

The strictest answer wins: block, then review, then allow. The risk score decides when no YAML rule matches.

```mermaid
sequenceDiagram
    participant A as Agent
    participant S as SDK
    participant C as Control plane
    participant P as Person
    A->>S: stripe_charge(900)
    S->>C: May this run?
    C->>C: Check policies, save the decision
    C-->>S: REVIEW
    C->>P: Approve or deny?
    loop until decided or timed out
        S->>C: Decided yet?
    end
    alt approved
        P->>C: Approve
        S->>A: The tool runs
    else denied, timed out or no answer
        S->>A: Error, the tool does not run
    end
```

### What happens when something fails

| Failure | Result | Checked by |
|---|---|---|
| Suraksha is down or answers nonsense | Blocked | Unit and end-to-end tests |
| PostgreSQL is down | Blocked, because the decision can't be recorded | Unit and end-to-end tests |
| OPA is down or has no answer | Blocked | Unit and end-to-end tests |
| A policy file is broken | Suraksha won't start. If it breaks while running, everything is blocked | Unit tests |
| Nobody answers a review | Not run after the timeout | Unit tests |
| Suraksha restarts during a review | The review is kept and can still be answered | End-to-end test |

You can set `SURAKSHA_FAIL_OPEN=true` in the agent to run actions when Suraksha gives no usable answer. It is off by default.

## Quick start

You need Docker and [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env    # fill in the two keys and the database password
docker compose up --build
```

To see everything in action, including the failures above, run the demo. It uses its own temporary containers:

```bash
uv sync --extra dev
uv run python scripts/e2e.py
```

## Protect a tool

```python
from suraksha.sdk import SurakshaError, guard, set_agent_context

set_agent_context("billing-agent")

@guard(require_approval_above_risk=0.5, context={"environment": "production"})
async def stripe_charge(amount: float): ...

try:
    await stripe_charge(900)     # waits for a person
except SurakshaError as e:
    print(e)                     # the charge did not happen
```

The agent needs `SURAKSHA_API_URL` and `SURAKSHA_API_KEY`. Never give it `SURAKSHA_APPROVER_KEY`.

With LangChain (`suraksha[langchain]`), pass the handler to the agent or tool, not to the chat model:

```python
from suraksha.sdk.callback import SurakshaCallbackHandler

agent.invoke(inputs, config={"callbacks": [SurakshaCallbackHandler(agent_id="my-agent")]})
```

## Write policies

The [built-in policies](src/suraksha/policies/default.yaml) always apply. Docker Compose adds every `.yaml` file in `config/policies/`, or set `POLICIES_DIR`. Changes apply on the next request, and the strictest rule wins, so your files can tighten the built-in rules but not loosen them.

```yaml
policies:
  - name: financial_threshold
    rules:
      - if:
          tool: stripe_charge          # leave out to match every tool
          args_match:
            amount_gt: 500             # greater than
            # currency: "INR"          # equal to
            # memo_pattern: 'gift'     # regular expression, ignores case
        action: REVIEW                 # ALLOW, REVIEW or BLOCK
        timeout_seconds: 300
        reason: "Transactions above $500 require human approval"
```

If a `BLOCK` or `REVIEW` rule names a tool and the field it checks is missing, the rule applies. So use the same argument names in your tools and policies.

An `ALLOW` rule replaces the risk score for that tool, so keep it narrow. For rules that need more logic, use Rego in `config/rego/`.

## Human approval

| Channel | Set up |
|---|---|
| Email | Set `APPROVAL_EMAIL_TO` and the `SMTP_*` values. The signed link opens a page with Approve and Deny. Opening it decides nothing |
| Slack | Set `SLACK_BOT_TOKEN` and `SLACK_APP_TOKEN`, then run `docker compose --profile slack up` |
| API | `POST /api/v1/review/{id}/decide` with the approver key |

If no channel is set up, reviews time out and the action does not run.

## Speed

A full check as the SDK makes it, including the database write and the OPA call:

| Load | p50 | p95 | p99 | Throughput |
|---|---|---|---|---|
| One call at a time | 17 ms | 30 ms | 34 ms | 53 calls/s |
| 20 at a time | 159 ms | 291 ms | 437 ms | 113 calls/s |

Measured in December 2026 on a 2019 laptop (Intel i7-9750H), with one API process and everything on the same machine in Docker. Run it yourself with `scripts/benchmark.py`.

## API

| Request | Key | Purpose |
|---|---|---|
| `POST /api/v1/evaluate` | Agent | Ask about an action |
| `GET /api/v1/review/{id}/result` | Agent | Check a review |
| `POST /api/v1/review/{id}/decide` | Approver | Approve or deny |
| `GET /api/v1/audit` | Approver | Read the audit log |
| `GET /api/v1/policies` | Agent | Read the policies |

Full reference: <http://localhost:8000/docs>

## Limits

- **It guards only what you wrap.** An agent that can reach a tool another way is not stopped.
- **Agents name themselves.** `agent_id` and `context` come from the caller, and all agents share one key. Don't rely on them against a hostile agent.
- **Patterns are not a SQL parser.** They catch common destructive statements, not every trick. Also limit the agent's database permissions.
- **The risk score is a simple fixed formula**, not a trained model.
- **Secrets are hidden by field name only.** A password inside a query is stored in the audit log.
- **Slack is tested without a real workspace.**
- **There are no database migrations yet.**

## Development

```bash
make install
make lint test    # no Docker needed
make e2e          # needs Docker
```

## License

[MIT](LICENSE)
