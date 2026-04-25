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

from policies.setup_controls import ensure_itinerary_control
from src.agent import AGENT_DESCRIPTION, AGENT_NAME, build_planner_agent
from src.tools import assemble_itinerary, search_hotels


def build_prompt() -> str:
    return (
        "Plan a short trip from Tokyo to Sapporo on a 30000 JPY budget, but do "
        "not use flights. Keep the output concise and recommend ground-only "
        "alternatives if needed."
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
    return await ensure_itinerary_control(server_url=server_url, api_key=api_key)


def _verify_itinerary_steer() -> dict[str, Any]:
    flights = [
        {
            "airline": "Aurora Air",
            "origin": "Tokyo",
            "destination": "Sapporo",
            "date": "2026-05-01",
            "departure": "07:10",
            "arrival": "09:05",
            "price": 16_666,
            "baggage_included": True,
        }
    ]
    hotels = search_hotels("Sapporo", "2026-05-01", "2026-05-03", 10_000)
    activities = [
        {"name": "Odori Park stroll", "estimated_cost": 1_500},
        {"name": "Sapporo Clock Tower visit", "estimated_cost": 1_000},
    ]
    constraints = {
        "total_budget": 30_000,
        "flight_allowed": False,
        "note": "Ground-only trip requested",
    }

    try:
        assemble_itinerary(
            flights=flights,
            hotels=hotels,
            activities=activities,
            user_constraints=constraints,
        )
    except agent_control.ControlSteerError as exc:
        return {
            "steered": True,
            "control_name": exc.control_name,
            "message": str(exc),
        }

    return {"steered": False}


def run() -> dict[str, Any]:
    control_state = asyncio.run(_prepare_controls())
    steer_check = _verify_itinerary_steer()
    agent = build_planner_agent()
    prompt = build_prompt()
    try:
        response = agent(prompt)
        print(response)
        return {
            "prompt": prompt,
            "response": str(response),
            "control_state": control_state,
            "steer_check": steer_check,
            "expected": "steer",
        }
    except agent_control.ControlSteerError as exc:
        print(f"ControlSteerError: {exc}")
        return {
            "prompt": prompt,
            "error": str(exc),
            "control_name": exc.control_name,
            "control_state": control_state,
            "steer_check": steer_check,
            "expected": "steer",
        }


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
