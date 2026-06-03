"""Enhanced command-line interface for the activity planning agent.

Features:
- ANSI color support for Windows and Unix
- Animated progress indicators
- Card-style plan display
- Friendly prompts and emoji-rich output
"""
import sys
import time
import threading
from typing import Optional

# Auto-detect project root when running cli.py directly
if __name__ == "__main__":
    import os
    _project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _project_root not in sys.path:
        sys.path.insert(0, _project_root)

from agent import CoordinatorAgent
from tools import (
    RestaurantTool,
    ActivityTool,
    BookingTool,
    NavigationTool,
    MessageTool,
    TimeWeatherTool,
    ReviewTool,
    FeasibilityTool,
)


# ==================== ANSI Colors ====================
class Color:
    """ANSI color codes."""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"


def _enable_ansi_on_windows():
    """Enable ANSI colors on Windows."""
    if sys.platform == "win32":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
        except Exception:
            pass


_enable_ansi_on_windows()


def c(text: str, color: str = Color.RESET) -> str:
    """Wrap text with color."""
    return f"{color}{text}{Color.RESET}"


# ==================== Animations ====================
class Spinner:
    """Thread-safe CLI spinner."""

    def __init__(self, message: str = "处理中"):
        self.message = message
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._frames = ["◐", "◓", "◑", "◒"]

    def start(self):
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        i = 0
        while not self._stop_event.is_set():
            frame = self._frames[i % len(self._frames)]
            sys.stdout.write(f"\r  {c(frame, Color.CYAN)}  {self.message}...")
            sys.stdout.flush()
            time.sleep(0.15)
            i += 1
        sys.stdout.write("\r" + " " * (len(self.message) + 10) + "\r")
        sys.stdout.flush()

    def stop(self, done_message: Optional[str] = None):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=0.5)
        if done_message:
            print(f"  {c('✓', Color.GREEN)}  {done_message}")


def print_banner():
    """Print welcome banner."""
    banner = f"""
{c('╔' + '═' * 58 + '╗', Color.CYAN)}
{c('║', Color.CYAN)}  {c('🍴  美团本地场景短时活动规划与执行 Agent', Color.BOLD + Color.WHITE)}         {c('║', Color.CYAN)}
{c('║', Color.CYAN)}  {c('  一句话说出你的需求，剩下的交给我', Color.DIM + Color.WHITE)}                {c('║', Color.CYAN)}
{c('╚' + '═' * 58 + '╝', Color.CYAN)}
"""
    print(banner)
    print(c("💡 示例需求：", Color.YELLOW))
    print(f'   {c("•", Color.CYAN)} 今天下午是空的，想和老婆孩子出去玩几个小时')
    print(f'   {c("•", Color.CYAN)} 朋友4个人，2男2女，下午想出去逛逛')
    print(f'   {c("•", Color.CYAN)} 孩子5岁，老婆最近在减肥，帮我安排一下')
    print()
    print(c("⌨️  输入 'quit' 或 'exit' 退出", Color.DIM))
    print()


def print_user_prompt():
    """Print user input prompt."""
    return c("👤 ", Color.GREEN) + c("您", Color.BOLD + Color.GREEN) + c(" ", Color.GREEN)


def print_agent_label():
    """Print agent label."""
    return c("🤖 ", Color.CYAN) + c("Agent", Color.BOLD + Color.CYAN)


def print_section(title: str):
    """Print a section divider."""
    print()
    print(c(f"── {title} ", Color.DIM) + c("─" * (56 - len(title)), Color.DIM))


def print_card(plan: dict, label: str):
    """Print a plan card with color coding."""
    strategy = plan.get("strategy", "classic")
    color = {
        "economic": Color.GREEN,
        "premium": Color.MAGENTA,
        "classic": Color.BLUE,
    }.get(strategy, Color.BLUE)

    budget = plan.get("budget_estimate", 0)
    start = plan.get("start_time", "?")
    end = plan.get("estimated_end_time", "?")

    print()
    print(c(f"  ┌─ 方案 {label} ", color) + c("─" * (50 - len(label)), color) + c("┐", color))
    print(c(f"  │", color) + f"  {c('💰', Color.YELLOW)} 预估总花费：约 {budget} 元"
          + f"  |  {c('🕐', Color.YELLOW)} {start} → {end}".ljust(47) + c("│", color))

    if plan.get("route_optimized"):
        hint = plan.get("route_hint", "")
        print(c(f"  │", color) + f"  {c('🚗', Color.CYAN)} {hint}".ljust(55) + c("│", color))

    for stage in plan.get("stages", []):
        if stage.get("is_rest"):
            line = f"     {c('☕', Color.YELLOW)} {stage['title']}: {stage['start_time']}-{stage['end_time']}（休息缓冲）"
            print(c(f"  │", color) + line.ljust(55) + c("│", color))
            continue

        sel = stage.get("selected")
        if sel:
            name = sel.get("name", "?")
            fav = c(" ❤️", Color.RED) if sel.get("is_favorited") else ""
            arrival = stage.get("arrival_time", stage["start_time"])
            end_t = stage["end_time"]
            wait = stage.get("wait_time_min")
            wait_txt = f" 等位{wait}min" if wait else ""
            rec = stage.get("recommendation_rate", 0)
            rec_txt = f" 推荐{rec}%" if rec else ""

            line = (f"     {c('📍', Color.CYAN)} {stage['title']}: {name}{fav}"
                    f"\n        {c('🕐', Color.DIM)} {arrival}-{end_t}{wait_txt}{rec_txt}"
                    f"  |  {c('💵', Color.YELLOW)} ¥{sel.get('price_per_person', '?')}/人")

            travel = stage.get("travel_to_next")
            if travel:
                line += f"\n        {c('🚗', Color.DIM)} 下一站约 {travel['distance_km']}km，{travel['duration_min']}min"

            for l in line.split("\n"):
                print(c(f"  │", color) + l.ljust(55) + c("│", color))
        else:
            print(c(f"  │", color) + f"     {c('⚠️', Color.RED)} {stage['title']}: [无合适选项]".ljust(55) + c("│", color))

    feasibility = plan.get("feasibility", {})
    if feasibility:
        issues = feasibility.get("issues", [])
        warnings = feasibility.get("warnings", [])
        suggestions = feasibility.get("suggestions", [])
        if issues:
            print(c(f"  │", color) + f"  {c('⚠️', Color.RED)} 严重提示: {issues[0]}".ljust(55) + c("│", color))
        for w in warnings[:2]:
            print(c(f"  │", color) + f"  {c('💡', Color.YELLOW)} 注意: {w}".ljust(55) + c("│", color))
        for s in suggestions[:2]:
            print(c(f"  │", color) + f"  {c('✨', Color.GREEN)} 建议: {s}".ljust(55) + c("│", color))

    print(c(f"  └" + "─" * 56 + "┘", color))


def run_cli():
    """Run the enhanced interactive CLI demo."""
    print_banner()

    tools = {
        "restaurant": RestaurantTool(),
        "activity": ActivityTool(),
        "booking": BookingTool(),
        "navigation": NavigationTool(),
        "message": MessageTool(),
        "time_weather": TimeWeatherTool(),
        "review": ReviewTool(),
        "feasibility": FeasibilityTool(),
    }

    agent = CoordinatorAgent(tools)
    state = {"awaiting_multi_select": False, "awaiting_confirmation": False, "awaiting_clarification": False}

    while True:
        try:
            user_input = input(print_user_prompt()).strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n  {c('👋 再见！', Color.YELLOW)}")
            break

        if not user_input:
            continue

        if user_input.lower() in ("quit", "exit", "退出"):
            print(f"  {c('👋 再见！', Color.YELLOW)}")
            break

        # Handle clarification (追问) state
        if state.get("awaiting_clarification"):
            print()
            spinner = Spinner("理解补充信息")
            spinner.start()
            result = agent.process(user_input)
            spinner.stop("处理完成")

            if result.get("stage") == "clarification":
                print(result.get("proposal_text", ""))
                state["awaiting_clarification"] = True
            elif result.get("stage") == "proposal":
                print(result.get("proposal_text", ""))
                state["awaiting_clarification"] = False
                state["awaiting_multi_select"] = True
            else:
                print(f"  {c('✗', Color.RED)} 处理失败：{result.get('message', '未知错误')}")
                state["awaiting_clarification"] = False
            continue

        # Handle multi-plan selection
        if state.get("awaiting_multi_select"):
            if user_input.upper() in ("A", "B", "C"):
                print()
                print(f"  {print_agent_label()} {c('已选择方案', Color.GREEN)} {c(user_input.upper(), Color.BOLD + Color.GREEN)}")
                spinner = Spinner("加载方案详情")
                spinner.start()
                result = agent.select_plan(user_input.upper())
                spinner.stop("方案详情已加载")

                if result.get("stage") == "proposal":
                    print(result.get("proposal_text", ""))
                    state["awaiting_multi_select"] = False
                    state["awaiting_confirmation"] = True
                else:
                    print(f"  {c('✗', Color.RED)} 错误：{result.get('message', '')}")
                    state["awaiting_multi_select"] = False
                continue
            elif user_input in ("取消", "不", "no", "n", "否"):
                print(f"\n  {print_agent_label()} {c('方案已取消', Color.YELLOW)}")
                state["awaiting_multi_select"] = False
                continue
            elif user_input in ("确认", "ok", "yes", "y", "是", "好", "行"):
                print(f"\n  {print_agent_label()} {c('请先选择方案 A / B / C，再输入【确认】', Color.YELLOW)}")
                continue
            elif user_input.startswith("发给") or user_input.startswith("发送"):
                print(f"\n  {print_agent_label()} {c('请先选择方案并确认预订，之后才能发送给朋友', Color.YELLOW)}")
                continue
            else:
                print(f"\n  {print_agent_label()} {c('已默认选择方案 A，并根据您的意见调整...', Color.YELLOW)}")
                spinner = Spinner("重新规划中")
                spinner.start()
                agent.select_plan("A")
                result = agent.handle_confirmation(confirmed=False, feedback=user_input)
                spinner.stop("调整完成")

                if result.get("stage") == "proposal":
                    print(result.get("proposal_text", ""))
                    state["awaiting_multi_select"] = False
                    state["awaiting_confirmation"] = True
                continue

        # Handle confirmation/rejection after plan selected
        if state.get("awaiting_confirmation"):
            if user_input in ("确认", "ok", "yes", "y", "是", "好", "行"):
                print()
                spinner = Spinner("正在执行预订")
                spinner.start()
                result = agent.handle_confirmation(confirmed=True)
                spinner.stop("预订完成")

                if result.get("stage") == "executed":
                    print()
                    print(c("🎉 预订成功！", Color.BOLD + Color.GREEN))
                    print(result.get("final_message", ""))
                    print()

                    send_prompt = c('要把计划发给谁？（直接输入联系人名称如"小张"，或输入"不"跳过）：', Color.YELLOW)
                    send_input = input(f"  {print_agent_label()} {send_prompt} ").strip()
                    if send_input and send_input.lower() not in ("不", "不用", "算了", "no", "n", "否", "skip", "跳过"):
                        import re
                        contact = send_input
                        for prefix in ["发给", "给", "发送给", "转给", "传给", "发给"]:
                            if contact.startswith(prefix):
                                contact = contact[len(prefix):].strip()
                                break
                        # Extract phone number
                        phone_match = re.search(r'(1[3-9]\d{9})', contact)
                        phone = phone_match.group(1) if phone_match else None
                        if phone:
                            contact = contact.replace(phone, "").strip().strip("，,、")
                        if contact:
                            spinner = Spinner(f"发送给 {contact}")
                            spinner.start()
                            msg_result = agent.send_plan_to_contact(contact)
                            spinner.stop("发送完成")
                            if msg_result.get("status") == "success":
                                display = f"{contact} ({phone})" if phone else contact
                                print(f"  {c('✓', Color.GREEN)} 已发送计划给 {c(display, Color.BOLD)}")
                            else:
                                print(f"  {c('✗', Color.RED)} 发送失败：{msg_result.get('message', '')}")
                    print()
                else:
                    print(f"  {c('✗', Color.RED)} 执行失败：{result.get('message', '')}")

                state["awaiting_confirmation"] = False
                continue

            elif user_input in ("取消", "不", "no", "n", "否"):
                result = agent.handle_confirmation(confirmed=False)
                print(f"\n  {print_agent_label()} {c(result.get('message', '方案已取消'), Color.YELLOW)}")
                state["awaiting_confirmation"] = False
                continue

            elif user_input.upper() in ("A", "B", "C"):
                selected_hint = c('您已经选择了方案，请输入【确认】执行预订，或输入调整需求（如"换一家餐厅"）', Color.YELLOW)
                print(f"\n  {print_agent_label()} {selected_hint}")
                continue

            else:
                print(f"\n  {print_agent_label()} {c('正在根据您的反馈重新规划...', Color.YELLOW)}")
                spinner = Spinner("重新规划中")
                spinner.start()
                result = agent.handle_confirmation(confirmed=False, feedback=user_input)
                spinner.stop("调整完成")

                if result.get("stage") == "proposal":
                    print(result.get("proposal_text", ""))
                    state["awaiting_confirmation"] = True
                continue

        # New request
        print()
        spinner = Spinner("理解需求并规划中")
        spinner.start()
        result = agent.process(user_input)
        spinner.stop("规划完成")

        if result.get("stage") == "proposal":
            profile = result.get("intent", {}).get("constraints", {})
            if profile.get("diet_preference") == "healthy" or profile.get("kid_friendly"):
                hints = []
                if profile.get("kid_friendly"):
                    hints.append("👶 儿童友好")
                if profile.get("diet_preference") == "healthy":
                    hints.append("🥗 健康饮食")
                if hints:
                    print(f"  {c('💡', Color.YELLOW)} 已根据您的需求自动优化：{c(' | '.join(hints), Color.GREEN)}")

            print(result.get("proposal_text", ""))
            state["awaiting_multi_select"] = True
            state["awaiting_clarification"] = False
        elif result.get("stage") == "clarification":
            print(result.get("proposal_text", ""))
            state["awaiting_clarification"] = True
            state["awaiting_multi_select"] = False
            state["awaiting_confirmation"] = False
        else:
            print(f"  {c('✗', Color.RED)} 规划失败：{result.get('message', '未知错误')}")


if __name__ == "__main__":
    run_cli()
