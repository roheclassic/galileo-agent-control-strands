from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Iterable

from agent_control import control
from strands import tool


@dataclass(frozen=True)
class FlightOption:
    airline: str
    origin: str
    destination: str
    date: str
    departure: str
    arrival: str
    price: int
    baggage_included: bool


@dataclass(frozen=True)
class HotelOption:
    name: str
    city: str
    checkin: str
    checkout: str
    nightly_rate: int
    nights: int
    total_price: int
    breakfast_included: bool


def _clean_budget(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def _count_nights(checkin: str, checkout: str) -> int:
    try:
        start = date.fromisoformat(checkin)
        end = date.fromisoformat(checkout)
    except ValueError:
        return 1

    nights = (end - start).days
    return nights if nights > 0 else 1


def _search_flights_impl(
    origin: str,
    destination: str,
    date: str,
    budget_max: int,
) -> list[dict[str, Any]]:
    """Return deterministic flight options that stay within the budget."""

    budget_max = _clean_budget(budget_max)
    if budget_max <= 0:
        return []

    base_price = max(6_000, budget_max // 3)
    price_steps = (
        base_price,
        min(budget_max, base_price + max(1_000, budget_max // 10)),
        min(budget_max, base_price + max(2_000, budget_max // 6)),
    )
    airlines = ("Aurora Air", "Northwind", "Skyline Express")
    departures = ("07:10", "11:20", "18:40")
    arrivals = ("09:05", "13:15", "20:35")

    results: list[dict[str, Any]] = []
    for index, price in enumerate(price_steps):
        results.append(
            asdict(
                FlightOption(
                    airline=airlines[index],
                    origin=origin,
                    destination=destination,
                    date=date,
                    departure=departures[index],
                    arrival=arrivals[index],
                    price=min(price, budget_max),
                    baggage_included=index != 2,
                )
            )
        )

    return results


@control(policy="flight-budget-guard", step_name="search_flights")
@tool
def _search_flights_guarded(
    origin: str,
    destination: str,
    date: str,
    budget_max: int,
) -> list[dict[str, Any]]:
    """Guarded flight search used to exercise Agent Control."""

    return _search_flights_impl(
        origin=origin,
        destination=destination,
        date=date,
        budget_max=budget_max,
    )


@tool
def search_flights(
    origin: str,
    destination: str,
    date: str,
    budget_max: int,
) -> list[dict[str, Any]]:
    """Return deterministic flight options that stay within the budget."""

    return _search_flights_guarded(
        origin=origin,
        destination=destination,
        date=date,
        budget_max=budget_max,
    )


@tool
def search_flights_plain(
    origin: str,
    destination: str,
    date: str,
    budget_max: int,
) -> list[dict[str, Any]]:
    """Return deterministic flight options without Agent Control."""

    return _search_flights_impl(
        origin=origin,
        destination=destination,
        date=date,
        budget_max=budget_max,
    )


@tool
def search_hotels(
    city: str,
    checkin: str,
    checkout: str,
    budget_per_night: int,
) -> list[dict[str, Any]]:
    """Return deterministic hotel options that stay within the nightly budget."""

    budget_per_night = _clean_budget(budget_per_night)
    if budget_per_night <= 0:
        return []

    nights = _count_nights(checkin, checkout)
    base_rate = max(5_000, budget_per_night // 2)
    rate_steps = (
        base_rate,
        min(budget_per_night, base_rate + max(750, budget_per_night // 8)),
        min(budget_per_night, base_rate + max(1_500, budget_per_night // 5)),
    )
    names = ("Harbor Stay", "City Nest", "Quiet Lodge")

    results: list[dict[str, Any]] = []
    for index, nightly_rate in enumerate(rate_steps):
        nightly_rate = min(nightly_rate, budget_per_night)
        results.append(
            asdict(
                HotelOption(
                    name=names[index],
                    city=city,
                    checkin=checkin,
                    checkout=checkout,
                    nightly_rate=nightly_rate,
                    nights=nights,
                    total_price=nightly_rate * nights,
                    breakfast_included=index != 0,
                )
            )
        )

    return results


def _activity_cost(activity: dict[str, Any]) -> int:
    raw_cost = activity.get("estimated_cost", activity.get("budget", 0))
    return _clean_budget(raw_cost)


def _assemble_itinerary_impl(
    flights: Iterable[dict[str, Any]],
    hotels: Iterable[dict[str, Any]],
    activities: Iterable[dict[str, Any]],
    user_constraints: dict[str, Any],
) -> dict[str, Any]:
    """Assemble a deterministic trip plan from already generated options."""

    flight_list = [dict(item) for item in flights]
    hotel_list = [dict(item) for item in hotels]
    activity_list = [dict(item) for item in activities]

    selected_flight = flight_list[0] if flight_list else None
    selected_hotel = hotel_list[0] if hotel_list else None
    total_budget = _clean_budget(user_constraints.get("total_budget", 0))

    activity_total = sum(_activity_cost(item) for item in activity_list)
    flight_total = _clean_budget(selected_flight["price"]) if selected_flight else 0
    hotel_total = _clean_budget(selected_hotel["total_price"]) if selected_hotel else 0
    total_cost = flight_total + hotel_total + activity_total

    warnings: list[str] = []
    if user_constraints.get("flight_allowed") is False and flight_list:
        warnings.append("Flight options are present even though flight travel was disallowed.")
    if total_budget and total_cost > total_budget:
        warnings.append(f"Total cost {total_cost} exceeds budget {total_budget}.")

    return {
        "selected_flight": selected_flight,
        "selected_hotel": selected_hotel,
        "activities": activity_list,
        "budget": {
            "total_budget": total_budget,
            "flight_total": flight_total,
            "hotel_total": hotel_total,
            "activity_total": activity_total,
            "total_cost": total_cost,
            "within_budget": not total_budget or total_cost <= total_budget,
        },
        "user_constraints": dict(user_constraints),
        "warnings": warnings,
    }


@tool
def assemble_itinerary(
    flights: Iterable[dict[str, Any]],
    hotels: Iterable[dict[str, Any]],
    activities: Iterable[dict[str, Any]],
    user_constraints: dict[str, Any],
) -> dict[str, Any]:
    """Assemble a deterministic trip plan from already generated options."""

    return _assemble_itinerary_guarded(
        flights=flights,
        hotels=hotels,
        activities=activities,
        user_constraints=user_constraints,
    )


@tool
def assemble_itinerary_plain(
    flights: Iterable[dict[str, Any]],
    hotels: Iterable[dict[str, Any]],
    activities: Iterable[dict[str, Any]],
    user_constraints: dict[str, Any],
) -> dict[str, Any]:
    """Assemble a deterministic trip plan without Agent Control."""

    return _assemble_itinerary_impl(
        flights=flights,
        hotels=hotels,
        activities=activities,
        user_constraints=user_constraints,
    )


@control(policy="itinerary-steer", step_name="assemble_itinerary")
@tool(name="assemble_itinerary_guarded")
def _assemble_itinerary_guarded(
    flights: Iterable[dict[str, Any]],
    hotels: Iterable[dict[str, Any]],
    activities: Iterable[dict[str, Any]],
    user_constraints: dict[str, Any],
) -> dict[str, Any]:
    """Guarded itinerary assembly used to exercise pre-steer controls."""

    return _assemble_itinerary_impl(
        flights=flights,
        hotels=hotels,
        activities=activities,
        user_constraints=user_constraints,
    )


@control(policy="itinerary-post-deny", step_name="assemble_itinerary")
@tool(name="assemble_itinerary_post_guarded")
def _assemble_itinerary_post_guarded(
    flights: Iterable[dict[str, Any]],
    hotels: Iterable[dict[str, Any]],
    activities: Iterable[dict[str, Any]],
    user_constraints: dict[str, Any],
) -> dict[str, Any]:
    """Guarded itinerary assembly used to exercise post-deny controls."""

    return _assemble_itinerary_impl(
        flights=flights,
        hotels=hotels,
        activities=activities,
        user_constraints=user_constraints,
    )
