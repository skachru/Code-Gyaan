import inspect
from orion_agent.graphs import tool_agent
from orion_agent.llm import FAST, get_llm
from orion_agent.tools import basic_tools
from langchain_core.messages import HumanMessage
import os
from dotenv import load_dotenv
from orion_agent.workspace import Workspace

load_dotenv()
print("API key loaded" if os.getenv("OPENROUTER_API_KEY") else "API key NOT found: copy .env.example to .env")

llm = get_llm(FAST)
ws = Workspace(r"C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan")
tools = basic_tools(ws)

llm_with_tools = llm.bind_tools(tools)
response = llm_with_tools.invoke("What files are in the current directory?")
print("Content:", response.content)
print("Tool calls:", response.tool_calls)

# Two nodes: agent and tools. One conditional edge: tool_calls or done.
print(inspect.getsource(tool_agent.build_tool_agent))
agent = tool_agent.build_tool_agent(llm, tools)
print("Graph compiled")


result = agent.invoke({"messages": [HumanMessage(content="""
Create a Python file called 'generated/calculator.py' with a Calculator class that has:
- add, subtract, multiply, divide methods
- A history list that tracks all operations
- A get_history method that returns the history

Write the file using the write_file tool.
""")]})
#print_messages(result["messages"])
print(result["messages"][-1].content)



