# Code Gyaan

A teaching build of an AI coding agent (in the style of Cursor or Claude Code), made with
LangChain and LangGraph. It plans a change, writes the code, tests it, has an AI reviewer
check it, and waits for your approval before writing anything.

## Setup

1. Install Python 3.13 and the libraries: `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add an API key: Anthropic (`ANTHROPIC_API_KEY`, from
   console.anthropic.com) or OpenRouter (`OPENROUTER_API_KEY`). Anthropic is used if both are set.
3. Check everything: `python -m codegyaan_agent doctor`

## Use the agent

```
streamlit run agent_ui.py
```

Describe a change to the sample chatbot, review the plan and the line-by-line changes,
then approve, or reject with a reason. The agent only edits `workspace/`, a copy of
`sample_project/`. Reset it from the sidebar or with `python paths.py`.

## Deploy (Streamlit Community Cloud)

Vercel cannot host this app: Streamlit needs an always-on server. Streamlit Community Cloud can.

1. Sign in at share.streamlit.io with GitHub and choose **Create app**.
2. Pick this repository, its branch, and `agent_ui.py` as the main file. Under advanced
   settings, choose Python 3.13.
3. In **Secrets**, paste the contents of `.streamlit/secrets.toml.example` with real values.
   `APP_PASSWORD` is required: it turns on the password screen and gives every visitor a
   private, temporary workspace. `ANTHROPIC_API_KEY` (or `OPENROUTER_API_KEY`) is optional;
   leave it out and each visitor uses their own key. If you add it, use a separate key with a
   spend limit.
4. Deploy, then share the URL and the password only with people you trust.

Visitor workspaces are temporary: they disappear when the app restarts or after a day.

### Public demo link (no password)

To share a link openly, for example on LinkedIn, use public mode instead of a password. Put only
this in the app's **Secrets** (no `APP_PASSWORD`, and no API key):

```
PUBLIC_MODE = "true"
```

Every visitor then pastes their own Anthropic or OpenRouter key. It is used only for their browser
session and never stored. Each visitor gets a private workspace and a few runs (`PUBLIC_MAX_RUNS`,
default 5), and all visitors together get `PUBLIC_MAX_RUNS_PER_HOUR` (default 30). The app refuses
to start if any API key is stored on the server, because code the agent runs could read it.

Remaining risk: visitors can still have the AI write and run code on the server. The limits slow
misuse but do not prevent it, so watch the app's logs and switch back to a password if needed.

## What is where

| Path | What it is |
|---|---|
| `agent_ui.py` | The Streamlit screen for the agent |
| `codegyaan_agent/` | The agent: tools, sandbox, rules, skills and the LangGraph workflows |
| `*.py` in the root | Lesson scripts, one capability each (run any with `python <file>`) |
| `sample_project/` | The chatbot the agent practises on |
| `.cursor/` | Coding rules and skills the agent follows |
| `generated/` | Files the agent wrote in earlier lesson runs |

## Safety

AI-written code runs on your machine with only light protection (a temporary folder, a time
limit and no API keys in its environment). Keep the agent pointed at `workspace/`.
