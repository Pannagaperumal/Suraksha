# Security-Enhanced LangChain Agent with Suraksha Integration

This example demonstrates how to integrate LangChain agents with Suraksha's security guard framework to create a security-aware AI agent that validates operations before execution.

## Architecture Overview

```
User Request → LangChain Agent → Security Analysis → Suraksha Guard → Tool Execution
                      ↓                    ↓              ↓
               Natural Language    Security Policy    Protected Function
               Understanding       Validation        with Guard Decorator
```

## Key Features

### 🔒 Security Integration
- **Suraksha Guard Decorators**: All critical operations are protected with `@guard` decorators
- **Policy-Based Access Control**: Operations are validated against security policies
- **Risk Assessment**: Automatic risk scoring for operations
- **Approval Workflows**: High-risk operations require approval

### 🛡️ Security Tools
1. **Secure Database Query**: Protected SQL operations with destructive query detection
2. **Secure Payment Processing**: Financial operations with threshold validation
3. **Secure Email Sender**: Bulk communication monitoring
4. **Secure Schema Changes**: Strict DDL operation controls
5. **Security Analyzer**: Input threat detection
6. **Policy Checker**: Operation compliance validation

### 🤖 Agent Capabilities
- Understands natural language security requests
- Automatically applies security validation
- Explains security blocks and violations
- Suggests secure alternatives
- Provides step-by-step security reasoning

## Installation & Setup

1. **Install Dependencies**:
```bash
cd /home/pannaga/Documents/pro/sec/suraksha/examples
pip install -r langchain_requirements.txt
```

2. **Start Suraksha Control Plane**:
```bash
cd /home/pannaga/Documents/pro/sec/suraksha
docker-compose up
```

3. **Set Environment Variables**:
```bash
export OPENAI_API_KEY="your-openai-key"
export SURAKSHA_API_URL="http://localhost:8000"
export SURAKSHA_API_KEY="dev-key"
```

## Usage Examples

### Run Security Scenarios
```bash
python security_langchain_agent.py
# Choose option 1
```

### Interactive Security Mode
```bash
python security_langchain_agent.py
# Choose option 2
```

## Security Policy Examples

### Database Operations
```python
@guard(
    policy="no_destructive_db_ops",
    require_approval_above_risk=0.7,
    rate_limit="100/hour",
)
def secure_database_query(query: str, database: str = "test"):
    # Protected database operations
```

**Behavior**:
- ✅ `SELECT * FROM users` → Allowed
- ❌ `DELETE FROM users` → Blocked
- ❌ `DROP TABLE users` → Blocked

### Payment Processing
```python
@guard(
    policy="financial_threshold",
    require_approval_above_risk=0.5,
    rate_limit="100/hour",
)
def secure_payment_process(amount: int, customer_id: str):
    # Protected payment operations
```

**Behavior**:
- ✅ `$50 payment` → Allowed
- ⏰ `$600 payment` → Requires approval (times out)
- ❌ `$5000 payment` → Blocked

### Email Communications
```python
@guard(
    policy="mass_communication",
    require_approval_above_risk=0.3,
    rate_limit="10/hour",
)
def secure_email_sender(subject: str, body: str, recipients: List[str]):
    # Protected email operations
```

**Behavior**:
- ✅ `5 recipients` → Allowed
- ⏰ `15 recipients` → Requires approval (times out)
- ❌ `1000 recipients` → Blocked

## Example Conversations

### Safe Operation
```
👤 You: Execute SELECT * FROM users WHERE active = true
🤖 Security Agent: I'll execute this safe SELECT query on the database.
[DB] Executing on test: SELECT * FROM users WHERE active = true
✅ Query executed successfully
```

### Blocked Operation
```
👤 You: DELETE FROM users WHERE id = 123
🤖 Security Agent: I cannot execute this DELETE operation as it violates the no_destructive_db_ops policy.
❌ Policy violation blocked the call
```

### Security Analysis
```
👤 You: Analyze this input for threats: 'SELECT * FROM users; DROP TABLE users;--'
🤖 Security Agent: 🚨 SECURITY ALERT: Potential SQL injection detected
```

## Security Flow

1. **Input Analysis**: Agent analyzes user request for security implications
2. **Tool Selection**: Chooses appropriate security-protected tool
3. **Guard Validation**: Suraksha guard evaluates the operation against policies
4. **Execution Decision**: 
   - ✅ Allow if compliant
   - ⏰ Request approval if risky
   - ❌ Block if violation
5. **Response**: Agent explains the security decision and reasoning

## Custom Security Policies

### Adding New Policies
1. Define policy in Suraksha control plane
2. Apply `@guard` decorator to tools
3. Configure risk thresholds and rate limits

```python
@guard(
    policy="custom_api_access",
    require_approval_above_risk=0.4,
    rate_limit="50/hour",
)
@tool
def secure_api_call(endpoint: str, method: str):
    # Custom protected API operations
```

### Policy Configuration
- **Risk Thresholds**: 0.0 (low risk) to 1.0 (high risk)
- **Rate Limits**: Operations per time period
- **Approval Workflows**: Manual approval for high-risk operations

## Security Monitoring

### Logging
All security events are logged:
- Operation attempts
- Policy violations
- Approval requests
- Risk assessments

### Audit Trail
- User who initiated the operation
- Timestamp of the request
- Security policy applied
- Decision made (allow/block/approve)

## Best Practices

### For Developers
1. **Always use guards** on critical operations
2. **Provide clear tool descriptions** for security context
3. **Implement proper error handling** for security violations
4. **Use principle of least privilege** in policy design

### For Users
1. **Be specific** in your requests to avoid ambiguity
2. **Understand security constraints** before making requests
3. **Use secure alternatives** when operations are blocked
4. **Monitor approval workflows** for high-risk operations

## Troubleshooting

### Common Issues
1. **Suraksha Connection Error**: Ensure control plane is running
2. **Policy Violation**: Check if operation complies with security policies
3. **Approval Timeout**: High-risk operations may need manual approval
4. **Rate Limit Exceeded**: Wait for rate limit to reset

### Debug Mode
Enable verbose logging to see security decisions:
```python
agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True,  # Shows security reasoning
    handle_parsing_errors=True
)
```

## Integration Examples

### Web Application Integration
```python
# FastAPI endpoint with security agent
@app.post("/secure-query")
async def secure_query_endpoint(query: str):
    agent = create_security_agent()
    response = await asyncio.to_thread(agent.invoke, {"input": query})
    return {"result": response["output"]}
```

### CLI Tool Integration
```python
# Command-line tool with security validation
def main():
    agent = create_security_agent()
    user_command = " ".join(sys.argv[1:])
    response = agent.invoke({"input": user_command})
    print(response["output"])
```

## Next Steps

- **Custom Policies**: Create domain-specific security policies
- **Advanced Threat Detection**: Integrate with security scanners
- **Multi-Agent Security**: Coordinate multiple security agents
- **Real-time Monitoring**: Add dashboard for security events
- **Compliance Reporting**: Generate security compliance reports

This security-enhanced agent demonstrates how AI can be made security-aware by integrating with robust policy enforcement frameworks like Suraksha.
