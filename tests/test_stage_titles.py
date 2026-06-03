#!/usr/bin/env python3
"""专项测试：阶段编号动态刷新"""
import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from agent.planner import Planner


def test_swap():
    stages = [
        {'type': 'activity', 'title': '第1站：游玩', 'order': 1},
        {'type': 'meal', 'title': '第2站：用餐', 'order': 2},
        {'type': 'extra', 'title': '第3站：附加活动/收尾', 'order': 3},
    ]
    stages[0], stages[1] = stages[1], stages[0]
    Planner.refresh_stage_titles(stages)
    assert stages[0]['title'] == '第1站：用餐', f"got {stages[0]['title']}"
    assert stages[0]['order'] == 1
    assert stages[1]['title'] == '第2站：游玩'
    assert stages[1]['order'] == 2
    assert stages[2]['title'] == '第3站：附加活动/收尾'
    assert stages[2]['order'] == 3
    print("PASS: test_swap")


def test_delete_middle():
    stages = [
        {'type': 'activity', 'title': '第1站：游玩', 'order': 1},
        {'type': 'meal', 'title': '第2站：用餐', 'order': 2},
        {'type': 'extra', 'title': '第3站：附加活动/收尾', 'order': 3},
    ]
    stages.pop(1)
    Planner.refresh_stage_titles(stages)
    assert stages[0]['title'] == '第1站：游玩'
    assert stages[0]['order'] == 1
    assert stages[1]['title'] == '第2站：附加活动/收尾'
    assert stages[1]['order'] == 2
    print("PASS: test_delete_middle")


def test_insert_rest():
    stages = [
        {'type': 'activity', 'title': '第1站：游玩', 'order': 1},
        {'type': 'meal', 'title': '第2站：用餐', 'order': 2},
        {'type': 'extra', 'title': '第3站：附加活动/收尾', 'order': 3},
    ]
    stages.insert(1, {'type': 'rest', 'title': '旧标题', 'order': 99})
    Planner.refresh_stage_titles(stages)
    assert stages[0]['title'] == '第1站：游玩'
    assert stages[1]['title'] == '第2站：休息/缓冲'
    assert stages[2]['title'] == '第3站：用餐'
    assert stages[3]['title'] == '第4站：附加活动/收尾'
    print("PASS: test_insert_rest")


def test_meal_first():
    stages = [
        {'type': 'meal', 'title': '第2站：用餐', 'order': 2},
        {'type': 'activity', 'title': '第1站：游玩', 'order': 1},
        {'type': 'extra', 'title': '第3站：附加活动/收尾', 'order': 3},
    ]
    Planner.refresh_stage_titles(stages)
    assert stages[0]['title'] == '第1站：用餐', f"got {stages[0]['title']}"
    assert stages[1]['title'] == '第2站：游玩'
    assert stages[2]['title'] == '第3站：附加活动/收尾'
    print("PASS: test_meal_first")


if __name__ == "__main__":
    test_swap()
    test_delete_middle()
    test_insert_rest()
    test_meal_first()
    print("\nAll stage title refresh tests passed!")
