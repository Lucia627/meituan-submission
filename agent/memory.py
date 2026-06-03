"""Conversation memory module with user preference profiling."""
from datetime import datetime
from typing import Dict, List, Any, Optional
import json
import os
import re


class ConversationMemory:
    """Maintains conversation state, user profile, and execution context.

    Enhanced capabilities:
    - Multi-turn intent merging
    - User preference profiling (distance, budget, cuisine, activity, avoidance)
    - Structured constraint extraction from natural language feedback
    """

    def __init__(self):
        self.messages: List[Dict[str, Any]] = []
        self.user_intent: Optional[Dict[str, Any]] = None
        self.proposed_plan: Optional[Dict[str, Any]] = None
        self.proposed_plans: List[Dict[str, Any]] = []
        self.executed_actions: List[Dict[str, Any]] = []
        self.confirmed: bool = False
        self.final_plan_sent: bool = False
        self.intent_history: List[Dict[str, Any]] = []

        # User preference profile (accumulated across sessions)
        self.user_profile: Dict[str, Any] = {
            "distance_preference": None,   # "near", "far", None
            "budget_preference": None,     # "economic", "premium", None
            "cuisine_preferences": [],     # list of preferred cuisines
            "activity_preferences": [],    # list of preferred activity types
            "avoid_list": [],              # list of things to avoid
            "energy_level": None,          # "low", "medium", "high"
            "kid_friendly_always": False,  # always prefer kid-friendly venues
            "group_size_hint": None,       # typical group size
        }

        self.load_profile()

    def add_user_message(self, content: str):
        """Add a user message to memory."""
        self.messages.append({
            "role": "user",
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })
        # Extract preferences from user message
        self._extract_preferences(content)

    def add_assistant_message(self, content: str):
        """Add an assistant message to memory."""
        self.messages.append({
            "role": "assistant",
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })

    def add_system_message(self, content: str):
        """Add a system message to memory."""
        self.messages.append({
            "role": "system",
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })

    def add_action_record(self, tool_name: str, params: Dict[str, Any], result: Dict[str, Any]):
        """Record a tool execution."""
        self.executed_actions.append({
            "tool": tool_name,
            "params": params,
            "result": result,
            "timestamp": datetime.now().isoformat(),
        })

    def set_user_intent(self, intent: Dict[str, Any]):
        """Store parsed user intent, merging with historical context."""
        self.user_intent = intent
        self.intent_history.append(dict(intent))

    def merge_historical_intent(self, new_intent: Dict[str, Any]) -> Dict[str, Any]:
        """Merge new intent with historical constraints for multi-turn continuity.
        
        Core principle: ONLY inherit historical values for fields that the user
        did NOT explicitly specify in the current request (tracked by 'signals').
        
        This prevents context pollution: e.g., "family + kid_friendly" from
        round 1 won't override a new "我要吃烧烤" request in round 2.
        """
        if not self.intent_history:
            return new_intent

        merged = dict(new_intent)
        signals = merged.get("signals", {})

        # --- Scene: inherit only if user didn't explicitly specify ---
        if not signals.get("scene") and merged.get("scene") == "unknown":
            for old in reversed(self.intent_history):
                if old.get("scene") and old["scene"] != "unknown":
                    merged["scene"] = old["scene"]
                    break

        # --- People count: inherit only if user didn't explicitly specify ---
        if not signals.get("people_count"):
            for old in reversed(self.intent_history):
                if old.get("people_count") is not None:
                    merged["people_count"] = old["people_count"]
                    break

        # Detect if scene changed across turns
        old_scene = None
        for old in reversed(self.intent_history):
            if old.get("scene") and old["scene"] != "unknown":
                old_scene = old["scene"]
                break
        scene_changed = old_scene is not None and old_scene != merged.get("scene")

        # --- Constraints: merge with signal-aware inheritance ---
        if "constraints" not in merged:
            merged["constraints"] = {}
        for old in reversed(self.intent_history):
            old_constraints = old.get("constraints", {})
            
            # kid_friendly: scene-specific constraint
            # Rules:
            # 1. Scene changed → NEVER inherit (new scene's defaults take priority)
            # 2. User explicitly mentioned children → set True (already done by parse_intent)
            # 3. User specified cuisine/dining_focus → don't inherit
            # 4. Otherwise (same scene, no explicit signals) → inherit
            if not signals.get("kid_friendly"):
                if old_constraints.get("kid_friendly") and not merged["constraints"].get("kid_friendly"):
                    if scene_changed:
                        pass  # New scene's defaults take priority
                    elif not signals.get("cuisine") and not signals.get("dining_focus"):
                        merged["constraints"]["kid_friendly"] = True
            
            # group_suitable: inherit if not explicitly contradicted (scene-independent)
            if not signals.get("group_suitable"):
                if old_constraints.get("group_suitable") and not merged["constraints"].get("group_suitable"):
                    merged["constraints"]["group_suitable"] = True
            
            # diet_preference: inherit ONLY if user didn't specify diet or cuisine
            if not signals.get("diet_preference") and not signals.get("cuisine"):
                if old_constraints.get("diet_preference") and not merged["constraints"].get("diet_preference"):
                    merged["constraints"]["diet_preference"] = old_constraints["diet_preference"]
            
            # cuisine: inherit if user didn't explicitly specify cuisine in current turn
            if not signals.get("cuisine"):
                if old_constraints.get("cuisine") and not merged["constraints"].get("cuisine"):
                    merged["constraints"]["cuisine"] = old_constraints["cuisine"]

        # --- Distance: inherit only if user didn't explicitly specify ---
        if not signals.get("distance"):
            if "max_distance_km" not in merged or merged["max_distance_km"] == 8.0:
                for old in reversed(self.intent_history):
                    if old.get("max_distance_km") is not None and old["max_distance_km"] != 8.0:
                        merged["max_distance_km"] = old["max_distance_km"]
                        break

        # --- Duration: inherit only if user didn't explicitly specify ---
        if not signals.get("duration") and merged.get("preferred_duration_hours") is None:
            for old in reversed(self.intent_history):
                if old.get("preferred_duration_hours") is not None:
                    merged["preferred_duration_hours"] = old["preferred_duration_hours"]
                    break

        # --- Start time: inherit only if user didn't explicitly specify ---
        if not signals.get("start_time") and merged.get("preferred_start_time") is None:
            for old in reversed(self.intent_history):
                if old.get("preferred_start_time") is not None:
                    merged["preferred_start_time"] = old["preferred_start_time"]
                    break

        # --- Target date: inherit only if user didn't explicitly specify ---
        if not signals.get("target_date") and merged.get("target_date") is None:
            for old in reversed(self.intent_history):
                if old.get("target_date") is not None:
                    merged["target_date"] = old["target_date"]
                    break

        return merged

    def _extract_preferences(self, text: str):
        """Extract structured preferences from natural language input/feedback.

        Extracts:
        - Distance preference (near/far)
        - Budget preference (economic/premium)
        - Cuisine preferences and avoidances
        - Activity preferences and avoidances
        - Energy level (tired/relaxed vs energetic)
        - Referential preferences (e.g. "上次那家披萨不错")
        - Comparative preferences (e.g. "比上次便宜点")
        - Strong negation (e.g. "再也不吃")
        """
        t = text.lower()

        # Distance preference
        near_signals = ["近一点", "附近", "离家近", "不要太远", "别离家太远", "就近", "近一些", "别太远"]
        far_signals = ["远一点", "远点没关系", "远一点没事", "不嫌远", "远一些", "远一点也行"]
        if any(s in t for s in near_signals):
            self.user_profile["distance_preference"] = "near"
        elif any(s in t for s in far_signals):
            self.user_profile["distance_preference"] = "far"

        # Budget preference
        if any(s in t for s in ["贵", "便宜", "省钱", "节俭", "预算有限", "太贵了", "省钱"]):
            self.user_profile["budget_preference"] = "economic"
        if any(s in t for s in ["品质", "高端", "不差钱", "贵一点没事", "享受", "好一点"]):
            self.user_profile["budget_preference"] = "premium"

        # Comparative budget: "比上次便宜点" -> lower budget threshold
        if "比上次便宜" in t or "比上次省" in t or "便宜点" in t:
            self.user_profile["budget_preference"] = "economic"
            self.user_profile["budget_comparative"] = "lower"

        # Energy level
        if any(s in t for s in ["累", "轻松", "休息", "不要太累", "悠闲", "慢节奏", "缓一缓"]):
            self.user_profile["energy_level"] = "low"
        if any(s in t for s in ["充实", "多玩", "满满当当", "丰富的", "安排满"]):
            self.user_profile["energy_level"] = "high"

        # Cuisine preferences
        cuisine_map = {
            "轻食": "轻食", "沙拉": "轻食", "火锅": "火锅", "川菜": "川菜",
            "西餐": "西餐", "日料": "日料", "烧烤": "烧烤", "海鲜": "海鲜",
            "面食": "面食", "粥": "粥", "素食": "素食", "汉堡": "快餐",
            "披萨": "披萨", "寿司": "寿司", "饺子": "饺子", "烤肉": "烤肉",
            "奶茶": "奶茶", "咖啡": "咖啡",
        }
        for kw, pref in cuisine_map.items():
            if kw in t and pref not in self.user_profile["cuisine_preferences"]:
                # Check if it's an avoidance
                if f"不要{kw}" in t or f"不吃{kw}" in t or f"不想{kw}" in t:
                    if kw not in self.user_profile["avoid_list"]:
                        self.user_profile["avoid_list"].append(kw)
                else:
                    self.user_profile["cuisine_preferences"].append(pref)

        # Strong negation / avoidance
        strong_avoid = re.findall(r'(?:再也不|再也不想|讨厌|厌恶)\s*(\S{2,4})', text)
        for item in strong_avoid:
            if item not in self.user_profile["avoid_list"]:
                self.user_profile["avoid_list"].append(item)

        # Activity preferences
        activity_map = {
            "公园": "公园", "展览": "展览", "电影": "电影", "ktv": "KTV",
            "酒吧": "酒吧", "咖啡": "咖啡", "书店": "书店", "博物馆": "博物馆",
            "游乐场": "游乐场", "乐园": "乐园", "逛街": "逛街", "购物": "购物",
            "剧本杀": "剧本杀", "密室": "密室", "滑冰": "滑冰", "射箭": "射箭",
            "猫咖": "猫咖", "citywalk": "Citywalk", "walk": "Citywalk",
            "亲子": "亲子", "户外": "户外", "室内": "室内",
        }
        for kw, pref in activity_map.items():
            if kw in t and pref not in self.user_profile["activity_preferences"]:
                if f"不要{kw}" in t or f"不去{kw}" in t or f"不想{kw}" in t:
                    if kw not in self.user_profile["avoid_list"]:
                        self.user_profile["avoid_list"].append(kw)
                else:
                    self.user_profile["activity_preferences"].append(pref)

        # Referential preference extraction (e.g. "上次那家披萨不错")
        if "上次" in t or "之前" in t or "上次去" in t:
            # Try to extract cuisine/type from historical plans
            hist_types = self._extract_types_from_history()
            for ht in hist_types:
                if ht in t and ht not in self.user_profile["cuisine_preferences"]:
                    self.user_profile["cuisine_preferences"].append(ht)

        # Kid-friendly always
        if any(s in t for s in ["孩子", "娃", "亲子", "儿童", "小孩"]):
            self.user_profile["kid_friendly_always"] = True

        self.save_profile()

    def _extract_types_from_history(self) -> List[str]:
        """Extract venue types from historical proposed plans."""
        types = []
        if not self.proposed_plan:
            return types
        for stage in self.proposed_plan.get("stages", []):
            sel = stage.get("selected")
            if sel:
                t = sel.get("type", "")
                if t and t not in types:
                    types.append(t)
                for tag in sel.get("tags", []):
                    if tag not in types:
                        types.append(tag)
        return types

    def get_profile_summary(self) -> str:
        """Get a human-readable summary of user profile."""
        p = self.user_profile
        parts = []
        if p["distance_preference"]:
            parts.append(f"距离偏好: {'近' if p['distance_preference'] == 'near' else '远'}")
        if p["budget_preference"]:
            parts.append(f"预算偏好: {'节俭' if p['budget_preference'] == 'economic' else '品质'}")
        if p["energy_level"]:
            parts.append(f"体力偏好: {'轻松' if p['energy_level'] == 'low' else '充实'}")
        if p["cuisine_preferences"]:
            parts.append(f"饮食偏好: {', '.join(p['cuisine_preferences'])}")
        if p["activity_preferences"]:
            parts.append(f"活动偏好: {', '.join(p['activity_preferences'])}")
        if p["avoid_list"]:
            parts.append(f"排斥内容: {', '.join(p['avoid_list'])}")
        if p["kid_friendly_always"]:
            parts.append("儿童友好: 是")
        return " | ".join(parts) if parts else "暂无偏好记录"

    def apply_profile_to_intent(self, intent: Dict[str, Any]) -> Dict[str, Any]:
        """Apply accumulated user profile to intent before planning.
        
        Core principle: profile preferences are SOFT DEFAULTS. They are only
        applied to fields that the user did NOT explicitly specify in the
        current request (tracked by 'signals').
        
        This prevents profile pollution: e.g., kid_friendly_always from a
        past session won't override a new "我要吃烧烤" request.
        """
        p = self.user_profile
        signals = intent.get("signals", {})

        # --- Distance: apply profile only if user didn't explicitly specify ---
        if not signals.get("distance"):
            if p["distance_preference"] == "near" and intent.get("max_distance_km", 8.0) >= 8.0:
                intent["max_distance_km"] = 5.0
            elif p["distance_preference"] == "far":
                intent["max_distance_km"] = 15.0

        # --- Budget/strategy: apply profile only if user didn't explicitly specify ---
        if not signals.get("budget"):
            if p["budget_preference"] == "economic":
                intent["preferred_strategy"] = "economic"
            elif p["budget_preference"] == "premium":
                intent["preferred_strategy"] = "premium"

        # --- Energy/duration: apply profile only if user didn't explicitly specify ---
        if not signals.get("energy") and not signals.get("duration"):
            if p["energy_level"] == "low":
                intent["preferred_duration_hours"] = min(intent.get("preferred_duration_hours", 5) or 5, 4)

        # --- Kid-friendly: apply profile only if appropriate for current context ---
        if p["kid_friendly_always"]:
            mentions_children = signals.get("kid_friendly", False)
            has_new_cuisine = signals.get("cuisine", False)
            is_dining_focus = signals.get("dining_focus", False)
            current_scene = intent.get("scene", "unknown")
            
            # Apply kid_friendly ONLY when:
            # 1. Current request explicitly mentions children
            # 2. Current scene is family (or unknown inherited family) AND no cuisine shift
            # 3. NOT when user switched to non-family scene (friends/couple/business)
            #    unless children are explicitly mentioned
            if mentions_children:
                # Explicit child mention always applies
                if "constraints" not in intent:
                    intent["constraints"] = {}
                intent["constraints"]["kid_friendly"] = True
            elif current_scene in ("family", "unknown") and not has_new_cuisine and not is_dining_focus:
                # Family-like scene, no cuisine shift → apply profile
                if "constraints" not in intent:
                    intent["constraints"] = {}
                intent["constraints"]["kid_friendly"] = True
            # Non-family scene (friends/couple/business/elderly) without child mention
            # → do NOT apply kid_friendly (respect scene context)

        return intent

    def set_proposed_plan(self, plan: Dict[str, Any]):
        """Store the proposed plan awaiting confirmation."""
        self.proposed_plan = plan

    def set_proposed_plans(self, plans: List[Dict[str, Any]]):
        """Store the latest A/B/C proposals for stable selection."""
        self.proposed_plans = list(plans or [])

    def confirm_plan(self):
        """Mark plan as confirmed by user."""
        self.confirmed = True

    def reject_plan(self):
        """Mark plan as rejected, clear proposed plan."""
        self.confirmed = False
        self.proposed_plan = None
        self.proposed_plans = []

    def get_context_summary(self) -> str:
        """Get a summary of current context for planning."""
        lines = []
        if self.user_intent:
            lines.append(f"用户意图: {self.user_intent}")
        if self.proposed_plan:
            lines.append(f"当前方案: {self.proposed_plan.get('title', '无')}")
        lines.append(f"已执行动作数: {len(self.executed_actions)}")
        lines.append(f"用户已确认: {self.confirmed}")
        lines.append(f"用户画像: {self.get_profile_summary()}")
        return "\n".join(lines)

    # ==================== Profile Persistence ====================

    PROFILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "user_profile.json")

    def save_profile(self):
        """Save user profile to disk as JSON."""
        try:
            with open(self.PROFILE_PATH, "w", encoding="utf-8") as f:
                json.dump(self.user_profile, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def load_profile(self):
        """Load user profile from disk if exists."""
        try:
            if os.path.exists(self.PROFILE_PATH):
                with open(self.PROFILE_PATH, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    # Merge loaded profile with defaults
                    for key in self.user_profile:
                        if key in loaded:
                            self.user_profile[key] = loaded[key]
        except Exception:
            pass
