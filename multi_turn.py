from paths import get_workspace
from langchain_core.messages import HumanMessage
from langchain_core.messages import SystemMessage
from codegyaan_agent.graphs import tool_agent
from codegyaan_agent.lesson import print_file, print_messages
from codegyaan_agent.llm import FAST, get_llm
from codegyaan_agent.workspace import Workspace
from codegyaan_agent.tools import basic_tools

import os
from dotenv import load_dotenv

load_dotenv()
print("API key loaded" if (os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENROUTER_API_KEY")) else "API key NOT found: copy .env.example to .env")

messages = [
#    SystemMessage(content=SYSTEM_PROMPT),
    HumanMessage(content="Create 'generated/logger.py' with a SimpleLogger class that writes timestamped messages to a log file."),
]
llm = get_llm(FAST)
ws = get_workspace()
tools = basic_tools(ws)
agent = tool_agent.build_tool_agent(llm, tools)
result = agent.invoke({"messages": messages})
messages = result["messages"]
print("=== Turn 1 complete ===")
print(ws.read("generated/logger.py")[:300])

messages.append(HumanMessage(content="""
Now read the logger.py file and add these features:
- Log levels: INFO, WARNING, ERROR
- A method to filter logs by level
Write the updated file.
"""))
result = agent.invoke({"messages": messages})
print("=== Turn 2 complete ===")
print_file(ws, "generated/logger.py")

result = agent.invoke({"messages": [
#    SystemMessage(content=SYSTEM_PROMPT),
    HumanMessage(content="Read generated/calculator.py, then create generated/test_calculator.py with pytest tests for all methods."),
]})
print_messages(result["messages"], width=100)