#!/usr/bin/env python3
"""专项测试：乱码/无意义输入防护 + 追问引导"""
import sys
import os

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


def test_garbage_input():
    """乱码输入应该返回追问，不生成方案。"""
    agent = CoordinatorAgent(get_tools())
    for garbage in ["asdfghjkl", "123456789", "qwertyuiop", "!!!@@@###", "xyzabc"]:
        result = agent.process(garbage)
        assert result["stage"] == "clarification", f"'{garbage}' should trigger clarification, got {result['stage']}"
        assert "unrecognizable" in result.get("missing_info", []), f"'{garbage}' missing_info should contain 'unrecognizable'"
        assert len(result.get("plans", [])) == 0, f"'{garbage}' should not generate plans"
    print("PASS: test_garbage_input")


def test_insufficient_info_core_intent():
    """只有人数没有时间/场景，应该追问核心意图。"""
    agent = CoordinatorAgent(get_tools())
    result = agent.process("4个人")
    assert result["stage"] == "clarification"
    assert "core_intent" in result.get("missing_info", [])
    print("PASS: test_insufficient_info_core_intent")


def test_insufficient_info_people():
    """只有场景没有人，应该追问人数。"""
    agent = CoordinatorAgent(get_tools())
    # "老人" → scene=elderly, no default people_count
    result = agent.process("老人")
    assert result["stage"] == "clarification"
    assert "people" in result.get("missing_info", [])
    print("PASS: test_insufficient_info_people")


def test_sufficient_info_direct_proposal():
    """完整意图应该直接生成方案。"""
    agent = CoordinatorAgent(get_tools())
    result = agent.process("今天下午想和朋友出去逛逛")
    assert result["stage"] == "proposal", f"Expected proposal, got {result['stage']}"
    assert len(result.get("plans", [])) > 0
    print("PASS: test_sufficient_info_direct_proposal")


def test_clarification_flow():
    """追问流程：第一轮信息不足 → 追问 → 第二轮补充后生成方案。"""
    agent = CoordinatorAgent(get_tools())

    # Round 1: vague activity intent, missing people and time
    result = agent.process("出去逛逛")
    assert result["stage"] == "clarification"
    assert "people" in result.get("missing_info", [])

    # Round 2: clarify with scene + people
    result = agent.process("和朋友4个人")
    assert result["stage"] == "proposal", f"Expected proposal after clarification, got {result['stage']}"
    assert len(result.get("plans", [])) > 0
    # Merged intent should have scene + people_count
    intent = result.get("intent", {})
    assert intent.get("scene") == "friends"
    assert intent.get("people_count") == 4
    print("PASS: test_clarification_flow")


def test_clarification_flow_multi_round():
    """多轮追问：日期 → 活动意图，合并后直接生成方案。"""
    agent = CoordinatorAgent(get_tools())

    # Round 1: only date, no core intent
    result = agent.process("明天")
    assert result["stage"] == "clarification"
    assert "core_intent" in result.get("missing_info", [])

    # Round 2: add activity intent → merged with date, sufficient
    result = agent.process("想出去逛逛")
    assert result["stage"] == "proposal"
    intent = result.get("intent", {})
    assert intent.get("target_date") is not None
    assert intent.get("signals", {}).get("has_activity") == True
    print("PASS: test_clarification_flow_multi_round")


def test_partial_chinese_garbage():
    """中文乱码/无意义组合。"""
    agent = CoordinatorAgent(get_tools())
    for garbage in ["啊啊啊啊啊", "嗯嗯嗯", "哦哦哦", "哈哈哈", "呜呜呜"]:
        result = agent.process(garbage)
        assert result["stage"] == "clarification", f"'{garbage}' should trigger clarification"
    print("PASS: test_partial_chinese_garbage")


if __name__ == "__main__":
    test_garbage_input()
    test_insufficient_info_core_intent()
    test_insufficient_info_people()
    test_sufficient_info_direct_proposal()
    test_clarification_flow()
    test_clarification_flow_multi_round()
    test_partial_chinese_garbage()
    print("\nAll clarification tests passed!")
