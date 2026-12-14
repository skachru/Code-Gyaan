# CodeGyaan: Orion coding agent

A teaching build of an AI coding agent (in the style of Cursor or Claude Code), made with
LangChain and LangGraph. It plans a change, writes the code, tests it, has an AI reviewer
check it, and waits for your approval before writing anything.

## Setup

1. Install Python 3.13 and the libraries: `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add your OpenRouter API key.
3. Check everything: `python -m orion_agent doctor`

## Use the agent

```
streamlit run agent_ui.py
```

Describe a change to the sample chatbot, review the plan and the line-by-line changes,
then approve, or reject with a reason. The agent only edits `workspace/`, a copy of
`sample_project/`. Reset it from the sidebar or with `python paths.py`.

## What is where

| Path | What it is |
|---|---|
| `agent_ui.py` | The Streamlit screen for the agent |
| `orion_agent/` | The agent: tools, sandbox, rules, skills and the LangGraph workflows |
| `*.py` in the root | Lesson scripts, one capability each (run any with `python <file>`) |
| `sample_project/` | The chatbot the agent practises on |
| `.cursor/` | Coding rules and skills the agent follows |
| `generated/` | Files the agent wrote in earlier lesson runs |

## Safety

AI-written code runs on your machine with only light protection (a temporary folder, a time
limit and no API keys in its environment). Keep the agent pointed at `workspace/`.
