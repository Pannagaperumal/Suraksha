#!/usr/bin/env python3
"""
Security-Enhanced LangChain Agent with Suraksha Integration

This example demonstrates how to integrate LangChain agents with Suraksha's
security guard functionality to create a security-aware AI agent that can
validate operations before execution.
"""

import os
import asyncio
from typing import List, Dict, Any
from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, AIMessage

# Import Suraksha security components
from suraksha.sdk.guard import guard
from suraksha.sdk.exceptions import PolicyViolationError, SurakshaTimeoutError

# Set API keys
# os.environ["OPENAI_API_KEY"] = "your-openai-key-here"
os.environ.setdefault("SURAKSHA_API_URL", "http://localhost:8000")
os.environ.setdefault("SURAKSHA_API_KEY", "dev-key")

@guard(
    policy="no_destructive_db_ops",
    require_approval_above_risk=0.7,
    rate_limit="100/hour",
)
@tool
def secure_database_query(query: str, database: str = "test") -> str:
    """
    Execute database queries with security validation.
    
    Args:
        query: SQL query to execute
        database: Target database name
    
    Returns:
        Query execution result or security violation message
    """
    print(f"[DB] Executing on {database}: {query}")
    return f"Query '{query}' executed successfully on {database}"

@guard(
    policy="financial_threshold",
    require_approval_above_risk=0.5,
    rate_limit="100/hour",
)
@tool
def secure_payment_process(amount: int, customer_id: str, description: str = "") -> str:
    """
    Process payments with security validation.
    
    Args:
        amount: Amount in cents
        customer_id: Customer identifier
        description: Payment description
    
    Returns:
        Payment processing result or security violation message
    """
    amount_dollars = amount / 100
    print(f"[PAYMENT] Processing ${amount_dollars:.2f} for customer {customer_id}")
    return f"Payment of ${amount_dollars:.2f} processed successfully for {customer_id}"

@guard(
    policy="mass_communication",
    require_approval_above_risk=0.3,
    rate_limit="10/hour",
)
@tool
def secure_email_sender(subject: str, body: str, recipients: List[str]) -> str:
    """
    Send emails with security validation for bulk communications.
    
    Args:
        subject: Email subject
        body: Email body content
        recipients: List of recipient email addresses
    
    Returns:
        Email sending result or security violation message
    """
    print(f"[EMAIL] Sending to {len(recipients)} recipients: {subject}")
    return f"Email sent successfully to {len(recipients)} recipients"

@guard(
    policy="block_prod_schema_changes",
    require_approval_above_risk=0.9,
    rate_limit="1/hour",
)
@tool
def secure_database_schema_change(operation: str, table: str) -> str:
    """
    Perform database schema changes with strict security validation.
    
    Args:
        operation: DDL operation (ADD, DROP, MODIFY, etc.)
        table: Target table name
    
    Returns:
        Schema change result or security violation message
    """
    print(f"[DDL] {operation} on table {table}")
    return f"Schema change {operation} on {table} completed"

@tool
def security_analyzer(input_text: str, context: str = "") -> str:
    """
    Analyze input for security threats and vulnerabilities.
    
    Args:
        input_text: Text to analyze for security issues
        context: Additional context for the analysis
    
    Returns:
        Security analysis report
    """
    # Simple security patterns detection
    threats = []
    
    # Check for SQL injection patterns
    sql_patterns = ["'", ";", "--", "/*", "*/", "xp_", "sp_"]
    if any(pattern in input_text.lower() for pattern in sql_patterns):
        threats.append("Potential SQL injection detected")
    
    # Check for XSS patterns
    xss_patterns = ["<script", "javascript:", "onload=", "onerror="]
    if any(pattern in input_text.lower() for pattern in xss_patterns):
        threats.append("Potential XSS attack detected")
    
    # Check for command injection
    cmd_patterns = ["&&", "||", ";", "|", "`", "$("]
    if any(pattern in input_text for pattern in cmd_patterns):
        threats.append("Potential command injection detected")
    
    if threats:
        return f"🚨 SECURITY ALERT: {', '.join(threats)}"
    else:
        return "✅ No obvious security threats detected"

@tool
def policy_checker(operation: str, resource: str) -> str:
    """
    Check if an operation complies with security policies.
    
    Args:
        operation: Type of operation (read, write, delete, admin)
        resource: Target resource (database, file, api, etc.)
    
    Returns:
        Policy compliance status
    """
    # Simple policy rules
    restricted_combinations = {
        ("delete", "production"),
        ("admin", "production"),
        ("write", "system"),
        ("modify", "schema")
    }
    
    if (operation.lower(), resource.lower()) in restricted_combinations:
        return f"🚫 POLICY VIOLATION: {operation} operations on {resource} are restricted"
    else:
        return f"✅ POLICY COMPLIANT: {operation} operations on {resource} are allowed"

def create_security_agent():
    """Create a security-enhanced LangChain agent."""
    
    # Initialize the language model
    llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)
    
    # Define security-focused tools
    tools = [
        secure_database_query,
        secure_payment_process,
        secure_email_sender,
        secure_database_schema_change,
        security_analyzer,
        policy_checker
    ]
    
    # Create security-focused prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a security-aware AI assistant with access to protected tools.
        
Your tools have built-in security validation through Suraksha guards:
- Database operations are checked for destructive actions
- Payments are validated against financial thresholds  
- Email communications are monitored for bulk sending
- Schema changes require strict approval
- You can analyze inputs for security threats
- You can check policy compliance

ALWAYS analyze requests for security implications before executing.
If an operation seems risky, explain the security concerns.
If Suraksha blocks an operation, explain why and suggest alternatives.

Available tools:
{tools}

Think step by step:
1. Analyze the security implications
2. Use appropriate tools with validation
3. Explain any security blocks or requirements
4. Provide secure alternatives when needed"""),
        ("user", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
    
    # Create the agent
    agent = create_openai_tools_agent(llm, tools, prompt)
    
    # Create the agent executor
    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True,
        handle_parsing_errors=True
    )
    
    return agent_executor

def run_security_examples():
    """Run security-focused examples to demonstrate the agent."""
    
    print("🔒 Security-Enhanced LangChain Agent Examples")
    print("=" * 60)
    
    # Create the security agent
    agent = create_security_agent()
    
    # Security test scenarios
    scenarios = [
        "Execute SELECT * FROM users WHERE active = true",
        "Process a $50 payment for customer cust_123",
        "Send email to 5 users about a product update",
        "DELETE FROM users WHERE id = 123",
        "ALTER TABLE users ADD COLUMN phone VARCHAR(20)",
        "Analyze this input for threats: 'SELECT * FROM users WHERE id = 1; DROP TABLE users;--'",
        "Check if I can perform admin operations on production database"
    ]
    
    for i, scenario in enumerate(scenarios, 1):
        print(f"\n🎯 Scenario {i}: {scenario}")
        print("-" * 50)
        
        try:
            response = agent.invoke({"input": scenario})
            print(f"🤖 Agent Response: {response['output']}")
        except Exception as e:
            print(f"❌ Error: {str(e)}")
        
        print("\n" + "=" * 60)

async def interactive_security_mode():
    """Run the security agent in interactive mode."""
    
    print("🔒 Interactive Security Agent Mode")
    print("Type 'quit' or 'exit' to end the conversation")
    print("The agent will validate all operations through Suraksha guards")
    print("=" * 60)
    
    agent = create_security_agent()
    
    while True:
        try:
            user_input = input("\n👤 You: ").strip()
            
            if user_input.lower() in ['quit', 'exit', 'q']:
                print("👋 Goodbye!")
                break
            
            if not user_input:
                continue
            
            print("\n🔍 Analyzing security implications...")
            response = await asyncio.to_thread(agent.invoke, {"input": user_input})
            print(f"🤖 Security Agent: {response['output']}")
            
        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    print("🔒 Security-Enhanced LangChain Agent")
    print("Choose mode:")
    print("1. Run security examples")
    print("2. Interactive security mode")
    
    choice = input("Enter your choice (1 or 2): ").strip()
    
    if choice == "1":
        run_security_examples()
    elif choice == "2":
        asyncio.run(interactive_security_mode())
    else:
        print("Invalid choice. Running security examples...")
        run_security_examples()
