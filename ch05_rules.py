from orion_agent.rules import list_rules
from orion_agent.rules import load_rules
from orion_agent.graphs import tool_agent
from orion_agent.llm import FAST, get_llm
from orion_agent.tools import basic_tools
from orion_agent.workspace import Workspace
from langchain_core.messages import HumanMessage
import os
from dotenv import load_dotenv

load_dotenv()
print("API key loaded" if os.getenv("OPENROUTER_API_KEY") else "API key NOT found: copy .env.example to .env")

llm = get_llm(FAST)
ws = Workspace(r"C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan")
tools = basic_tools(ws)

for rule in list_rules("C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan"):
    print(f"{rule.source:40} always={rule.always_apply!s:5} globs={rule.globs}")

SYSTEM_PROMPT = load_rules("C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan", "workspace/generated/data_processor.py")
print("\n" + SYSTEM_PROMPT)

agent = tool_agent.build_tool_agent(llm, tools, system_prompt=SYSTEM_PROMPT)
result = agent.invoke({"messages": [HumanMessage(content="""
Create a file 'generated/data_processor.py' with a DataProcessor class that:
- Takes a list of dictionaries in __init__
- Has filter_by(key, value) -> returns filtered list
- Has group_by(key) -> returns dict of grouped items
- Has summarize() -> returns count, keys present, sample row
""")]})
for msg in result["messages"]:
    if msg.type == "ai" and not msg.tool_calls:
        print(msg.content)