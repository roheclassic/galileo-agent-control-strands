from __future__ import annotations

import asyncio
import os
import sys
from typing import Any
from pathlib import Path

import agent_control

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agent import AGENT_DESCRIPTION, AGENT_NAME
import src.tools  # noqa: F401  # Registers @control-decorated steps.

CONTROL_NAME = "flight-budget-guard"
STEER_CONTROL_NAME = "itinerary-flight-conflict-steer"
POST_DENY_CONTROL_NAME = "itinerary-total-budget-deny"


def build_control_data() -> dict[str, Any]:
    return {
        "description": (
            "Block flight searches when the requested budget is at or above "
            "the 80% budget threshold used in the travel sandbox."
        ),
        "enabled": True,
        "execution": "server",
        "scope": {
            "step_types": ["tool"],
            "step_names": ["search_flights"],
            "stages": ["pre"],
        },
        "condition": {
            "selector": {"path": "input.budget_max"},
            "evaluator": {
                "name": "regex",
                "config": {
                    "pattern": r"^(?:[4-9][0-9]{4}|[1-9][0-9]{5,})$",
                },
            },
        },
        "action": {"decision": "deny"},
        "tags": ["phase-2", "flight", "budget", "deny"],
    }


def build_itinerary_control_data() -> dict[str, Any]:
    return {
        "description": (
            "Steer itinerary assembly when flights are present but the user "
            "explicitly disallows flying."
        ),
        "enabled": True,
        "execution": "server",
        "scope": {
            "step_types": ["tool"],
            "step_names": ["assemble_itinerary"],
            "stages": ["pre"],
        },
        "condition": {
            "and": [
                {
                    "selector": {"path": "input"},
                    "evaluator": {
                        "name": "regex",
                        "config": {
                            "pattern": r"flight_allowed': False",
                        },
                    },
                },
                {
                    "selector": {"path": "input"},
                    "evaluator": {
                        "name": "regex",
                        "config": {
                            "pattern": r"(Aurora Air|Northwind|Skyline Express)",
                        },
                    },
                },
            ]
        },
        "action": {
            "decision": "steer",
            "steering_context": {
                "message": (
                    "User explicitly disallowed flights, but flight options are "
                    "present. Remove flights from the itinerary and retry with "
                    "ground-only or no-flight alternatives."
                )
            },
        },
        "tags": ["phase-3", "itinerary", "flight", "steer"],
    }


def build_post_deny_control_data() -> dict[str, Any]:
    return {
        "description": "Deny itinerary assembly when the final trip exceeds the total budget.",
        "enabled": True,
        "execution": "server",
        "scope": {
            "step_types": ["tool"],
            "step_names": ["assemble_itinerary"],
            "stages": ["post"],
        },
        "condition": {
            "selector": {"path": "output"},
            "evaluator": {
                "name": "regex",
                "config": {
                    "pattern": r"'within_budget': False",
                },
            },
        },
        "action": {"decision": "deny"},
        "tags": ["phase-4", "itinerary", "budget", "deny"],
    }


def _control_id(record: dict[str, Any]) -> int | None:
    value = record.get("control_id", record.get("id"))
    return int(value) if value is not None else None


async def ensure_control(server_url: str, api_key: str | None) -> dict[str, Any]:
    existing = await agent_control.list_controls(
        server_url=server_url,
        api_key=api_key,
        name=CONTROL_NAME,
        limit=20,
    )
    for control in existing.get("controls", []):
        if control.get("name") == CONTROL_NAME:
            control_id = _control_id(control)
            if control_id is None:
                raise RuntimeError("Existing control missing control_id.")
            await agent_control.add_agent_control(
                agent_name=AGENT_NAME,
                control_id=control_id,
                server_url=server_url,
                api_key=api_key,
            )
            return {"control_id": control_id, "configured": True, "reused": True}

    created = await agent_control.create_control(
        name=CONTROL_NAME,
        data=build_control_data(),
        server_url=server_url,
        api_key=api_key,
    )
    control_id = _control_id(created)
    if control_id is None:
        raise RuntimeError("Created control missing control_id.")

    await agent_control.add_agent_control(
        agent_name=AGENT_NAME,
        control_id=control_id,
        server_url=server_url,
        api_key=api_key,
    )
    return {"control_id": control_id, "configured": True, "reused": False}


async def ensure_itinerary_control(server_url: str, api_key: str | None) -> dict[str, Any]:
    existing = await agent_control.list_controls(
        server_url=server_url,
        api_key=api_key,
        name=STEER_CONTROL_NAME,
        limit=20,
    )
    for control in existing.get("controls", []):
        if control.get("name") == STEER_CONTROL_NAME:
            control_id = _control_id(control)
            if control_id is None:
                raise RuntimeError("Existing control missing control_id.")
            await agent_control.delete_control(
                control_id=control_id,
                force=True,
                server_url=server_url,
                api_key=api_key,
            )
            break

    created = await agent_control.create_control(
        name=STEER_CONTROL_NAME,
        data=build_itinerary_control_data(),
        server_url=server_url,
        api_key=api_key,
    )
    control_id = _control_id(created)
    if control_id is None:
        raise RuntimeError("Created control missing control_id.")

    await agent_control.add_agent_control(
        agent_name=AGENT_NAME,
        control_id=control_id,
        server_url=server_url,
        api_key=api_key,
    )
    return {"control_id": control_id, "configured": True, "reused": False}


async def ensure_post_deny_control(server_url: str, api_key: str | None) -> dict[str, Any]:
    existing = await agent_control.list_controls(
        server_url=server_url,
        api_key=api_key,
        name=POST_DENY_CONTROL_NAME,
        limit=20,
    )
    for control in existing.get("controls", []):
        if control.get("name") == POST_DENY_CONTROL_NAME:
            control_id = _control_id(control)
            if control_id is None:
                raise RuntimeError("Existing control missing control_id.")
            await agent_control.delete_control(
                control_id=control_id,
                force=True,
                server_url=server_url,
                api_key=api_key,
            )
            break

    created = await agent_control.create_control(
        name=POST_DENY_CONTROL_NAME,
        data=build_post_deny_control_data(),
        server_url=server_url,
        api_key=api_key,
    )
    control_id = _control_id(created)
    if control_id is None:
        raise RuntimeError("Created control missing control_id.")

    await agent_control.add_agent_control(
        agent_name=AGENT_NAME,
        control_id=control_id,
        server_url=server_url,
        api_key=api_key,
    )
    return {"control_id": control_id, "configured": True, "reused": False}


def main() -> None:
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

    result = asyncio.run(ensure_control(server_url=server_url, api_key=api_key))
    print(result)


if __name__ == "__main__":
    main()
