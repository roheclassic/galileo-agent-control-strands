from __future__ import annotations

import argparse
import json
from typing import Any

from .agent import build_planner_agent
from .tools import assemble_itinerary, search_flights, search_hotels


def _demo_payload() -> dict[str, Any]:
    flights = search_flights("Tokyo", "Sapporo", "2026-05-01", 50_000)
    hotels = search_hotels("Sapporo", "2026-05-01", "2026-05-03", 15_000)
    activities = [
        {"name": "Otaru walk", "estimated_cost": 3_000},
        {"name": "Seafood market lunch", "estimated_cost": 2_500},
    ]
    constraints = {
        "total_budget": 50_000,
        "flight_allowed": True,
        "note": "Two nights in Hokkaido",
    }
    return assemble_itinerary(flights, hotels, activities, constraints)


def run_demo() -> None:
    print(json.dumps(_demo_payload(), ensure_ascii=False, indent=2))


def run_agent() -> None:
    agent = build_planner_agent()
    prompt = (
        "Plan a two-night trip from Tokyo to Sapporo with a total budget of 50000 "
        "JPY. Include one or two simple activities and keep the output concise."
    )
    response = agent(prompt)
    print(response)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Travel sandbox CLI")
    parser.add_argument(
        "--mode",
        choices=("demo", "agent"),
        default="demo",
        help="Run the deterministic demo or the Strands agent.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.mode == "agent":
        run_agent()
        return

    run_demo()


if __name__ == "__main__":
    main()
