"""Orion Agent UI: one Streamlit screen for the plan -> code -> test -> review -> approve workflow.

Run it from the project folder:

    streamlit run agent_ui.py

The agent edits workspace/ only (a copy of sample_project/). Nothing is written there until you
approve. The agent and its checkpoints are cached with st.cache_resource, because Streamlit
re-runs this whole script on every click and the paused run must survive that.
"""

from __future__ import annotations

import os
import uuid

import streamlit as st
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from orion_agent import llm as llm_mod
from orion_agent.graphs.orchestrator import build_orchestrator
from orion_agent.graphs.tool_agent import build_tool_agent
from orion_agent.lesson import pending_review, run
from orion_agent.sandbox import LocalSandbox
from orion_agent.schemas import CodeResult, Plan, ReviewResult
from orion_agent.skills import load_skills, make_read_skill_tool, skills_catalog
from orion_agent.tools import make_tools
from orion_agent.workspace import Workspace
from paths import ROOT, get_workspace, reset_workspace

MODELS = {
    "Claude Sonnet 4.5 (stronger, recommended)": llm_mod.STRONG,
    "GPT-4.1 Mini (faster, cheaper)": llm_mod.FAST,
}
FINAL_MESSAGES = {
    "done": ("success", "Changes applied to workspace/ and verified."),
    "verify_failed": ("warning", "Changes applied, but the final test run failed. See the test output."),
    "apply_failed": ("error", "Could not write the changes to workspace/."),
    "path_rejected": ("error", "The plan tried to write outside workspace/, so the run was stopped."),
}


@st.cache_resource(show_spinner=False)
def build_agent(model: str, api_key: str, research: bool) -> CompiledStateGraph:
    """Build the orchestrator once per settings combination, with an in-memory checkpointer."""
    ws = get_workspace()
    llm = llm_mod.get_llm(model, api_key=api_key)
    sandbox = LocalSandbox()
    researcher = None
    if research:
        tools = make_tools(ws, sandbox)
        skills = load_skills(ROOT)
        research_tools = [tools["grep_files"], tools["glob_files"], tools["read_file"], make_read_skill_tool(skills)]
        researcher = build_tool_agent(llm, research_tools, system_prompt=skills_catalog(skills) or None)
    return build_orchestrator(
        llm_mod.structured(llm, Plan),
        llm_mod.structured(llm, CodeResult),
        llm_mod.structured(llm, ReviewResult),
        ws,
        sandbox,
        planner_agent=researcher,
        rules_root=ROOT,
        checkpointer=InMemorySaver(),
    )


def describe_step(node: str, out: dict, status) -> None:
    """Write one line of progress for a finished graph step into the status box."""
    if node == "plan":
        status.update(label="Planned. Writing code...")
        status.markdown(f"**Plan:** {out.get('plan', '')}")
        for task in out.get("file_tasks", []):
            status.markdown(f"- `{task['action']}` **{task['filepath']}**: {task['description']}")
        if out.get("error"):
            status.error(out["error"])
    elif node == "code":
        status.update(label="Code written. Running tests...")
        files = ", ".join(f"`{g['filepath']}`" for g in out.get("generated_code", []))
        status.markdown(f"Wrote {files}")
    elif node == "test":
        passed = out.get("status") == "tests_passed"
        status.update(label="Tests passed. AI review..." if passed else "Tests failed. Fixing...")
        status.markdown(f"Tests, attempt {out.get('test_attempts', '?')}: {'passed ✅' if passed else 'failed ❌'}")
    elif node == "ai_review":
        approved = out.get("status") == "approved"
        status.markdown(f"AI review: {'approved ✅' if approved else 'changes requested 🔁'}")
        if not approved:
            status.caption(out.get("review_result", "")[:300])
    elif node in ("apply", "verify"):
        status.markdown(f"{node.capitalize()}: {out.get('status', '')}")


def run_agent(agent: CompiledStateGraph, payload, label: str) -> None:
    """Run (or resume) the agent, show live progress, then record where it stopped."""
    config = {"configurable": {"thread_id": st.session_state.thread_id}}

    async def stream(status) -> None:
        async for step in agent.astream(payload, config, stream_mode="updates"):
            for node, out in step.items():
                if node != "__interrupt__" and isinstance(out, dict):
                    describe_step(node, out, status)

    with st.status(label, expanded=True) as status:
        try:
            run(stream(status))
        except Exception as exc:  # noqa: BLE001 - show any model or network failure in the UI
            status.update(label="The agent stopped with an error", state="error")
            st.session_state.update(phase="idle", error=f"{type(exc).__name__}: {exc}")
            return
        status.update(label="Finished this stage", state="complete", expanded=False)
    if pending_review(agent, config) is not None:
        st.session_state.phase = "review"
    else:
        st.session_state.update(phase="done", final=agent.get_state(config).values)


def sidebar(ws: Workspace) -> tuple[str, str, bool]:
    """Draw settings and the workspace browser; return (model, api_key, research)."""
    locked = st.session_state.phase == "review"
    with st.sidebar:
        st.header("Settings")
        api_key = os.getenv("OPENROUTER_API_KEY", "")
        if api_key:
            st.success("OpenRouter key loaded from .env", icon="🔑")
        else:
            api_key = st.text_input("OpenRouter API key", type="password", help="Or put it in .env")
        model = MODELS[st.selectbox("Model", list(MODELS), disabled=locked)]
        research = st.checkbox("Research the codebase before planning", value=True, disabled=locked)
        if locked:
            st.caption("Settings are locked while a change waits for your review.")
        st.divider()
        st.header("Workspace")
        files = ws.glob("**/*")
        chosen = st.selectbox("View a file", files, index=None, placeholder="Choose a file")
        if chosen:
            st.code(ws.read(chosen), language="python" if chosen.endswith(".py") else None)
        if st.button("Reset workspace", disabled=locked, help="Throw away the agent's changes"):
            reset_workspace()
            st.session_state.update(phase="idle", final=None)
            st.rerun()
    return model, api_key, research


def request_form(agent: CompiledStateGraph) -> None:
    """Ask for a feature request and start a new run."""
    st.caption("Describe a change to the chatbot in workspace/. The agent plans, codes and tests it, "
               "then waits for your approval before writing anything.")
    with st.form("request"):
        request = st.text_area("Feature request", height=120,
                               placeholder="Add a 'Clear Chat' button to the sidebar in app.py.")
        submitted = st.form_submit_button("Run agent", type="primary")
    if submitted and request.strip():
        st.session_state.update(thread_id=str(uuid.uuid4()), error="", final=None)
        run_agent(agent, {"feature_request": request.strip()}, "Researching and planning...")
        st.rerun()


def review_panel(agent: CompiledStateGraph) -> None:
    """Show the paused run's plan, changes, tests and AI verdict, with approve and reject."""
    config = {"configurable": {"thread_id": st.session_state.thread_id}}
    payload = pending_review(agent, config) or {}
    st.subheader("Review the proposed changes")
    st.markdown(f"**Plan:** {payload.get('plan', '')}")
    st.info(f"**AI reviewer:** {payload.get('review_result') or 'No review (tests did not pass).'}")
    with st.expander("Test output"):
        st.code(payload.get("test_output", "") or "(none)")
    for change in payload.get("changes", []):
        with st.expander(f"{change['action'].upper()}  {change['filepath']}", expanded=True):
            st.caption(change["explanation"])
            diff_tab, full_tab = st.tabs(["Changes", "Full file"])
            diff_tab.code(change["diff"] or "(no changes)", language="diff")
            full_tab.code(change["code"], language="python")
    approve_col, reject_col = st.columns(2)
    if approve_col.button("Approve and apply", type="primary", use_container_width=True):
        run_agent(agent, Command(resume={"decision": "approve", "feedback": ""}), "Applying and verifying...")
        st.rerun()
    with reject_col.form("reject", border=False):
        reason = st.text_input("Reason for rejecting", placeholder="What should the agent change?")
        rejected = st.form_submit_button("Reject and revise", use_container_width=True)
    if rejected and not reason.strip():
        reject_col.warning("Give a reason: it is what the agent reads before trying again.")
    elif rejected:
        run_agent(agent, Command(resume={"decision": "reject", "feedback": reason.strip()}), "Revising...")
        st.rerun()


def result_panel() -> None:
    """Show how the last run ended."""
    final = st.session_state.final or {}
    kind, message = FINAL_MESSAGES.get(final.get("status", ""), ("info", f"Run ended: {final.get('status')}"))
    getattr(st, kind)(message)
    if final.get("error"):
        st.code(final["error"])
    if final.get("test_output"):
        with st.expander("Final test output"):
            st.code(final["test_output"])
    if st.button("Start a new request", type="primary"):
        st.session_state.phase = "idle"
        st.rerun()


def main() -> None:
    """Lay out the page and route to the panel for the current phase."""
    st.set_page_config(page_title="Orion Coding Agent", page_icon="🛰️", layout="wide")
    for key, default in {"phase": "idle", "thread_id": "", "error": "", "final": None}.items():
        st.session_state.setdefault(key, default)
    st.title("🛰️ Orion Coding Agent")
    model, api_key, research = sidebar(get_workspace())
    if not api_key:
        st.warning("Add your OpenRouter API key in .env or in the sidebar to start.")
        st.stop()
    if st.session_state.error:
        st.error(f"The agent stopped with an error: {st.session_state.error}")
    agent = build_agent(model, api_key, research)
    if st.session_state.phase == "review":
        review_panel(agent)
    elif st.session_state.phase == "done":
        result_panel()
    else:
        request_form(agent)


main()
