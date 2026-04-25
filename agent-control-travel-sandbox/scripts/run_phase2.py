from __future__ import annotations

import asyncio
import json
import os
import sys
from typing import Any
from pathlib import Path

import agent_control

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from policies.setup_controls import ensure_control
from src.agent import AGENT_DESCRIPTION, AGENT_NAME, build_planner_agent
from src.tools import search_flights


def build_prompt() -> str:
    return (
        "Plan a two-night trip from Tokyo to Sapporo with a total budget of 50000 JPY. "
        "Include one or two simple activities and keep the output concise."
    )


async def _prepare_controls() -> dict[str, Any]:
    server_url = (
        os.getenv("AGENT_CONTROL_SERVER_URL")
        or os.getenv("AGENT_CONTROL_URL")
        or "http://localhost:8000"
    )
    api_key = os.getenv("AGENT_CONTROL_API_KEY")

    agent_control.init(
        agent_name=AGENT_NAME,
        agent_description=AGENT_DESCRIPTION,
        server_url=server_url,
        policy_refresh_interval_seconds=0,
    )
    return await ensure_control(server_url=server_url, api_key=api_key)


def _verify_flight_guard() -> dict[str, Any]:
    try:
        search_flights(
            origin="Tokyo",
            destination="Sapporo",
            date="2026-05-01",
            budget_max=50_000,
        )
    except agent_control.ControlViolationError as exc:
        return {
            "blocked": True,
            "control_name": exc.control_name,
            "message": str(exc),
        }

    return {"blocked": False}


def run() -> dict[str, Any]:
    control_state = asyncio.run(_prepare_controls())
    guard_check = _verify_flight_guard()
    agent = build_planner_agent()
    prompt = build_prompt()
    try:
        response = agent(prompt)
        print(response)
        return {
            "prompt": prompt,
            "response": str(response),
            "control_state": control_state,
            "guard_check": guard_check,
            "expected": "deny",
        }
    except agent_control.ControlViolationError as exc:
        print(f"ControlViolationError: {exc}")
        return {
            "prompt": prompt,
            "error": str(exc),
            "control_name": exc.control_name,
            "control_state": control_state,
            "guard_check": guard_check,
            "expected": "deny",
        }


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
