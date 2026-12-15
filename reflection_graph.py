from codegyaan_agent.sandbox import LocalSandbox
from codegyaan_agent.llm import FAST, get_llm, structured
import os
from dotenv import load_dotenv
from codegyaan_agent.schemas import CodeOutput, ReviewResult
from codegyaan_agent.graphs import self_correcting
from codegyaan_agent.graphs.self_correcting import build_full_agent

load_dotenv()
print("API key loaded" if (os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENROUTER_API_KEY")) else "API key NOT found: copy .env.example to .env")

llm = get_llm(FAST)

reviewer = structured(llm, ReviewResult)
test_code = "x = [1,2,3]\nfor i in x:\n  print(i)"
review = reviewer.invoke(f"Review this Python code for quality (type hints, naming, PEP 8, efficiency):\n\n{test_code}")
print(f"Approved: {review.approved}")
print(f"Feedback: {review.feedback}")

import inspect

from codegyaan_agent.graphs import self_correcting

for name, kind in self_correcting.FullAgentState.__annotations__.items():
    print(f"  {name}: {kind}")
print(inspect.getsource(self_correcting.build_full_agent))

sandbox = LocalSandbox()
coder = structured(llm, CodeOutput)
full_agent = build_full_agent(coder, reviewer, sandbox)
result = full_agent.invoke({
    "task": "Write a function to find all prime numbers up to n using the Sieve of Eratosthenes. Test it by printing primes up to 50.",
    "rules": "",
    "attempts": 0,
    "max_attempts": 3,
})
print(f"Status: {result['status']} (after {result['attempts']} attempt(s))")
print(f"Output: {result['execution_result']}")
print(f"\nCode:\n{result['code']}")

for step in full_agent.stream({
    "task": "Create a dataclass called 'Point' with x,y coordinates. Add methods for distance_to(other), midpoint(other), and __str__. Test with Point(3,4) and Point(0,0).",
    "rules": "",
    "attempts": 0,
    "max_attempts": 3,
}):
    node_name, state = next(iter(step.items()))
    if node_name == "generate":
        print(f"[generate] Attempt {state.get('attempts', '?')}: {state.get('explanation', '')[:100]}")
    elif node_name == "execute":
        if state.get("error"):
            print(f"[execute] FAILED: {state['error'][:150]}")
        else:
            print(f"[execute] OK: {state['execution_result'][:150]}")
    elif node_name == "review":
        print(f"[review] {state.get('status', '')}: {state.get('review_feedback', '')[:150]}")
    print()