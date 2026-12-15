"""The `codegyaan` command: setup chores for learners.

    python -m codegyaan_agent doctor         check the key, the models, and the workspace
    python -m codegyaan_agent reset          restore workspace/ from sample_project/
    python -m codegyaan_agent check-models   verify the two model ids exist at the key's provider
    python -m codegyaan_agent ide            serve the CodeGyaan IDE backend (needs codegyaan-ide/, not in this repo)
    python -m codegyaan_agent sync-web       copy web-tagged lesson cells into the site (needs scripts/, not in this repo)

Run `python -m codegyaan_agent doctor` first. It says exactly what is missing and how to fix it.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

import httpx

from dotenv import dotenv_values

from codegyaan_agent.llm import FAST, KEY_ENV, OPENROUTER, STRONG, check_key, check_models, model_id, provider_for
from codegyaan_agent.workspace import Workspace, find_repo_root

REPO_ROOT = find_repo_root(Path(__file__).parent)


def _http_client() -> httpx.Client:
    return httpx.Client(timeout=15)


def reset(root: Path) -> Path:
    """Copy sample_project/ into workspace/, wiping anything the agent left there."""
    ws = Workspace(root / "workspace")
    ws.reset(root / "sample_project")
    return ws.root


def _key_from(root: Path) -> tuple[str, str]:
    """Return (key, where it came from): the environment first, then root/.env.

    ANTHROPIC_API_KEY is preferred over OPENROUTER_API_KEY unless LLM_PROVIDER=openrouter.
    """
    names = list(KEY_ENV.values())
    if os.environ.get("LLM_PROVIDER", "").strip().lower() == OPENROUTER:
        names.reverse()
    env_file = root / ".env"
    file_values = dotenv_values(env_file) if env_file.exists() else {}
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value, f"environment, {name}"
    for name in names:
        value = (file_values.get(name) or "").strip()
        if value and not value.startswith("your"):
            return value, f"{env_file}, {name}"
    return "", ""


def _check_models_line(key: str, client: httpx.Client) -> tuple[bool, str]:
    """Check the FAST and STRONG models at the key's provider; return (ok, detail)."""
    provider = provider_for(key) if key else provider_for()
    names = f"{model_id(FAST, provider)}, {model_id(STRONG, provider)}"
    if provider != OPENROUTER and not key:
        return False, f"cannot check {names} without a key"
    try:
        missing = check_models((FAST, STRONG), client=client, provider=provider, api_key=key or None)
    except Exception as exc:  # noqa: BLE001 - doctor reports every failure instead of raising
        return False, f"could not list {provider} models: {exc}"
    return (not missing), (names if not missing else f"missing at {provider}: " + ", ".join(missing))


def doctor(root: Path, client: httpx.Client | None = None) -> int:
    """Print one line per check and return 0 when everything a learner needs is in place."""
    client = client or _http_client()
    failures = 0

    def report(ok: bool, name: str, detail: str) -> None:
        nonlocal failures
        failures += 0 if ok else 1
        print(f"[{'OK' if ok else 'FAIL'}] {name}: {detail}")

    report(sys.version_info[:2] == (3, 13), "python", f"{sys.version.split()[0]} (the project pins 3.13)")

    key, source = _key_from(root)
    if not key:
        report(False, "api key", "No key. Copy .env.example to .env and set ANTHROPIC_API_KEY (console.anthropic.com) or OPENROUTER_API_KEY")
    else:
        info = check_key(key, client=client)
        extra = f", label {info['label']}" if info.get("label") else ""
        usage = info.get("usage")
        limit = info.get("limit")
        if info["ok"] and usage is not None:
            extra += f", spent ${usage:.2f}" + (f" of ${limit:.2f}" if limit else "")
        report(info["ok"], "api key", f"{info['message']} (from {source}{extra})")

    ok, detail = _check_models_line(key, client)
    report(ok, "models", detail)

    ws = root / "workspace"
    expected = sorted(p.name for p in (root / "sample_project").iterdir()) if (root / "sample_project").exists() else []
    if not ws.exists() or not any(ws.iterdir()):
        report(False, "workspace", "empty. Run `python -m codegyaan_agent reset`")
    else:
        present = sorted(p.name for p in ws.iterdir() if p.name not in ("__pycache__", ".pytest_cache"))
        report(True, "workspace", f"{len(present)} entries: {', '.join(present)}" + ("" if present == expected else " (run `python -m codegyaan_agent reset` for a clean copy)"))

    node = shutil.which("node")
    report(True, "node", f"found at {node} (only needed for the IDE frontend)" if node else "not found; only needed for the IDE frontend")

    print("All good. Run any lesson script, for example `python setting_up_llm.py`." if failures == 0 else f"{failures} check(s) failed. Fix them in the order shown.")
    return 0 if failures == 0 else 1


def serve_ide(root: Path, host: str = "127.0.0.1", port: int = 8000) -> int:
    """Run the IDE backend with uvicorn. Serves the built frontend too when codegyaan-ide/frontend/dist exists."""
    try:
        import uvicorn
    except ImportError:
        print("uvicorn is not installed. Run `uv sync --group ide` first.")
        return 1
    backend = root / "codegyaan-ide" / "backend"
    if not backend.exists():
        print(f"IDE backend not found at {backend}")
        return 1
    sys.path.insert(0, str(backend))
    os.chdir(backend)
    dist = root / "codegyaan-ide" / "frontend" / "dist"
    if dist.exists():
        print(f"CodeGyaan IDE: http://{host}:{port}")
    else:
        print(f"Backend only on http://{host}:{port}. For the UI, run `npm run build` in codegyaan-ide/frontend (then restart)")
        print("or `npm run dev` there for a live-reloading frontend on http://localhost:5173.")
    uvicorn.run("main:app", host=host, port=port, log_level="info")
    return 0


def main(argv: list[str] | None = None, root: Path = REPO_ROOT) -> int:
    """Run one `codegyaan` subcommand and return its exit code."""
    parser = argparse.ArgumentParser(prog="codegyaan", description="CodeGyaan teaching kit commands")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="check the API key, the models, and the workspace")
    sub.add_parser("reset", help="restore workspace/ from sample_project/")
    sub.add_parser("check-models", help="verify the model IDs exist at the key's provider")
    sub.add_parser("sync-web", help="copy web-tagged lesson cells into the site's chapter files")
    ide = sub.add_parser("ide", help="serve the CodeGyaan IDE backend, and the frontend if it is built")
    ide.add_argument("--port", type=int, default=8000)
    ide.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args(argv)

    if args.command == "doctor":
        return doctor(root, client=_http_client())

    if args.command == "ide":
        return serve_ide(root, host=args.host, port=args.port)

    if args.command == "reset":
        path = reset(root)
        print(f"workspace restored at {path}")
        return 0

    if args.command == "check-models":
        ok, detail = _check_models_line(_key_from(root)[0], _http_client())
        print(("OK: " if ok else "") + detail)
        return 0 if ok else 1

    if args.command == "sync-web":
        import importlib.util

        script = root / "scripts" / "sync_web_chapters.py"
        if not script.exists():
            print(f"sync-web needs {script}, which is not in this repository.")
            return 1
        spec = importlib.util.spec_from_file_location("sync_web_chapters", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name in module.sync(root):
            print(f"synced {name}")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
