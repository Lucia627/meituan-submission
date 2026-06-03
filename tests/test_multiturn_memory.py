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


def test_scene_preserved_across_turns():
    """第一轮说'带老婆孩子'，第二轮说'明天去'，scene仍为family。"""
    agent = CoordinatorAgent(get_tools())
    agent.process("带老婆孩子")
    result = agent.process("明天去")
    intent = agent.memory.user_intent
    assert intent.get("scene") == "family", f"期望 scene=family, 实际为 {intent.get('scene')}"
    print("PASS: test_scene_preserved_across_turns")


def test_people_count_preserved():
    """第一轮说'4个人'，第二轮说'想出去逛逛'，people_count仍为4。"""
    agent = CoordinatorAgent(get_tools())
    agent.process("4个人")
    result = agent.process("想出去逛逛")
    intent = agent.memory.user_intent
    assert intent.get("people_count") == 4, f"期望 people_count=4, 实际为 {intent.get('people_count')}"
    print("PASS: test_people_count_preserved")


def test_new_constraint_overrides_old():
    """第一轮说'吃清淡的'，第二轮说'想吃火锅'，diet_preference被覆盖。"""
    agent = CoordinatorAgent(get_tools())
    agent.process("吃清淡的")
    result = agent.process("想吃火锅")
    intent = agent.memory.user_intent
    # 新的 cuisine 信号存在，不应再继承旧的 diet_preference
    assert intent.get("constraints", {}).get("diet_preference") != "light", (
        f"diet_preference 应被覆盖，实际为 {intent.get('constraints', {}).get('diet_preference')}"
    )
    print("PASS: test_new_constraint_overrides_old")


def test_clarification_to_proposal_merge():
    """追问流程中，部分意图能正确合并。"""
    agent = CoordinatorAgent(get_tools())
    result1 = agent.process("出去逛逛")
    assert result1["stage"] == "clarification", "第一轮应触发追问"

    result2 = agent.process("和朋友4个人")
    assert result2["stage"] == "proposal", "第二轮补充后应直接生成方案"

    intent = result2.get("intent", {})
    assert intent.get("scene") == "friends", f"期望 scene=friends, 实际为 {intent.get('scene')}"
    assert intent.get("people_count") == 4, f"期望 people_count=4, 实际为 {intent.get('people_count')}"
    print("PASS: test_clarification_to_proposal_merge")


if __name__ == "__main__":
    test_scene_preserved_across_turns()
    test_people_count_preserved()
    test_new_constraint_overrides_old()
    test_clarification_to_proposal_merge()
    print("\nAll multiturn memory tests passed!")
