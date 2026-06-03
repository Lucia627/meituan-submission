#!/usr/bin/env python3
import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from agent.route_agent import RouteAgent
from tools.navigation_tool import NavigationTool


def _total_distance(plan, nav_tool):
    stages = plan.get("stages", [])
    locs = []
    for s in stages:
        sel = s.get("selected")
        if sel and sel.get("location"):
            locs.append(sel["location"])
    total = 0.0
    for i in range(len(locs) - 1):
        total += nav_tool._estimate_distance(locs[i], locs[i + 1])
    return total


def test_same_mall_clustering():
    """构造3个同商场的venue，验证优化后被连排。"""
    nav_tool = NavigationTool()
    router = RouteAgent({"navigation": nav_tool})

    plan = {
        "start_time": "14:00",
        "total_duration_hours": 5,
        "stages": [
            {
                "type": "activity2",
                "title": "活动1",
                "selected": {
                    "id": "v1",
                    "name": "大悦城活动",
                    "location": "朝阳区大悦城5层",
                    "mall": "大悦城",
                },
            },
            {
                "type": "activity",
                "title": "活动2",
                "selected": {
                    "id": "v2",
                    "name": "合生汇活动",
                    "location": "朝阳区合生汇B2",
                    "mall": "合生汇",
                },
            },
            {
                "type": "meal",
                "title": "用餐",
                "selected": {
                    "id": "v3",
                    "name": "大悦城餐厅",
                    "location": "朝阳区大悦城6层",
                    "mall": "大悦城",
                },
            },
        ],
    }

    original = router.optimize_route(plan)
    assert original.get("route_optimized") is True, "Expected route to be optimized"

    stages = original["stages"]
    malls = [RouteAgent._extract_mall(s.get("selected")) for s in stages]
    # 大悦城 venues should be consecutive
    dayue_indices = [i for i, m in enumerate(malls) if m == "大悦城"]
    assert dayue_indices == [dayue_indices[0], dayue_indices[0] + 1], "同商场 venue 应被连排"

    print("PASS: test_same_mall_clustering")


def test_route_saves_distance():
    """验证优化后的总距离 <= 优化前。"""
    nav_tool = NavigationTool()
    router = RouteAgent({"navigation": nav_tool})

    plan = {
        "start_time": "14:00",
        "total_duration_hours": 5,
        "stages": [
            {
                "type": "activity",
                "title": "活动A",
                "selected": {
                    "id": "v1",
                    "name": "国贸活动",
                    "location": "朝阳区国贸商城",
                },
            },
            {
                "type": "activity2",
                "title": "活动B",
                "selected": {
                    "id": "v2",
                    "name": "三里屯活动",
                    "location": "朝阳区三里屯太古里北区",
                },
            },
            {
                "type": "meal",
                "title": "用餐",
                "selected": {
                    "id": "v3",
                    "name": "合生汇餐厅",
                    "location": "朝阳区合生汇B2",
                },
            },
            {
                "type": "extra",
                "title": "额外",
                "selected": {
                    "id": "v4",
                    "name": "大悦城甜品",
                    "location": "朝阳区大悦城1层",
                },
            },
        ],
    }

    before = _total_distance(plan, nav_tool)
    optimized = router.optimize_route(plan)
    after = _total_distance(optimized, nav_tool)

    assert after <= before, f"优化后距离应更小或相等: before={before}, after={after}"
    print("PASS: test_route_saves_distance")


if __name__ == "__main__":
    test_same_mall_clustering()
    test_route_saves_distance()
    print("\nAll route optimization tests passed!")
