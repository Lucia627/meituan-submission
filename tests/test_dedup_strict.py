#!/usr/bin/env python3
"""Strict deduplication tests for A/B/C plans."""
import os, sys
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from agent import CoordinatorAgent
from tools import RestaurantTool, ActivityTool, BookingTool, NavigationTool, MessageTool, TimeWeatherTool, ReviewTool, FeasibilityTool

def get_tools():
    return {
        "restaurant": RestaurantTool(), "activity": ActivityTool(),
        "booking": BookingTool(), "navigation": NavigationTool(),
        "message": MessageTool(), "time_weather": TimeWeatherTool(),
        "review": ReviewTool(), "feasibility": FeasibilityTool(),
    }

def test_abc_plans_have_no_venue_overlap():
    """A/B/C plans must not share any selected venue IDs."""
    agent = CoordinatorAgent(get_tools())
    result = agent.process("朋友4个人，下午想出去逛逛")
    plans = result.get("plans", [])
    assert len(plans) == 3, f"Expected 3 plans, got {len(plans)}"
    
    all_ids = set()
    for plan in plans:
        for stage in plan.get("stages", []):
            sel = stage.get("selected")
            if sel and sel.get("id"):
                vid = sel["id"]
                assert vid not in all_ids, f"Venue {vid} appears in multiple plans"
                all_ids.add(vid)
    print("PASS: test_abc_plans_have_no_venue_overlap")

def test_single_plan_has_no_duplicate_venues():
    """Each individual plan must not repeat venues."""
    agent = CoordinatorAgent(get_tools())
    result = agent.process("今天下午想和家人出去吃饭")
    for plan in result.get("plans", []):
        ids = []
        for stage in plan.get("stages", []):
            sel = stage.get("selected")
            if sel and sel.get("id"):
                ids.append(sel["id"])
        assert len(ids) == len(set(ids)), f"Plan {plan.get('label')} has duplicate venues: {ids}"
    print("PASS: test_single_plan_has_no_duplicate_venues")

if __name__ == "__main__":
    test_abc_plans_have_no_venue_overlap()
    test_single_plan_has_no_duplicate_venues()
    print("\nAll dedup tests passed!")
