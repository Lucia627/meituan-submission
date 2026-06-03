"""RouteAgent: route optimization and timeline calculation."""
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional


class RouteAgent:
    """Agent responsible for route optimization and realistic timeline calculation.

    Capabilities:
    - Heuristic route optimization preserving stage semantics
    - Travel time estimation between venues
    - Wait-time aware timeline recalculation
    """

    def __init__(self, tools: Dict[str, Any]):
        self.tools = tools

    def optimize_route(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Optimize visit order while preserving stage-type semantics.
        
        Enhanced with mall-clustering: venues within the same commercial complex
        are grouped together to minimize unnecessary travel.
        """
        nav_tool = self.tools.get("navigation")
        if not nav_tool or not hasattr(nav_tool, "_estimate_distance"):
            return plan

        stages = plan.get("stages", [])
        if len(stages) <= 2:
            return plan

        # Build location list
        locations = []
        for stage in stages:
            sel = stage.get("selected")
            if sel and sel.get("location"):
                locations.append(sel["location"])

        if len(locations) <= 1:
            return plan

        # Calculate current total distance
        current_total = 0.0
        for i in range(len(locations) - 1):
            d = nav_tool._estimate_distance(locations[i], locations[i + 1])
            current_total += d

        # Phase 1: Try mall-clustered optimization
        mall_optimized = self._optimize_by_mall_clustering(stages, nav_tool)
        
        # Phase 2: Try swapping compatible adjacent stages
        best_stages = list(stages)
        best_total = current_total
        improved = False

        candidates = [stages, mall_optimized] if mall_optimized else [stages]
        for candidate in candidates:
            cand_locs = []
            for s in candidate:
                sel = s.get("selected")
                if sel and sel.get("location"):
                    cand_locs.append(sel["location"])
            if len(cand_locs) >= 2:
                cand_total = 0.0
                for k in range(len(cand_locs) - 1):
                    cand_total += nav_tool._estimate_distance(cand_locs[k], cand_locs[k + 1])
                if cand_total < best_total:
                    best_total = cand_total
                    best_stages = list(candidate)
                    improved = True

            # Also try adjacent swaps on this candidate
            for i in range(len(candidate) - 1):
                j = i + 1
                type_i = candidate[i]["type"]
                type_j = candidate[j]["type"]

                if self._can_swap_types(type_i, type_j):
                    swapped = list(candidate)
                    swapped[i], swapped[j] = swapped[j], swapped[i]

                    # Semantic guard: meal should not be first or last
                    if swapped[0]["type"] == "meal" or swapped[-1]["type"] == "meal":
                        continue

                    new_locs = []
                    for s in swapped:
                        sel = s.get("selected")
                        if sel and sel.get("location"):
                            new_locs.append(sel["location"])

                    if len(new_locs) >= 2:
                        new_total = 0.0
                        for k in range(len(new_locs) - 1):
                            new_total += nav_tool._estimate_distance(new_locs[k], new_locs[k + 1])

                        if new_total < best_total:
                            best_total = new_total
                            best_stages = swapped
                            improved = True

        if improved:
            plan["stages"] = best_stages
            plan["route_optimized"] = True
            saving = round(current_total - best_total, 1)
            # Detect if mall clustering was applied
            mall_hint = ""
            malls = [self._extract_mall(s.get("selected")) for s in best_stages]
            unique_malls = [m for m in malls if m]
            if len(unique_malls) != len(set(unique_malls)):
                mall_hint = "，同商场 venue 已智能连排"
            plan["route_hint"] = f"优化后节省约 {saving} 公里路程{mall_hint}"
            self.recalculate_timeline(plan)
            # Refresh stage titles after order change
            from agent.utils import refresh_stage_titles
            refresh_stage_titles(plan["stages"])
        else:
            plan["route_optimized"] = False
            plan["route_hint"] = ""

        return plan

    @staticmethod
    def _extract_mall(venue: Dict[str, Any]) -> str:
        from agent.utils import extract_mall
        return extract_mall(venue)

    def _optimize_by_mall_clustering(
        self,
        stages: List[Dict[str, Any]],
        nav_tool: Any,
    ) -> Optional[List[Dict[str, Any]]]:
        """Group venues by mall and order malls to minimize inter-mall travel.
        
        Returns a reordered stage list or None if no improvement possible.
        """
        if len(stages) <= 2:
            return None

        # Assign each stage to a mall
        stage_malls = []
        for stage in stages:
            sel = stage.get("selected")
            mall = self._extract_mall(sel) if sel else ""
            stage_malls.append(mall)

        # If all stages are in different malls, no clustering benefit
        mall_counts = {}
        for m in stage_malls:
            if m:
                mall_counts[m] = mall_counts.get(m, 0) + 1
        if not any(c > 1 for c in mall_counts.values()):
            return None

        # Group stages by mall (preserve original order within each mall)
        from collections import OrderedDict
        mall_groups = OrderedDict()
        for i, stage in enumerate(stages):
            mall = stage_malls[i]
            if mall not in mall_groups:
                mall_groups[mall] = []
            mall_groups[mall].append((i, stage))

        # If only one mall group, return as-is
        if len(mall_groups) <= 1:
            return None

        # Compute inter-mall distances (use first venue of each mall)
        mall_names = list(mall_groups.keys())
        mall_reps = {}
        for mall in mall_names:
            first_stage = mall_groups[mall][0][1]
            sel = first_stage.get("selected")
            mall_reps[mall] = sel.get("location", "") if sel else ""

        # Try all permutations of mall groups (small N, so brute-force is fine)
        from itertools import permutations
        best_order = None
        best_cost = float("inf")

        for perm in permutations(mall_names):
            cost = 0.0
            # Cost = sum of distances between consecutive mall representative venues
            for i in range(len(perm) - 1):
                loc1 = mall_reps[perm[i]]
                loc2 = mall_reps[perm[i + 1]]
                if loc1 and loc2:
                    cost += nav_tool._estimate_distance(loc1, loc2)
            if cost < best_cost:
                best_cost = cost
                best_order = perm

        if best_order is None:
            return None

        # Rebuild stage list: for each mall in best_order, append all its stages
        # But we must preserve stage-type semantics (activity before meal before extra)
        # So within each mall group, sort by type order
        type_order = {"activity": 1, "activity2": 2, "meal": 3, "extra": 4}
        result = []
        for mall in best_order:
            group = mall_groups[mall]
            # Sort within mall by type order, then by original index
            group_sorted = sorted(group, key=lambda x: (type_order.get(x[1]["type"], 99), x[0]))
            for _, stage in group_sorted:
                result.append(stage)

        # P0-fix: Global semantic guard — ensure activity → meal → extra order
        if not self._is_semantically_valid(result):
            return None

        return result if len(result) == len(stages) else None

    @staticmethod
    def _is_semantically_valid(stages: List[Dict[str, Any]]) -> bool:
        """Check if stage order respects activity → meal → extra semantics.
        
        All activity stages must come before any meal stage.
        All meal stages must come before any extra stage.
        """
        activity_pos = [i for i, s in enumerate(stages) if s["type"] in ("activity", "activity2")]
        meal_pos = [i for i, s in enumerate(stages) if s["type"] == "meal"]
        extra_pos = [i for i, s in enumerate(stages) if s["type"] == "extra"]
        
        max_activity = max(activity_pos) if activity_pos else -1
        min_meal = min(meal_pos) if meal_pos else float("inf")
        max_meal = max(meal_pos) if meal_pos else -1
        min_extra = min(extra_pos) if extra_pos else float("inf")
        
        # All activities before any meal
        if max_activity > min_meal:
            return False
        # All meals before any extra
        if max_meal > min_extra:
            return False
        return True

    def _can_swap_types(self, type_a: str, type_b: str) -> bool:
        """Check if two stage types can be swapped without breaking semantics.
        
        Allow flexible swaps as long as neither is a rest stage.
        The actual meal-edge check is done at the swap site.
        """
        if type_a == "rest" or type_b == "rest":
            return False
        return True

    def recalculate_timeline(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Recalculate full timeline with travel and wait times.
        
        Dynamically adjusts stage duration based on selected venue's actual
        duration_hours when available, for more accurate planning.
        """
        try:
            hour, minute = map(int, plan.get("start_time", "14:00").split(":"))
        except ValueError:
            hour, minute = 14, 0

        current = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
        nav_tool = self.tools.get("navigation")
        stages = plan.get("stages", [])
        total_hours = plan.get("total_duration_hours", 5)

        # First pass: determine dynamic durations
        dynamic_durations = []
        for stage in stages:
            sel = stage.get("selected")
            base_dur = stage.get("duration_hours", 1.5) or 1.5
            
            # If venue has actual duration_hours, use it (within bounds)
            if sel and sel.get("duration_hours"):
                venue_dur = sel["duration_hours"]
                # Clamp to reasonable bounds around template duration
                min_dur = max(0.5, base_dur * 0.6)
                max_dur = min(base_dur * 1.5, total_hours / max(len(stages) - 1, 1))
                adjusted = max(min_dur, min(venue_dur, max_dur))
                dynamic_durations.append(round(adjusted, 1))
            else:
                dynamic_durations.append(base_dur)
        
        # Second pass: build timeline
        for i, stage in enumerate(stages):
            stage["arrival_time"] = current.strftime("%H:%M")
            stage["start_time"] = current.strftime("%H:%M")

            wait_min = stage.get("wait_time_min", 0) or 0
            if wait_min > 0:
                stage["wait_display"] = f"预计等位 {wait_min} 分钟"
                current += timedelta(minutes=wait_min)
            else:
                stage["wait_display"] = None

            dur = dynamic_durations[i]
            stage["duration_hours"] = dur
            current += timedelta(hours=dur)
            stage["end_time"] = current.strftime("%H:%M")

            if i < len(stages) - 1:
                curr_sel = stage.get("selected")
                next_sel = stages[i + 1].get("selected")
                if curr_sel and next_sel and nav_tool:
                    loc1 = curr_sel.get("location", "")
                    loc2 = next_sel.get("location", "")
                    if loc1 and loc2:
                        distance = nav_tool._estimate_distance(loc1, loc2)
                        duration_min = nav_tool._estimate_duration(distance, "driving")
                        stage["travel_to_next"] = {
                            "distance_km": round(distance, 1),
                            "duration_min": round(duration_min),
                            "to_location": loc2,
                        }
                        current += timedelta(minutes=duration_min)
                    else:
                        stage["travel_to_next"] = None
                else:
                    stage["travel_to_next"] = None

        plan["estimated_end_time"] = current.strftime("%H:%M")
        return plan
