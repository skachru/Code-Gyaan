from paths import ROOT
# .cursor/rules/python.mdc applies to every .py file. .cursor/rules/tests.mdc applies only to test files.
from codegyaan_agent.graphs.self_correcting import build_full_agent
from codegyaan_agent.lesson import print_messages
from codegyaan_agent.rules import load_rules
from langchain_core.messages import HumanMessage
from codegyaan_agent.graphs.tool_agent import build_tool_agent
from codegyaan_agent.llm import FAST, get_llm, structured
from codegyaan_agent.sandbox import LocalSandbox

import os
from dotenv import load_dotenv

from codegyaan_agent.schemas import CodeOutput, ReviewResult

load_dotenv()
print("API key loaded" if (os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENROUTER_API_KEY")) else "API key NOT found: copy .env.example to .env")

llm = get_llm(FAST)



app_rules = load_rules(ROOT, "workspace/app.py")
print("app rules ----\n"+app_rules)
test_rules = load_rules(ROOT, "workspace/tests/test_sort.py")
print("test rules ----\n"+test_rules)
print("rules for app.py mention tests.mdc:", "tests.mdc" in app_rules)
print("rules for tests/test_sort.py mention tests.mdc:", "tests.mdc" in test_rules)

sandbox = LocalSandbox()
coder = structured(llm, CodeOutput)
reviewer = structured(llm, ReviewResult)
full_agent = build_full_agent(coder, reviewer, sandbox)

result_with_rules = full_agent.invoke({
    "task": "Write a function to sort a list of dictionaries by a given key. Test with sample data.",
    "rules": test_rules,
    "attempts": 0,
    "max_attempts": 3,
})
print("=== With the test-file rules ===")
print(result_with_rules["code"])

from codegyaan_agent.schemas import CodeOutput
from codegyaan_agent.skills import load_skills, make_read_skill_tool, skills_catalog

skills = load_skills(ROOT)
print("skills ===== ", skills)
#print(skills)
print("catalog ===\n"+skills_catalog(skills))
# The agent sees only these lines. It loads a body when a description matches.


skill_agent = build_tool_agent(llm, [make_read_skill_tool(skills)], system_prompt=skills_catalog(skills))
result = skill_agent.invoke({"messages": [HumanMessage(content=(
    "I am about to add a feature to an unfamiliar codebase. Load the skill that covers this "
    "and give me its steps, one line each."
))]})
print_messages(result["messages"], width=300)