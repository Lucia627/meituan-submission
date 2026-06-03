"""CoordinatorAgent: orchestrates multi-agent collaboration for activity planning."""
import re
from typing import Dict, List, Any, Optional

from .memory import ConversationMemory
from .planner_agent import PlannerAgent
from .search_agent import SearchAgent
from .route_agent import RouteAgent
from .evaluator_agent import EvaluatorAgent
from .executor_agent import ExecutorAgent


class CoordinatorAgent:
    """Multi-agent coordinator implementing the full ReAct planning pipeline.

    Architecture:
    - PlannerAgent: intent parsing + plan template generation
    - SearchAgent: parallel POI search + availability checking
    - RouteAgent: route optimization + timeline calculation
    - EvaluatorAgent: feasibility check + review summarization
    - ExecutorAgent: booking execution + notification

    Workflow:
    1. Think (PlannerAgent): parse user intent
    2. Plan (PlannerAgent): generate A/B/C templates
    3. Search (SearchAgent): find candidates for each stage
    4. Optimize (RouteAgent): optimize visit order + calculate timeline
    5. Evaluate (EvaluatorAgent): check feasibility + add reviews
    6. Propose: present multi-plan proposal to user
    7. Execute (ExecutorAgent): on confirmation, make bookings
    8. Notify (ExecutorAgent): send plan to contact
    """

    def __init__(self, tools: Dict[str, Any]):
        self.memory = ConversationMemory()
        self.planner = PlannerAgent()
        self.searcher = SearchAgent(tools)
        self.router = RouteAgent(tools)
        self.evaluator = EvaluatorAgent(tools)
        self.executor = ExecutorAgent(tools)
        self.tools = tools

    def process(self, user_input: str) -> Dict[str, Any]:
        """Main entry: process user input and generate multiple plans.

        If the input is unrecognizable (garbage) or critically incomplete,
        returns a clarification response instead of generating plans.
        """
        self.memory.add_user_message(user_input)

        # === FEEDBACK GUARD: If we have a proposed plan and input looks like feedback ===
        if self.memory.proposed_plan and self._is_feedback_input(user_input):
            fb_stripped = user_input.strip()
            fb_upper = fb_stripped.upper()
            fb_lower = fb_stripped.lower()

            # A/B/C selection
            if fb_upper in ("A", "B", "C"):
                return self.select_plan(fb_upper)

            # Simple confirmation
            if self._is_simple_confirmation(fb_lower):
                return self.handle_confirmation(True)

            # Simple rejection
            if self._is_simple_rejection(fb_lower):
                return self.handle_confirmation(False)

            # Feedback-based replanning (delegate to existing rich logic)
            return self._replan_with_feedback(user_input)

        # Step 1: Think - Parse intent with historical context
        intent = self.planner.parse_intent(user_input)
        intent = self.memory.merge_historical_intent(intent)

        # === INPUT GUARD: Check if input is unrecognizable (garbage) ===
        if intent.get("recognition_score", 0) == 0:
            # No recognizable signal at all — treat as garbage / 乱码
            return self._build_clarification_response(intent, ["unrecognizable"])

        # === INPUT GUARD: Check if intent has enough information ===
        missing = self._get_missing_info(intent)
        if missing:
            # Save partial intent so next round can merge with it
            self.memory.set_user_intent(intent)
            return self._build_clarification_response(intent, missing)

        # Intent is sufficient — proceed with normal flow
        intent = self.memory.apply_profile_to_intent(intent)
        self.memory.set_user_intent(intent)

        # Step 2-5: Generate A/B/C plans through multi-agent pipeline
        plans = self._generate_multiple_plans(intent)

        # Guard: if all plans are infeasible, guide user to adjust time
        if plans and all(not p.get("feasibility", {}).get("feasible", True) for p in plans):
            guidance = self._build_time_adjustment_guidance(intent, plans)
            return {
                "stage": "clarification",
                "intent": intent,
                "plans": [],
                "plan": None,
                "proposal_text": guidance,
                "awaiting_confirmation": False,
                "missing_info": ["time_adjustment"],
            }

        if plans:
            self.memory.set_proposed_plans(plans)
            self.memory.set_proposed_plan(plans[0])

        proposal = self._format_multi_proposal(plans)
        # Optionally show user profile hint if we have preferences
        profile_summary = self.memory.get_profile_summary()
        if profile_summary and profile_summary != "暂无偏好记录":
            proposal = f"[Agent] 已根据您的历史偏好优化方案（{profile_summary}）\n\n" + proposal
        return {
            "stage": "proposal",
            "intent": intent,
            "plans": plans,
            "plan": plans[0] if plans else None,
            "proposal_text": proposal,
            "awaiting_confirmation": True,
        }

    def _suggest_earlier_start_time(self, plans: List[Dict[str, Any]]) -> str:
        """Analyze infeasible plans and suggest an earlier start time.
        
        Finds the earliest opening hour among conflicting venues and backs off
        by the typical total activity duration to recommend a viable start time.
        """
        earliest_open_min = 24 * 60  # midnight in minutes
        
        for plan in plans:
            for stage in plan.get("stages", []):
                sel = stage.get("selected")
                if not sel:
                    continue
                opening = sel.get("opening_hours", "")
                start_t = stage.get("start_time", "")
                if self._has_opening_conflict(opening, start_t, stage.get("end_time", "")):
                    # Parse earliest opening time from opening_hours
                    if opening and opening != "全天" and "-" in opening:
                        first_seg = opening.split(",")[0].strip()
                        if "-" in first_seg:
                            try:
                                open_str = first_seg.split("-")[0].strip()
                                h, m = map(int, open_str.split(":"))
                                earliest_open_min = min(earliest_open_min, h * 60 + m)
                            except Exception:
                                pass
        
        # Back off by ~2.5 hours (typical activity + meal + buffer)
        suggested_min = max(earliest_open_min - 150, 600)  # no earlier than 10:00
        suggested_h = suggested_min // 60
        suggested_m = suggested_min % 60
        return f"{suggested_h:02d}:{suggested_m:02d}"

    def _build_time_adjustment_guidance(self, intent: Dict[str, Any], plans: List[Dict[str, Any]]) -> str:
        """Build user-facing guidance when all generated plans are infeasible."""
        start_time = intent.get("preferred_start_time") or ""
        start_hour = None
        try:
            start_hour = int(start_time.split(":")[0])
        except Exception:
            pass

        if start_hour is not None and start_hour >= 21:
            return (
                "抱歉，这个时间点附近多数餐厅和活动已经关门或即将打烊，"
                "很难安排完整的「玩 + 吃 + 后续」行程。\n\n"
                "💡 建议：如果是夜宵场景，可以改成「只安排夜宵/酒吧/24小时营业店」；"
                "如果想保留完整活动链路，建议把出发时间提前到 18:30-19:30。\n\n"
                "您可以告诉我新的时间或直接说“只吃夜宵”，我会重新规划。"
            )

        suggested_time = self._suggest_earlier_start_time(plans)
        return (
            f"抱歉，该时段大部分 venue 已关门或即将打烊，难以安排完整的行程。\n\n"
            f"💡 建议：将出发时间提前到 **{suggested_time}** 之前，"
            f"这样能有更充裕的时间体验。\n\n"
            f"您可以告诉我新的出发时间，我立即为您重新规划！"
        )

    def _is_feedback_input(self, text: str) -> bool:
        """Check if the input is feedback on an existing proposal."""
        text_lower = text.lower().strip()

        # Price feedback
        if any(kw in text_lower for kw in ["贵", "便宜", "省钱", "预算", "降价", "优惠", "划算"]):
            return True

        # Replacement
        if any(kw in text_lower for kw in ["换一家", "换一个", "换别的", "换成", "改成", "改为"]):
            return True

        # Deletion
        if any(kw in text_lower for kw in ["去掉", "不要", "删除", "取消", "减掉", "不想", "算了"]):
            return True

        # Distance
        if any(kw in text_lower for kw in ["太远", "太近", "远点", "近点", "近一些", "远一些"]):
            return True

        # Diet / taste preference
        if any(kw in text_lower for kw in ["辣", "清淡", "咸", "甜", "油", "腻", "酸"]):
            return True

        # Stage operations (e.g. "第3站", "去掉第二站")
        if re.search(r'第\s*[一二三四五12345]\s*站', text_lower):
            return True

        # Energy / pace
        if any(kw in text_lower for kw in ["太累", "轻松", "休息", "缓一缓", "慢点", "快点", "紧凑", "松散"]):
            return True

        # Date / time adjustment — short phrases without scene/people signals
        if any(kw in text_lower for kw in ["明天", "后天", "改天", "改到", "提前", "推迟", "晚点", "早点"]):
            if len(text_lower) <= 10:
                return True

        # Pure time adjustment
        if re.search(r'\d{1,2}\s*[点:：]', text_lower) and len(text_lower) <= 12:
            return True

        # A/B/C selection
        if text_lower in ("a", "b", "c"):
            return True

        # Simple confirmation / rejection (single words)
        if self._is_simple_confirmation(text_lower) or self._is_simple_rejection(text_lower):
            return True

        return False

    def _is_simple_confirmation(self, text: str) -> bool:
        return text in ("好", "可以", "行", "确认", "确定", "ok", "yes", "y", "嗯", "没问题", "挺好的", "满意")

    def _is_simple_rejection(self, text: str) -> bool:
        return text in ("不行", "不要", "算了", "取消", "否", "no", "n", "不喜欢", "不满意", "再改改")

    def _get_missing_info(self, intent: Dict[str, Any]) -> List[str]:
        """Check which critical pieces of information are missing from the intent.

        Returns a list of missing item keys, empty list if intent is sufficient.
        Sufficient = has core intent + at least 1 other key detail (people/time/date).
        Priority order: core_intent > people > time
        """
        has_scene = intent.get("scene") != "unknown"
        has_dining = intent.get("dining_focus", False)
        has_time = intent.get("preferred_start_time") is not None
        has_duration = intent.get("preferred_duration_hours") is not None
        has_date = intent.get("target_date") is not None
        has_people = intent.get("people_count") is not None
        has_activity = intent.get("signals", {}).get("has_activity", False)
        has_core = has_scene or has_dining or has_time or has_duration or has_activity

        # Count key pieces of information
        key_count = sum([has_scene, has_dining, has_time, has_duration, has_date, has_people, has_activity])

        # If we have core intent + at least 1 other key detail → sufficient
        if has_core and key_count >= 2:
            return []

        # Otherwise identify what's missing (up to 2 items)
        missing = []
        if not has_core:
            missing.append("core_intent")
        if not has_people:
            missing.append("people")
        if not has_time and not has_duration:
            missing.append("time")

        if not missing:
            return []

        priority = ["core_intent", "people", "time"]
        ordered = [m for m in priority if m in missing]
        return ordered[:2]

    def _build_clarification_response(
        self, intent: Dict[str, Any], missing: List[str]
    ) -> Dict[str, Any]:
        """Build a response that asks the user for missing information."""
        if "unrecognizable" in missing:
            text = (
                "抱歉，我没有理解您的意思 😅\n\n"
                "您可以这样告诉我：\n"
                "  • \"今天下午想和朋友出去逛逛\"\n"
                "  • \"周末带老婆孩子去吃饭\"\n"
                "  • \"明天晚上约客户谈事\"\n"
                "  • \"想一个人去喝咖啡\""
            )
        else:
            prompts = {
                "core_intent": "您想出去做什么？（比如吃饭、逛街、游玩）",
                "people": "一共有几个人？",
                "time": "大概什么时候出发？（比如今天下午、晚上7点）",
            }
            questions = [prompts[m] for m in missing if m in prompts]
            text = "了解您的需求！为了给您更精准的建议，还想确认一下：\n"
            for q in questions:
                text += f"\n  💬 {q}"
            text += "\n\n（也可以直接告诉我完整的计划哦）"

        return {
            "stage": "clarification",
            "intent": intent,
            "plans": [],
            "plan": None,
            "proposal_text": text,
            "awaiting_confirmation": False,
            "missing_info": missing,
        }

    def _generate_multiple_plans(self, intent: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate A/B/C plans through the multi-agent pipeline.
        
        Ensures no venue overlap between A/B/C plans by tracking used venue IDs.
        If user has a preferred strategy from profile, prioritize it in plan A.
        """
        preferred = intent.get("preferred_strategy")
        if preferred == "economic":
            strategies = ["economic", "classic", "premium"]
            labels = ["A", "B", "C"]
        elif preferred == "premium":
            strategies = ["premium", "classic", "economic"]
            labels = ["A", "B", "C"]
        else:
            strategies = ["classic", "economic", "premium"]
            labels = ["A", "B", "C"]
        plans = []
        used_venue_ids: set = set()  # Track venues used across plans for deduplication

        for strategy, label in zip(strategies, labels):
            # Step 2: Plan template
            plan = self.planner.generate_plan_template(intent, strategy=strategy)
            plan["label"] = label

            # Step 3: Search candidates (excluding already-used venues)
            tool_results = self.searcher.search_candidates(plan, intent)
            plan = self.searcher.fill_plan_with_candidates(
                plan, tool_results, self.planner, exclude_ids=used_venue_ids,
                user_profile=self.memory.user_profile,
            )

            # Step 4: Optimize route + calculate timeline
            plan = self.router.optimize_route(plan)
            # Ensure timeline is calculated even if route not changed
            if not plan.get("route_optimized"):
                plan = self.router.recalculate_timeline(plan)

            # Check availability and attach wait times
            availability = self.searcher.check_availability_chain(plan)
            plan["availability_check"] = availability
            self._attach_wait_times(plan, availability)

            # Force dedup within same plan AND across plans
            plan_used_ids: set = set()
            max_distance = plan.get("max_distance_km", 8.0)
            for stage in plan.get("stages", []):
                sel = stage.get("selected")
                if not sel:
                    continue
                sel_id = sel.get("id")
                if not sel_id:
                    continue
                # Check duplicate within same plan or across previous plans
                if sel_id in plan_used_ids or sel_id in used_venue_ids:
                    candidates = stage.get("candidates", [])
                    found_alt = False
                    for cand in candidates:
                        cid = cand.get("id")
                        dist = cand.get("distance_km", 0)
                        if cid and cid not in plan_used_ids and cid not in used_venue_ids and dist <= max_distance:
                            stage["selected"] = cand
                            stage["fallback_applied"] = True
                            stage["fallback_reason"] = "为避免与其他方案重复，已更换为不同 venue"
                            found_alt = True
                            break
                    if not found_alt:
                        # Try to re-search respecting distance constraint for a fresh candidate
                        fresh = self._search_fresh_candidate(stage, plan, list(used_venue_ids | plan_used_ids))
                        if fresh:
                            stage["selected"] = fresh
                            stage["candidates"] = [fresh] + candidates[:4]
                            stage["fallback_applied"] = True
                            stage["fallback_reason"] = "原候选与其他方案重复，已重新搜索同距离范围内备选"
                            found_alt = True
                    sel_id = stage.get("selected", {}).get("id")
                if sel_id:
                    plan_used_ids.add(sel_id)

            # Handle unavailability (may change selected venues)
            if availability.get("status") == "partial_unavailable":
                # Track old selections before fallback
                old_selections = {}
                for i, stage in enumerate(plan.get("stages", [])):
                    sel = stage.get("selected")
                    if sel:
                        old_selections[i] = sel.get("id")
                plan = self.evaluator.handle_unavailability(plan, availability)
                # If any stage still has error (no candidates left), try fresh search
                for i, stage in enumerate(plan.get("stages", [])):
                    if stage.get("error") == "所有候选均不可用，建议更换时间段":
                        fresh = self._search_fresh_candidate(stage, plan, list(used_venue_ids | plan_used_ids))
                        if fresh:
                            old_name = stage.get("selected", {}).get("name", "原venue")
                            stage["selected"] = fresh
                            stage["candidates"] = [fresh] + stage.get("candidates", [])[:4]
                            stage["fallback_applied"] = True
                            stage["fallback_reason"] = f"{old_name} 不可用，已重新搜索同距离范围内备选"
                            stage.pop("error", None)
                # Update used_venue_ids: remove old, add new
                for i, stage in enumerate(plan.get("stages", [])):
                    sel = stage.get("selected")
                    if sel:
                        new_id = sel.get("id")
                        old_id = old_selections.get(i)
                        if old_id and old_id != new_id:
                            used_venue_ids.discard(old_id)
                            used_venue_ids.add(new_id)
                # Recalculate timeline after fallback
                plan = self.router.recalculate_timeline(plan)
                availability = self.searcher.check_availability_chain(plan)
                plan["availability_check"] = availability
                self._attach_wait_times(plan, availability)

            # Record final selected venues
            for stage in plan.get("stages", []):
                sel = stage.get("selected")
                if sel and sel.get("id"):
                    used_venue_ids.add(sel["id"])

            # Step 5: Evaluate
            self.evaluator.evaluate_plan(plan)

            # P0-fix: Auto-correct feasibility conflicts (opening hours mismatch)
            if not plan.get("feasibility", {}).get("feasible", True):
                plan = self._auto_fix_feasibility(plan)

            # If still infeasible after auto-fix, try one more fallback: regenerate with wider search
            if not plan.get("feasibility", {}).get("feasible", True):
                plan = self._fallback_regenerate_plan(plan, intent, used_venue_ids)

            # Budget recalculation (include transport)
            self._recalculate_budget(plan)

            # Addon suggestion
            self._check_addon_suggestion(plan, intent)

            # Refresh stage titles to ensure correct numbering after any order changes
            from agent.utils import refresh_stage_titles
            refresh_stage_titles(plan["stages"])

            plans.append(plan)

        return plans

    def _search_fresh_candidate(
        self,
        stage: Dict[str, Any],
        plan: Dict[str, Any],
        exclude_ids: List[str],
    ) -> Optional[Dict[str, Any]]:
        """Re-search for a candidate not in exclude_ids, respecting distance constraint.
        
        If no candidate is found within the original distance, progressively widen
        the search radius (1.5x, 2x) to ensure fallback success.
        """
        stage_type = stage.get("type")
        keywords = stage.get("keywords", "")
        base_max_distance = plan.get("max_distance_km", 8.0)
        constraints = plan.get("constraints", {})
        people = plan.get("people_count") or 2
        
        for multiplier in (1.0, 1.5, 2.0, 3.0):
            max_distance = base_max_distance * multiplier
            result = self.searcher._search_stage(
                stage_type, keywords, max_distance, constraints, people, plan
            )
            if result.get("status") != "success":
                continue
            
            items = result.get("restaurants", []) or result.get("activities", [])
            for item in items:
                if item.get("id") not in exclude_ids and item.get("distance_km", 999) <= max_distance:
                    return item
        return None

    def _attach_wait_times(self, plan: Dict[str, Any], availability: Dict[str, Any]):
        """Attach wait time info from availability check to each stage.
        
        Also searches for low-wait alternatives when wait time exceeds 30 minutes.
        """
        avail_results = availability.get("results", [])
        for i, stage in enumerate(plan.get("stages", [])):
            if i < len(avail_results) and stage.get("selected"):
                res = avail_results[i]
                if res.get("status") == "available":
                    wait = res.get("estimated_wait_min", 0)
                    stage["wait_time_min"] = wait
                    # If wait is long, find alternatives
                    if wait and wait > 30:
                        alt = self._find_low_wait_alternative(stage, plan)
                        if alt:
                            stage["wait_alternative"] = alt
                else:
                    stage["wait_time_min"] = None

    def _find_low_wait_alternative(
        self, stage: Dict[str, Any], plan: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Search for a same-type venue with shorter wait time in same mall or nearby."""
        selected = stage.get("selected")
        if not selected:
            return None
        
        stage_type = stage.get("type")
        keywords = stage.get("keywords", "")
        max_distance = plan.get("max_distance_km", 8.0)
        
        # Try to find in same mall first
        from agent.utils import extract_mall
        current_mall = extract_mall(selected)
        
        # Search for alternatives
        if stage_type == "meal":
            result = self.searcher._search_stage(
                "meal", keywords, max_distance, {}, plan.get("people_count") or 2, plan
            )
            items = result.get("restaurants", [])
        else:
            result = self.searcher._search_stage(
                "activity", keywords, max_distance, {}, plan.get("people_count") or 2, plan
            )
            items = result.get("activities", [])
        
        if not items:
            return None
        
        # Filter: exclude current, prefer same mall, wait time < 15 min
        candidates = []
        for item in items:
            if item.get("id") == selected.get("id"):
                continue
            item_wait = item.get("wait_time_min", 0) or 0
            item_mall = extract_mall(item)
            same_mall = current_mall and item_mall == current_mall
            candidates.append({
                "item": item,
                "wait": item_wait,
                "same_mall": same_mall,
                "score": item_wait - (10 if same_mall else 0),  # lower is better
            })
        
        if not candidates:
            return None
        
        # Sort by score (prefer same mall, low wait)
        candidates.sort(key=lambda x: x["score"])
        best = candidates[0]
        if best["wait"] <= 15:
            return {
                "name": best["item"]["name"],
                "location": best["item"]["location"],
                "wait_time_min": best["wait"],
                "same_mall": best["same_mall"],
            }
        return None

    def _recalculate_budget(self, plan: Dict[str, Any]):
        """Recalculate total budget including transport estimates."""
        total = 0
        stages = plan.get("stages", [])
        for i, stage in enumerate(stages):
            if stage.get("is_rest"):
                continue
            sel = stage.get("selected")
            if sel:
                people = plan.get("people_count") or 2
                total += sel.get("price_per_person", 0) * people
                # Only add transport if there's a next stage with travel
                if i < len(stages) - 1 and stage.get("travel_to_next"):
                    total += 15
        plan["budget_estimate"] = total

    def _auto_fix_feasibility(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Auto-fix feasibility issues by replacing conflicting venues with valid candidates.
        
        Checks each stage's selected venue opening_hours against planned time.
        If conflict found, tries to swap with a candidate that has compatible hours.
        If no candidate works, attempts a fresh search for a compatible venue.
        """
        stages = plan.get("stages", [])
        fixed_any = False
        
        for stage in stages:
            sel = stage.get("selected")
            if not sel:
                continue
            opening = sel.get("opening_hours", "")
            start_t = stage.get("start_time", "")
            end_t = stage.get("end_time", "")
            
            if self._has_opening_conflict(opening, start_t, end_t):
                # Try 1: swap with a compatible candidate
                candidates = stage.get("candidates", [])
                found_fix = False
                for cand in candidates:
                    if cand.get("id") == sel.get("id"):
                        continue
                    cand_opening = cand.get("opening_hours", "")
                    if not self._has_opening_conflict(cand_opening, start_t, end_t):
                        stage["selected"] = cand
                        stage["fallback_applied"] = True
                        stage["fallback_reason"] = "原 venue 营业时间冲突，已自动替换为兼容备选"
                        fixed_any = True
                        found_fix = True
                        break
                
                # Try 2: fresh search for a compatible venue
                if not found_fix:
                    fresh = self._search_fresh_candidate(stage, plan, [])
                    if fresh and not self._has_opening_conflict(fresh.get("opening_hours", ""), start_t, end_t):
                        stage["selected"] = fresh
                        stage["candidates"] = [fresh] + candidates[:4]
                        stage["fallback_applied"] = True
                        stage["fallback_reason"] = "原 venue 营业时间冲突，已重新搜索兼容备选"
                        fixed_any = True
                    else:
                        # Try 3: search with broader food keywords (stay in dining domain)
                        if stage.get("type") == "meal":
                            original_keywords = stage.get("keywords", "")
                            broader_food_keywords = ["餐厅", "中餐", "快餐", "家常菜", "面食"]
                            for bk in broader_food_keywords:
                                stage["keywords"] = bk
                                fresh2 = self._search_fresh_candidate(stage, plan, [])
                                if fresh2 and not self._has_opening_conflict(fresh2.get("opening_hours", ""), start_t, end_t):
                                    stage["selected"] = fresh2
                                    stage["candidates"] = [fresh2] + candidates[:4]
                                    stage["fallback_applied"] = True
                                    stage["fallback_reason"] = f"原 venue 营业时间冲突，已更换为{bk}类兼容备选"
                                    fixed_any = True
                                    found_fix = True
                                    break
                            stage["keywords"] = original_keywords
        
        if fixed_any:
            # Recalculate timeline after venue swaps
            plan = self.router.recalculate_timeline(plan)
            # Re-evaluate feasibility
            self.evaluator.evaluate_plan(plan)
        
        return plan
    
    @staticmethod
    def _has_opening_conflict(opening_hours: str, start_time: str, end_time: str) -> bool:
        """Check if planned time conflicts with opening hours.
        
        Supports formats: 'HH:MM-HH:MM' and 'HH:MM-HH:MM, HH:MM-HH:MM'.
        Returns False if no conflict or opening_hours is invalid/全天.
        """
        if not opening_hours or opening_hours == "全天":
            return False
        if "-" not in opening_hours:
            return False
        
        def _parse_time(t: str) -> int:
            h, m = map(int, t.split(":"))
            return h * 60 + m
        
        try:
            start_min = _parse_time(start_time)
            end_min = _parse_time(end_time)
        except Exception:
            return False
        
        # Split by comma for split hours
        segments = [s.strip() for s in opening_hours.split(",")]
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
            return False
        
        # Check if planned time falls within ANY segment
        for open_min, close_min in parsed_segments:
            if start_min >= open_min and end_min <= close_min:
                return False
        
        return True

    def _fallback_regenerate_plan(
        self,
        plan: Dict[str, Any],
        intent: Dict[str, Any],
        exclude_ids: set,
    ) -> Dict[str, Any]:
        """Last-resort fallback: regenerate the entire plan with wider search.
        
        If a plan is still infeasible after auto-fix, try to rebuild it
        with relaxed constraints and exclude already-conflicting venues.
        """
        # Mark conflicting venues as excluded
        conflicting_ids = set()
        for stage in plan.get("stages", []):
            sel = stage.get("selected")
            if sel:
                opening = sel.get("opening_hours", "")
                start_t = stage.get("start_time", "")
                end_t = stage.get("end_time", "")
                if self._has_opening_conflict(opening, start_t, end_t):
                    conflicting_ids.add(sel.get("id"))
        
        # Try to replace each conflicting stage with a broader search
        for stage in plan.get("stages", []):
            sel = stage.get("selected")
            if sel and sel.get("id") in conflicting_ids:
                fresh = self._search_fresh_candidate(stage, plan, list(exclude_ids | conflicting_ids))
                if fresh:
                    stage["selected"] = fresh
                    stage["candidates"] = [fresh] + stage.get("candidates", [])[:4]
                    stage["fallback_applied"] = True
                    stage["fallback_reason"] = "原方案存在营业时间冲突，已重新搜索备选"
        
        # Recalculate and re-evaluate
        plan = self.router.recalculate_timeline(plan)
        self.evaluator.evaluate_plan(plan)
        return plan

    def _check_addon_suggestion(self, plan: Dict[str, Any], intent: Dict[str, Any]):
        """Check if addon service is suggested for special occasions.
        
        Only trigger when user explicitly mentions special occasions.
        """
        raw_input = (intent.get("raw_input") or "").lower()
        if any(w in raw_input for w in ["生日", "纪念", "约会", "浪漫", "惊喜"]):
            plan["needs_addon_service"] = True
            plan["addon_suggestion"] = "可预订鲜花/蛋糕为今天的行程增添仪式感"
        else:
            plan["needs_addon_service"] = False
            plan["addon_suggestion"] = None

    def handle_confirmation(self, confirmed: bool, feedback: Optional[str] = None) -> Dict[str, Any]:
        """Handle user confirmation or feedback-based replanning."""
        plan = self.memory.proposed_plan
        if not plan:
            return {"stage": "error", "message": "没有待确认的提案"}

        if not confirmed:
            if feedback:
                # Extract preferences from feedback
                self.memory.add_user_message(feedback)
                fb = feedback.strip().upper()
                if fb in ("A", "B", "C"):
                    return self.select_plan(fb)
                return self._replan_with_feedback(feedback)
            self.memory.reject_plan()
            return {"stage": "rejected", "message": "方案已取消，请告诉我您的具体调整需求。"}

        self.memory.confirm_plan()
        execution_results = self.executor.execute_plan(plan)
        self.memory.executed_actions = execution_results
        failed = [r for r in execution_results if r.get("status") not in ("success",)]
        if failed:
            self.memory.confirmed = False
            messages = [r.get("message", "执行失败") for r in failed]
            return {
                "stage": "execution_failed",
                "plan": plan,
                "execution_results": execution_results,
                "message": "执行前复核发现部分项目不可预订：\n" + "\n".join(f"- {m}" for m in messages),
                "awaiting_confirmation": True,
            }
        final_message = self.executor.build_final_message(plan, execution_results)

        return {
            "stage": "executed",
            "plan": plan,
            "execution_results": execution_results,
            "final_message": final_message,
            "awaiting_confirmation": False,
        }

    def select_plan(self, label: str) -> Dict[str, Any]:
        """Select a specific plan (A/B/C) as the active plan."""
        plans = self.memory.proposed_plans or []
        if not plans:
            return {"stage": "error", "message": "没有可选择的缓存方案，请先生成方案"}
        for plan in plans:
            if plan.get("label") == label.upper():
                self.memory.set_proposed_plan(plan)
                proposal = self._format_single_proposal(plan)
                return {
                    "stage": "proposal",
                    "plan": plan,
                    "plans": [plan],
                    "proposal_text": proposal,
                    "awaiting_confirmation": True,
                }
        return {"stage": "error", "message": f"未找到方案 {label}"}

    def send_plan_to_contact(self, contact: str) -> Dict[str, Any]:
        """Send the confirmed plan to a contact."""
        if not self.memory.confirmed or not self.memory.proposed_plan:
            return {"status": "error", "message": "没有已确认的方案可发送"}

        plan = self.memory.proposed_plan
        return self.executor.send_plan_to_contact(
            plan, self.memory.executed_actions, contact
        )

    # ==================== Feedback Replanning ====================

    def _replan_with_feedback(self, feedback: str) -> Dict[str, Any]:
        """Replan based on user feedback.
        
        Distinguishes between:
        - LOCAL adjustments: "太贵了", "换一家", "去掉第三站" → modify current plan
        - NEW requests: "我要吃烧烤", "明天去", "和朋友去" → full replan with fresh intent
        """
        import re
        CN_NUM = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '1': 1, '2': 2, '3': 3, '4': 4, '5': 5}

        def parse_stage_num(s: str) -> int:
            m = re.search(r'第?\s*([一二三四五12345])\s*站', s)
            if m:
                return CN_NUM.get(m.group(1), 0)
            m2 = re.search(r'第?\s*(\d+)\s*站', s)
            if m2:
                return int(m2.group(1))
            return 0

        # === Early detection: is feedback a NEW REQUEST or LOCAL adjustment? ===
        fb_intent = self.planner.parse_intent(feedback)
        fb_signals = fb_intent.get("signals", {})
        
        # Strong new-request signals: scene, cuisine, time, date, people, distance, budget, energy
        strong_signals = [
            fb_signals.get("scene"),
            fb_signals.get("cuisine"),
            fb_signals.get("start_time"),
            fb_signals.get("target_date"),
            fb_signals.get("people_count"),
            fb_signals.get("distance"),
            fb_signals.get("budget"),
            fb_signals.get("energy"),
            fb_signals.get("dining_focus"),
        ]
        
        # Adjustment keywords: if present, treat as local adjustment even with strong signals
        adjustment_keywords = ["换成", "换", "改成", "改为", "去掉", "不要", "删除", "取消", "第", "站", "太贵", "便宜", "省钱", "近", "远", "累", "轻松", "休息", "太", "辣", "清淡", "咸", "下一", "上一个", "下一个"]
        is_adjustment = any(kw in feedback for kw in adjustment_keywords)
        
        # If strong new-request signals present AND not a local adjustment → full replan
        if any(strong_signals) and not is_adjustment:
            return self._process_single(feedback)

        intent = self.memory.user_intent or {}
        plan = self.memory.proposed_plan
        modified = False
        reply_hint = ""

        # Stage-specific operations
        stage_idx = parse_stage_num(feedback) - 1
        deletion_kws = ["不要", "去掉", "删除", "取消", "减掉", "不想", "算了"]
        if stage_idx >= 0:
            stages = plan.get("stages", []) if plan else []
            if 0 <= stage_idx < len(stages):
                if any(kw in feedback for kw in deletion_kws) or re.search(r'算了.*第\s*[一二三四五12345]\s*站', feedback):
                    stages.pop(stage_idx)
                    modified = True
                    reply_hint = f"已去掉第{stage_idx + 1}站，重新生成方案。"
                elif "累" in feedback or "轻松" in feedback or "休息" in feedback or "改" in feedback:
                    stage = stages[stage_idx]
                    candidates = stage.get("candidates", [])
                    current = stage.get("selected")
                    for cand in candidates:
                        if current and cand.get("id") != current.get("id"):
                            if cand.get("price_per_person", 999) <= current.get("price_per_person", 999):
                                stage["selected"] = cand
                                stage["fallback_applied"] = True
                                stage["fallback_reason"] = "根据反馈调整为更轻松的选项"
                                modified = True
                                reply_hint = f"第{stage_idx + 1}站已调整为：{cand.get('name')}"
                                break
                    if not modified and stage["type"] == "extra":
                        stages.pop(stage_idx)
                        modified = True
                        reply_hint = f"已去掉第{stage_idx + 1}站（附加活动），让行程更轻松。"

        # Colloquial deletion without explicit stage number (e.g. "不想唱歌了")
        if not modified and plan and ("不想" in feedback or "算了" in feedback):
            colloq_match = re.search(r'不想(\S+?)了', feedback)
            if not colloq_match:
                colloq_match = re.search(r'算了.*?(\S+?)吧', feedback)
            if colloq_match:
                kw = colloq_match.group(1)
                stages = plan.get("stages", [])
                for i, stage in enumerate(stages):
                    sel = stage.get("selected")
                    if sel and (kw in sel.get("name", "") or kw in sel.get("type", "") or any(kw in t for t in sel.get("tags", []))):
                        stages.pop(i)
                        modified = True
                        reply_hint = f"已去掉包含 '{kw}' 的第{i + 1}站，重新生成方案。"
                        break

        # Distance constraint
        if not modified and ("远" in feedback or "近" in feedback):
            intent["max_distance_km"] = 3.0 if "近" in feedback else 15.0
            modified = True
            reply_hint = "已调整距离范围，重新搜索。"

        # Budget constraint
        if not modified and ("贵" in feedback or "便宜" in feedback):
            intent["budget_sensitive"] = True
            if plan:
                cheapest_changed = False
                for stage in plan.get("stages", []):
                    candidates = stage.get("candidates", [])
                    current = stage.get("selected")
                    for cand in candidates:
                        if current and cand.get("id") != current.get("id"):
                            if cand.get("price_per_person", 999) < current.get("price_per_person", 999):
                                stage["selected"] = cand
                                stage["fallback_applied"] = True
                                stage["fallback_reason"] = "根据反馈更换为更便宜的选项"
                                cheapest_changed = True
                                break
                if cheapest_changed:
                    modified = True
                    reply_hint = "已尝试更换为更便宜的选项。"
                else:
                    reply_hint = "当前方案已经是备选中最便宜的了。"
                    self.memory.set_user_intent(intent)
                    return self._build_feedback_response(plan, reply_hint)

        # Food preference
        if not modified and ("辣" in feedback or "清淡" in feedback or "咸" in feedback):
            intent["constraints"] = intent.get("constraints", {})
            intent["constraints"]["diet_preference"] = "healthy" if "清淡" in feedback else "spicy"
            modified = True
            reply_hint = "已调整饮食偏好，重新搜索。"

        # Restaurant switch
        if not modified and ("换一家" in feedback or "换一个" in feedback) and "换成" not in feedback:
            if plan:
                for stage in plan.get("stages", []):
                    if stage["type"] == "meal":
                        candidates = stage.get("candidates", [])
                        current = stage.get("selected")
                        for cand in candidates:
                            if current and cand.get("id") != current.get("id"):
                                stage["selected"] = cand
                                stage["fallback_applied"] = True
                                stage["fallback_reason"] = "根据用户反馈更换"
                                modified = True
                                reply_hint = f"餐厅已更换为：{cand.get('name')}"
                                break
                        if not modified:
                            reply_hint = "暂无更多备选餐厅，建议调整其他条件。"
                            return self._build_feedback_response(plan, reply_hint)
                        break

        # Exclude type
        exclude_match = re.search(r'(?:不要|不想)\s*(\S+)', feedback)
        if not modified and exclude_match:
            exclude_kw = exclude_match.group(1)
            intent["exclude_keywords"] = exclude_kw
            modified = True
            reply_hint = f"已排除 '{exclude_kw}' 相关内容，重新搜索。"

        intent = self.memory.apply_profile_to_intent(intent)
        self.memory.set_user_intent(intent)

        if modified and plan:
            self.router.recalculate_timeline(plan)
            self._recalculate_budget(plan)
            from agent.utils import refresh_stage_titles
            refresh_stage_titles(plan["stages"])
            return self._build_feedback_response(plan, reply_hint)

        # Explicit cuisine request (e.g. "我要吃烧烤", "吃日料", "火锅")
        cuisine_keywords = ["烧烤", "火锅", "日料", "西餐", "川菜", "粤菜", "湘菜", "海鲜", "烤肉", "面食", "粥", "轻食", "沙拉", "素食", "汉堡", "披萨", "寿司", "饺子", "串串", "奶茶"]
        if not modified:
            for kw in cuisine_keywords:
                if kw in feedback:
                    # Update intent: user explicitly wants this cuisine
                    intent["constraints"] = intent.get("constraints", {})
                    # 用户明确指定了新菜系 → 重置与新需求冲突的旧约束
                    # 保留场景和人数等基础信息，但移除 kid_friendly 对饮食的强制
                    if not any(w in feedback for w in ["孩子", "娃", "亲子", "儿童", "小孩", "宝宝", "儿子", "女儿"]):
                        intent["constraints"]["kid_friendly"] = False
                    # 在 intent 中记录 cuisine 偏好，供后续轮次继承
                    intent["constraints"]["cuisine"] = kw
                    # 在 user_profile 中记录新的 cuisine 偏好
                    if kw not in self.memory.user_profile["cuisine_preferences"]:
                        self.memory.user_profile["cuisine_preferences"].append(kw)
                    
                    for stage in plan.get("stages", []) if plan else []:
                        if stage["type"] == "meal":
                            result = self.searcher._search_stage("meal", kw, plan.get("max_distance_km", 8.0), {}, 2, plan)
                            if result.get("status") == "success":
                                items = result.get("restaurants", [])
                                if items:
                                    strategy = plan.get("strategy", "classic")
                                    selected = self.planner.select_by_strategy(items, strategy, "meal")
                                    stage["selected"] = selected
                                    stage["candidates"] = items[:3]
                                    stage["keywords"] = kw
                                    stage["fallback_applied"] = True
                                    stage["fallback_reason"] = f"已根据您的需求更换为{kw}"
                                    modified = True
                                    reply_hint = f"已为您更换为{kw}餐厅"
                                    break
                    if modified:
                        break

        # Persist any intent mutations (cuisine, constraints, etc.) before returning
        self.memory.set_user_intent(intent)

        if modified and plan:
            self.router.recalculate_timeline(plan)
            self._recalculate_budget(plan)
            from agent.utils import refresh_stage_titles
            refresh_stage_titles(plan["stages"])
            return self._build_feedback_response(plan, reply_hint)

        # Type-switch request
        if not modified:
            switch_result = self._try_switch_type(plan, feedback)
            if switch_result:
                self.router.recalculate_timeline(switch_result)
                self._recalculate_budget(switch_result)
                return self._build_feedback_response(switch_result, "")

        # Ultimate fallback: full replan using feedback as new input
        # Use feedback as the new raw_input, not the old intent's raw_input
        return self._process_single(feedback if feedback else intent.get("raw_input", "重新规划"))

    def _process_single(self, user_input: str) -> Dict[str, Any]:
        """Generate a single plan for fallback replanning."""
        self.memory.add_user_message(user_input)
        intent = self.planner.parse_intent(user_input)
        intent = self.memory.merge_historical_intent(intent)
        intent = self.memory.apply_profile_to_intent(intent)
        self.memory.set_user_intent(intent)

        plan = self.planner.generate_plan_template(intent, strategy=intent.get("preferred_strategy", "classic"))
        plan["label"] = "A"

        tool_results = self.searcher.search_candidates(plan, intent)
        plan = self.searcher.fill_plan_with_candidates(
            plan, tool_results, self.planner,
            user_profile=self.memory.user_profile,
        )
        plan = self.router.optimize_route(plan)
        if not plan.get("route_optimized"):
            plan = self.router.recalculate_timeline(plan)

        availability = self.searcher.check_availability_chain(plan)
        plan["availability_check"] = availability
        self._attach_wait_times(plan, availability)
        if availability.get("status") == "partial_unavailable":
            plan = self.evaluator.handle_unavailability(plan, availability)
            plan = self.router.recalculate_timeline(plan)
            availability = self.searcher.check_availability_chain(plan)
            plan["availability_check"] = availability
            self._attach_wait_times(plan, availability)

        self.evaluator.evaluate_plan(plan)
        self._recalculate_budget(plan)
        self._check_addon_suggestion(plan, intent)

        from agent.utils import refresh_stage_titles
        refresh_stage_titles(plan["stages"])

        self.memory.set_proposed_plan(plan)
        self.memory.set_proposed_plans([plan])
        proposal = self._format_single_proposal(plan)
        return {
            "stage": "proposal",
            "intent": intent,
            "plans": [plan],
            "plan": plan,
            "proposal_text": proposal,
            "awaiting_confirmation": True,
        }

    def _try_switch_type(self, plan: Dict[str, Any], feedback: str) -> Any:
        """Handle feedback like '换成轻食', '换成火锅', '我要吃烧烤'."""
        import re
        # 增强正则：支持更多表达（要吃/吃/想吃/要/去等）
        m = re.search(r'(?:换成|换|改成|改为|想吃|要吃|吃|想看|想玩|要去|去|要)\s*([\u4e00-\u9fa5]+)', feedback)
        if not m:
            return None
        target_kw = m.group(1)

        # 清洗前缀词（如"吃烧烤"→"烧烤"，"吃火锅"→"火锅"）
        prefixes_to_remove = ["吃", "去", "玩", "看", "喝", "逛"]
        for prefix in prefixes_to_remove:
            if target_kw.startswith(prefix) and len(target_kw) > len(prefix):
                target_kw = target_kw[len(prefix):]
                break

        food_kw = ["轻食", "火锅", "川菜", "西餐", "烧烤", "日料", "烤肉", "海鲜", "面食", "粥", "沙拉", "素食", "汉堡", "披萨", "寿司", "饺子", "烤肉", "奶茶", "串串", "湘菜", "粤菜"]
        activity_kw = ["公园", "展览", "电影", "KTV", "酒吧", "咖啡", "书店", "博物馆", "游乐场", "乐园", "逛街", "购物", "剧本杀", "密室", "滑冰", "射箭", "猫咖", "Citywalk"]

        is_food = any(kw in target_kw for kw in food_kw)
        is_activity = any(kw in target_kw for kw in activity_kw)

        if not is_food and not is_activity:
            if "吃" in feedback or "餐厅" in feedback or "饭" in feedback:
                is_food = True
            elif "玩" in feedback or "去" in feedback or "逛" in feedback:
                is_activity = True
            else:
                return None

        import copy
        new_plan = copy.deepcopy(plan)
        target_type = "meal" if is_food else "activity"

        for stage in new_plan.get("stages", []):
            if stage["type"] == target_type:
                if target_type == "meal":
                    result = self.searcher._search_stage("meal", target_kw, new_plan.get("max_distance_km", 8.0), {}, 2, new_plan)
                else:
                    result = self.searcher._search_stage("activity", target_kw, new_plan.get("max_distance_km", 8.0), {}, 2, new_plan)

                if result.get("status") == "success":
                    items = result.get("restaurants", []) or result.get("activities", [])
                    if items:
                        strategy = new_plan.get("strategy", "classic")
                        selected = self.planner.select_by_strategy(items, strategy, target_type)
                        stage["selected"] = selected
                        stage["candidates"] = items[:3]
                        stage["keywords"] = target_kw
                        stage["fallback_applied"] = True
                        stage["fallback_reason"] = f"根据反馈更换为{target_kw}"
                        # Refresh review
                        review_tool = self.tools.get("review")
                        if review_tool and selected:
                            rev = review_tool.run({
                                "venue_id": selected.get("id", ""),
                                "venue_type": selected.get("type", ""),
                                "tags": selected.get("tags", []),
                            })
                            if rev.get("status") == "success":
                                stage["review_summary"] = rev.get("summary", "")
                                stage["recommendation_rate"] = rev.get("recommendation_rate", 0)
                        return new_plan
                return None
        return None

    def _build_feedback_response(self, plan: Dict[str, Any], reply_hint: str) -> Dict[str, Any]:
        """Build a proposal response after feedback modification."""
        self.memory.set_proposed_plan(plan)
        self.memory.set_proposed_plans([plan])
        proposal = self._format_single_proposal(plan)
        if reply_hint:
            proposal = f"[Agent] {reply_hint}\n\n" + proposal
        return {
            "stage": "proposal",
            "intent": self.memory.user_intent,
            "plan": plan,
            "plans": [plan],
            "proposal_text": proposal,
            "awaiting_confirmation": True,
        }

    # ==================== Formatting ====================

    def _format_single_proposal(self, plan: Dict[str, Any]) -> str:
        """Format a single plan into human-readable proposal text."""
        lines = []
        lines.append("=" * 50)
        date_display = plan.get("date_display", "")
        date_prefix = f"{date_display} " if date_display else ""
        lines.append(f"【方案】 {date_prefix}{plan.get('title', '出游方案')}")
        lines.append("=" * 50)
        lines.append(f"👥 人数：{plan.get('people_count', '?')} 人")
        lines.append(f"🕐 时间：{date_prefix}{plan.get('start_time', '?')} 出发 → {plan.get('estimated_end_time', '?')} 结束")
        if not plan.get("time_specified", True):
            lines.append("💡 您未指定出发时间，默认从下午2点开始，可随时告诉我调整")
        lines.append(f"💰 预估总花费：约 {plan.get('budget_estimate', 0)} 元")
        lines.append("")

        for i, stage in enumerate(plan.get("stages", [])):
            sel = stage.get("selected")
            lines.append(f"📍 {stage['title']}")
            if sel:
                arrival = stage.get('arrival_time', stage['start_time'])
                end = stage['end_time']
                wait_disp = stage.get("wait_display")
                if wait_disp:
                    lines.append(f"   🕐 {arrival} 到达 → 等位后体验至 {end}")
                    lines.append(f"   ⏳ {wait_disp}")
                else:
                    lines.append(f"   🕐 {arrival} 到达 → 体验至 {end}")
                fav = " ❤️收藏" if sel.get("is_favorited") else ""
                lines.append(f"   🏠 {sel.get('name', '?')}{fav}")
                lines.append(f"   📌 {sel.get('location', '?')} | 距您约 {sel.get('distance_km', '?')} km")
                lines.append(f"   ⭐ 评分：{sel.get('rating', '?')} | 💵 人均：{sel.get('price_per_person', '?')} 元")
                fit_tags = []
                if sel.get("kid_friendly"):
                    fit_tags.append("儿童友好")
                if sel.get("group_suitable"):
                    fit_tags.append("适合聚餐")
                tags = sel.get("tags", [])
                if any(t in tags for t in ["减脂", "低卡", "健康", "轻食"]):
                    fit_tags.append("健康轻食")
                if fit_tags:
                    lines.append(f"   🏷️ {' / '.join(fit_tags)}")
                if stage.get("fallback_applied"):
                    lines.append(f"   ⚠️ {stage.get('fallback_reason', '原选择不可用，已自动替换为备选')}")
                travel = stage.get("travel_to_next")
                if travel:
                    lines.append(f"   🚗 前往下一站：约 {travel['distance_km']} 公里，{travel['duration_min']} 分钟")
            else:
                lines.append("   ❌ 未找到合适选项")
            lines.append("")

        availability = plan.get("availability_check", {})
        if availability.get("status") == "partial_unavailable":
            lines.append("⚠️ 注意：部分时段可能需要等位，已自动调整至备选方案。")
            lines.append("")

        conflicts = plan.get("conflicts", [])
        for c in conflicts:
            lines.append(f"⚠️ {c.get('message', '')}")
        if conflicts:
            lines.append("")

        feasibility = plan.get("feasibility", {})
        if feasibility.get("warnings"):
            for w in feasibility["warnings"]:
                lines.append(f"💡 {w}")
            lines.append("")

        if plan.get("needs_addon_service"):
            lines.append(f"🎁 附加服务：{plan.get('addon_suggestion', '')}")
            lines.append("")

        lines.append("-" * 50)
        lines.append('请输入：【确认】执行预订，或告诉我调整需求（如"换一家餐厅"、"太远"等）')
        lines.append("-" * 50)
        return "\n".join(lines)

    def _format_multi_proposal(self, plans: List[Dict[str, Any]]) -> str:
        """Format multiple plans (A/B/C) into a single proposal text."""
        lines = []
        lines.append("=" * 60)
        lines.append("[Agent] 为您生成以下多套方案，请输入 A / B / C 选择，或提出调整意见")
        lines.append("=" * 60)
        lines.append("")

        for plan in plans:
            label = plan.get("label", "?")
            strategy = plan.get("strategy", "classic")
            strategy_desc = {
                "classic": "经典平衡",
                "economic": "高性价比",
                "premium": "品质优选",
            }.get(strategy, strategy)

            date_display = plan.get("date_display", "")
            date_prefix = f"{date_display} " if date_display else ""
            lines.append(f"--- 方案 {label}（{strategy_desc}）---")
            lines.append(f"💰 预估总花费：约 {plan.get('budget_estimate', 0)} 元 | 🕐 {date_prefix}{plan.get('start_time', '?')} 出发 → {plan.get('estimated_end_time', '?')} 结束")
            if not plan.get("time_specified", True):
                lines.append("💡 您未指定出发时间，默认从下午2点开始，可随时告诉我调整")

            if plan.get("route_optimized"):
                lines.append(f"[路线优化] {plan.get('route_hint', '')}")

            feasibility = plan.get("feasibility", {})
            if not feasibility.get("feasible", True):
                lines.append("⚠️ 该方案存在可行性问题，建议调整")
            elif feasibility.get("warnings"):
                lines.append(f"💡 {len(feasibility['warnings'])} 项提醒")

            for stage in plan.get("stages", []):
                if stage.get("is_rest"):
                    lines.append(f"  {stage['title']}: {stage['start_time']}-{stage['end_time']}（休息缓冲）")
                    continue
                sel = stage.get("selected")
                if sel:
                    rev = stage.get("review_summary", "")
                    rec_rate = stage.get("recommendation_rate", 0)
                    rec_text = f"  推荐率{rec_rate}%" if rec_rate else ""
                    wait_text = ""
                    wait = stage.get("wait_time_min")
                    if wait is not None and wait > 0:
                        wait_text = f"  等位{wait}分钟"
                    alt_text = ""
                    alt = stage.get("wait_alternative")
                    if alt:
                        alt_text = f" [备选:{alt['name']}等位{alt['wait_time_min']}分钟]"
                    fav_text = " ❤️" if sel.get("is_favorited") else ""
                    arrival = stage.get('arrival_time', stage['start_time'])
                    lines.append(f"  {stage['title']}: {sel.get('name', '?')}{fav_text}（{arrival}-{stage['end_time']} | 人均{sel.get('price_per_person', '?')}元{rec_text}{wait_text}{alt_text}）")
                    if rev:
                        lines.append(f"     -> {rev}")
                    if stage.get("fallback_applied"):
                        lines.append(f"     -> ⚠️ {stage.get('fallback_reason', '原选择不可用，已自动替换为备选')}")
                    travel = stage.get("travel_to_next")
                    if travel:
                        lines.append(f"     -> 🚗 下一站约 {travel['distance_km']}km，{travel['duration_min']}分钟")
                else:
                    lines.append(f"  {stage['title']}: [无合适选项]")
            lines.append("")

        lines.append("=" * 60)
        lines.append('输入 A / B / C 选择方案，或直接输入调整意见（如"B方案太贵"、"去掉第三站"）')
        lines.append("=" * 60)
        return "\n".join(lines)
