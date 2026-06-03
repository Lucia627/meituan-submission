"""Plan feasibility checker: opening hours, weather, budget, etc."""
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional


class FeasibilityTool:
    """Check if a plan is feasible given time, weather, and venue constraints."""

    name = "feasibility_tool"
    description = "检查方案可行性：营业时间、天气影响、预算超支、时间冲突等。"
    parameters = {
        "type": "object",
        "properties": {
            "plan": {"type": "object", "description": "计划对象"},
            "weather": {"type": "object", "description": "天气信息"},
        },
    }

    def run(self, params: Dict[str, Any]) -> Dict[str, Any]:
        plan = params.get("plan", {})
        weather = params.get("weather", {})
        return self.check_plan(plan, weather)

    def check_plan(self, plan: Dict[str, Any], weather: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Run all feasibility checks on a plan."""
        issues = []
        warnings = []
        suggestions = []

        stages = plan.get("stages", [])
        total_budget = plan.get("budget_estimate", 0)
        user_budget_limit = plan.get("user_budget_limit")

        # 1. Check opening hours
        for stage in stages:
            sel = stage.get("selected")
            if not sel:
                if stage.get("type") == "rest" or stage.get("is_rest"):
                    continue
                issues.append(f"{stage['title']} 未选择 venue")
                continue
            opening = sel.get("opening_hours", "")
            start_t = stage.get("start_time", "")
            end_t = stage.get("end_time", "")
            oh_issue = self._check_opening_hours(opening, start_t, end_t)
            if oh_issue:
                issues.append(oh_issue)

        # 2. Check weather impact
        if weather:
            condition = weather.get("condition", "晴")
            if condition in ("小雨", "中雨", "大雨"):
                outdoor_stages = [s for s in stages if s.get("type") in ("activity", "activity2") and self._is_outdoor(s)]
                if outdoor_stages:
                    warnings.append(f"天气{condition}，{len(outdoor_stages)}个户外活动可能受影响")
                    suggestions.append("建议将户外活动替换为室内项目")
            elif weather.get("temperature_c", 20) < 10:
                warnings.append("气温较低，建议优先室内活动")

        # 3. Check budget
        if user_budget_limit and total_budget > user_budget_limit:
            issues.append(f"预估花费 {total_budget} 元超出预算限制 {user_budget_limit} 元")

        # 4. Check time reasonableness
        total_hours = plan.get("total_duration_hours", 0)
        if total_hours > 8:
            warnings.append("行程超过8小时，可能过于疲劳")
        elif total_hours < 2:
            warnings.append("行程不足2小时，建议增加活动")

        # 5. Check meal timing
        meal_times = [s for s in stages if s["type"] == "meal"]
        for mt in meal_times:
            start_h = int(mt["start_time"].split(":")[0])
            if start_h < 10:
                warnings.append(f"用餐时间 {mt['start_time']} 过早，部分餐厅可能未营业")
            elif start_h > 21:
                warnings.append(f"用餐时间 {mt['start_time']} 过晚，部分餐厅可能已关门")

        # 6. Check transition time (travel time between venues)
        for i in range(len(stages) - 1):
            travel = stages[i].get("travel_to_next")
            if travel:
                dur_min = travel.get("duration_min", 0)
                if dur_min > 60:
                    warnings.append(f"第{i+1}站到第{i+2}站交通时间约 {dur_min} 分钟，路程较远")
                elif dur_min > 30:
                    suggestions.append(f"第{i+1}站到第{i+2}站交通约 {dur_min} 分钟，建议预留充足转场时间")

        # 6.5. Check time conflict: arrival + wait + experience exceeds next venue closing time
        for i in range(len(stages) - 1):
            curr_stage = stages[i]
            next_stage = stages[i + 1]
            next_sel = next_stage.get("selected")
            if not next_sel:
                continue
            
            # Calculate when we would arrive at next venue
            curr_end = self._parse_time_min(curr_stage.get("end_time", "00:00"))
            travel = curr_stage.get("travel_to_next", {})
            travel_min = travel.get("duration_min", 0) if travel else 0
            arrival_at_next = curr_end + travel_min
            
            # Check if arrival is after next venue's closing time
            opening = next_sel.get("opening_hours", "")
            if opening and opening != "全天":
                close_min = self._get_closing_time_min(opening)
                if close_min is not None and arrival_at_next > close_min:
                    issues.append(
                        f"时间冲突：第{i+1}站结束后，交通{travel_min}分钟，"
                        f"到达第{i+2}站时已超营业结束时间 {self._format_minutes(close_min)}"
                    )

        # 7. Check if wait times cause overly tight schedule
        total_wait = sum(s.get("wait_time_min", 0) or 0 for s in stages)
        if total_wait > 45:
            warnings.append(f"全程预计等位累计 {total_wait} 分钟，行程可能偏紧张")
        
        # 7.5. Check if any stage's experience end time exceeds venue closing time
        for stage in stages:
            sel = stage.get("selected")
            if not sel:
                continue
            opening = sel.get("opening_hours", "")
            if opening and opening != "全天":
                close_min = self._get_closing_time_min(opening)
                end_min = self._parse_time_min(stage.get("end_time", "00:00"))
                if close_min is not None and end_min > close_min:
                    issues.append(
                        f"{sel.get('name', '该场所')} 体验结束时间 {stage['end_time']} "
                        f"晚于营业结束时间 {self._format_minutes(close_min)}"
                    )

        # 8. Check meal peak hours
        for stage in stages:
            peak_msg = self._check_meal_peak_hours(stage)
            if peak_msg:
                suggestions.append(peak_msg)

        status = "ok" if not issues else "has_issues"
        if warnings and status == "ok":
            status = "has_warnings"

        return {
            "status": status,
            "issues": issues,
            "warnings": warnings,
            "suggestions": suggestions,
            "feasible": len(issues) == 0,
        }

    def _check_opening_hours(self, opening_hours: str, start_time: str, end_time: str) -> Optional[str]:
        """Check if venue is open during planned time with enhanced precision.
        
        Supports formats: 'HH:MM-HH:MM' and 'HH:MM-HH:MM, HH:MM-HH:MM' (split hours).
        Enhanced checks:
        - Buffer time: arrival should be at least 30 min before closing
        - Gap detection: planned time should not fall in split-hour gaps
        """
        if not opening_hours or opening_hours == "全天":
            return None
        if "-" not in opening_hours:
            return None

        def _parse_time(t: str) -> int:
            h, m = map(int, t.split(":"))
            return h * 60 + m

        # Split by comma for venues with split hours (e.g. lunch & dinner)
        segments = [s.strip() for s in opening_hours.split(",")]

        try:
            start_min = _parse_time(start_time)
            end_min = _parse_time(end_time)
        except Exception:
            return None

        # Parse all segments
        parsed_segments = []
        for seg in segments:
            if "-" not in seg:
                continue
            try:
                open_str, close_str = seg.split("-")
                open_min = _parse_time(open_str)
                close_min = _parse_time(close_str)
                if close_min < open_min:  # overnight
                    close_min += 24 * 60
                parsed_segments.append((open_min, close_min))
            except Exception:
                continue

        if not parsed_segments:
            return None

        # Check if planned time falls within ANY segment
        in_any_segment = False
        for open_min, close_min in parsed_segments:
            if start_min >= open_min and end_min <= close_min:
                in_any_segment = True
                # Buffer check: arrival should be at least 30 min before closing
                if close_min - start_min < 30:
                    return f"计划时间 {start_time}-{end_time} 距离关门时间 {self._format_minutes(close_min)} 不足30分钟，体验时间可能不够"
                break

        if in_any_segment:
            return None

        # Check if planned time falls in a gap between segments
        if len(parsed_segments) > 1:
            # Sort by open time
            parsed_segments.sort(key=lambda x: x[0])
            for i in range(len(parsed_segments) - 1):
                gap_start = parsed_segments[i][1]
                gap_end = parsed_segments[i + 1][0]
                if start_min >= gap_start and end_min <= gap_end:
                    return f"计划时间 {start_time}-{end_time} 落在午休/休市空档 {self._format_minutes(gap_start)}-{self._format_minutes(gap_end)} 内"

        # If no segment covers the planned time, report the issue
        first_seg = segments[0]
        if "-" in first_seg:
            open_str, _ = first_seg.split("-")
            return f"计划时间 {start_time}-{end_time} 不在营业时段 {opening_hours} 内"
        return None

    @staticmethod
    def _format_minutes(minutes: int) -> str:
        """Convert minutes-since-midnight to HH:MM string."""
        minutes = minutes % (24 * 60)
        h = minutes // 60
        m = minutes % 60
        return f"{h:02d}:{m:02d}"

    @staticmethod
    def _parse_time_min(time_str: str) -> int:
        """Parse HH:MM to minutes since midnight."""
        try:
            h, m = map(int, time_str.split(":"))
            return h * 60 + m
        except Exception:
            return 0

    @staticmethod
    def _get_closing_time_min(opening_hours: str) -> Optional[int]:
        """Extract the latest closing time from opening_hours string.
        
        Supports formats like '10:00-21:00' or '11:30-14:00, 17:30-22:00'.
        Returns None for '全天' or invalid formats.
        """
        if not opening_hours or opening_hours == "全天":
            return None
        try:
            segments = [s.strip() for s in opening_hours.split(",")]
            max_close = 0
            for seg in segments:
                if "-" not in seg:
                    continue
                _, close_str = seg.split("-")
                h, m = map(int, close_str.split(":"))
                close_min = h * 60 + m
                # Handle overnight (e.g. 02:00)
                if close_min < 6 * 60:  # Before 6am likely means overnight
                    close_min += 24 * 60
                max_close = max(max_close, close_min)
            return max_close if max_close > 0 else None
        except Exception:
            return None

    def _check_meal_peak_hours(self, stage: Dict[str, Any]) -> Optional[str]:
        """Check if meal time falls during peak hours and may have long waits."""
        if stage.get("type") != "meal":
            return None
        start_time = stage.get("start_time", "")
        try:
            hour = int(start_time.split(":")[0])
        except Exception:
            return None
        # Lunch peak: 11:30-13:30, Dinner peak: 18:00-20:00
        if 11 <= hour <= 13:
            return "用餐时间正值午餐高峰，等位时间可能较长"
        elif 18 <= hour <= 20:
            return "用餐时间正值晚餐高峰，等位时间可能较长"
        return None

    def _is_outdoor(self, stage: Dict[str, Any]) -> bool:
        """Rough heuristic for outdoor activities."""
        outdoor_tags = ["户外", "骑行", "自然", "野餐", "公园"]
        outdoor_types = ["户外", "自然", "公园"]
        sel = stage.get("selected") or {}
        tags = sel.get("tags", [])
        venue_type = sel.get("type", "")
        return any(t in outdoor_tags for t in tags) or any(t in venue_type for t in outdoor_types)
