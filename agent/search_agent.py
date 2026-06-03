"""SearchAgent: parallel POI search and availability checking."""
from typing import Dict, List, Any, Optional


class SearchAgent:
    """Agent responsible for searching POI candidates and checking availability.

    Capabilities:
    - Parallel search across multiple stages
    - Availability chain checking with wait-time extraction
    - Candidate ranking and filtering
    """

    def __init__(self, tools: Dict[str, Any]):
        self.tools = tools

    def search_candidates(
        self,
        plan: Dict[str, Any],
        intent: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Search candidates for each stage of the plan sequentially."""
        constraints = intent.get("constraints", {})
        people_count = plan.get("people_count", 2)
        max_distance = plan.get("max_distance_km", 8.0)
        stages = plan.get("stages", [])

        # Build args list for stage-by-stage execution
        search_args = []
        for stage in stages:
            stage_type = stage.get("type")
            keywords = stage.get("keywords", "")
            search_args.append((stage_type, keywords, max_distance, constraints, people_count, plan))

        results = [self._search_stage(*args) for args in search_args]

        return results

    def _search_stage(
        self,
        stage_type: str,
        keywords: str,
        max_distance: float,
        constraints: Dict[str, Any],
        people_count: int,
        plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Search for a single stage."""
        tool_name = None
        params = {
            "keywords": keywords,
            "max_distance_km": max_distance,
            "limit": 5,
        }

        if stage_type in ("activity", "activity2"):
            tool_name = "activity"
            if constraints.get("kid_friendly"):
                params["kid_friendly"] = True
            if constraints.get("group_suitable"):
                params["group_suitable"] = True

        elif stage_type == "meal":
            tool_name = "restaurant"
            max_price = 150 if plan.get("scene") == "friends" else 120
            params["max_price_per_person"] = max_price
            if constraints.get("kid_friendly"):
                params["kid_friendly"] = True
            if constraints.get("group_suitable"):
                params["group_suitable"] = True
            if constraints.get("diet_preference") == "healthy":
                params["healthy"] = True

        elif stage_type == "extra":
            tool_name = "activity"
            params["max_duration_hours"] = 2.5

        elif stage_type == "rest":
            # Rest stage needs no venue search
            return {"status": "success", "activities": []}

        else:
            return {"status": "error", "message": f"未知阶段类型: {stage_type}"}

        # Increase limit for richer candidate pool (A/B/C dedup needs more options)
        params["limit"] = 15

        tool = self.tools.get(tool_name)
        if not tool:
            return {"status": "error", "message": f"工具 {tool_name} 不存在"}

        return tool.run(params)

    def check_availability_chain(
        self,
        plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Check availability for all selected venues in the plan."""
        selections = []
        for stage in plan.get("stages", []):
            selected = stage.get("selected")
            if selected and selected.get("id"):
                item_type = "restaurant" if stage["type"] == "meal" else "activity"
                selections.append({
                    "type": item_type,
                    "id": selected["id"],
                    "time": stage.get("start_time", ""),
                    "people_count": plan.get("people_count") or 2,
                })

        if not selections:
            return {"status": "all_available", "results": []}

        availability_results = []
        all_available = True

        for sel in selections:
            item_type = sel.get("type")
            item_id = sel.get("id")
            time_str = sel.get("time")
            people = sel.get("people_count", 2)

            if item_type == "restaurant":
                tool = self.tools.get("restaurant")
                result = tool.check_availability(item_id, time_str, people) if tool else {"status": "error", "message": "餐厅工具不可用"}
            else:
                tool = self.tools.get("activity")
                result = tool.check_availability(item_id, time_str, people) if tool else {"status": "error", "message": "活动工具不可用"}

            availability_results.append(result)
            if result.get("status") != "available":
                all_available = False

        return {
            "status": "all_available" if all_available else "partial_unavailable",
            "results": availability_results,
        }

    def fill_plan_with_candidates(
        self,
        plan: Dict[str, Any],
        tool_results: List[Dict[str, Any]],
        planner_agent: Any,
        exclude_ids: set = None,
        user_profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Fill plan stages with candidates, applying strategy selection.
        
        Args:
            exclude_ids: venue IDs already used in other plans (for A/B/C deduplication)
            user_profile: accumulated user preferences for personalized ranking
        """
        strategy = plan.get("strategy", "classic")
        constraints = plan.get("constraints", {})
        preferred_venue_id = constraints.get("preferred_venue_id")
        preferred_venue_name = constraints.get("preferred_venue_name")
        exclude_ids = exclude_ids or set()
        user_profile = user_profile or {}
        avoid_list = [a.lower() for a in user_profile.get("avoid_list", [])]
        cuisine_prefs = [p.lower() for p in user_profile.get("cuisine_preferences", [])]
        activity_prefs = [p.lower() for p in user_profile.get("activity_preferences", [])]

        for i, stage in enumerate(plan.get("stages", [])):
            if i < len(tool_results):
                result = tool_results[i]
                if result.get("status") == "success":
                    items = result.get("restaurants", []) or result.get("activities", [])
                    
                    # Filter out excluded venues for deduplication
                    available_items = [it for it in items if it.get("id") not in exclude_ids]
                    # Filter out avoided venues
                    if avoid_list:
                        available_items = [
                            it for it in available_items
                            if not any(
                                a in it.get("name", "").lower() 
                                or a in it.get("type", "").lower()
                                or any(a in t.lower() for t in it.get("tags", []))
                                for a in avoid_list
                            )
                        ]
                    # If filtering removes everything, try to pick a different one from original items
                    if not available_items and len(items) > 1:
                        available_items = items
                    elif not available_items and items:
                        available_items = items
                    
                    # Apply preference-based re-ranking
                    stage_type = stage.get("type", "")
                    if available_items and (cuisine_prefs or activity_prefs):
                        prefs = cuisine_prefs if stage_type == "meal" else activity_prefs
                        if prefs:
                            available_items = self._apply_preference_boost(
                                available_items, prefs
                            )
                    
                    stage["candidates"] = available_items[:5]
                    if available_items:
                        selected = self._select_preferred_venue(
                            available_items, preferred_venue_id, preferred_venue_name
                        )
                        if selected:
                            stage["preferred_venue_requested"] = True
                        else:
                            selected = planner_agent.select_by_strategy(available_items, strategy, stage["type"])
                        # If selected is excluded and we have alternatives, pick first available
                        if selected.get("id") in exclude_ids and len(available_items) > 1:
                            for alt in available_items:
                                if alt.get("id") not in exclude_ids:
                                    selected = alt
                                    stage["fallback_applied"] = True
                                    stage["fallback_reason"] = "为避免与其他方案重复，已更换为不同 venue"
                                    break
                        stage["selected"] = selected
                        price = selected.get("price_per_person", 0)
                        people = plan.get("people_count") or 2
                        plan["budget_estimate"] = plan.get("budget_estimate", 0) + price * people
                    elif items:
                        # All excluded but we need something
                        stage["selected"] = items[0]
                        price = items[0].get("price_per_person", 0)
                        people = plan.get("people_count") or 2
                        plan["budget_estimate"] = plan.get("budget_estimate", 0) + price * people
                else:
                    stage["candidates"] = []
                    stage["error"] = result.get("message", "搜索失败")
        return plan

    @staticmethod
    def _apply_preference_boost(
        items: List[Dict[str, Any]],
        preferences: List[str],
    ) -> List[Dict[str, Any]]:
        """Re-rank items by boosting those matching user preferences.
        
        Items matching any preference get a +0.3 rating boost for sorting.
        The original order is preserved for ties.
        """
        def _preference_score(item: Dict[str, Any]) -> float:
            base = item.get("rating", 0)
            name = item.get("name", "").lower()
            item_type = item.get("type", "").lower()
            tags = [t.lower() for t in item.get("tags", [])]
            for pref in preferences:
                if pref in name or pref in item_type or any(pref in t for t in tags):
                    return base + 0.3
            return base
        
        # Sort by preference-boosted score descending, preserving original index for stability
        return sorted(items, key=lambda x: (_preference_score(x), -items.index(x)), reverse=True)

    @staticmethod
    def _select_preferred_venue(
        items: List[Dict[str, Any]],
        preferred_id: Optional[str],
        preferred_name: Optional[str],
    ) -> Optional[Dict[str, Any]]:
        """Return the explicitly requested venue if it is in the candidate pool."""
        if not preferred_id and not preferred_name:
            return None
        for item in items:
            if preferred_id and item.get("id") == preferred_id:
                return item
        if not preferred_name:
            return None
        short_name = preferred_name.split("·")[0].strip()
        for item in items:
            name = item.get("name", "")
            if preferred_name in name or name in preferred_name or (short_name and short_name in name):
                return item
        return None
