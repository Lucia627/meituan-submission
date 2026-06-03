#!/usr/bin/env python3
import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from agent import CoordinatorAgent
from tools import (
    RestaurantTool, ActivityTool, BookingTool, NavigationTool,
    MessageTool, TimeWeatherTool, ReviewTool, FeasibilityTool,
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


def test_opening_hours_conflict_triggers_fallback():
    """构造一个plan使某stage的营业时间冲突，验证fallback_applied=True。"""
    agent = CoordinatorAgent(get_tools())
    plan = {
        "start_time": "23:00",
        "total_duration_hours": 1,
        "stages": [
            {
                "type": "meal",
                "title": "夜宵",
                "start_time": "23:00",
                "end_time": "23:30",
                "selected": {
                    "id": "r001",
                    "name": "云海肴云南菜",
                    "opening_hours": "10:30-21:30",
                    "location": "朝阳区大悦城6层",
                },
                "candidates": [
                    {
                        "id": "r002",
                        "name": "外婆家·杭帮菜",
                        "opening_hours": "10:30-21:00",
                        "location": "朝阳区大悦城6层",
                    },
                    {
                        "id": "r004",
                        "name": "凑凑火锅·茶憩",
                        "opening_hours": "11:00-02:00",
                        "location": "朝阳区大悦城7层",
                    },
                ],
            }
        ],
    }

    fixed = agent._auto_fix_feasibility(plan)
    stage = fixed["stages"][0]
    assert stage.get("fallback_applied") is True, "营业时间冲突应触发 fallback"
    print("PASS: test_opening_hours_conflict_triggers_fallback")


def test_auto_fix_replaces_with_compatible_venue():
    """验证替换后的venue营业时间兼容。"""
    agent = CoordinatorAgent(get_tools())
    plan = {
        "start_time": "23:00",
        "total_duration_hours": 1,
        "stages": [
            {
                "type": "meal",
                "title": "夜宵",
                "start_time": "23:00",
                "end_time": "23:30",
                "selected": {
                    "id": "r001",
                    "name": "云海肴云南菜",
                    "opening_hours": "10:30-21:30",
                    "location": "朝阳区大悦城6层",
                },
                "candidates": [
                    {
                        "id": "r002",
                        "name": "外婆家·杭帮菜",
                        "opening_hours": "10:30-21:00",
                        "location": "朝阳区大悦城6层",
                    },
                    {
                        "id": "r004",
                        "name": "凑凑火锅·茶憩",
                        "opening_hours": "11:00-02:00",
                        "location": "朝阳区大悦城7层",
                    },
                ],
            }
        ],
    }

    fixed = agent._auto_fix_feasibility(plan)
    stage = fixed["stages"][0]
    sel = stage["selected"]
    conflict = CoordinatorAgent._has_opening_conflict(
        sel.get("opening_hours", ""), stage["start_time"], stage["end_time"]
    )
    assert conflict is False, f"替换后的 venue {sel['name']} 仍与计划时间冲突"
    print("PASS: test_auto_fix_replaces_with_compatible_venue")


def test_all_plans_feasible_after_autofix():
    """验证auto-fix后所有plan的feasible=True。"""
    agent = CoordinatorAgent(get_tools())

    # Plan A: activity stage 营业时间冲突
    plan_a = {
        "start_time": "23:00",
        "total_duration_hours": 1,
        "stages": [
            {
                "type": "activity",
                "title": "夜游",
                "start_time": "23:00",
                "end_time": "23:30",
                "selected": {
                    "id": "a001",
                    "name": "朝阳公园",
                    "opening_hours": "10:00-22:00",
                    "location": "朝阳区朝阳公园南路1号",
                },
                "candidates": [
                    {
                        "id": "a002",
                        "name": "三里屯酒吧",
                        "opening_hours": "18:00-04:00",
                        "location": "朝阳区三里屯太古里北区",
                    }
                ],
            }
        ],
    }

    # Plan B: meal stage 营业时间冲突
    plan_b = {
        "start_time": "23:00",
        "total_duration_hours": 1,
        "stages": [
            {
                "type": "meal",
                "title": "夜宵",
                "start_time": "23:00",
                "end_time": "23:30",
                "selected": {
                    "id": "r002",
                    "name": "外婆家",
                    "opening_hours": "10:30-21:00",
                    "location": "朝阳区大悦城6层",
                },
                "candidates": [
                    {
                        "id": "r004",
                        "name": "凑凑火锅",
                        "opening_hours": "11:00-02:00",
                        "location": "朝阳区大悦城7层",
                    }
                ],
            }
        ],
    }

    for label, plan in [("A", plan_a), ("B", plan_b)]:
        fixed = agent._auto_fix_feasibility(plan)
        feasible = fixed.get("feasibility", {}).get("feasible", False)
        assert feasible is True, f"方案 {label} 在 auto-fix 后仍不可行"
    print("PASS: test_all_plans_feasible_after_autofix")


if __name__ == "__main__":
    test_opening_hours_conflict_triggers_fallback()
    test_auto_fix_replaces_with_compatible_venue()
    test_all_plans_feasible_after_autofix()
    print("\nAll feasibility autofix tests passed!")
