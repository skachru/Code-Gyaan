import inspect

from orion_agent.graphs import parallel, tool_agent
from orion_agent.llm import get_llm, FAST, structured
from orion_agent.schemas import CodeOutput, Plan
from orion_agent.tools import basic_tools
from orion_agent.workspace import Workspace
import os
from dotenv import load_dotenv

ws = Workspace(r"C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan")

snapshot = Workspace(ws.snapshot())  # the parallel demo works on a copy of the workspace
for name, kind in parallel.ParallelState.__annotations__.items():
    print(f"  {name}: {kind}")
print(inspect.getsource(parallel.add_to_list))
print(inspect.getsource(parallel.build_parallel_agent))

load_dotenv()
print("API key loaded" if os.getenv("OPENROUTER_API_KEY") else "API key NOT found: copy .env.example to .env")

llm = get_llm(FAST)
tools = basic_tools(ws)
#parallel_agent = tool_agent.build_tool_agent(llm, tools)
planner = structured(llm, Plan)
coder = llm.with_structured_output (CodeOutput)
parallel_agent = parallel.build_parallel_agent(planner,coder, ws)
result = parallel_agent.invoke({"feature_request": (
    "Add two features to the chatbot: "
    "1) A conversation export button in the sidebar that saves chat history as a .txt file. "
    "2) A model selector dropdown in the sidebar that lets users pick from 3 models. "
    "Update config.py with available models, chat.py to accept a model parameter, "
    "and app.py for the UI controls. Accept the API key from the sidebar as before, do not change it."
)})
print("=" * 60)
print(f"  {len(result['generated_code'])} files generated in parallel")
print("=" * 60)
for item in result["generated_code"]:
    print(f"\n--- {item['filepath']} ---")
    print(f"  {item['explanation'][:120]}")
    print(item["code"][:300])
    if len(item["code"]) > 300:
        print("  ...")

from orion_agent.graphs.orchestrator import run_tests
from orion_agent.sandbox import LocalSandbox

for item in result["generated_code"]:
    snapshot.write(item["filepath"], item["code"])
    print(f"  Applied: {item['filepath']}")
output, ok = run_tests(snapshot, LocalSandbox(), [i["filepath"] for i in result["generated_code"]])
print("\nTests:", "PASS" if ok else "FAIL")
print(output)