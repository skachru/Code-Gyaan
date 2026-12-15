
from codegyaan_agent import llm
from codegyaan_agent.graphs.self_correcting import build_full_agent
from codegyaan_agent.sandbox import LocalSandbox
from codegyaan_agent.schemas import CodeOutput, ReviewResult
from codegyaan_agent.llm import FAST, get_llm, structured
import os
from dotenv import load_dotenv

load_dotenv()
print("API key loaded" if (os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENROUTER_API_KEY")) else "API key NOT found: copy .env.example to .env")

llm = get_llm(FAST)

sandbox = LocalSandbox()
coder = structured(llm, CodeOutput)
reviewer = structured(llm, ReviewResult)
full_agent = build_full_agent(coder, reviewer, sandbox)

existing_code = """
def greet(name):
    print("Hello " + name)

greet("World")
"""
result = full_agent.invoke({
    "task": f"""Modify this existing code:
```python
{existing_code}
```

Changes requested:
- Add type hints
- Add a docstring
- Support an optional greeting parameter (default "Hello")
- Return the string instead of printing it
- Add tests that verify the output""",
    "rules": "",
    "attempts": 0,
    "max_attempts": 3,
})
print(f"Status: {result['status']} (attempts: {result['attempts']})")
print(f"Output: {result['execution_result']}")
print(f"\nModified code:\n{result['code']}")

legacy_code = """
import csv

def read_data(file):
    f = open(file)
    r = csv.reader(f)
    data = []
    for row in r:
        data.append(row)
    f.close()
    return data

d = read_data("test.csv")
print(d)
"""
MODERNIZE_RULES = """- Use context managers (with statement) for file handling
- Use pathlib.Path instead of string paths
- Use list comprehensions where appropriate
- Add proper error messages
- Use type hints everywhere"""
result = full_agent.invoke({
    "task": f"""Modernize this legacy code:
```python
{legacy_code}
```
Rewrite it following modern Python best practices. Create a small test CSV inline using io.StringIO for testing.""",
    "rules": MODERNIZE_RULES,
    "attempts": 0,
    "max_attempts": 3,
})
print(f"Status: {result['status']} (attempts: {result['attempts']})")
print(f"Output: {result['execution_result']}")
print(f"\nModernized code:\n{result['code']}")