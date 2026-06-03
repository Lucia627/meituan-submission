#!/usr/bin/env python3
"""Regression tests for critical planning/execution blockers."""
import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from agent import CoordinatorAgent
from tools import (
    ActivityTool,
    BookingTool,
    FeasibilityTool,
    MessageTool,
    NavigationTool,
    RestaurantTool,
    ReviewTool,
    TimeWeatherTool,
)


def get_tools():
    return {
        "restaurant": RestaurantTool(),
        "activity": ActivityTool(),
        "booking": BookingTool(),
        "navigation": NavigationTool(),
        "message": MessageTool(),
        "time_weather": TimeWeatherTool(),
        "review": ReviewTool(),
        "feasibility": FeasibilityTool(),
    }


def test_select_plan_uses_cached_plan():
    agent = CoordinatorAgent(get_tools())
    result = agent.process("朋友4个人，2男2女，下午想出去逛逛")
    cached_b = result["plans"][1]

    selected = agent.select_plan("B")

    assert selected["stage"] == "proposal"
    assert selected["plan"] is cached_b
    assert agent.memory.proposed_plan is cached_b
    print("PASS: test_select_plan_uses_cached_plan")


def test_booking_rejects_unavailable_restaurant():
    booking = BookingTool()
    result = booking.run({
        "action": "reserve_restaurant",
        "target_id": "r004",
        "time": "18:00",
        "people_count": 4,
    })

    assert result["status"] == "failed"
    assert result["failure_type"] == "capacity_full"
    print("PASS: test_booking_rejects_unavailable_restaurant")


def test_explicit_unavailable_venue_falls_back_with_reason():
    agent = CoordinatorAgent(get_tools())
    result = agent.process("朋友4个人，下午想吃火锅，去凑凑火锅")

    assert result["intent"]["constraints"]["preferred_venue_id"] == "r004"
    for plan in result["plans"]:
        meal = next(s for s in plan["stages"] if s["type"] == "meal")
        assert meal["selected"]["id"] != "r004"
        assert meal.get("fallback_applied") is True
        assert "凑凑火锅" in meal.get("fallback_reason", "")
    print("PASS: test_explicit_unavailable_venue_falls_back_with_reason")


if __name__ == "__main__":
    test_select_plan_uses_cached_plan()
    test_booking_rejects_unavailable_restaurant()
    test_explicit_unavailable_venue_falls_back_with_reason()
    print("\nAll blocker regression tests passed!")
