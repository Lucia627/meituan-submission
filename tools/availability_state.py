"""Shared mock availability state for search, evaluation and booking."""
from typing import Any, Dict, Optional, Tuple

from .mock_data import ACTIVITIES, RESTAURANTS


RESTAURANT_DETERMINISTIC_FAILURES = {
    "r004": "capacity_full",   # 凑凑火锅
    "r014": "capacity_full",   # 西贝莜面村
    "r071": "sold_out",        # 海底捞·中关村店
}

RESTAURANT_TIME_BASED_FAILURES = {
    "r099": ("17:00", "21:00", "capacity_full"),
}

ACTIVITY_DETERMINISTIC_FAILURES = {
    "a001": "sold_out",        # TeamLab无相艺术空间
    "a036": "time_conflict",   # 鸟巢·水立方参观
    "a010": "capacity_full",   # 室内攀岩馆
}

ACTIVITY_TIME_BASED_FAILURES = {
    "a039": ("00:00", "23:59", "time_conflict"),
}


def get_restaurant(restaurant_id: str) -> Optional[Dict[str, Any]]:
    return next((r for r in RESTAURANTS if r["id"] == restaurant_id), None)


def get_activity(activity_id: str) -> Optional[Dict[str, Any]]:
    return next((a for a in ACTIVITIES if a["id"] == activity_id), None)


def _parse_time_min(time_str: str) -> Optional[int]:
    try:
        h, m = map(int, time_str.split(":"))
        return h * 60 + m
    except Exception:
        return None


def _time_failure(
    item_id: str,
    time_str: str,
    failures: Dict[str, Tuple[str, str, str]],
) -> Optional[str]:
    if not time_str or item_id not in failures:
        return None
    start_str, end_str, failure_type = failures[item_id]
    current = _parse_time_min(time_str)
    start = _parse_time_min(start_str)
    end = _parse_time_min(end_str)
    if current is None or start is None or end is None:
        return None
    if end < start:
        end += 24 * 60
        if current < start:
            current += 24 * 60
    if start <= current <= end:
        return failure_type
    return None


def check_restaurant_availability(
    restaurant_id: str,
    time_str: str,
    people_count: int,
) -> Dict[str, Any]:
    restaurant = get_restaurant(restaurant_id)
    if not restaurant:
        return {"status": "error", "message": f"餐厅 {restaurant_id} 不存在"}

    failure_type = RESTAURANT_DETERMINISTIC_FAILURES.get(restaurant_id)
    if not failure_type:
        failure_type = _time_failure(restaurant_id, time_str, RESTAURANT_TIME_BASED_FAILURES)

    if failure_type:
        return {
            "status": "unavailable",
            "restaurant_id": restaurant_id,
            "restaurant_name": restaurant["name"],
            "time": time_str,
            "failure_type": failure_type,
            "message": f"{restaurant['name']} 在 {time_str} 已满座（{failure_type}），建议选择其他时间或餐厅。",
        }

    wait_time = restaurant["wait_time_min"]
    if (people_count or 2) > 4:
        wait_time += 15

    return {
        "status": "available",
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant["name"],
        "time": time_str,
        "people_count": people_count,
        "estimated_wait_min": wait_time,
        "message": f"{restaurant['name']} 在 {time_str} 有位置，预计等位 {wait_time} 分钟。",
    }


def check_activity_availability(
    activity_id: str,
    time_str: str,
    people_count: int,
) -> Dict[str, Any]:
    activity = get_activity(activity_id)
    if not activity:
        return {"status": "error", "message": f"活动 {activity_id} 不存在"}

    if not activity["need_booking"]:
        return {
            "status": "available",
            "activity_id": activity_id,
            "activity_name": activity["name"],
            "time": time_str,
            "need_booking": False,
            "message": f"{activity['name']} 无需预约，可直接前往。",
        }

    failure_type = ACTIVITY_DETERMINISTIC_FAILURES.get(activity_id)
    if not failure_type:
        failure_type = _time_failure(activity_id, time_str, ACTIVITY_TIME_BASED_FAILURES)

    if failure_type:
        return {
            "status": "unavailable",
            "activity_id": activity_id,
            "activity_name": activity["name"],
            "time": time_str,
            "failure_type": failure_type,
            "message": f"{activity['name']} 该时段不可用（{failure_type}）。",
        }

    return {
        "status": "available",
        "activity_id": activity_id,
        "activity_name": activity["name"],
        "time": time_str,
        "people_count": people_count,
        "need_booking": True,
        "message": f"{activity['name']} 在 {time_str} 有名额，建议立即预约。",
    }


def check_availability(
    venue_type: str,
    item_id: str,
    time_str: str,
    people_count: int,
) -> Dict[str, Any]:
    if venue_type == "restaurant":
        return check_restaurant_availability(item_id, time_str, people_count)
    if venue_type == "activity":
        return check_activity_availability(item_id, time_str, people_count)
    return {"status": "error", "message": f"未知可用性类型: {venue_type}"}
