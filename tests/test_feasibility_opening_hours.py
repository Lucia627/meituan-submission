#!/usr/bin/env python3
"""Tests for feasibility opening hours edge cases."""
import os, sys
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from tools.feasibility_tool import FeasibilityTool

def test_split_hours_gap_detection():
    """Plan during lunch break gap should be flagged."""
    ft = FeasibilityTool()
    plan = {
        "stages": [
            {
                "title": "第1站：用餐",
                "type": "meal",
                "start_time": "15:00",
                "end_time": "16:00",
                "selected": {"name": "Test", "opening_hours": "11:30-14:00, 17:30-22:00"},
            }
        ],
        "budget_estimate": 100,
    }
    result = ft.check_plan(plan)
    assert not result["feasible"], "Should be infeasible during gap"
    assert any("空档" in i for i in result["issues"]), f"Expected gap warning, got {result['issues']}"
    print("PASS: test_split_hours_gap_detection")

def test_overnight_hours():
    """Venue open past midnight should be handled."""
    ft = FeasibilityTool()
    plan = {
        "stages": [
            {
                "title": "第1站：用餐",
                "type": "meal",
                "start_time": "23:00",
                "end_time": "23:30",
                "selected": {"name": "Bar", "opening_hours": "18:00-04:00"},
            }
        ],
        "budget_estimate": 100,
    }
    result = ft.check_plan(plan)
    assert result["feasible"], f"Should be feasible overnight, got {result['issues']}"
    print("PASS: test_overnight_hours")

def test_buffer_time_warning():
    """Arriving less than 30 min before closing should warn."""
    ft = FeasibilityTool()
    plan = {
        "stages": [
            {
                "title": "第1站：用餐",
                "type": "meal",
                "start_time": "21:05",
                "end_time": "21:25",
                "selected": {"name": "Test", "opening_hours": "10:00-21:30"},
            }
        ],
        "budget_estimate": 100,
    }
    result = ft.check_plan(plan)
    assert any("不足30分钟" in i for i in result["issues"]), f"Expected buffer warning, got {result['issues']}"
    print("PASS: test_buffer_time_warning")

if __name__ == "__main__":
    test_split_hours_gap_detection()
    test_overnight_hours()
    test_buffer_time_warning()
    print("\nAll feasibility opening-hours tests passed!")
