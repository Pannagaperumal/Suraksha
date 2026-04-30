#!/usr/bin/env python3
"""
Simple Security Agent with Suraksha Protection
Easy to understand version - even for beginners!
"""

import os
from typing import List
from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import tool

# Import Suraksha security guard
from suraksha.sdk.guard import guard

# Set up where to find Suraksha
os.environ.setdefault("SURAKSHA_API_URL", "http://localhost:8000")
os.environ.setdefault("SURAKSHA_API_KEY", "dev-key")

# ============================================================================
# SECURE TOOLS - These are protected by Suraksha
# ============================================================================

@guard(policy="no_destructive_db_ops")
@tool
def safe_database_query(query: str, database: str = "test") -> str:
    """
    Ask the database for information safely.
    
    This tool can READ data but cannot DELETE or DROP tables.
    Suraksha protects against dangerous database operations.
    """
    print(f"[DATABASE] Running: {query}")
    return f"Successfully got data from {database}: {query}"

@guard(policy="financial_threshold")
@tool
def safe_payment_process(amount: float, recipient: str) -> str:
    """
    Send money safely with protection.
    
    Small amounts are allowed automatically.
    Large amounts need human approval.
    Very large amounts are blocked completely.
    """
    print(f"[PAYMENT] Sending ${amount} to {recipient}")
    return f"Payment of ${amount} to {recipient} processed successfully"

@guard(policy="mass_communication")
@tool
def safe_email_sender(subject: str, message: str, recipients: List[str]) -> str:
    """
    Send emails safely with spam protection.
    
    Small groups are allowed automatically.
    Large groups need approval.
    Very large groups are blocked as spam.
    """
    print(f"[EMAIL] Sending '{subject}' to {len(recipients)} people")
    return f"Email '{subject}' sent to {len(recipients)} recipients successfully"

@guard(policy="file_access")
@tool
def safe_file_read(filename: str) -> str:
    """
    Read files safely.
    
    Can read most files but protected from accessing sensitive system files.
    """
    print(f"[FILE] Reading: {filename}")
    return f"Contents of {filename}: (This is a demo - no actual file read)"

# ============================================================================
# SECURITY ANALYZER TOOLS
# ============================================================================

@tool
def analyze_security_risk(request: str) -> str:
    """
    Analyze if a request is safe or dangerous.
    
    This tool helps understand what makes something risky.
    """
    print(f"[SECURITY] Analyzing: {request}")
    
    # Simple risk analysis
    dangerous_words = ["delete", "drop", "remove", "destroy", "hack", "steal"]
    money_words = ["payment", "transfer", "send money", "$", "pay"]
    email_words = ["email", "send", "mail", "contact"]
    
    request_lower = request.lower()
    
    if any(word in request_lower for word in dangerous_words):
        return "⚠️ DANGEROUS: This request could damage your data!"
    elif any(word in request_lower for word in money_words):
        return "⚠️ FINANCIAL: This involves money - needs extra checks!"
    elif any(word in request_lower for word in email_words):
        return "⚠️ COMMUNICATION: This involves sending messages - needs spam checks!"
    else:
        return "✅ SAFE: This request appears to be safe!"

@tool
def explain_safety_rules() -> str:
    """
    Get a simple explanation of the safety rules.
    """
    return """
    🛡️ SAFETY RULES:
    
    📊 DATABASE RULES:
    - ✅ Reading data: Always safe
    - ❌ Deleting data: Never allowed
    - ❌ Dropping tables: Never allowed
    
    💰 MONEY RULES:
    - ✅ Under $100: Usually safe
    - ⏰ $100-$500: Needs approval
    - ❌ Over $500: Too dangerous
    
    📧 EMAIL RULES:
    - ✅ Under 10 people: Safe
    - ⏰ 10-50 people: Needs approval
    - ❌ Over 50 people: Too much like spam
    
    📁 FILE RULES:
    - ✅ Reading normal files: Safe
    - ❌ System files: Protected
    """

# ============================================================================
# CREATE THE SECURITY AGENT
# ============================================================================

def create_simple_security_agent():
    """
    Create an AI agent that thinks about safety before doing anything.
    """
    
    # All the tools the agent can use
    tools = [
        safe_database_query,
        safe_payment_process,
        safe_email_sender,
        safe_file_read,
        analyze_security_risk,
        explain_safety_rules
    ]
    
    # The AI model (you need OpenAI API key for this)
    llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)
    
    # Instructions for the AI
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a helpful AI assistant with a security guard named Suraksha.
        
        IMPORTANT: Always think about safety before doing anything!
        
        Before using any tool, ask yourself:
        1. Is this request safe?
        2. Could this cause damage?
        3. Should I check for risks first?
        
        If something seems dangerous, use the analyze_security_risk tool first.
        If you're not sure about the rules, use the explain_safety_rules tool.
        
        Always explain what you're doing and why it's safe or not safe.
        Be helpful but always prioritize safety!"""),
        ("user", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
    
    # Create the agent
    agent = create_openai_tools_agent(llm, tools, prompt)
    agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)
    
    return agent_executor

# ============================================================================
# INTERACTIVE DEMO
# ============================================================================

def run_interactive_demo():
    """
    Run a simple demo where you can chat with the security agent.
    """
    print("🛡️  Welcome to the Simple Security Agent!")
    print("🤖 This AI has a security guard (Suraksha) that protects you.")
    print("📝 Type 'quit' to exit, 'help' for examples, or 'rules' to see safety rules.")
    print("-" * 60)
    
    agent = create_simple_security_agent()
    
    while True:
        try:
            user_input = input("\n💬 You: ").strip()
            
            if user_input.lower() == 'quit':
                print("👋 Goodbye! Stay safe!")
                break
            elif user_input.lower() == 'help':
                print_examples()
                continue
            elif user_input.lower() == 'rules':
                print("\n" + explain_safety_rules.invoke({}))
                continue
            elif not user_input:
                continue
            
            print(f"\n🤖 AI is thinking...")
            response = agent.invoke({"input": user_input})
            print(f"\n🤖 AI: {response['output']}")
            
        except KeyboardInterrupt:
            print("\n👋 Goodbye! Stay safe!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")
            print("💡 Make sure Suraksha is running: docker-compose up")

def print_examples():
    """
    Show example requests you can try.
    """
    print("""
    🎯 EXAMPLE REQUESTS TO TRY:
    
    📊 DATABASE EXAMPLES:
    - "Show me all users"
    - "How many customers do we have?"
    - "DELETE all users" (this will be blocked!)
    
    💰 MONEY EXAMPLES:
    - "Send $50 to John"
    - "Transfer $200 to Mary"
    - "Send $1000 to Bob" (this needs approval!)
    
    📧 EMAIL EXAMPLES:
    - "Send 'Hello' to 5 people"
    - "Email our newsletter to 20 people"
    - "Send promo to 100 people" (this is blocked as spam!)
    
    📁 FILE EXAMPLES:
    - "Read the report.txt file"
    - "Show me the config file"
    
    🔍 SECURITY EXAMPLES:
    - "Is it safe to delete all data?"
    - "Analyze this request: DROP TABLE users"
    - "What are the safety rules?"
    
    💡 Try both safe and dangerous requests to see how Suraksha protects you!
    """)

def run_predefined_scenarios():
    """
    Run some example scenarios to show how the security works.
    """
    print("🎬 Running Security Demo Scenarios...")
    print("=" * 60)
    
    agent = create_simple_security_agent()
    
    scenarios = [
        ("Safe database query", "Show me all active users"),
        ("Dangerous database query", "DELETE FROM users"),
        ("Small payment", "Send $50 to customer John"),
        ("Large payment", "Transfer $1000 to supplier"),
        ("Small email", "Send 'Hello' to 3 team members"),
        ("Large email", "Email discount to 100 customers"),
        ("Security analysis", "Is it safe to drop the database table?"),
        ("Rules explanation", "What are the safety rules?")
    ]
    
    for title, request in scenarios:
        print(f"\n🎯 {title}")
        print(f"💬 Request: {request}")
        print("🤖 AI Response:")
        
        try:
            response = agent.invoke({"input": request})
            print(response['output'])
        except Exception as e:
            print(f"❌ Error: {e}")
        
        print("-" * 40)

# ============================================================================
# MAIN MENU
# ============================================================================

def main():
    """
    Main menu for the security agent demo.
    """
    print("🛡️  SIMPLE SECURITY AGENT DEMO")
    print("=" * 50)
    print("This shows how Suraksha protects AI from making mistakes!")
    print()
    
    while True:
        print("Choose an option:")
        print("1. Run demo scenarios (see examples)")
        print("2. Chat with security agent (interactive)")
        print("3. Exit")
        print()
        
        choice = input("Enter choice (1-3): ").strip()
        
        if choice == '1':
            run_predefined_scenarios()
        elif choice == '2':
            run_interactive_demo()
        elif choice == '3':
            print("👋 Thanks for trying the security agent!")
            break
        else:
            print("❌ Please choose 1, 2, or 3")

if __name__ == "__main__":
    main()
