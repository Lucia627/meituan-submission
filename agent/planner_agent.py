"""PlannerAgent: parses intent and generates plan templates with strategies."""
from typing import Dict, List, Any
from .planner import Planner


class PlannerAgent:
    """Agent responsible for intent parsing and plan template generation.

    Capabilities:
    - Natural language intent parsing (scene, people, constraints, time)
    - Multi-strategy plan template generation (classic/economic/premium)
    - Keyword inference for each stage based on user profile
    """

    def __init__(self):
        self.planner = Planner()

    def parse_intent(self, user_input: str) -> Dict[str, Any]:
        """Parse natural language into structured intent."""
        return self.planner.parse_intent(user_input)

    def generate_plan_template(
        self,
        intent: Dict[str, Any],
        strategy: str = "classic",
    ) -> Dict[str, Any]:
        """Generate a plan template for given intent and strategy."""
        return self.planner.generate_plan_template(intent, strategy=strategy)

    def generate_all_templates(
        self,
        intent: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Generate A/B/C plan templates with different strategies."""
        strategies = ["classic", "economic", "premium"]
        labels = ["A", "B", "C"]
        plans = []
        for strategy, label in zip(strategies, labels):
            plan = self.planner.generate_plan_template(intent, strategy=strategy)
            plan["label"] = label
            plans.append(plan)
        return plans

    def check_conflicts(self, plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Check for basic conflicts in the plan."""
        return self.planner.check_plan_conflicts(plan)

    def select_by_strategy(
        self,
        items: List[Dict[str, Any]],
        strategy: str,
        stage_type: str,
    ) -> Dict[str, Any]:
        """Select best item based on strategy."""
        return self.planner._select_by_strategy(items, strategy, stage_type)
