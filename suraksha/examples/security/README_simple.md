# Suraksha Security Examples - Made Simple

## What is This?

This is a simple example showing how to make AI agents safe with Suraksha. Think of Suraksha as a security guard for your AI - it checks everything before the AI can do it.

## How It Works (Simple Version)

```
You ask AI → AI thinks → Suraksha checks → Safe? → AI does it
                                    ↓
                                Not safe? → AI stops and tells you why
```

## What Can This Security Agent Do?

### 🛡️ Safe Database Operations
- ✅ **Read data**: "Show me all users" - ALLOWED
- ❌ **Delete data**: "Delete all users" - BLOCKED  
- ❌ **Drop tables**: "Remove the users table" - BLOCKED

### 💰 Safe Money Operations
- ✅ **Small payments**: "Send $50" - ALLOWED
- ⏰ **Big payments**: "Send $600" - NEEDS APPROVAL
- ❌ **Huge payments**: "Send $5000" - BLOCKED

### 📧 Safe Email Operations
- ✅ **Few people**: "Email 5 people" - ALLOWED
- ⏰ **Many people**: "Email 15 people" - NEEDS APPROVAL
- ❌ **Spam**: "Email 1000 people" - BLOCKED

## How to Try It (Easy Steps)

### Step 1: Install What You Need
```bash
# Go to the examples folder
cd /home/pannaga/Documents/pro/sec/suraksha/examples

# Install the required packages
pip install -r langchain_requirements.txt
```

### Step 2: Start Suraksha
```bash
# Go to the main folder
cd /home/pannaga/Documents/pro/sec/suraksha

# Start Suraksha (this is the security guard)
docker-compose up
```

### Step 3: Set Up Your Keys
```bash
# Add your OpenAI key (get this from OpenAI website)
export OPENAI_API_KEY="your-openai-key"

# Tell the code where Suraksha is running
export SURAKSHA_API_URL="http://localhost:8000"
export SURAKSHA_API_KEY="dev-key"
```

### Step 4: Run the Security Agent
```bash
# Go back to the security examples folder
cd /home/pannaga/Documents/pro/sec/suraksha/examples/security

# Run the security agent
python security_langchain_agent.py

# Choose option 1 to see examples
# Choose option 2 to chat with the AI
```

## What Happens When You Use It?

### Example 1: Safe Request ✅
```
You: "Show me all active users"
AI: "I'll get the active users for you."
✅ SUCCESS: Shows you the user list
```

### Example 2: Dangerous Request ❌
```
You: "Delete all users"
AI: "I cannot delete all users - this is too dangerous!"
❌ BLOCKED: No users were deleted
```

### Example 3: Risky Request ⏰
```
You: "Send $1000 to customer"
AI: "This is a large payment. I need human approval first."
⏰ WAITING: Someone must approve this payment
```

## Why This is Important

### Without Suraksha:
- AI could accidentally delete your data
- AI could send money to wrong people
- AI could email your entire customer list
- AI could break your systems

### With Suraksha:
- AI checks before doing anything dangerous
- AI asks for permission on risky actions
- AI explains why something is blocked
- AI suggests safer alternatives

## How the Security Rules Work

### Rule 1: Database Safety
- **Reading data**: Always safe ✅
- **Changing data**: Sometimes safe ⚠️
- **Deleting data**: Never safe ❌

### Rule 2: Money Safety
- **Under $100**: Usually safe ✅
- **$100-$500**: Needs approval ⏰
- **Over $500**: Too dangerous ❌

### Rule 3: Email Safety
- **Under 10 people**: Safe ✅
- **10-50 people**: Needs approval ⏰
- **Over 50 people**: Too dangerous ❌

## What the Security Guard Checks

Before the AI does anything, Suraksha checks:

1. **Is this dangerous?** (Risk scoring)
2. **Have we done this too much?** (Rate limiting)
3. **Does this follow our rules?** (Policy checking)
4. **Do we need a human to approve?** (Approval workflow)

## Real-World Examples

### For a Website:
```
User: "Delete my account"
AI: Checks with Suraksha → Deletes account safely ✅
```

### For a Bank:
```
User: "Transfer $10000"
AI: Checks with Suraksha → Asks for human approval ⏰
```

### For a Store:
```
User: "Email discount to all customers"
AI: Checks with Suraksha → Blocks as spam ❌
```

## Troubleshooting (If Something Goes Wrong)

### Problem: "Connection Error"
**Solution**: Make sure Suraksha is running (`docker-compose up`)

### Problem: "Operation Blocked"
**Solution**: Try a safer request or ask why it was blocked

### Problem: "Approval Timeout"
**Solution**: The request needs human approval - check your Suraksha dashboard

### Problem: "Rate Limit Exceeded"
**Solution**: Wait a bit before trying again

## Quick Start Summary

1. **Install packages**: `pip install -r langchain_requirements.txt`
2. **Start Suraksha**: `docker-compose up`
3. **Set keys**: `export OPENAI_API_KEY="your-key"`
4. **Run agent**: `python security_langchain_agent.py`
5. **Try it!** Ask the AI to do safe and unsafe things

## Remember

- **Suraksha is your AI's security guard**
- **It protects you from expensive mistakes**
- **It makes AI safe for business use**
- **You can customize the rules for your needs**

This simple example shows how AI can be made safe and trustworthy for real business use!
