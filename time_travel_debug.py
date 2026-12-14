from orion_agent.lesson import demo_orchestrator, run
from orion_agent.workspace import Workspace

import os
from dotenv import load_dotenv
load_dotenv()

print("API key loaded" if os.getenv("OPENROUTER_API_KEY") else "API key NOT found: copy .env.example to .env")

ROOT = "C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan"
ws = Workspace(r"C:\Old Dell Laptop Backup\Artificial Intelligence\Training Material\Outskill\AI Engineering Accelerator Program\Day 13\CodeGyaan")
config = {"configurable": {"thread_id": "demo-1"}}

agent = demo_orchestrator(ROOT, ws)
history = list(agent.get_state_history(config))
print(f"Total checkpoints for demo-1: {len(history)}\n")
for i, snapshot in enumerate(reversed(history)):
    values = snapshot.values
    print(
        f"  Step {i}: status={values.get('status', 'initial')}, files={len(values.get('generated_code', []))}, "
        f"tests={values.get('test_attempts', 0)}, reviews={values.get('review_attempts', 0)}, next={snapshot.next}"
    )

config2 = {"configurable": {"thread_id": "demo-2"}}


async def stream_second_feature() -> None:
    async for step in agent.astream({"feature_request": (
        "Add a 'Clear Chat' button to the sidebar in app.py that resets st.session_state.messages "
        "to an empty list and reruns the app. Also add a message counter in the sidebar that shows "
        "how many messages are in the conversation."
    )}, config2):
        node_name, output = next(iter(step.items()))
        if node_name == "__interrupt__":
            print("\n[PAUSED] waiting for your approval")
            continue
        if not isinstance(output, dict):
            continue
        if node_name == "plan":
            print(f"[PLAN] {output.get('plan', '')}")
            for ft in output.get("file_tasks", []):
                print(f"  [{ft['action']}] {ft['filepath']}")
        elif node_name == "code":
            for item in output.get("generated_code", []):
                print(f"[CODE] {item['filepath']}: {item['explanation'][:80]}")
        elif node_name == "test":
            print(f"[TEST] {output.get('status')}")
        elif node_name == "ai_review":
            print(f"[REVIEW] {output.get('status')}: {output.get('review_result', '')[:100]}")


run(stream_second_feature())