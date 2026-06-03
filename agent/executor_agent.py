"""ExecutorAgent: booking execution and notification."""
from typing import Dict, List, Any


class ExecutorAgent:
    """Agent responsible for executing bookings and sending notifications.

    Capabilities:
    - Restaurant reservation and activity booking
    - Addon service ordering (cake, flowers)
    - Plan message generation and sending
    """

    def __init__(self, tools: Dict[str, Any]):
        self.tools = tools

    def execute_plan(self, plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Execute all bookings for the confirmed plan."""
        results = []
        people = plan.get("people_count", 2)

        for stage in plan.get("stages", []):
            sel = stage.get("selected")
            if not sel:
                continue

            stage_type = stage.get("type")
            item_id = sel.get("id")
            time_str = stage.get("start_time")

            if stage_type == "meal":
                availability = self._check_availability("restaurant", item_id, time_str, people)
                if availability.get("status") != "available":
                    results.append(self._build_availability_failure(stage, availability))
                    continue
                result = self._book_restaurant(item_id, time_str, people)
            elif stage_type in ("activity", "activity2", "extra"):
                if not sel.get("need_booking", True):
                    results.append({
                        "status": "success",
                        "booking_id": None,
                        "message": f"{sel['name']} 无需预约，可直接前往",
                        "no_booking_required": True,
                    })
                    continue
                availability = self._check_availability("activity", item_id, time_str, people)
                if availability.get("status") != "available":
                    results.append(self._build_availability_failure(stage, availability))
                    continue
                result = self._book_activity(item_id, time_str, people)
            else:
                continue

            results.append(result)

        # Only place addon orders after all required reservations passed validation.
        if all(r.get("status") == "success" for r in results):
            addon_result = self._handle_addon(plan)
            if addon_result:
                results.append(addon_result)

        return results

    def _check_availability(self, item_type: str, item_id: str, time_str: str, people: int) -> Dict[str, Any]:
        if item_type == "restaurant":
            tool = self.tools.get("restaurant")
            if tool and hasattr(tool, "check_availability"):
                return tool.check_availability(item_id, time_str, people)
        elif item_type == "activity":
            tool = self.tools.get("activity")
            if tool and hasattr(tool, "check_availability"):
                return tool.check_availability(item_id, time_str, people)
        return {"status": "error", "message": "可用性工具不可用"}

    @staticmethod
    def _build_availability_failure(stage: Dict[str, Any], availability: Dict[str, Any]) -> Dict[str, Any]:
        sel = stage.get("selected") or {}
        return {
            "status": "failed",
            "stage_title": stage.get("title"),
            "target_id": sel.get("id"),
            "target_name": sel.get("name"),
            "failure_type": availability.get("failure_type", "unavailable"),
            "message": availability.get("message", "执行前复核发现不可预订"),
            "availability": availability,
        }

    def _book_restaurant(self, item_id: str, time_str: str, people: int) -> Dict[str, Any]:
        tool = self.tools.get("booking")
        if not tool:
            return {"status": "error", "message": "预订工具不可用"}
        return tool.run({
            "action": "reserve_restaurant",
            "target_id": item_id,
            "time": time_str,
            "people_count": people,
            "notes": "由Agent自动预订",
        })

    def _book_activity(self, item_id: str, time_str: str, people: int) -> Dict[str, Any]:
        tool = self.tools.get("booking")
        if not tool:
            return {"status": "error", "message": "预订工具不可用"}
        return tool.run({
            "action": "reserve_activity",
            "target_id": item_id,
            "time": time_str,
            "people_count": people,
            "notes": "由Agent自动预约",
        })

    def _handle_addon(self, plan: Dict[str, Any]) -> Any:
        """Handle addon service (cake/flowers) if needed."""
        if not plan.get("needs_addon_service"):
            return None

        restaurant = next(
            (s["selected"] for s in plan["stages"] if s["type"] == "meal" and s.get("selected")),
            None,
        )
        if not restaurant:
            return None

        tool = self.tools.get("booking")
        if not tool:
            return None

        return tool.run({
            "action": "place_order",
            "target_id": "s002",
            "delivery_location": restaurant.get("location", ""),
        })

    def send_plan_to_contact(
        self,
        plan: Dict[str, Any],
        execution_results: List[Dict[str, Any]],
        contact: str,
    ) -> Dict[str, Any]:
        """Send the final plan to a contact."""
        message = self.build_final_message(plan, execution_results, for_contact=True)
        tool = self.tools.get("message")
        if tool:
            return tool.run({"contact": contact, "message": message})
        return {"status": "error", "message": "消息工具不可用"}

    def build_final_message(
        self,
        plan: Dict[str, Any],
        execution_results: Any,
        for_contact: bool = False,
    ) -> str:
        """Build the final summary message in a human-friendly tone."""
        lines = []
        scene = plan.get("scene", "")
        start_time = plan.get("start_time", "?")

        if for_contact:
            if scene == "friends":
                lines.append("搞定了！下午安排好啦 👇")
            elif scene == "family":
                lines.append("安排好啦！下午带宝贝出去玩 👇")
            else:
                lines.append("安排好啦！下午的计划 👇")
            lines.append(f"🕐 {start_time} 出发")
        else:
            lines.append("[完成] 所有预订已完成！")
            lines.append(f"🕐 {start_time} 出发")

        stops = []
        for i, stage in enumerate(plan.get("stages", [])):
            sel = stage.get("selected")
            if sel:
                name = sel.get('name', '?')
                arrival = stage.get('arrival_time', stage['start_time'])
                end = stage['end_time']
                wait = stage.get("wait_time_min")
                wait_info = ""
                if wait is not None and wait > 0:
                    wait_info = f"，预计等位{wait}分钟"
                elif wait is not None and wait == 0:
                    wait_info = "，无需等位"
                stops.append(f"→ {stage['title']}：{name}")
                stops.append(f"  {arrival} 到达 → 体验至 {end}{wait_info}")
                travel = stage.get("travel_to_next")
                if travel:
                    stops.append(f"  🚗 前往下一站约 {travel['distance_km']} 公里，{travel['duration_min']} 分钟")

        if stops:
            lines.append("")
            lines.extend(stops)

        booking_ids = []
        no_booking_items = []
        order_ids = []
        for r in execution_results if isinstance(execution_results, list) else []:
            if r.get("status") == "success":
                if r.get("booking_id"):
                    booking_ids.append(r["booking_id"])
                elif r.get("no_booking_required"):
                    no_booking_items.append(r.get("message", "某活动无需预约"))
                if "order_id" in r:
                    order_ids.append(r["order_id"])

        if booking_ids or order_ids or no_booking_items:
            lines.append("")
            if no_booking_items:
                lines.append("✅ " + "；".join(no_booking_items))
            if booking_ids:
                lines.append(f"📋 预订号：{', '.join(booking_ids)}")
            if order_ids:
                lines.append(f"📦 订单号：{', '.join(order_ids)}")

        lines.append(f"\n💰 预估总花费：约 {plan.get('budget_estimate', 0)} 元")

        if for_contact:
            if scene == "friends":
                lines.append("到时候见！🍻")
            elif scene == "family":
                lines.append("祝你们玩得开心！")
            else:
                lines.append("祝玩得开心！")
        else:
            lines.append("祝你们玩得开心！")

        return "\n".join(lines)
