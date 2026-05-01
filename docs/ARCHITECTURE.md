# Suraksha Architecture

## Overview

Suraksha is an AI agent trust layer that intercepts, evaluates, and governs actions taken by autonomous AI agents before they execute on real systems.

## System Architecture

```mermaid
flowchart TD
    A["AI Agent"]
    B["Suraksha SDK"]
    C["FastAPI Control Plane"]
    D["OPA Policy Engine"]
    E["PostgreSQL Audit Log"]
    F["Redis Cache"]
    G["Celery Workers"]
    H["Slack Bot"]

    A --> B
    B --> C
    C --> D
    D -->|Decision| C
    C --> E
    C --> F
    C --> G
    G --> H
```

## Components

### 1. SDK Layer
- **Guard Decorator**: Python decorator for protecting functions
- **Callback Handler**: LangChain integration for agent protection
- **Client**: HTTP client for communicating with control plane

### 2. Control Plane
- **FastAPI Server**: RESTful API for policy evaluation
- **Authentication**: Simple API key authentication
- **Rate Limiting**: Request throttling capabilities
- **Middleware**: Logging, timing, and error handling

### 3. Policy Engine
- **OPA Integration**: Open Policy Agent for rule evaluation
- **Risk Scoring**: Multi-factor risk assessment
- **Policy Management**: CRUD operations for policies
- **Decision Engine**: Allow/block/review logic

### 4. Data Layer
- **PostgreSQL**: Audit logs and policy storage
- **Redis**: Caching and session management
- **Migrations**: Database schema management

### 5. Workflow Engine
- **Celery**: Asynchronous task processing
- **Approval Workflows**: Human-in-the-loop processes
- **Slack Integration**: Notification and approval UI

## Data Flow

1. **Interception**: SDK intercepts tool calls from AI agents
2. **Evaluation**: Control plane evaluates against policies
3. **Decision**: Allow, block, or escalate for human review
4. **Execution**: Agent proceeds or waits for approval
5. **Audit**: All actions logged for compliance

## Security Model

### Defense in Depth
- **Input Validation**: Sanitize all inputs
- **Policy Enforcement**: Centralized policy engine
- **Audit Trail**: Complete action logging
- **Fail Safe**: Default to block on errors

### Risk Assessment Factors
- **Reversibility**: Can the action be undone?
- **Blast Radius**: Impact scope of the action
- **Environment**: Development vs production
- **Tool Category**: Read-only vs destructive
- **Temporal**: Business hours vs off-hours
- **Rate**: Frequency of similar actions

## Deployment Architecture

### Development
- Single Docker Compose setup
- Local PostgreSQL and Redis
- Debug logging enabled
- Hot reload for API server

### Production
- Multi-replica deployment
- Load balancer (Nginx)
- External managed databases
- Monitoring and alerting
- SSL termination

## Scaling Considerations

### Horizontal Scaling
- Stateless API servers
- Redis for shared state
- Database connection pooling
- Celery worker scaling

### Performance
- Sub-20ms decision latency
- Redis caching for policies
- Async/await throughout
- Connection pooling

### Reliability
- Health checks
- Graceful degradation
- Circuit breakers
- Retry logic with backoff
