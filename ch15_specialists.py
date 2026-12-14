import inspect

from orion_agent.graphs import orchestrator

print("orchestrator.RESEARCH_PROMPT=========")
print(orchestrator.RESEARCH_PROMPT)
print("orchestrator.PLAN_PROMPT=========")
print(orchestrator.PLAN_PROMPT)
print("inspect.getsource(orchestrator.check_task_paths)==========")
print(inspect.getsource(orchestrator.check_task_paths))
print("inspect.getsource(orchestrator.build_code_prompt)==========")
print(inspect.getsource(orchestrator.build_code_prompt))
task = {"filepath": "config.py", "action": "modify", "description": "add DEFAULT_SYSTEM_PROMPT"}
state = {
    "codebase_context": "config.py: PAGE_TITLE, PAGE_ICON, MODEL, BASE_URL",
    "status": "needs_revision",
    "review_result": "Name the constant DEFAULT_SYSTEM_PROMPT and add a docstring.",
    "human_feedback": "",
}

ROOT = "C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan"

print("orchestrator.build_code_prompt(state, task, rules_root=ROOT)========")
print(orchestrator.build_code_prompt(state, task, rules_root=ROOT))
print("inspect.getsource(orchestrator.build_review_prompt)========")
print(inspect.getsource(orchestrator.build_review_prompt))
print("inspect.getsource(orchestrator.run_tests)================")
print(inspect.getsource(orchestrator.run_tests))