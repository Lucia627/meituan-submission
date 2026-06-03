"""EvaluatorAgent: feasibility checking and review summarization."""
from typing import Dict, List, Any


class EvaluatorAgent:
    """Agent responsible for plan evaluation and quality assurance.

    Capabilities:
    - Feasibility checking (opening hours, weather, budget, time)
    - User review summarization for each venue
    - Conflict detection and resolution suggestions
    """

    def __init__(self, tools: Dict[str, Any]):
        self.tools = tools

    def evaluate_plan(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Run full evaluation on a plan."""
        result = {
            "feasibility": self._check_feasibility(plan),
            "conflicts": self._check_conflicts(plan),
            "reviews": self._add_reviews(plan),
        }
        # Merge feasibility into plan for display
        plan["feasibility"] = result["feasibility"]
        plan["conflicts"] = result["conflicts"]
        return result

    def _check_feasibility(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Check plan feasibility using feasibility tool."""
        fea_tool = self.tools.get("feasibility")
        weather_tool = self.tools.get("time_weather")
        weather = None
        if weather_tool:
            w = weather_tool.run({"query_type": "weather_now"})
            if w.get("status") == "success":
                weather = w

        if fea_tool:
            return fea_tool.check_plan(plan, weather)
        return {"status": "ok", "issues": [], "warnings": [], "suggestions": [], "feasible": True}

    def _check_conflicts(self, plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Check for conflicts between stages."""
        conflicts = []
        stages = plan.get("stages", [])

        for i in range(len(stages) - 1):
            curr = stages[i].get("selected")
            next_s = stages[i + 1].get("selected")
            if curr and next_s:
                # Same location redundancy
                if curr.get("location") == next_s.get("location"):
                    conflicts.append({
                        "type": "redundant_location",
                        "message": f"第{i+1}站和第{i+2}站在同一地点，建议调整。",
                        "stage_indices": [i, i + 1],
                    })

                # Travel time too long
                travel = stages[i].get("travel_to_next")
                if travel and travel.get("duration_min", 0) > 60:
                    conflicts.append({
                        "type": "long_travel",
                        "message": f"第{i+1}站到第{i+2}站交通时间约 {travel['duration_min']} 分钟，路程较远。",
                        "stage_indices": [i, i + 1],
                    })

        return conflicts

    def _add_reviews(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Add user review summaries to each stage."""
        review_tool = self.tools.get("review")
        if not review_tool:
            return plan

        for stage in plan.get("stages", []):
            sel = stage.get("selected")
            if sel and sel.get("id"):
                rev = review_tool.run({
                    "venue_id": sel["id"],
                    "venue_type": sel.get("type", ""),
                    "tags": sel.get("tags", []),
                })
                if rev.get("status") == "success":
                    stage["review_summary"] = rev.get("summary", "")
                    stage["recommendation_rate"] = rev.get("recommendation_rate", 0)
        return plan

    def handle_unavailability(
        self,
        plan: Dict[str, Any],
        availability: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Switch to next candidate for unavailable venues."""
        results = availability.get("results", [])
        stages = plan.get("stages", [])

        for i, avail_result in enumerate(results):
            if avail_result.get("status") != "available" and i < len(stages):
                stage = stages[i]
                candidates = stage.get("candidates", [])
                current = stage.get("selected")

                for candidate in candidates:
                    if candidate.get("id") != current.get("id"):
                        stage["selected"] = candidate
                        stage["fallback_applied"] = True
                        stage["fallback_reason"] = avail_result.get("message", "原选择不可用")
                        break
                else:
                    stage["error"] = "所有候选均不可用，建议更换时间段"

        return plan
