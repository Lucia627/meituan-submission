"""Non-interactive demo runner for judges.

This script exercises the full competition flow without requiring keyboard
input: natural-language request -> A/B/C planning -> plan selection ->
booking execution -> message sending. It uses only local Mock APIs.
"""
import os
import sys
import time
import io

# Force UTF-8 output on Windows to support emoji and Chinese characters
if sys.platform == "win32":
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'buffer'):
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from agent import CoordinatorAgent
from tools import (
    ActivityTool,
    BookingTool,
    FeasibilityTool,
    MessageTool,
    NavigationTool,
    RestaurantTool,
    ReviewTool,
    TimeWeatherTool,
)


def build_tools():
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


def print_plan_summary(plan):
    print(f"方案 {plan.get('label', '-')}: {plan.get('strategy')} | "
          f"{plan.get('start_time')} -> {plan.get('estimated_end_time')} | "
          f"约 {plan.get('budget_estimate')} 元")
    for stage in plan.get("stages", []):
        selected = stage.get("selected")
        if not selected:
            print(f"  - {stage.get('title')}: 无合适选项")
            continue
        wait = stage.get("wait_time_min")
        wait_text = f", 等位{wait}分钟" if wait else ""
        print(f"  - {stage.get('title')}: {selected.get('name')} "
              f"({stage.get('start_time')}-{stage.get('end_time')}{wait_text})")


def run_case(title, request, selected_label="A", contact="小张"):
    print("=" * 72)
    print(title)
    print(f"用户输入：{request}")
    agent = CoordinatorAgent(build_tools())

    start = time.time()
    result = agent.process(request)
    elapsed = time.time() - start

    print(f"\n[1] 规划完成，用时 {elapsed:.3f} 秒，stage={result.get('stage')}")
    if result.get("stage") != "proposal":
        print(result.get("proposal_text") or result.get("message"))
        return

    for plan in result.get("plans", []):
        print_plan_summary(plan)

    selected = agent.select_plan(selected_label)
    print(f"\n[2] 选择方案 {selected_label}")
    print_plan_summary(selected["plan"])

    executed = agent.handle_confirmation(True)
    print(f"\n[3] 执行预订，stage={executed.get('stage')}")
    for item in executed.get("execution_results", []):
        print(f"  - {item.get('status')}: "
              f"{item.get('booking_id') or item.get('order_id') or ''} "
              f"{item.get('message', '')}")

    sent = agent.send_plan_to_contact(contact)
    print(f"\n[4] 发送计划给 {contact}，status={sent.get('status')}")
    if sent.get("status") == "success":
        print("消息预览：")
        print(sent.get("message", "")[:500])
    print()


def run_failure_case():
    print("=" * 72)
    print("异常处理演示：指定满座餐厅后自动 fallback")
    request = "朋友4个人，下午想吃火锅，去凑凑火锅"
    agent = CoordinatorAgent(build_tools())
    result = agent.process(request)
    print(f"用户输入：{request}")
    print(f"stage={result.get('stage')}")

    for plan in result.get("plans", []):
        meal = next((s for s in plan.get("stages", []) if s.get("type") == "meal"), {})
        selected = meal.get("selected", {})
        print(f"方案 {plan.get('label')}: 餐厅={selected.get('name')}, "
              f"fallback={meal.get('fallback_applied')}, "
              f"reason={meal.get('fallback_reason')}")
    print()


def main():
    run_case(
        "家庭场景：孩子5岁 + 健康饮食约束",
        "今天下午是空的，想和老婆孩子出去玩几个小时，孩子5岁，老婆最近在减肥",
        selected_label="B",
        contact="老婆",
    )
    run_case(
        "朋友场景：4人聚会",
        "朋友4个人，2男2女，下午想出去逛逛，别离家太远",
        selected_label="A",
        contact="小张",
    )
    run_failure_case()


if __name__ == "__main__":
    main()
