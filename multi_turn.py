from langchain_core.messages import HumanMessage
from langchain_core.messages import SystemMessage
from orion_agent.graphs import tool_agent
from orion_agent.lesson import print_file, print_messages
from orion_agent.llm import FAST, get_llm
from orion_agent.workspace import Workspace
from orion_agent.tools import basic_tools

import os
from dotenv import load_dotenv

load_dotenv()
print("API key loaded" if os.getenv("OPENROUTER_API_KEY") else "API key NOT found: copy .env.example to .env")

messages = [
#    SystemMessage(content=SYSTEM_PROMPT),
    HumanMessage(content="Create 'generated/logger.py' with a SimpleLogger class that writes timestamped messages to a log file."),
]
llm = get_llm(FAST)
ws = Workspace(r"C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan")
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