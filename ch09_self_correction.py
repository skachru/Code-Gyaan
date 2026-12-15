from codegyaan_agent.sandbox import LocalSandbox
from codegyaan_agent.graphs import tool_agent
from codegyaan_agent.llm import FAST, get_llm, structured
from codegyaan_agent.schemas import CodeOutput
from codegyaan_agent.tools import basic_tools
from codegyaan_agent.workspace import Workspace
import os
from dotenv import load_dotenv

load_dotenv()
print("API key loaded" if (os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENROUTER_API_KEY")) else "API key NOT found: copy .env.example to .env")


sandbox = LocalSandbox()
# Open codegyaan_agent/sandbox.py: isolated interpreter, scrubbed environment, temp cwd,
# and a timeout that returns a result instead of raising.

out = sandbox.run_python("import time; time.sleep(20)", timeout=3)
print(out)
print("ok:", out.ok, "timed_out:", out.timed_out)

from codegyaan_agent.graphs.self_correcting import AgentState

for name, kind in AgentState.__annotations__.items():
    print(f"  {name}: {kind}")

import inspect

from codegyaan_agent.graphs import self_correcting

print(inspect.getsource(self_correcting._generate_prompt))
print(inspect.getsource(self_correcting._make_nodes))

from codegyaan_agent.graphs.self_correcting import build_bugbot

llm = get_llm(FAST)

coder = structured(llm, CodeOutput)
bugbot = build_bugbot(coder, sandbox)
print("Self-correcting graph compiled")

result = bugbot.invoke({"task": "Print the first 10 Fibonacci numbers", "attempts": 0, "max_attempts": 3})
print(f"Status: {result['status']}")
print(f"Attempts: {result['attempts']}")
print(f"Explanation: {result['explanation']}")
print(f"Output: {result['execution_result']}")
print(f"Code:\n{result['code']}")

inputs = {
    "task": "Write the diffusers code to generate an image of a cat using the model 'CompVis/stable-diffusion-v1-4'",
    "attempts": 0,
    "max_attempts": 3,
}
for step in bugbot.stream(inputs):
    node_name, state = next(iter(step.items()))
    if node_name == "generate":
        print(f"[generate] Attempt {state.get('attempts', '?')}")
        print(f"  Code preview: {state['code'][:80]}...")
    elif node_name == "execute":
        if state.get("error"):
            print(f"[execute] FAILED: {state['error'][:100]}")
        else:
            print(f"[execute] SUCCESS: {state['execution_result'][:100]}")
    print()