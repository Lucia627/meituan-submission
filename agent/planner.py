"""Planner: parses natural language intent and generates structured plans."""
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import random
import re


class Planner:
    """Planner: parses natural language intent and generates structured plans."""

    SCENE_FAMILY = [
        "老婆", "孩子", "娃", "儿子", "女儿", "小孩", "亲子", "家庭", "一家人",
        "父母", "爸妈", "双方父母", "岳父", "岳母", "公公", "婆婆",
        "带孩子", "带宝宝", "一家老小", "全家", "儿女",
    ]
    SCENE_FRIENDS = [
        "朋友", "兄弟", "姐妹", "闺蜜", "同学", "同事", "约", "聚",
        "男生", "女生", "男", "女", "大伙儿", "大伙", "哥们", "姐们",
    ]
    SCENE_COUPLE = [
        "约会", "浪漫", "二人世界", "情侣", "谈恋爱", "对象", "男/女朋友", "女朋友",
    ]
    SCENE_ELDERLY = [
        "爸妈", "父母", "老人", "慢节奏", "养生", "散步", "长辈", "爷爷", "奶奶",
        "不要太累", "轻松点", "悠闲", "慢点",
    ]
    SCENE_BUSINESS = [
        "客户", "谈事", "商务", "领导", "应酬", "招待", "合作", "签约",
        "公司", "单位", "团建", "部门", "团队", "宴请", "接待",
    ]

    TIME_PATTERN = re.compile(
        r"(下午|晚上|傍晚|早上|上午)?\s*(\d{1,2}|[一二两三四五六七八九十十一十二])\s*[点:：]\s*(\d{0,2})?\s*(出发|开始|到|左右|出门|回家)?"
    )
    DURATION_PATTERN = re.compile(r"(\d+|[一二两三四五六七八九十]+)\s*个?\s*(小时|钟头|h)")
    CHINESE_NUMBERS = {
        "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
        "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
        "十一": 11, "十二": 12,
    }

    def __init__(self):
        pass

    # ------------------------------------------------------------------
    # parse_intent
    # ------------------------------------------------------------------
    def parse_intent(self, user_input: str) -> Dict[str, Any]:
        text = user_input
        intent: Dict[str, Any] = {
            "raw_input": user_input,
            "scene": "unknown",
            "people_count": None,
            "constraints": {},
            "preferred_start_time": None,
            "preferred_end_time": None,
            "preferred_duration_hours": None,
            "target_date": None,
            "max_distance_km": 8.0,
            "signals": {},
            "recognition_score": 0,
            "dining_focus": False,
        }

        if not text or not text.strip():
            return intent

        text_lower = text.lower()

        # Scene
        scene = self._detect_scene(text)
        intent["scene"] = scene
        if scene != "unknown":
            intent["signals"]["scene"] = True
            intent["recognition_score"] += 1

        # People count
        people_count = self._detect_people_count(text)
        if people_count is not None:
            intent["people_count"] = people_count
            intent["signals"]["people_count"] = True
            intent["recognition_score"] += 1

        # Constraints
        constraints = self._detect_constraints(text)
        intent["constraints"] = constraints
        if constraints:
            intent["recognition_score"] += 1
        if constraints.get("preferred_venue_name"):
            intent["signals"]["preferred_venue"] = True

        # Distance preference
        max_dist = self._detect_distance_preference(text)
        if max_dist is not None:
            intent["max_distance_km"] = max_dist
            intent["signals"]["distance"] = True
            intent["recognition_score"] += 1

        # Time & duration
        start_time = self._detect_start_time(text)
        if start_time:
            intent["preferred_start_time"] = start_time
            intent["signals"]["start_time"] = True
            intent["recognition_score"] += 1

        end_time = self._detect_end_time(text)
        if end_time:
            intent["preferred_end_time"] = end_time
            intent["signals"]["end_time"] = True
            intent["recognition_score"] += 1

        duration = self._detect_duration(text)
        if duration is not None:
            intent["preferred_duration_hours"] = duration
            intent["signals"]["duration"] = True
            intent["recognition_score"] += 1
        elif start_time and end_time:
            # Infer duration from start/end time difference
            try:
                from datetime import datetime
                st = datetime.strptime(start_time, "%H:%M")
                et = datetime.strptime(end_time, "%H:%M")
                # Smart fix: if end_time is earlier than start_time and looks like AM,
                # it might actually be PM (e.g. 15:00 -> 18:00, not 06:00 next day)
                if et < st and et.hour <= 12:
                    et = et.replace(hour=et.hour + 12)
                if et < st:
                    et = et.replace(day=et.day + 1)
                diff_hours = (et - st).total_seconds() / 3600
                if diff_hours > 0:
                    intent["preferred_duration_hours"] = round(diff_hours, 1)
                    intent["signals"]["duration"] = True
            except Exception:
                pass

        target_date = self._detect_target_date(text)
        if target_date:
            intent["target_date"] = target_date
            intent["signals"]["target_date"] = True
            intent["recognition_score"] += 1

        # Activity / dining signals
        has_activity = self._has_activity_signal(text)
        has_dining = any(kw in text_lower for kw in ["吃", "饭", "餐厅", "聚餐", "吃饭", "美食", "菜", "火锅", "烧烤", "日料", "西餐"])
        # Refine: if dining-focused and no explicit non-dining activity keywords, treat as dining-only
        if has_dining and has_activity:
            core_activity_signals = ["玩", "出去", "逛", "游玩", "出游", "聚会", "约会", "活动", "散步", "游", "走走", "转转", "看看", "聚聚"]
            if not any(s in text_lower for s in core_activity_signals):
                has_activity = False
        intent["signals"]["has_activity"] = has_activity
        intent["signals"]["dining_focus"] = has_dining
        intent["dining_focus"] = has_dining
        if has_activity:
            intent["recognition_score"] += 1
        if has_dining:
            intent["recognition_score"] += 1

        # Scene post-processing defaults
        if scene == "family":
            intent["constraints"]["kid_friendly"] = True
            if intent["people_count"] is None:
                intent["people_count"] = 3
        elif scene == "friends":
            intent["constraints"]["group_suitable"] = True
        elif scene == "couple":
            intent["preferred_strategy"] = "premium"
            if intent["people_count"] is None:
                intent["people_count"] = 2
        elif scene == "elderly":
            intent["constraints"]["kid_friendly"] = False
            if intent.get("max_distance_km", 8.0) >= 8.0:
                intent["max_distance_km"] = 5.0
            if not intent.get("preferred_strategy"):
                intent["preferred_strategy"] = "classic"
        elif scene == "business":
            intent["constraints"]["group_suitable"] = True
            intent["preferred_strategy"] = "premium"

        # Dining focus default people
        if intent.get("dining_focus") and intent["people_count"] is None:
            intent["people_count"] = 2

        return intent

    # ------------------------------------------------------------------
    # _detect_scene
    # ------------------------------------------------------------------
    def _detect_scene(self, text: str) -> str:
        text_lower = text.lower()
        family_score = sum(1 for w in self.SCENE_FAMILY if w in text)
        friend_score = sum(1 for w in self.SCENE_FRIENDS if w in text)
        couple_score = sum(2 for w in self.SCENE_COUPLE if w in text)
        elderly_score = sum(1 for w in self.SCENE_ELDERLY if w in text)
        business_score = sum(1 for w in self.SCENE_BUSINESS if w in text)

        couple_bonus_signals = ["纪念日", "惊喜", "浪漫", "约会", "二人世界", "烛光"]
        if any(s in text_lower for s in couple_bonus_signals):
            couple_score += 3

        elderly_bonus_signals = ["慢节奏", "养生", "悠闲", "不要太累"]
        if any(s in text_lower for s in elderly_bonus_signals):
            elderly_score += 3

        if re.search(r"\d+\s*(?:个)?\s*[男女](?:生)?", text_lower):
            friend_score += 2

        if re.search(r"总共\s*\d+\s*个人", text_lower) and family_score == 0:
            friend_score += 1

        if business_score > 0:
            if "聚餐" in text_lower or "吃饭" in text_lower or "聚" in text_lower:
                business_score += 2

        scores = {
            "family": family_score,
            "friends": friend_score,
            "couple": couple_score,
            "elderly": elderly_score,
            "business": business_score,
        }
        best = max(scores, key=scores.get)
        if scores[best] > 0:
            # Tie-breaking: elderly wins over family when elderly bonus signals present
            if best == "family" and elderly_score == family_score and any(s in text_lower for s in elderly_bonus_signals):
                return "elderly"
            return best
        return "unknown"

    # ------------------------------------------------------------------
    # _detect_people_count
    # ------------------------------------------------------------------
    def _detect_people_count(self, text: str) -> Optional[int]:
        text_lower = text.lower()
        text_normalized = text_lower.replace("俺", "我").replace("咱", "我们")

        has_me = "我" in text_lower or "俺" in text_lower

        if not has_me:
            compact = re.sub(r"\s+", "", text_normalized)
            if compact in ("爷爷和奶奶", "奶奶和爷爷", "爷爷奶奶"):
                return 2
            if compact in ("陪父母", "陪爸妈", "陪爸爸妈妈"):
                return 2
            if compact in ("带孩子", "陪老婆", "跟老公"):
                return None

        explicit_patterns = [
            r"(?:总共|一共|有|是|约|合计)\s*(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?人",
            r"(?:我们|咱们|大家|所有人)\s*(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?人",
            r"(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?人\s*(?:左右|大概|差不多|总共|一起|一块|一块儿)",
        ]
        for pat in explicit_patterns:
            m = re.search(pat, text_normalized)
            if m:
                num = self._parse_chinese_number(m.group(1))
                if num is not None:
                    return num

        if "双方父母" in text_normalized and "一家" in text_normalized:
            base_count = 4
            m = re.search(r"一家\s*(\d+|[一二两三四五六七八九十]+)\s*口", text_normalized)
            if m:
                family_size = self._parse_chinese_number(m.group(1))
                if family_size:
                    return base_count + family_size
            if "三口" in text_normalized or "3口" in text_normalized:
                return 7

        m = re.search(r"一家\s*(\d+|[一二两三四五六七八九十]+)\s*口", text_normalized)
        if m:
            num = self._parse_chinese_number(m.group(1))
            if num is not None:
                return num

        me_plus_number_patterns = [
            r"我\s*[和跟与、的]\s*(?:的\s*)?(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?(?:朋友|同事|同学|伙伴|人)",
            r"我\s*(?:带|约|叫|喊|拉|喊上|叫上|带上|找|请|约着|叫着)\s*(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?(?:朋友|同事|同学|伙伴|人)",
            r"(?:带|约|叫|喊)\s*(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?(?:朋友|同事|同学|伙伴|人)\s*[和跟与、]?\s*我",
            r"(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?(?:朋友|同事|同学|伙伴|人)?\s*(?:加|加上)\s*我",
            r"(?:加|加上)\s*我\s*(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?(?:朋友|同事|同学|伙伴|人)?",
        ]
        for pat in me_plus_number_patterns:
            m = re.search(pat, text_normalized)
            if m:
                num = self._parse_chinese_number(m.group(1))
                if num is not None:
                    return num + 1

        if any(kw in text_normalized for kw in ("两口子", "小两口", "夫妻俩", "夫妻两个", "夫妻")):
            return 2

        has_carry_verb = any(v in text_lower for v in ("带", "陪", "约", "叫", "喊", "找", "请", "拉着", "领着"))
        if has_carry_verb and not has_me:
            carry_family_count = self._count_family_after_carry(text_lower)
            if carry_family_count > 0:
                return carry_family_count + 1

        base_count = 0
        has_both_parents = False

        if "双方父母" in text_normalized:
            base_count += 4
            has_both_parents = True
        elif any(kw in text_normalized for kw in ("父母", "爸妈", "父亲母亲", "爸爸和妈妈", "老爸老妈")):
            base_count += 2
        elif any(kw in text_normalized for kw in ("父亲", "爸爸", "老爸")):
            base_count += 1
        elif any(kw in text_normalized for kw in ("母亲", "妈妈", "老妈")):
            base_count += 1

        if any(kw in text_normalized for kw in ("爷爷奶奶", "祖父祖母", "外公外婆", "姥姥姥爷")):
            base_count += 2
        elif any(kw in text_normalized for kw in ("爷爷", "祖父", "外公", "姥爷")):
            base_count += 1
        elif any(kw in text_normalized for kw in ("奶奶", "祖母", "外婆", "姥姥")):
            base_count += 1

        if "岳父岳母" in text_normalized or "公公婆婆" in text_normalized:
            base_count += 2
        elif any(kw in text_normalized for kw in ("岳父", "岳母", "公公", "婆婆")):
            base_count += 2

        if "兄弟姐妹" in text_normalized:
            base_count += 2
        else:
            for kw in ("哥哥", "弟弟", "姐姐", "妹妹"):
                if kw in text_normalized:
                    base_count += 1

        if base_count > 0:
            explicit_total = None
            for pat in explicit_patterns:
                m = re.search(pat, text_normalized)
                if m:
                    explicit_total = self._parse_chinese_number(m.group(1))
                    break
            if explicit_total is not None and explicit_total > base_count:
                return explicit_total

            m = re.search(r"(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?[人位口]", text_normalized)
            if m:
                explicit_total = self._parse_chinese_number(m.group(1))
                if explicit_total is not None and explicit_total >= base_count:
                    return explicit_total

            if has_me:
                base_count += 1
            else:
                going_out_signals = ["去", "玩", "逛", "吃", "出游", "走走", "出门", "出去", "出发", "来"]
                has_going_out = any(s in text_lower for s in going_out_signals)
                if has_going_out or has_carry_verb:
                    base_count += 1

            has_spouse_kw = any(kw in text_normalized for kw in ("老婆", "妻子", "媳妇", "老公", "丈夫", "爱人", "男朋友", "女朋友", "对象"))
            if has_spouse_kw:
                base_count += 1

            has_child_kw = any(kw in text_normalized for kw in ("孩子", "儿子", "女儿", "宝宝", "娃", "小孩", "小朋友", "宝贝"))
            if has_child_kw:
                base_count += 1

            if has_both_parents and has_me and not has_spouse_kw:
                base_count += 1
            if has_both_parents and not has_me:
                base_count += 2

            has_grandparent_kw = any(kw in text_normalized for kw in ("爷爷奶奶", "祖父祖母", "外公外婆", "姥姥姥爷", "爷爷", "奶奶", "外公", "外婆", "姥姥", "姥爷"))
            if has_grandparent_kw and not has_me:
                if has_going_out or has_carry_verb:
                    base_count += 1

            return base_count

        if has_me:
            enum_count = self._count_enumerated_family(text_normalized)
            if enum_count > 0:
                return enum_count

        group_patterns = [r"(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?(?:朋友|同事|同学|伙伴)"]
        for pat in group_patterns:
            m = re.search(pat, text_normalized)
            if m:
                num = self._parse_chinese_number(m.group(1))
                if num is not None:
                    invitation_verbs = ["约", "叫", "带", "喊", "找", "请", "拉着", "喊上", "叫着", "约着", "拉着"]
                    if any(v in text_normalized for v in invitation_verbs):
                        return num + 1
                    return num

        if "全家" in text_normalized or "一家老小" in text_normalized:
            m = re.search(r"(\d+|[一二两三四五六七八九十]+)\s*(?:个\s*)?[人位口]", text_normalized)
            if m:
                num = self._parse_chinese_number(m.group(1))
                if num is not None and num > 4:
                    return num
            return 4

        if any(kw in text_normalized for kw in ("一个人", "单独", "独自", "自己一个人", "只身", "就我一个", "只有我一个", "仅我一个", "我自己", "就我自己")):
            return 1

        if has_me:
            m = re.search(r"我\s*[和跟与、]\s*(?:我的\s*)?(?:朋友|同事|同学|伙伴|人|大家)", text_normalized)
            if m:
                return 2

        if text_lower.strip() in ("我", "俺"):
            return 1

        simple_patterns = [
            r"(\d+)\s*(?:个\s*)?人",
            r"([一二两三四五六七八九十]+)\s*(?:个\s*)?人",
        ]
        for pat in simple_patterns:
            m = re.search(pat, text_normalized)
            if m:
                num = self._parse_chinese_number(m.group(1))
                if num is not None:
                    return num

        if not has_me:
            has_child_kw = any(kw in text_lower for kw in ["孩子", "儿子", "女儿", "宝宝", "娃", "小孩", "小朋友", "宝贝", "亲子"])
            has_grandparent_kw = any(kw in text_lower for kw in ["爷爷奶奶", "外公外婆", "姥姥姥爷"])
            has_spouse_kw = any(kw in text_lower for kw in ["老婆", "妻子", "媳妇", "老公", "丈夫", "爱人", "男朋友", "女朋友", "对象"])

            if has_child_kw and not has_grandparent_kw:
                single_parent_signals = ["单亲", "一个人带", "自己带", "独自带"]
                if not any(s in text_lower for s in single_parent_signals):
                    return 3
            if has_grandparent_kw:
                return 4
            if has_spouse_kw:
                return 2

        return None

    # ------------------------------------------------------------------
    # _count_family_after_carry
    # ------------------------------------------------------------------
    def _count_family_after_carry(self, text: str) -> int:
        count = 0
        spouse = ["老婆", "妻子", "媳妇", "老公", "丈夫", "先生", "爱人", "男朋友", "女朋友", "对象"]
        for kw in spouse:
            if kw in text:
                count += 1
                break
        child = ["孩子", "儿子", "女儿", "宝宝", "娃", "小孩", "小朋友", "宝贝"]
        for kw in child:
            if kw in text:
                count += 1
                break
        if any(kw in text for kw in ("爸妈", "父母", "爸爸和妈妈")):
            count += 2
        elif any(kw in text for kw in ("爸爸", "老爸", "父亲")):
            count += 1
        elif any(kw in text for kw in ("妈妈", "老妈", "母亲")):
            count += 1
        if any(kw in text for kw in ("爷爷奶奶", "外公外婆", "姥姥姥爷")):
            count += 2
            return count
        elif any(kw in text for kw in ("爷爷", "外公", "姥爷")):
            count += 1
        elif any(kw in text for kw in ("奶奶", "外婆", "姥姥")):
            count += 1

        if count == 1:
            has_child_kw = any(kw in text for kw in child)
            has_spouse_kw = any(kw in text for kw in spouse)
            if has_child_kw and not has_spouse_kw:
                if "亲子" in text or "乐园" in text or "宝宝" in text or "去" in text:
                    count += 1
        return count

    # ------------------------------------------------------------------
    # _count_enumerated_family
    # ------------------------------------------------------------------
    def _count_enumerated_family(self, text: str) -> int:
        if "我" not in text and "俺" not in text:
            return 0
        other_relatives = ["父母", "爸妈", "父亲", "母亲", "爸爸", "妈妈", "老爸", "老妈", "岳父", "岳母", "公公", "婆婆", "爷爷", "奶奶", "祖父", "祖母", "外公", "外婆", "姥姥", "姥爷", "哥哥", "弟弟", "姐姐", "妹妹", "兄弟", "姐妹", "双方父母"]
        if any(kw in text for kw in other_relatives):
            return 0
        spouse = ["老婆", "妻子", "媳妇", "老公", "丈夫", "先生", "爱人", "男朋友", "女朋友", "对象"]
        child = ["孩子", "儿子", "女儿", "宝宝", "娃", "小孩", "小朋友", "宝贝"]
        count = 1
        has_family = False
        for kw in spouse:
            if kw in text:
                count += 1
                has_family = True
                break
        for kw in child:
            if kw in text:
                count += 1
                has_family = True
                break
        if has_family:
            return count
        return 0

    # ------------------------------------------------------------------
    # _detect_constraints
    # ------------------------------------------------------------------
    def _detect_constraints(self, text: str) -> Dict[str, Any]:
        text_lower = text.lower()
        constraints: Dict[str, Any] = {}
        if any(kw in text_lower for kw in ["孩子", "儿童", "小孩", "5岁", "亲子", "娃", "宝宝"]):
            constraints["kid_friendly"] = True
        if any(kw in text_lower for kw in ["减肥", "减脂", "轻食", "低卡", "健康", "吃素", "沙拉"]):
            constraints["diet_preference"] = "healthy"
        if any(kw in text_lower for kw in ["辣", "川菜", "火锅", "重口味"]):
            constraints["diet_preference"] = "spicy"
        if any(kw in text_lower for kw in ["清淡", "少油", "少盐", "粤菜", "粥"]):
            constraints["diet_preference"] = "light"
        if any(kw in text_lower for kw in ["安静", "私密", "包间", "隔音"]):
            constraints["quiet"] = True
        if any(kw in text_lower for kw in ["户外", "露天", "阳台", "野餐"]):
            constraints["outdoor_preferred"] = True
        if "生日" in text_lower or "纪念" in text_lower or "惊喜" in text_lower:
            constraints["special_occasion"] = True
        
        # Extract explicit cuisine preference from input
        cuisine_keywords = ["日料", "川菜", "粤菜", "湘菜", "火锅", "烧烤", "西餐", "法餐", "海鲜", "烤肉", "面食", "粥", "轻食", "沙拉", "素食", "汉堡", "披萨", "寿司", "饺子", "串串", "奶茶", "北京菜", "泰国菜", "云南菜", "杭帮菜", "福建菜", "鲁菜", "西北菜", "新疆菜", "韩式烤肉", "茶餐厅", "Omakase"]
        for kw in cuisine_keywords:
            if kw in text_lower:
                constraints["cuisine"] = kw
                break

        preferred_venue = self._detect_preferred_venue(text)
        if preferred_venue:
            constraints["preferred_venue_name"] = preferred_venue["name"]
            constraints["preferred_venue_id"] = preferred_venue["id"]
            constraints["preferred_venue_kind"] = preferred_venue["kind"]
        
        return constraints

    def _detect_preferred_venue(self, text: str) -> Optional[Dict[str, str]]:
        """Detect explicit venue mentions from mock data."""
        try:
            from tools.mock_data import ACTIVITIES, RESTAURANTS
        except Exception:
            return None

        candidates = []
        for kind, items in (("restaurant", RESTAURANTS), ("activity", ACTIVITIES)):
            for item in items:
                name = item.get("name", "")
                aliases = {name}
                for sep in ("·", "店", "（", "("):
                    if sep in name:
                        aliases.add(name.split(sep)[0])
                for alias in aliases:
                    alias = alias.strip()
                    if len(alias) >= 3 and alias in text:
                        candidates.append({
                            "id": item.get("id", ""),
                            "name": name,
                            "kind": kind,
                            "alias": alias,
                        })
        if not candidates:
            return None
        candidates.sort(key=lambda x: len(x["alias"]), reverse=True)
        return candidates[0]

    # ------------------------------------------------------------------
    # _detect_distance_preference
    # ------------------------------------------------------------------
    def _detect_distance_preference(self, text: str) -> Optional[float]:
        text_lower = text.lower()
        if any(kw in text_lower for kw in ["附近", "就近", "离家近", "不要太远", "别离家太远", "近一点", "近一些", "别太远"]):
            return 5.0
        if any(kw in text_lower for kw in ["远一点", "远点", "远一些", "远一点也行", "不嫌远"]):
            return 15.0
        if "公里" in text_lower:
            m = re.search(r"(\d+(?:\.\d+)?)\s*公里", text_lower)
            if m:
                return float(m.group(1))
        return None

    # ------------------------------------------------------------------
    # _parse_hour
    # ------------------------------------------------------------------
    def _parse_hour(self, hour_str: str) -> int:
        hour_str = hour_str.strip()
        if hour_str.isdigit():
            return int(hour_str)
        return self.CHINESE_NUMBERS.get(hour_str, 0)

    # ------------------------------------------------------------------
    # _parse_chinese_number
    # ------------------------------------------------------------------
    def _parse_chinese_number(self, s: str) -> Optional[int]:
        s = s.strip()
        if s.isdigit():
            return int(s)
        # Simple two-digit chinese numbers like "十二", "二十"
        if s in self.CHINESE_NUMBERS:
            return self.CHINESE_NUMBERS[s]
        # Handle "二十" etc.
        total = 0
        for ch in s:
            if ch in self.CHINESE_NUMBERS:
                total += self.CHINESE_NUMBERS[ch]
        if total > 0:
            return total
        return None

    # ------------------------------------------------------------------
    # _apply_time_period
    # ------------------------------------------------------------------
    def _apply_time_period(self, hour: int, period: str) -> int:
        if period in ["下午", "傍晚", "晚上"] and hour < 12:
            hour += 12
        return hour

    # ------------------------------------------------------------------
    # _has_activity_signal
    # ------------------------------------------------------------------
    def _has_activity_signal(self, text: str) -> bool:
        text_lower = text.lower()
        activity_signals = ["玩", "出去", "逛", "吃饭", "游玩", "出游", "聚会", "约会", "活动", "散步", "吃", "喝", "游", "走走", "转转", "看看", "聚聚", "朋友", "客户", "爸妈", "父母", "孩子", "老婆", "老公"]
        return any(s in text_lower for s in activity_signals)

    # ------------------------------------------------------------------
    # _smart_infer_am_pm
    # ------------------------------------------------------------------
    def _smart_infer_am_pm(self, hour: int, context_hint: str, has_activity: bool, has_dining: bool, is_weekend: bool) -> str:
        if context_hint in ["下午", "傍晚", "晚上"]:
            return "pm"
        if context_hint in ["早上", "上午"]:
            return "am"
        if hour >= 6 and hour <= 11:
            return "am"
        if hour >= 13 and hour <= 18:
            return "pm"
        if hour == 12:
            if has_dining:
                return "pm"
            return "am"
        if hour >= 19:
            return "pm"
        if hour <= 5:
            return "am"
        # Ambiguous hour (e.g., 11 without context)
        if is_weekend:
            return "am" if hour <= 10 else "pm"
        return "pm" if has_dining else "am"

    # ------------------------------------------------------------------
    # _detect_start_time
    # ------------------------------------------------------------------
    def _detect_start_time(self, text: str) -> Optional[str]:
        text_lower = text.lower()
        m = self.TIME_PATTERN.search(text_lower)
        if not m:
            return None
        period_hint = m.group(1) or ""
        hour_str = m.group(2)
        minute_str = m.group(3) or "0"
        context_hint = m.group(4) or ""

        hour = self._parse_hour(hour_str)
        if hour == 0:
            return None

        minute = int(minute_str) if minute_str.isdigit() else 0
        if minute >= 60:
            minute = 0

        # Apply period hint
        hour = self._apply_time_period(hour, period_hint)

        # Weekend check
        is_weekend = any(kw in text_lower for kw in ["周末", "周六", "周日", "星期天", "星期六"])
        has_activity = self._has_activity_signal(text)
        has_dining = any(kw in text_lower for kw in ["吃", "饭", "餐厅", "聚餐"])

        # Detect early morning markers to force AM
        early_morning_marker = False
        if "凌晨" in text_lower or "半夜" in text_lower:
            if 0 <= hour <= 5:
                early_morning_marker = True
        elif "夜宵" in text_lower or "深夜" in text_lower:
            if 0 <= hour <= 4:
                early_morning_marker = True

        # If no explicit period hint, infer from context
        if not period_hint and not early_morning_marker:
            inferred = self._smart_infer_am_pm(hour, context_hint, has_activity, has_dining, is_weekend)
            if inferred == "pm" and hour < 12:
                hour += 12

        return f"{hour:02d}:{minute:02d}"

    # ------------------------------------------------------------------
    # _detect_end_time
    # ------------------------------------------------------------------
    def _detect_end_time(self, text: str) -> Optional[str]:
        text_lower = text.lower()
        # Look for "X点回家/结束"
        m = re.search(r"(\d{1,2}|[一二两三四五六七八九十]+)\s*[点:：]\s*(\d{0,2})?\s*(回家|结束|回来|到家)", text_lower)
        if m:
            hour = self._parse_hour(m.group(1))
            minute = int(m.group(2)) if m.group(2) and m.group(2).isdigit() else 0
            if hour > 0:
                return f"{hour:02d}:{minute:02d}"
        return None

    # ------------------------------------------------------------------
    # _detect_duration
    # ------------------------------------------------------------------
    def _detect_duration(self, text: str) -> Optional[float]:
        text_lower = text.lower()
        # Pattern: "几个小时", "3个小时", "两个小时"
        m = self.DURATION_PATTERN.search(text_lower)
        if m:
            num_str = m.group(1)
            num = int(num_str) if num_str.isdigit() else self._parse_chinese_number(num_str)
            if num is not None:
                # Check if followed by "半" before the unit, e.g. "两个半小时"
                prefix_end = m.end(1)
                unit_start = m.start(2)
                between = text_lower[prefix_end:unit_start]
                if "半" in between:
                    return float(num) + 0.5
                return float(num)
        # Fallback: explicit "半" patterns like "3个半小时" (when DURATION_PATTERN didn't match)
        m = re.search(r"(\d+|[一二两三四五六七八九十]+)\s*个?\s*半\s*(小时|钟头|h)", text_lower)
        if m:
            num_str = m.group(1)
            num = int(num_str) if num_str.isdigit() else self._parse_chinese_number(num_str)
            if num is not None:
                return float(num) + 0.5
        # "几个小时" (vague plural)
        if "几个小时" in text_lower:
            return 4.0
        # "半天"
        if "半天" in text_lower:
            return 4.0
        # "一整天"
        if "一整天" in text_lower or "一天" in text_lower:
            return 8.0
        return None

    # ------------------------------------------------------------------
    # _detect_target_date
    # ------------------------------------------------------------------
    def _detect_target_date(self, text: str) -> Optional[str]:
        text_lower = text.lower()
        today = datetime.now()
        if "今天" in text_lower:
            return today.strftime("%Y-%m-%d")
        if "明天" in text_lower:
            return (today + timedelta(days=1)).strftime("%Y-%m-%d")
        if "后天" in text_lower:
            return (today + timedelta(days=2)).strftime("%Y-%m-%d")
        if "大后天" in text_lower:
            return (today + timedelta(days=3)).strftime("%Y-%m-%d")
        # Weekday
        weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日", "星期天", "星期六"]
        for i, wd in enumerate(weekdays):
            if wd in text_lower:
                return f"weekday_{i}"
        return None

    # ------------------------------------------------------------------
    # generate_plan_template
    # ------------------------------------------------------------------
    def generate_plan_template(self, intent: Dict[str, Any], strategy: str = "classic") -> Dict[str, Any]:
        scene = intent.get("scene", "unknown")
        people_count = intent.get("people_count") or 2
        duration = intent.get("preferred_duration_hours") or 4
        start_time = intent.get("preferred_start_time")
        if not start_time:
            if duration > 5:
                start_time = "10:00"
            else:
                start_time = "14:00"
        max_distance = intent.get("max_distance_km", 8.0)
        has_dining = intent.get("dining_focus", False)
        has_activity = intent.get("signals", {}).get("has_activity", False)
        constraints = intent.get("constraints", {})

        # Base durations by strategy
        if strategy == "economic":
            base_durations = {"activity": 1.5, "meal": 1.0, "extra": 0.5, "activity2": 1.2, "rest": 0.5}
        elif strategy == "premium":
            base_durations = {"activity": 2.5, "meal": 1.5, "extra": 1.0, "activity2": 2.0, "rest": 0.8}
        else:
            base_durations = {"activity": 2.0, "meal": 1.5, "extra": 0.5, "activity2": 1.5, "rest": 0.5}

        # Determine stage types based on intent signals and duration
        stage_types: List[str] = []
        if has_dining and not has_activity:
            # Dining-only: meal + extra (post-meal wrap-up)
            stage_types = ["meal", "extra"]
        elif has_activity and not has_dining and duration <= 3:
            # Short activity-only queries
            stage_types = ["activity", "extra"] if duration > 2 else ["activity"]
        else:
            # Both or neither: use duration-based template
            if duration <= 3:
                stage_types = ["activity", "meal"]
            elif duration <= 5:
                stage_types = ["activity", "meal", "extra"]
            else:
                stage_types = ["activity", "meal", "activity2", "rest", "extra"]

        # Calculate transit time: ~15-20 min per segment
        transit_time_total = max(0, len(stage_types) - 1) * 0.25
        experience_time = max(duration - transit_time_total, 0.5)

        # Get base durations for selected stages
        selected_base = [base_durations.get(t, 1.0) for t in stage_types]
        total_base = sum(selected_base)

        # Scale to fit experience_time
        if total_base > 0:
            scale = experience_time / total_base
            stage_durations = [round(d * scale, 1) for d in selected_base]
        else:
            stage_durations = [experience_time / len(stage_types)] * len(stage_types)

        # Ensure minimum duration per stage
        for i in range(len(stage_durations)):
            if stage_durations[i] < 0.5:
                stage_durations[i] = 0.5

        # Determine meal keywords: use explicit cuisine preference if available
        cuisine_pref = constraints.get("cuisine")
        meal_keywords = cuisine_pref if cuisine_pref else self._restaurant_keywords(scene, strategy, constraints)

        # Build stages
        stages: List[Dict[str, Any]] = []
        for i, stype in enumerate(stage_types):
            if stype == "activity":
                kw = self._activity_keywords(scene, strategy, has_dining, has_activity)
                dur = stage_durations[i]
                if scene == "elderly":
                    dur = round(dur * 0.7, 1)
                stages.append({"type": stype, "keywords": kw, "duration_hours": dur})
            elif stype == "activity2":
                kw = self._activity_keywords(scene, strategy, has_dining, has_activity)
                stages.append({"type": stype, "keywords": kw, "duration_hours": stage_durations[i]})
            elif stype == "meal":
                stages.append({"type": stype, "keywords": meal_keywords, "duration_hours": stage_durations[i]})
            else:
                stages.append({"type": stype, "keywords": self._extra_keywords(scene, strategy), "duration_hours": stage_durations[i]})

        self.refresh_stage_titles(stages)

        # Set start times
        current = datetime.strptime(start_time, "%H:%M")
        for stage in stages:
            stage["start_time"] = current.strftime("%H:%M")
            current += timedelta(hours=stage["duration_hours"])
            stage["end_time"] = current.strftime("%H:%M")

        plan = {
            "title": self._plan_title(scene, strategy),
            "scene": scene,
            "people_count": people_count,
            "start_time": start_time,
            "estimated_end_time": current.strftime("%H:%M"),
            "total_duration_hours": duration,
            "max_distance_km": max_distance,
            "strategy": strategy,
            "stages": stages,
            "budget_estimate": 0,
            "constraints": constraints,
        }
        return plan

    def _plan_title(self, scene: str, strategy: str) -> str:
        titles = {
            ("family", "classic"): "家庭出游方案",
            ("family", "economic"): "家庭高性价比方案",
            ("family", "premium"): "家庭品质优选方案",
            ("friends", "classic"): "朋友聚会方案",
            ("friends", "economic"): "朋友省钱方案",
            ("friends", "premium"): "朋友品质方案",
            ("couple", "classic"): "情侣约会方案",
            ("couple", "economic"): "情侣经济方案",
            ("couple", "premium"): "浪漫约会方案",
            ("business", "classic"): "商务宴请方案",
            ("business", "economic"): "商务实惠方案",
            ("business", "premium"): "高端商务方案",
            ("elderly", "classic"): "长辈休闲方案",
            ("elderly", "economic"): "长辈实惠方案",
            ("elderly", "premium"): "长辈品质方案",
        }
        return titles.get((scene, strategy), "周末活动方案")

    # ------------------------------------------------------------------
    # refresh_stage_titles
    # ------------------------------------------------------------------
    @staticmethod
    def refresh_stage_titles(stages: List[Dict[str, Any]]) -> None:
        for i, stage in enumerate(stages):
            stage["order"] = i + 1
            stage["title"] = Planner._stage_title(stage["type"], i + 1)

    @staticmethod
    def _stage_title(stage_type: str, order: int) -> str:
        type_names = {
            "activity": "游玩",
            "activity2": "第二活动",
            "meal": "用餐",
            "extra": "附加活动/收尾",
            "rest": "休息/缓冲",
        }
        return f"第{order}站：{type_names.get(stage_type, '活动')}"

    # ------------------------------------------------------------------
    # _activity_keywords
    # ------------------------------------------------------------------
    def _activity_keywords(self, scene: str, strategy: str, has_dining: bool, has_activity: bool) -> str:
        keywords_map = {
            ("family", "classic"): "亲子乐园",
            ("family", "economic"): "公园",
            ("family", "premium"): "儿童博物馆",
            ("friends", "classic"): "逛街",
            ("friends", "economic"): "公园",
            ("friends", "premium"): "密室逃脱",
            ("couple", "classic"): "逛街",
            ("couple", "economic"): "公园",
            ("couple", "premium"): "艺术展",
            ("business", "classic"): "茶馆",
            ("business", "economic"): "咖啡厅",
            ("business", "premium"): "高尔夫",
            ("elderly", "classic"): "公园",
            ("elderly", "economic"): "公园",
            ("elderly", "premium"): "温泉",
        }
        return keywords_map.get((scene, strategy), "休闲")

    # ------------------------------------------------------------------
    # _restaurant_keywords
    # ------------------------------------------------------------------
    def _restaurant_keywords(self, scene: str, strategy: str, constraints: Optional[Dict[str, Any]] = None) -> str:
        keywords_map = {
            ("family", "classic"): "亲子餐厅",
            ("family", "economic"): "家常菜",
            ("family", "premium"): "西餐",
            ("friends", "classic"): "火锅",
            ("friends", "economic"): "烧烤",
            ("friends", "premium"): "日料",
            ("couple", "classic"): "西餐厅",
            ("couple", "economic"): "简餐",
            ("couple", "premium"): "法餐",
            ("business", "classic"): "中餐",
            ("business", "economic"): "快餐",
            ("business", "premium"): "私房菜",
            ("elderly", "classic"): "清淡",
            ("elderly", "economic"): "粥",
            ("elderly", "premium"): "粤菜",
        }
        kw = keywords_map.get((scene, strategy), "餐厅")
        # Apply diet constraints
        if constraints:
            diet = constraints.get("diet_preference")
            if diet == "healthy":
                kw = "轻食" if kw != "粥" else kw
            elif diet == "spicy":
                kw = "川菜" if scene in ("friends", "family") else kw
            elif diet == "light":
                kw = "粤菜" if scene in ("friends", "family", "elderly") else kw
            cuisine = constraints.get("cuisine")
            if cuisine:
                kw = cuisine
        return kw

    # ------------------------------------------------------------------
    # _extra_keywords
    # ------------------------------------------------------------------
    def _extra_keywords(self, scene: str, strategy: str) -> str:
        keywords_map = {
            ("family", "classic"): "书店",
            ("family", "economic"): "散步",
            ("family", "premium"): "手工",
            ("friends", "classic"): "KTV",
            ("friends", "economic"): "咖啡",
            ("friends", "premium"): "酒吧",
            ("couple", "classic"): "电影",
            ("couple", "economic"): "咖啡",
            ("couple", "premium"): "夜景",
            ("business", "classic"): "茶室",
            ("business", "economic"): "咖啡",
            ("business", "premium"): "雪茄吧",
            ("elderly", "classic"): "散步",
            ("elderly", "economic"): "公园",
            ("elderly", "premium"): "茶艺",
        }
        return keywords_map.get((scene, strategy), "休闲")

    # ------------------------------------------------------------------
    # fill_plan_with_candidates
    # ------------------------------------------------------------------
    def fill_plan_with_candidates(self, plan: Dict[str, Any], tool_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        stages = plan.get("stages", [])
        for i, stage in enumerate(stages):
            if i < len(tool_results):
                result = tool_results[i]
                if result.get("status") == "success":
                    items = result.get("restaurants", []) or result.get("activities", [])
                    if items:
                        strategy = plan.get("strategy", "classic")
                        target_type = "restaurant" if stage["type"] == "meal" else "activity"
                        selected = self._select_by_strategy(items, strategy, target_type)
                        stage["selected"] = selected
                        stage["candidates"] = items[:3]
                    else:
                        stage["selected"] = None
                        stage["candidates"] = []
                else:
                    stage["selected"] = None
                    stage["candidates"] = []
            else:
                stage["selected"] = None
                stage["candidates"] = []
        return plan

    # ------------------------------------------------------------------
    # _select_by_strategy
    # ------------------------------------------------------------------
    def _select_by_strategy(self, items: List[Dict[str, Any]], strategy: str, target_type: str) -> Dict[str, Any]:
        if not items:
            return {}
        if strategy == "economic":
            # Pick cheapest with rating >= 4.0
            candidates = [it for it in items if it.get("rating", 0) >= 4.0]
            if not candidates:
                candidates = items
            return min(candidates, key=lambda x: x.get("price_per_person", 999))
        elif strategy == "premium":
            # Pick highest rating, then highest price
            return max(items, key=lambda x: (x.get("rating", 0), x.get("price_per_person", 0)))
        else:
            # Classic: balanced - good rating, moderate price
            def score(item):
                r = item.get("rating", 4.0)
                p = item.get("price_per_person", 100)
                # Prefer rating > 4.2 and price between 80-150
                return (r >= 4.2, -(abs(p - 100)))
            return max(items, key=score)

    # ------------------------------------------------------------------
    # check_plan_conflicts
    # ------------------------------------------------------------------
    def check_plan_conflicts(self, plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        conflicts = []
        stages = plan.get("stages", [])
        for i in range(len(stages) - 1):
            curr = stages[i]
            nxt = stages[i + 1]
            # Check if there's enough time between end and next start
            try:
                end = datetime.strptime(curr["end_time"], "%H:%M")
                nxt_start = datetime.strptime(nxt["start_time"], "%H:%M")
                gap = (nxt_start - end).total_seconds() / 60
                if gap < 0:
                    conflicts.append({
                        "type": "time_overlap",
                        "message": f"第{i+1}站与第{i+2}站时间冲突",
                        "stages": [i, i + 1],
                    })
                elif gap < 15:
                    conflicts.append({
                        "type": "tight_schedule",
                        "message": f"第{i+1}站到第{i+2}站时间较紧（仅{int(gap)}分钟）",
                        "stages": [i, i + 1],
                    })
            except Exception:
                pass
        return conflicts
