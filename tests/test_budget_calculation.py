#!/usr/bin/env python3
"""Tests for budget calculation correctness."""
import os, sys
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from agent.coordinator_agent import CoordinatorAgent
from tools import RestaurantTool, ActivityTool, BookingTool, NavigationTool, MessageTool, TimeWeatherTool, ReviewTool, FeasibilityTool

def get_tools():
    return {
        "restaurant": RestaurantTool(), "activity": ActivityTool(),
        "booking": BookingTool(), "navigation": NavigationTool(),
        "message": MessageTool(), "time_weather": TimeWeatherTool(),
        "review": ReviewTool(), "feasibility": FeasibilityTool(),
    }

def test_budget_excludes_last_stage_transport():
    """Budget should NOT add transport fee for the last stage."""
    agent = CoordinatorAgent(get_tools())
    result = agent.process("朋友4个人，下午想出去逛逛")
    plan = result["plans"][0]
    stages = plan["stages"]
    
    # Manual calculation
    expected = 0
    for i, stage in enumerate(stages):
        if stage.get("is_rest"):
            continue
        sel = stage.get("selected")
        if sel:
            expected += sel.get("price_per_person", 0) * plan.get("people_count", 4)
            if i < len(stages) - 1 and stage.get("travel_to_next"):
                expected += 15
    
    assert plan["budget_estimate"] == expected, f"Budget mismatch: {plan['budget_estimate']} != {expected}"
    print("PASS: test_budget_excludes_last_stage_transport")

if __name__ == "__main__":
    test_budget_excludes_last_stage_transport()
    print("\nAll budget tests passed!")
