"""Activity search and query tool."""
from typing import Dict, List, Optional, Any
from .mock_data import ACTIVITIES
from .availability_state import check_activity_availability


class ActivityTool:
    """Tool for searching and querying activities."""

    name = "activity_tool"
    description = "搜索附近娱乐活动，支持按类型（亲子乐园/展览/Citywalk/户外运动等）、距离、是否需预约筛选。"
    parameters = {
        "type": "object",
        "properties": {
            "keywords": {"type": "string", "description": "搜索关键词，如'亲子'、'展览'、'Citywalk'"},
            "max_distance_km": {"type": "number", "description": "最大距离（公里）"},
            "max_price_per_person": {"type": "number", "description": "人均最高预算"},
            "kid_friendly": {"type": "boolean", "description": "是否适合儿童"},
            "group_suitable": {"type": "boolean", "description": "是否适合多人"},
            "max_duration_hours": {"type": "number", "description": "最长持续时间（小时）"},
            "limit": {"type": "integer", "description": "返回结果数量上限", "default": 5},
        },
    }

    # 关键词同义词扩展：当精确匹配失败时，用扩展词重新搜索
    KEYWORD_SYNONYMS = {
        "展览": ["艺术", "文化", "博物馆", "沉浸式展览"],
        "公园": ["户外", "自然", "休闲", "野餐", "散步"],
        "亲子": ["儿童", "游乐", "乐园", "亲子乐园"],
        "室内": ["游乐", "娱乐", "电影", "书店"],
        "休闲": ["逛街", "咖啡", "书店", "拍照"],
        "文化": ["艺术", "博物馆", "书店", "历史"],
        "散步": ["公园", "户外", "自然", "免费"],
        "茶室": ["茶艺", "文化", "书店", "咖啡"],
        "Citywalk": ["逛街", "街拍", "老北京", "街头"],
        "DIY": ["手作", "陶艺", "油画", "体验"],
        "真人CS": ["密室", "剧本杀", "刺激", "运动"],
        "高尔夫": ["运动", "品鉴", "户外"],
        "演出": ["电影", "话剧", "相声", "脱口秀"],
    }

    def run(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Search activities based on criteria."""
        keywords = params.get("keywords", "").lower()
        max_distance = params.get("max_distance_km", float("inf"))
        max_price = params.get("max_price_per_person", float("inf"))
        kid_friendly = params.get("kid_friendly")
        group_suitable = params.get("group_suitable")
        max_duration = params.get("max_duration_hours", float("inf"))
        limit = params.get("limit", 5)

        results = self._do_search(
            keywords, max_distance, max_price, kid_friendly, group_suitable, max_duration, limit
        )

        # Fallback 1: 如果关键词搜索无结果，尝试同义词扩展
        if not results and keywords and keywords not in ("活动", "游玩", "休闲"):
            synonyms = self.KEYWORD_SYNONYMS.get(keywords, [])
            for syn in synonyms:
                results = self._do_search(
                    syn, max_distance, max_price, kid_friendly, group_suitable, max_duration, limit
                )
                if results:
                    break

        # Fallback 2: 如果同义词也失败，尝试通用关键词
        if not results and keywords and keywords not in ("活动", "游玩", "休闲"):
            results = self._do_search(
                "休闲", max_distance, max_price, kid_friendly, group_suitable, max_duration, limit
            )

        # Fallback 3: 如果仍有约束导致无结果，放宽约束重试
        if not results and (kid_friendly is not None or group_suitable is not None):
            results = self._do_search(
                keywords if keywords else "休闲",
                max_distance, max_price, None, None, max_duration, limit
            )

        # Fallback 4: 最后兜底：返回同距离范围内评分最高的活动（无视关键词和约束）
        if not results:
            all_results = sorted(
                [a for a in ACTIVITIES if a["distance_km"] <= max_distance and a["price_per_person"] <= max_price and a["duration_hours"] <= max_duration],
                key=lambda a: a["rating"],
                reverse=True,
            )[:limit]
            if all_results:
                return {
                    "status": "success",
                    "count": len(all_results),
                    "activities": [
                        {
                            "id": a["id"],
                            "name": a["name"],
                            "type": a["type"],
                            "tags": a["tags"],
                            "price_per_person": a["price_per_person"],
                            "rating": a["rating"],
                            "location": a["location"],
                            "distance_km": a["distance_km"],
                            "duration_hours": a["duration_hours"],
                            "need_booking": a["need_booking"],
                            "opening_hours": a["opening_hours"],
                            "wait_time_min": a.get("wait_time_min", 0),
                            "kid_friendly": a.get("kid_friendly", False),
                            "child_friendly": a.get("kid_friendly", False),
                            "group_suitable": a.get("group_suitable", False),
                            "is_favorited": a.get("is_favorited", False),
                            "mall": a.get("mall"),
                        }
                        for a in all_results
                    ],
                }
            return {"status": "no_results", "message": "未找到符合条件的活动，建议放宽条件重试。"}

        return {
            "status": "success",
            "count": len(results),
            "activities": [
                {
                    "id": a["id"],
                    "name": a["name"],
                    "type": a["type"],
                    "tags": a["tags"],
                    "price_per_person": a["price_per_person"],
                    "rating": a["rating"],
                    "location": a["location"],
                    "distance_km": a["distance_km"],
                    "duration_hours": a["duration_hours"],
                    "need_booking": a["need_booking"],
                    "opening_hours": a["opening_hours"],
                    "wait_time_min": a.get("wait_time_min", 0),
                    "kid_friendly": a.get("kid_friendly", False),
                    "child_friendly": a.get("kid_friendly", False),
                    "group_suitable": a.get("group_suitable", False),
                    "is_favorited": a.get("is_favorited", False),
                    "mall": a.get("mall"),
                }
                for a in results
            ],
        }

    def _do_search(
        self,
        keywords: str,
        max_distance: float,
        max_price: float,
        kid_friendly: Optional[bool],
        group_suitable: Optional[bool],
        max_duration: float,
        limit: int,
    ) -> List[Dict[str, Any]]:
        """Internal search without fallback."""
        results = []
        for a in ACTIVITIES:
            if a["distance_km"] > max_distance:
                continue
            if a["price_per_person"] > max_price:
                continue
            if a["duration_hours"] > max_duration:
                continue
            if kid_friendly is not None and a["kid_friendly"] != kid_friendly:
                continue
            if group_suitable is not None and a["group_suitable"] != group_suitable:
                continue
            if keywords:
                match = (
                    keywords in a["name"].lower()
                    or keywords in a["type"].lower()
                    or any(keywords in t.lower() for t in a["tags"])
                )
                if not match:
                    continue
            results.append(a)

        def _score(a):
            rating = a["rating"] * 1.15 if a.get("is_favorited") else a["rating"]
            return rating / (a["distance_km"] + 1)

        results.sort(key=_score, reverse=True)
        return results[:limit * 2]

    def check_availability(self, activity_id: str, time_str: str, people_count: int) -> Dict[str, Any]:
        """Check if an activity has available slots (deterministic for testing).
        
        Simulates 3 failure types for robustness testing:
        - sold_out: 票已售罄 / 名额已满
        - capacity_full: 当前场次满座
        - time_conflict: 该时段不开放
        """
        return check_activity_availability(activity_id, time_str, people_count)

    def get_details(self, activity_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed info of an activity."""
        activity = next((a for a in ACTIVITIES if a["id"] == activity_id), None)
        if not activity:
            return None
        return dict(activity)
