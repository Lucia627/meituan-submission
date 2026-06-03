"""Booking and ordering tool."""
import random
import time
from datetime import datetime
from typing import Dict, List, Optional, Any
from .mock_data import RESTAURANTS, ACTIVITIES, SERVICES
from .availability_state import check_activity_availability, check_restaurant_availability


class BookingTool:
    """Tool for making reservations and placing orders."""

    name = "booking_tool"
    description = "预订餐厅/活动，或下单购买商品（蛋糕、鲜花等）。支持查询预订状态和取消预订。"
    parameters = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["reserve_restaurant", "reserve_activity", "place_order", "check_status", "cancel"],
                "description": "操作类型",
            },
            "target_id": {"type": "string", "description": "目标ID（餐厅/活动/商品ID）"},
            "time": {"type": "string", "description": "预订时间"},
            "people_count": {"type": "integer", "description": "人数"},
            "delivery_location": {"type": "string", "description": "配送地址（下单时）"},
            "notes": {"type": "string", "description": "备注"},
        },
        "required": ["action", "target_id"],
    }

    def __init__(self):
        # In-memory booking storage (per-instance)
        self._bookings: Dict[str, Dict[str, Any]] = {}
        self._orders: Dict[str, Dict[str, Any]] = {}
        self._counter = 0

    def run(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute booking/order action."""
        action = params.get("action")
        target_id = params.get("target_id")

        if action == "reserve_restaurant":
            return self._reserve_restaurant(
                target_id, params.get("time"), params.get("people_count", 2), params.get("notes", "")
            )
        elif action == "reserve_activity":
            return self._reserve_activity(
                target_id, params.get("time"), params.get("people_count", 2), params.get("notes", "")
            )
        elif action == "place_order":
            return self._place_order(target_id, params.get("delivery_location", ""))
        elif action == "check_status":
            return self._check_status(target_id)
        elif action == "cancel":
            return self._cancel(target_id)
        else:
            return {"status": "error", "message": f"未知操作: {action}"}

    def _reserve_restaurant(self, restaurant_id: str, time_str: str, people_count: int, notes: str) -> Dict[str, Any]:
        restaurant = next((r for r in RESTAURANTS if r["id"] == restaurant_id), None)
        if not restaurant:
            return {"status": "error", "message": f"餐厅 {restaurant_id} 不存在"}
        if not time_str:
            return {"status": "error", "message": "预订时间不能为空"}

        availability = check_restaurant_availability(restaurant_id, time_str, people_count)
        if availability.get("status") != "available":
            return {
                "status": "failed",
                "failure_type": availability.get("failure_type", "unavailable"),
                "message": availability.get("message", "餐厅当前不可预订"),
                "availability": availability,
            }

        self._counter += 1
        booking_id = f"BK{self._counter:04d}"
        booking = {
            "id": booking_id,
            "type": "restaurant",
            "target_id": restaurant_id,
            "target_name": restaurant["name"],
            "time": time_str,
            "people_count": people_count,
            "notes": notes,
            "status": "confirmed",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._bookings[booking_id] = booking

        return {
            "status": "success",
            "booking_id": booking_id,
            "message": f"成功预订 {restaurant['name']}，{time_str}，{people_count}人。预订号：{booking_id}",
            "details": booking,
        }

    def _reserve_activity(self, activity_id: str, time_str: str, people_count: int, notes: str) -> Dict[str, Any]:
        activity = next((a for a in ACTIVITIES if a["id"] == activity_id), None)
        if not activity:
            return {"status": "error", "message": f"活动 {activity_id} 不存在"}
        if not time_str:
            return {"status": "error", "message": "预订时间不能为空"}

        availability = check_activity_availability(activity_id, time_str, people_count)
        if availability.get("status") != "available":
            return {
                "status": "failed",
                "failure_type": availability.get("failure_type", "unavailable"),
                "message": availability.get("message", "活动当前不可预约"),
                "availability": availability,
            }

        self._counter += 1
        booking_id = f"BK{self._counter:04d}"
        booking = {
            "id": booking_id,
            "type": "activity",
            "target_id": activity_id,
            "target_name": activity["name"],
            "time": time_str,
            "people_count": people_count,
            "notes": notes,
            "status": "confirmed",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._bookings[booking_id] = booking

        return {
            "status": "success",
            "booking_id": booking_id,
            "message": f"成功预约 {activity['name']}，{time_str}，{people_count}人。预约号：{booking_id}",
            "details": booking,
        }

    def _place_order(self, service_id: str, delivery_location: str) -> Dict[str, Any]:
        service = next((s for s in SERVICES if s["id"] == service_id), None)
        if not service:
            return {"status": "error", "message": f"商品 {service_id} 不存在"}
        if not delivery_location:
            return {"status": "error", "message": "配送地址不能为空"}

        self._counter += 1
        order_id = f"OD{self._counter:04d}"
        order = {
            "id": order_id,
            "type": "order",
            "target_id": service_id,
            "target_name": service["name"],
            "price": service["price"],
            "delivery_location": delivery_location,
            "status": "confirmed",
            "estimated_delivery_min": service["delivery_time_min"],
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._orders[order_id] = order

        return {
            "status": "success",
            "order_id": order_id,
            "message": f"成功下单 {service['name']}，预计{service['delivery_time_min']}分钟送达{delivery_location}。订单号：{order_id}",
            "details": order,
        }

    def _check_status(self, id_str: str) -> Dict[str, Any]:
        if id_str in self._bookings:
            b = self._bookings[id_str]
            return {"status": "success", "type": "booking", "details": b}
        if id_str in self._orders:
            o = self._orders[id_str]
            return {"status": "success", "type": "order", "details": o}
        return {"status": "error", "message": f"未找到订单/预订 {id_str}"}

    def _cancel(self, id_str: str) -> Dict[str, Any]:
        if id_str in self._bookings:
            self._bookings[id_str]["status"] = "cancelled"
            return {"status": "success", "message": f"已取消预订 {id_str}"}
        if id_str in self._orders:
            self._orders[id_str]["status"] = "cancelled"
            return {"status": "success", "message": f"已取消订单 {id_str}"}
        return {"status": "error", "message": f"未找到订单/预订 {id_str}"}

    def list_services(self) -> List[Dict[str, Any]]:
        """List available add-on services."""
        return [dict(s) for s in SERVICES]
