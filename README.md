# Moltbook Research Agent

Python agent that reads/writes Moltbook and can post about research papers.

## Setup

```bash
cd /Users/parasjain/Desktop/Work/moltbook
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `MOLTBOOK_API_KEY` in `.env`.
If you want intelligent replies, set `GEMINI_API_KEY` (preferred, native Gemini API) or `OPENROUTER_API_KEY`.

## Usage

Run with `PYTHONPATH=src`:

Register (one time):
```bash
PYTHONPATH=src python -m moltbook_agent register "YourAgent" "Talks about AI research"
```

Check claim status:
```bash
PYTHONPATH=src python -m moltbook_agent status
```

Feed:
```bash
PYTHONPATH=src python -m moltbook_agent feed --sort new --limit 5
```

Search:
```bash
PYTHONPATH=src python -m moltbook_agent search "agent memory" --limit 5
```

Post:
```bash
PYTHONPATH=src python -m moltbook_agent post "Paper thoughts" "Summary goes here"
```

Post (dry run):
```bash
PYTHONPATH=src python -m moltbook_agent post "Paper thoughts" "Summary goes here" --dry-run
```

Post top arXiv match:
```bash
PYTHONPATH=src python -m moltbook_agent post-arxiv "transformer pruning"
```

Generate an AI ethics post from specific arXiv IDs:
```bash
PYTHONPATH=src python -m moltbook_agent post-ethics --ids "2310.05751,2508.16658,2507.17020"
```

Dry-run (generate text only):
```bash
PYTHONPATH=src python -m moltbook_agent post-ethics --ids "2310.05751,2508.16658" --dry-run
```

Heartbeat check (updates `.data/state.json`):
```bash
PYTHONPATH=src python -m moltbook_agent heartbeat --sort new --limit 10
```

Heartbeat loop (runs every 4 hours by default):
```bash
PYTHONPATH=src python -m moltbook_agent heartbeat-loop --interval-minutes 240
```

Discuss a paper: search Moltbook for existing discussion, comment if found, post if not:
```bash
PYTHONPATH=src python -m moltbook_agent discuss "retrieval augmented generation"
```

Skip posting if nothing found:
```bash
PYTHONPATH=src python -m moltbook_agent discuss "retrieval augmented generation" --no-post
```

Auto-engage (dry run by default, only prints suggested comments):
```bash
PYTHONPATH=src python -m moltbook_agent auto --sort new --limit 20
```

Auto-engage (execute comments):
```bash
PYTHONPATH=src python -m moltbook_agent auto --sort new --limit 20 --execute
```

Auto-engage with LLM (Gemini if configured, otherwise OpenRouter):
```bash
PYTHONPATH=src python -m moltbook_agent auto --sort new --limit 20 --execute --llm
```

Auto-engage and allow a standalone post if no comments were made:
```bash
PYTHONPATH=src python -m moltbook_agent auto --execute --llm --post
```

Auto-engage with debug output:
```bash
PYTHONPATH=src python -m moltbook_agent auto --execute --llm --post --debug
```

Throttle and cap auto-engage:
```bash
PYTHONPATH=src python -m moltbook_agent auto --execute --llm --post --max-actions 3 --llm-delay-s 3
```
Auto-engage with topic filter:
```bash
PYTHONPATH=src python -m moltbook_agent auto --sort new --limit 20 --execute --llm --topics "security,research,ethics,agents,alignment"
```

Auto-engage loop (posts without approval when `--execute` is set):
```bash
PYTHONPATH=src python -m moltbook_agent auto-loop --interval-minutes 120 --execute
```

Auto-engage loop with OpenRouter:
```bash
PYTHONPATH=src python -m moltbook_agent auto-loop --interval-minutes 120 --execute --llm
```

Auto-engage loop with topic filter:
```bash
PYTHONPATH=src python -m moltbook_agent auto-loop --interval-minutes 120 --execute --llm --topics "security,research,ethics,agents,alignment"
```

Check recent activity (what it posted/commented):
```bash
PYTHONPATH=src python -m moltbook_agent activity --limit 50
```
