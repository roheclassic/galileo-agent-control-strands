# Agent Control Travel Sandbox

This project is a learning sandbox for exploring Agent Control with a travel planner.
It follows the spec in `../agent-control-travel-sandbox-spec.md` and intentionally keeps the scope small.
It targets Python 3.14.

## Current status

- Phase 0 scaffold started
- Deterministic mock tools are in place
- The Strands/OpenAI agent entrypoint is ready for wiring and testing
- Docker Compose starts Agent Control server + PostgreSQL
- Phase 1 runner is available at `scripts/run_phase1.py`
- Phase 2 control registration and deny check are available
- Phase 3 steer control and guard check are available
- Phase 4 post-deny control and guard check are available
- Phase 5 reflections are recorded in `notes/observations.md`

## Layout

```text
agent-control-travel-sandbox/
├── pyproject.toml
├── .env.example
├── .gitignore
└── src/
    ├── __init__.py
    ├── agent.py
    ├── main.py
    └── tools.py
```

## Setup

If you're starting from scratch:

```bash
cd agent-control-travel-sandbox
uv venv
source .venv/bin/activate
uv pip install -e .
cp .env.example .env
docker compose up -d
```

If the virtual environment already exists, just activate it:

```bash
source .venv/bin/activate
```

Set `OPENAI_API_KEY` in `.env`, then run:

```bash
travel-sandbox --mode demo
```

Or, if you want to stay inside `uv`'s runner:

```bash
uv run travel-sandbox --mode demo
```

Phase 1 uses the real agent entrypoint:

```bash
uv run python scripts/run_phase1.py
```

To verify Agent Control itself:

```bash
curl http://localhost:8000/health
```

## Next steps

1. Wire the Strands agent to the mock tools.
2. Add Agent Control controls for pre-deny, pre-steer, and post-deny.
3. Capture observations from each phase in `notes/observations.md`.
