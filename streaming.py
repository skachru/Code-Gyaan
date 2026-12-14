from langchain_core.messages import HumanMessage
from langchain_core.messages import SystemMessage
from orion_agent.rules import load_rules
from orion_agent.graphs import tool_agent
from orion_agent.llm import FAST, get_llm
from orion_agent.tools import basic_tools
from orion_agent.workspace import Workspace
import asyncio

import os
from dotenv import load_dotenv

load_dotenv()
print("API key loaded" if os.getenv("OPENROUTER_API_KEY") else "API key NOT found: copy .env.example to .env")
SYSTEM_PROMPT = load_rules("C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan", "workspace/generated/")
llm = get_llm(FAST)
ws = Workspace(r"C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan")
tools = basic_tools(ws)
agent = tool_agent.build_tool_agent(llm, tools, system_prompt=SYSTEM_PROMPT)
async def stream_agent(user_message: str) -> None:
#    inputs = {"messages": [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_message)]}
    inputs = {"messages": [HumanMessage(content=user_message)]}
    async for event in agent.astream_events(inputs, version="v2"):
        if event["event"] == "on_chat_model_stream":
            chunk = event["data"]["chunk"]
            if chunk.content:
                print(chunk.content, end="", flush=True)
        elif event["event"] == "on_tool_start":
            print(f"\n--- calling tool: {event['name']} ---")
        elif event["event"] == "on_tool_end":
            print("--- tool done ---\n")


asyncio.run(stream_agent("List files in the 'generated' directory and read calculator.py"))
