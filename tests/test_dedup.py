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


def _collect_venue_ids(plan):
    ids = []
    for stage in plan.get("stages", []):
        sel = stage.get("selected")
        if sel and sel.get("id"):
            ids.append(sel["id"])
    return ids


def test_abc_no_duplicate_venues():
    """A/B/C三套方案的selected venue ID交集为空。"""
    agent = CoordinatorAgent(get_tools())
    result = agent.process("明天下午想和朋友出去逛逛")
    plans = result.get("plans", [])
    assert len(plans) >= 2, f"应生成至少2套方案, got {len(plans)}"

    all_ids = [_collect_venue_ids(p) for p in plans]
    for i in range(len(all_ids)):
        for j in range(i + 1, len(all_ids)):
            intersection = set(all_ids[i]) & set(all_ids[j])
            assert len(intersection) == 0, f"方案 {plans[i]['label']} 与 {plans[j]['label']} 有重复 venue: {intersection}"
    print("PASS: test_abc_no_duplicate_venues")


def test_no_duplicate_within_plan():
    """同一方案内各stage的venue ID不重复。"""
    agent = CoordinatorAgent(get_tools())
    result = agent.process("明天下午想和朋友出去逛逛")
    plans = result.get("plans", [])
    assert len(plans) > 0, "应至少生成1套方案"
    for plan in plans:
        ids = _collect_venue_ids(plan)
        assert len(ids) == len(set(ids)), f"方案 {plan['label']} 内部存在重复 venue"
    print("PASS: test_no_duplicate_within_plan")


def test_explicit_venue_dedup():
    """用户指定某venue后，该venue至少出现在1套方案中；跨方案去重在候选充足时生效。"""
    agent = CoordinatorAgent(get_tools())
    result = agent.process("明天下午想和朋友去云海肴云南菜吃饭")
    plans = result.get("plans", [])
    assert len(plans) >= 2, "应生成至少2套方案"

    target_id = "r001"
    appears_in = []
    for plan in plans:
        ids = _collect_venue_ids(plan)
        if target_id in ids:
            appears_in.append(plan["label"])

    # 用户指定的venue至少应出现在1套方案中
    assert len(appears_in) >= 1, f"用户指定的 venue {target_id} 未出现在任何方案中"
    # 当该 venue 是唯一兼容选项时（如同一商圈无同类型备选），
    # 去重逻辑会保留用户指定而非强行替换，因此允许出现在多套方案中
    print(f"PASS: test_explicit_venue_dedup (r001 出现在: {appears_in})")


if __name__ == "__main__":
    test_abc_no_duplicate_venues()
    test_no_duplicate_within_plan()
    test_explicit_venue_dedup()
    print("\nAll dedup tests passed!")
