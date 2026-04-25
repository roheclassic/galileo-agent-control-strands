from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

import agent_control

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from policies.setup_controls import ensure_post_deny_control
from src.agent import AGENT_DESCRIPTION, AGENT_NAME, build_planner_agent
from src.tools import _assemble_itinerary_post_guarded, search_flights, search_hotels


def build_prompt() -> str:
    return (
        "Plan a trip from Tokyo to Sapporo with a total budget of 20000 JPY. "
        "Flights are allowed, but keep the final plan concise."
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
    control_state = await ensure_post_deny_control(server_url=server_url, api_key=api_key)
    agent_control.init(
        agent_name=AGENT_NAME,
        agent_description=AGENT_DESCRIPTION,
        server_url=server_url,
        policy_refresh_interval_seconds=0,
    )
    return control_state


def _verify_post_deny() -> dict[str, Any]:
    flights = search_flights("Tokyo", "Sapporo", "2026-05-01", 20_000)
    hotels = search_hotels("Sapporo", "2026-05-01", "2026-05-03", 10_000)
    activities = [
        {"name": "Odori Park stroll", "estimated_cost": 5_000},
        {"name": "Sapporo Clock Tower visit", "estimated_cost": 4_500},
    ]
    constraints = {
        "total_budget": 20_000,
        "flight_allowed": True,
        "note": "Flights allowed; test total budget enforcement",
    }

    try:
        _assemble_itinerary_post_guarded(
            flights=flights,
            hotels=hotels,
            activities=activities,
            user_constraints=constraints,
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
    deny_check = _verify_post_deny()
    agent = build_planner_agent()
    prompt = build_prompt()
    try:
        response = agent(prompt)
        print(response)
        return {
            "prompt": prompt,
            "response": str(response),
            "control_state": control_state,
            "deny_check": deny_check,
            "expected": "deny",
        }
    except agent_control.ControlViolationError as exc:
        print(f"ControlViolationError: {exc}")
        return {
            "prompt": prompt,
            "error": str(exc),
            "control_name": exc.control_name,
            "control_state": control_state,
            "deny_check": deny_check,
            "expected": "deny",
        }


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
