from orion_agent.lesson import print_messages
from orion_agent.search import repo_map, search_codebase
from orion_agent.llm import FAST, get_llm
from orion_agent.workspace import Workspace

ws = Workspace(r"C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan")

for match in ws.grep("stream"):
    print(f"{match.path}:{match.line}: {match.text}")
print()
print(repo_map(ws))
print()
print(search_codebase(ws, "streaming chat response"))

from langchain_core.messages import HumanMessage

from orion_agent.graphs.tool_agent import build_tool_agent
from orion_agent.sandbox import LocalSandbox
from orion_agent.tools import make_tools

import os
from dotenv import load_dotenv
load_dotenv()

print("API key loaded" if os.getenv("OPENROUTER_API_KEY") else "API key NOT found: copy .env.example to .env")
llm = get_llm(FAST)


tools = make_tools(ws, LocalSandbox())
searcher = build_tool_agent(llm, [tools["grep_files"], tools["glob_files"], tools["read_file"]])
result = searcher.invoke({"messages": [HumanMessage(content=(
    "How does the streaming response work in this project? Name the file and the function, in brief."
))]})
print_messages(result["messages"], width=160)