"""Code Gyaan UI: one Streamlit screen for the plan -> code -> test -> review -> approve workflow.

Run it from the project folder:

    streamlit run agent_ui.py

The agent edits workspace/ only (a copy of sample_project/). Nothing is written there until you
approve. The agent and its checkpoints are kept in st.session_state, because Streamlit re-runs
this whole script on every click and the paused run must survive that.

Deployed mode switches on when APP_PASSWORD is set (in .streamlit/secrets.toml or the hosting
service's secrets). Then visitors must enter the password, and each visitor gets a private,
temporary copy of sample_project/ instead of the shared workspace/. An ANTHROPIC_API_KEY or
OPENROUTER_API_KEY kept in secrets is used only behind the password; without one, each visitor
enters their own key. The key decides the provider: Anthropic keys start with sk-ant-.

Public mode (PUBLIC_MODE = "true") is for an open demo link: no password, and every visitor
brings their own key, used only in their browser session and never stored. The app refuses to
start if any API key is stored on the server, because code the agent runs could read it. Runs
are capped per visitor session and per hour across all visitors.
"""

from __future__ import annotations

import ctypes
import hashlib
import hmac
import os
import shutil
import sys
import tempfile
import threading
import time
import uuid
from collections import deque
from pathlib import Path

import streamlit as st
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from codegyaan_agent import llm as llm_mod
from codegyaan_agent.graphs.orchestrator import build_orchestrator
from codegyaan_agent.graphs.tool_agent import build_tool_agent
from codegyaan_agent.lesson import pending_review, run
from codegyaan_agent.sandbox import LocalSandbox
from codegyaan_agent.schemas import CodeResult, Plan, ReviewResult
from codegyaan_agent.skills import load_skills, make_read_skill_tool, skills_catalog
from codegyaan_agent.tools import make_tools
from codegyaan_agent.workspace import Workspace
from paths import ROOT, SAMPLE_PROJECT, get_workspace

TIER_LABELS = {llm_mod.STRONG: "stronger, recommended", llm_mod.FAST: "faster, cheaper"}
PROVIDER_NAMES = {llm_mod.ANTHROPIC: "Anthropic", llm_mod.OPENROUTER: "OpenRouter"}
FINAL_MESSAGES = {
    "done": ("success", "Changes applied to the workspace and verified."),
    "verify_failed": ("warning", "Changes applied, but the final test run failed. See the test output."),
    "apply_failed": ("error", "Could not write the changes to the workspace."),
    "path_rejected": ("error", "The plan tried to write outside the workspace, so the run was stopped."),
}
VISITOR_PREFIX = "codegyaan-visitor-"
VISITOR_MAX_AGE_SECONDS = 24 * 60 * 60


def secret(name: str) -> str:
    """Return a value from Streamlit secrets, or "" when there is no secrets file or no such key."""
    try:
        return str(st.secrets.get(name, "") or "").strip()
    except Exception:  # noqa: BLE001 - no secrets file is normal when running locally
        return ""


def setting(name: str, default: str = "") -> str:
    """Return a setting from Streamlit secrets, else the environment, else the default."""
    return secret(name) or os.getenv(name, "").strip() or default


def setting_int(name: str, default: int) -> int:
    """Return a whole-number setting, falling back to the default if it is missing or invalid."""
    try:
        return max(0, int(setting(name, str(default))))
    except ValueError:
        return default


APP_PASSWORD = setting("APP_PASSWORD")
PUBLIC_MODE = setting("PUBLIC_MODE").lower() in ("1", "true", "yes", "on")
DEPLOYED = bool(APP_PASSWORD) or PUBLIC_MODE
PUBLIC_MAX_RUNS = setting_int("PUBLIC_MAX_RUNS", 5)
PUBLIC_MAX_RUNS_PER_HOUR = setting_int("PUBLIC_MAX_RUNS_PER_HOUR", 30)
PUBLIC_MAX_REQUEST_CHARS = 1000
PUBLIC_MAX_REASON_CHARS = 500


def harden_process() -> None:
    """On Linux, stop other processes of the same user (such as code the agent runs) reading
    this process's memory, where visitors' API keys live during their session."""
    if sys.platform.startswith("linux"):
        try:
            ctypes.CDLL(None, use_errno=True).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE = 0
        except (OSError, AttributeError):
            pass


harden_process()


def server_keys() -> list[str]:
    """Names of API keys stored on the server, in secrets or the environment (including .env)."""
    return [name for name in llm_mod.KEY_ENV.values() if secret(name) or os.getenv(name, "").strip()]


def public_mode_guard() -> None:
    """In public mode, refuse to run while any API key is stored on the server."""
    stored = server_keys()
    if PUBLIC_MODE and stored:
        st.title("🛰️ Code Gyaan")
        st.error(f"Public mode is on, but {', '.join(stored)} is stored on the server. Code the agent "
                 "runs could read it. Remove it from the app's secrets (and .env), then reboot the app.")
        st.stop()


def password_gate() -> None:
    """With APP_PASSWORD set, show only a password form until the visitor enters the right password."""
    if not APP_PASSWORD or st.session_state.get("authenticated"):
        return
    st.title("🛰️ Code Gyaan")
    with st.form("login"):
        entered = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Enter", type="primary")
    if submitted:
        if hmac.compare_digest(entered.encode(), APP_PASSWORD.encode()):
            st.session_state.authenticated = True
            st.rerun()
        time.sleep(1)  # slow down password guessing
        st.error("Wrong password.")
    st.stop()


def remove_old_visitor_workspaces() -> None:
    """Delete visitor workspaces older than a day, so the server's disk does not fill up."""
    cutoff = time.time() - VISITOR_MAX_AGE_SECONDS
    for folder in Path(tempfile.gettempdir()).glob(f"{VISITOR_PREFIX}*"):
        if folder.is_dir() and folder.stat().st_mtime < cutoff:
            shutil.rmtree(folder, ignore_errors=True)


def session_workspace() -> Workspace:
    """Return workspace/ locally, or this visitor's own temporary copy of sample_project/ when deployed."""
    if not DEPLOYED:
        return get_workspace()
    if "ws_root" not in st.session_state:
        remove_old_visitor_workspaces()
        st.session_state.ws_root = tempfile.mkdtemp(prefix=VISITOR_PREFIX)
    ws = Workspace(st.session_state.ws_root)
    if not any(ws.root.iterdir()):
        ws.reset(SAMPLE_PROJECT)
    return ws


def key_names() -> list[str]:
    """The key settings in order of preference: Anthropic first, unless LLM_PROVIDER=openrouter."""
    names = list(llm_mod.KEY_ENV.values())
    preferred = (secret("LLM_PROVIDER") or os.getenv("LLM_PROVIDER", "")).strip().lower()
    return names[::-1] if preferred == llm_mod.OPENROUTER else names


def api_key_input() -> str:
    """Pick the API key: a visitor's own, else the app's (secrets only behind a password, or .env)."""
    if PUBLIC_MODE:
        key = st.text_input("Your API key (Anthropic or OpenRouter)", type="password",
                            help="Anthropic keys start with sk-ant-. Get one at console.anthropic.com")
        st.caption("Used only for this browser session and never stored. Use a key with a spend limit.")
        return key.strip()
    names = key_names()
    from_secrets = {name: secret(name) for name in names}
    from_env = {name: os.getenv(name, "").strip() for name in names}
    if any(from_secrets.values()) and not DEPLOYED:
        st.error("This app has an API key in its secrets but no APP_PASSWORD, so the key is not used. "
                 "Add APP_PASSWORD to the secrets.")
        # Streamlit also copies secrets into environment variables, so drop that copy too.
        from_env = {name: "" if value == from_secrets[name] else value for name, value in from_env.items()}
        from_secrets = dict.fromkeys(names, "")
    pool = from_secrets if DEPLOYED else from_env
    app_key = next((pool[name] for name in names if pool[name]), "")
    if app_key:
        st.success(f"Using the app's {PROVIDER_NAMES[llm_mod.provider_for(app_key)]} key", icon="🔑")
        own = st.text_input("Or use your own key (optional)", type="password")
        return own.strip() or app_key
    return st.text_input("API key (Anthropic or OpenRouter)", type="password",
                         help="Anthropic keys start with sk-ant-. Get one at console.anthropic.com").strip()


def model_choices(api_key: str) -> dict[str, str]:
    """Label each tier with the model it means for this key's provider."""
    provider = llm_mod.provider_for(api_key) if api_key else llm_mod.ANTHROPIC
    return {
        f"{llm_mod.MODEL_NAMES[llm_mod.model_id(tier, provider)]} ({label})": tier
        for tier, label in TIER_LABELS.items()
    }


def build_agent(model: str, api_key: str, research: bool, ws_root: str) -> CompiledStateGraph:
    """Build the orchestrator for one set of settings and one workspace, with an in-memory checkpointer."""
    ws = Workspace(ws_root)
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


def session_agent(model: str, api_key: str, research: bool, ws_root: str) -> CompiledStateGraph:
    """Keep this visitor's agent in their own session, rebuilt only when the settings change.

    Session state, not a shared cache, so one visitor's key never sits in another's reach.
    """
    fingerprint = (model, hashlib.sha256(api_key.encode()).hexdigest(), research, ws_root)
    if st.session_state.get("agent_fingerprint") != fingerprint:
        st.session_state.agent = build_agent(model, api_key, research, ws_root)
        st.session_state.agent_fingerprint = fingerprint
    return st.session_state.agent


@st.cache_resource(show_spinner=False)
def hourly_runs() -> tuple[threading.Lock, deque]:
    """Start times of recent runs across all visitors, shared by every session of this server."""
    return threading.Lock(), deque()


def runs_left_in_session() -> int:
    """How many more runs this visitor may start in public mode."""
    return max(0, PUBLIC_MAX_RUNS - st.session_state.get("runs_used", 0))


def claim_run(where) -> bool:
    """In public mode, count a run against the visitor's and the hourly limit; say so if refused."""
    if not PUBLIC_MODE:
        return True
    if runs_left_in_session() == 0:
        where.error(f"This demo allows {PUBLIC_MAX_RUNS} runs per visitor. Thanks for trying it! "
                    "Run your own copy from GitHub for more.")
        return False
    lock, starts = hourly_runs()
    with lock:
        while starts and starts[0] < time.time() - 3600:
            starts.popleft()
        if len(starts) >= PUBLIC_MAX_RUNS_PER_HOUR:
            where.error("The demo is busy right now. Please try again in a while.")
            return False
        starts.append(time.time())
    st.session_state.runs_used = st.session_state.get("runs_used", 0) + 1
    return True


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
        api_key = api_key_input()
        choices = model_choices(api_key)
        model = choices[st.selectbox("Model", list(choices), disabled=locked)]
        research = st.checkbox("Research the codebase before planning", value=True, disabled=locked)
        if locked:
            st.caption("Settings are locked while a change waits for your review.")
        if PUBLIC_MODE:
            st.caption(f"Runs left in this demo session: {runs_left_in_session()} of {PUBLIC_MAX_RUNS}")
        st.divider()
        st.header("Workspace")
        files = ws.glob("**/*")
        chosen = st.selectbox("View a file", files, index=None, placeholder="Choose a file")
        if chosen:
            st.code(ws.read(chosen), language="python" if chosen.endswith(".py") else None)
        if st.button("Reset workspace", disabled=locked, help="Throw away the agent's changes"):
            ws.reset(SAMPLE_PROJECT)
            st.session_state.update(phase="idle", final=None)
            st.rerun()
    return model, api_key, research


def request_form(agent: CompiledStateGraph) -> None:
    """Ask for a feature request and start a new run."""
    where = "your private copy of the sample chatbot" if DEPLOYED else "the chatbot in workspace/"
    st.caption(f"Describe a change to {where}. The agent plans, codes and tests it, "
               "then waits for your approval before writing anything.")
    with st.form("request"):
        request = st.text_area("Feature request", height=120,
                               max_chars=PUBLIC_MAX_REQUEST_CHARS if PUBLIC_MODE else None,
                               placeholder="Add a 'Clear Chat' button to the sidebar in app.py.")
        submitted = st.form_submit_button("Run agent", type="primary")
    if submitted and request.strip() and claim_run(st):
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
        reason = st.text_input("Reason for rejecting", placeholder="What should the agent change?",
                               max_chars=PUBLIC_MAX_REASON_CHARS if PUBLIC_MODE else None)
        rejected = st.form_submit_button("Reject and revise", use_container_width=True)
    if rejected and not reason.strip():
        reject_col.warning("Give a reason: it is what the agent reads before trying again.")
    elif rejected and claim_run(reject_col):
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
    st.set_page_config(page_title="Code Gyaan", page_icon="🛰️", layout="wide")
    public_mode_guard()
    password_gate()
    for key, default in {"phase": "idle", "thread_id": "", "error": "", "final": None}.items():
        st.session_state.setdefault(key, default)
    st.title("🛰️ Code Gyaan")
    if PUBLIC_MODE:
        st.info("**Public demo.** Bring your own Anthropic or OpenRouter API key: it is used only for "
                "this browser session and never stored, so use one with a low spend limit. "
                "Code written by the AI runs on this server, so don't paste anything private. "
                "Your workspace is temporary.")
    ws = session_workspace()
    model, api_key, research = sidebar(ws)
    if not api_key:
        st.warning("Add an Anthropic or OpenRouter API key in the sidebar to start.")
        st.stop()
    if st.session_state.error:
        st.error(f"The agent stopped with an error: {st.session_state.error}")
    agent = session_agent(model, api_key, research, str(ws.root))
    if st.session_state.phase == "review":
        review_panel(agent)
    elif st.session_state.phase == "done":
        result_panel()
    else:
        request_form(agent)


main()
