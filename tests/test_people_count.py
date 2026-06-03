#!/usr/bin/env python3
"""专项测试：人数识别逻辑全面验证"""
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from agent.planner import Planner

planner = Planner()

test_cases = [
    # (输入, 期望人数, 说明)
    ("我和我的三个朋友", 4, "我+3朋友=4"),
    ("我和三个朋友", 4, "我+3朋友=4"),
    ("我和3个朋友", 4, "我+3朋友=4"),
    ("我约了三个朋友", 4, "我约+3朋友=4"),
    ("我们三个人", 3, "我们已包含我"),
    ("我们3个人", 3, "我们已包含我"),
    ("总共4个人", 4, "明确总数"),
    ("4个人", 4, "简单数字"),
    ("一家三口", 3, "一家X口"),
    ("我和老婆", 2, "夫妻两人"),
    ("我和老婆孩子", 3, "一家三口"),
    ("我和父母", 3, "我+父母=3"),
    ("一个人", 1, "单人"),
    ("独自", 1, "单人"),
    ("朋友4个人", 4, "朋友场景+数字"),
    ("我和两个同事", 3, "我+2同事=3"),
    ("约三个朋友", 4, "约暗示说话者在"),
    ("三个人", 3, "仅三人"),
    ("双方父母", 6, "双方父母+夫妇"),
    ("我和双方父母", 6, "我+双方父母+配偶"),
    ("我和4个人", 5, "我+4人=5"),
    ("我带了一个朋友", 2, "我+1朋友=2"),
    ("叫着两个同学", 3, "叫+2同学+我=3"),
]

passed = 0
failed = 0
for text, expected, desc in test_cases:
    result = planner._detect_people_count(text)
    status = "PASS" if result == expected else "FAIL"
    if result == expected:
        passed += 1
    else:
        failed += 1
    print(f"[{status}] {desc}")
    print(f"       输入: \"{text}\" → 期望: {expected}, 实际: {result}")
    print()

print("=" * 50)
print(f"结果: {passed}/{len(test_cases)} 通过, {failed} 失败")
if failed == 0:
    print("All people count tests passed!")
    sys.exit(0)
else:
    sys.exit(1)
