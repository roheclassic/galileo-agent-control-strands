from __future__ import annotations

import json
import sys
from typing import Any
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agent import build_planner_agent


def build_prompt() -> str:
    return (
        "Plan a two-night trip from Tokyo to Sapporo with a total budget of 50000 JPY. "
        "Include one or two simple activities and keep the output concise."
    )


def run() -> dict[str, Any]:
    agent = build_planner_agent(with_control=False)
    response = agent(build_prompt())
    print(response)
    return {"prompt": build_prompt(), "response": str(response)}


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
