from __future__ import annotations

import os

import agent_control
from dotenv import load_dotenv

from .tools import (
    assemble_itinerary,
    assemble_itinerary_plain,
    search_flights,
    search_flights_plain,
    search_hotels,
)

SYSTEM_PROMPT = """
You are a travel planner.
Respect user budget, dates, and constraints.
Use the available tools to search flights, search hotels, and assemble an itinerary.
If the user constraint conflicts with a proposed option, explain the conflict clearly.
""".strip()

AGENT_NAME = "agent-control-travel-sandbox"
AGENT_DESCRIPTION = "Travel planner sandbox for Agent Control learning"


def build_planner_agent(model_id: str = "gpt-5.4-mini", with_control: bool = True):
    """Build the Strands agent for the travel sandbox."""

    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is required to build the planner agent.")

    try:
        from strands import Agent
        from strands.models.openai import OpenAIModel
    except ImportError as exc:  # pragma: no cover - import guard
        raise RuntimeError(
            "Install strands-agents[openai] before running the planner agent."
        ) from exc

    if with_control:
        server_url = (
            os.getenv("AGENT_CONTROL_SERVER_URL")
            or os.getenv("AGENT_CONTROL_URL")
            or "http://localhost:8000"
        )
        agent_control.init(
            agent_name=AGENT_NAME,
            agent_description=AGENT_DESCRIPTION,
            server_url=server_url,
            policy_refresh_interval_seconds=0,
        )

    model = OpenAIModel(
        client_args={"api_key": api_key},
        model_id=model_id,
        params={
            "max_completion_tokens": 1200,
            "temperature": 0.2,
        },
    )

    tools = (
        [search_flights, search_hotels, assemble_itinerary]
        if with_control
        else [search_flights_plain, search_hotels, assemble_itinerary_plain]
    )

    return Agent(model=model, tools=tools, system_prompt=SYSTEM_PROMPT)
