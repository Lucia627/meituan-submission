"""Time and weather tool."""
import random
from datetime import datetime, timedelta
from typing import Dict, Any


class TimeWeatherTool:
    """Tool for getting current time and weather info."""

    name = "time_weather_tool"
    description = "获取当前时间、日期、天气信息，支持查询未来几小时天气预报。"
    parameters = {
        "type": "object",
        "properties": {
            "query_type": {
                "type": "string",
                "enum": ["current_time", "weather_now", "weather_forecast"],
                "description": "查询类型",
            },
            "hours_ahead": {"type": "integer", "description": "查询未来几小时天气", "default": 0},
        },
        "required": ["query_type"],
    }

    def run(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get time or weather info."""
        query_type = params.get("query_type", "current_time")

        if query_type == "current_time":
            now = datetime.now()
            return {
                "status": "success",
                "datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
                "date": now.strftime("%Y-%m-%d"),
                "time": now.strftime("%H:%M"),
                "weekday": now.strftime("%A"),
                "weekday_cn": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.weekday()],
            }

        elif query_type == "weather_now":
            return self._get_weather(0)

        elif query_type == "weather_forecast":
            hours = params.get("hours_ahead", 0)
            return self._get_weather(hours)

        return {"status": "error", "message": f"未知查询类型: {query_type}"}

    def _get_weather(self, hours_ahead: int) -> Dict[str, Any]:
        """Mock weather data."""
        # Use a deterministic seed based on date so same-day queries are consistent
        today_seed = datetime.now().strftime("%Y%m%d")
        rng = random.Random(today_seed)
        base_temp = 22 + rng.randint(-2, 2)
        conditions = ["晴", "多云", "阴", "小雨"]
        # Pick condition based on a hash of the date, not hours_ahead
        condition = conditions[rng.randint(0, len(conditions) - 1)]
        # Small hourly variation
        temp = base_temp + random.randint(-2, 2) - hours_ahead // 4

        target_time = datetime.now() + timedelta(hours=hours_ahead)

        return {
            "status": "success",
            "time": target_time.strftime("%H:00"),
            "temperature_c": temp,
            "condition": condition,
            "wind": "微风",
            "humidity": f"{random.randint(40, 70)}%",
            "suggestion": self._weather_suggestion(condition, temp),
        }

    def _weather_suggestion(self, condition: str, temp: int) -> str:
        if condition == "小雨":
            return "建议携带雨具，优先选择室内活动。"
        if temp < 15:
            return "气温较低，建议穿外套，优先室内活动。"
        if temp > 28:
            return "气温较高，注意防晒，建议多喝水。"
        return "天气舒适，适合户外活动。"
