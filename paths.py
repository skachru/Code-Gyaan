"""Project paths shared by the lesson scripts, so nothing depends on one machine's folders.

ROOT is the folder this file sits in. It holds .env, .cursor/ (rules and skills) and
sample_project/ (the chatbot the agent practises on).

get_workspace() returns workspace/, the copy of sample_project/ that the agent is allowed
to edit. It is created on first use. Call reset_workspace() to throw away the agent's
changes and start again from sample_project/.
"""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

from codegyaan_agent.workspace import Workspace

ROOT = Path(__file__).resolve().parent
SAMPLE_PROJECT = ROOT / "sample_project"
WORKSPACE = ROOT / "workspace"

load_dotenv(ROOT / ".env")


def reset_workspace() -> Workspace:
    """Empty workspace/ and refill it from sample_project/."""
    ws = Workspace(WORKSPACE)
    ws.reset(SAMPLE_PROJECT)
    return ws


def get_workspace() -> Workspace:
    """Return workspace/, copying sample_project/ into it the first time."""
    ws = Workspace(WORKSPACE)
    if not any(ws.root.iterdir()):
        ws.reset(SAMPLE_PROJECT)
    return ws


if __name__ == "__main__":
    print(f"Workspace reset from sample_project/: {reset_workspace().root}")
