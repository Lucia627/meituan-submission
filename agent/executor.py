"""Tool execution module with retry and error handling."""
import time
from typing import Dict, List, Any, Callable, Optional


class ToolExecutor:
    """Executes tools with retry logic, error handling, and fallback strategies."""

    def __init__(self, tools: Dict[str, Any]):
        self.tools = tools
        self.retry_count = 2
        self.retry_delay = 1.0

    def execute(self, tool_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool with retry and error handling."""
        tool = self.tools.get(tool_name)
        if not tool:
            return {
                "status": "error",
                "error_type": "tool_not_found",
                "message": f"工具 {tool_name} 不存在",
            }

        last_error = None
        for attempt in range(self.retry_count + 1):
            try:
                result = tool.run(params)
                result["_tool"] = tool_name
                result["_params"] = params
                return result
            except Exception as e:
                last_error = str(e)
                if attempt < self.retry_count:
                    time.sleep(self.retry_delay)

        return {
            "status": "error",
            "error_type": "execution_failed",
            "message": f"工具 {tool_name} 执行失败（重试{self.retry_count}次后）：{last_error}",
            "_tool": tool_name,
            "_params": params,
        }

    def execute_batch(self, tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Execute a batch of tool calls sequentially."""
        results = []
        for task in tasks:
            result = self.execute(task["tool"], task.get("params", {}))
            results.append(result)
            # If a critical tool fails, stop the batch
            if result.get("status") != "success" and task.get("critical", False):
                break
        return results

    def execute_with_fallback(
        self,
        primary_task: Dict[str, Any],
        fallback_tasks: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Execute primary task, fall back to alternatives on failure."""
        primary_result = self.execute(primary_task["tool"], primary_task.get("params", {}))
        if primary_result.get("status") == "success":
            return primary_result

        for fallback in fallback_tasks:
            result = self.execute(fallback["tool"], fallback.get("params", {}))
            if result.get("status") == "success":
                result["_fallback_from"] = primary_task["tool"]
                return result

        return {
            "status": "error",
            "error_type": "all_fallbacks_failed",
            "message": f"主工具 {primary_task['tool']} 及所有备选均失败",
            "primary_error": primary_result.get("message"),
        }

    def check_availability_chain(
        self,
        selections: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Check availability for a chain of selected venues."""
        availability_results = []
        all_available = True

        for sel in selections:
            item_type = sel.get("type")  # 'restaurant' or 'activity'
            item_id = sel.get("id")
            time_str = sel.get("time")
            people = sel.get("people_count", 2)

            if item_type == "restaurant":
                tool = self.tools.get("restaurant")
                if tool:
                    result = tool.check_availability(item_id, time_str, people)
                else:
                    result = {"status": "error", "message": "餐厅工具不可用"}
            elif item_type == "activity":
                tool = self.tools.get("activity")
                if tool:
                    result = tool.check_availability(item_id, time_str, people)
                else:
                    result = {"status": "error", "message": "活动工具不可用"}
            else:
                result = {"status": "error", "message": f"未知类型: {item_type}"}

            availability_results.append(result)
            if result.get("status") != "available":
                all_available = False

        return {
            "status": "all_available" if all_available else "partial_unavailable",
            "results": availability_results,
        }
