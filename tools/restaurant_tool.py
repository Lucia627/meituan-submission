"""Restaurant search and query tool."""
from typing import Dict, List, Optional, Any
from .mock_data import RESTAURANTS
from .availability_state import check_restaurant_availability


class RestaurantTool:
    """Tool for searching and querying restaurants."""

    name = "restaurant_tool"
    description = "搜索附近餐厅，支持按类型、价格、距离、是否亲子友好、是否适合聚餐等条件筛选。"
    parameters = {
        "type": "object",
        "properties": {
            "keywords": {"type": "string", "description": "搜索关键词，如'川菜'、'亲子'、'轻食'"},
            "max_distance_km": {"type": "number", "description": "最大距离（公里）"},
            "max_price_per_person": {"type": "number", "description": "人均最高预算"},
            "kid_friendly": {"type": "boolean", "description": "是否适合儿童"},
            "group_suitable": {"type": "boolean", "description": "是否适合多人聚餐"},
            "healthy": {"type": "boolean", "description": "是否健康/轻食/低卡（适合减肥、清淡饮食）"},
            "min_rating": {"type": "number", "description": "最低评分"},
            "limit": {"type": "integer", "description": "返回结果数量上限", "default": 5},
        },
    }

    def run(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Search restaurants based on criteria."""
        keywords = params.get("keywords", "").lower()
        max_distance = params.get("max_distance_km", float("inf"))
        max_price = params.get("max_price_per_person", float("inf"))
        kid_friendly = params.get("kid_friendly")
        group_suitable = params.get("group_suitable")
        healthy = params.get("healthy")
        min_rating = params.get("min_rating", 0)
        limit = params.get("limit", 5)

        results = []
        for r in RESTAURANTS:
            if r["distance_km"] > max_distance:
                continue
            if r["price_per_person"] > max_price:
                continue
            if r["rating"] < min_rating:
                continue
            if kid_friendly is not None and r["kid_friendly"] != kid_friendly:
                continue
            if group_suitable is not None and r["group_suitable"] != group_suitable:
                continue
            if healthy is not None and r.get("healthy", False) != healthy:
                continue
            if keywords:
                match = (
                    keywords in r["name"].lower()
                    or keywords in r["type"].lower()
                    or any(keywords in t.lower() for t in r["tags"])
                )
                if not match:
                    continue
            results.append(r)

        # Sort by composite score: rating / (distance + 1), with favorite bonus
        # Favorited venues get a 15% rating boost for sorting priority.
        # Note: we return up to limit*2 so that planner's strategy selector
        # has enough candidates to differentiate classic/economic/premium.
        def _score(r):
            rating = r["rating"] * 1.15 if r.get("is_favorited") else r["rating"]
            return rating / (r["distance_km"] + 1)
        results.sort(key=_score, reverse=True)
        results = results[:limit * 2]

        # Fallback: if keyword search yields nothing, retry with generic keywords
        if not results and keywords and keywords not in ("餐厅", "聚餐", "吃饭"):
            fallback_params = dict(params)
            fallback_params["keywords"] = "聚餐"
            return self.run(fallback_params)

        if not results:
            # Last resort: return top-rated restaurants regardless of keywords
            all_results = sorted(
                [r for r in RESTAURANTS if r["distance_km"] <= max_distance and r["rating"] >= min_rating],
                key=lambda r: r["rating"],
                reverse=True,
            )[:limit]
            if all_results:
                return {
                    "status": "success",
                    "count": len(all_results),
                    "restaurants": [
                        {
                            "id": r["id"],
                            "name": r["name"],
                            "type": r["type"],
                            "tags": r["tags"],
                            "price_per_person": r["price_per_person"],
                            "rating": r["rating"],
                            "location": r["location"],
                            "distance_km": r["distance_km"],
                            "wait_time_min": r["wait_time_min"],
                            "opening_hours": r["opening_hours"],
                            "kid_friendly": r.get("kid_friendly", False),
                            "child_friendly": r.get("kid_friendly", False),
                            "group_suitable": r.get("group_suitable", False),
                            "healthy": r.get("healthy", False),
                            "is_favorited": r.get("is_favorited", False),
                            "mall": r.get("mall"),
                        }
                        for r in all_results
                    ],
                }
            return {"status": "no_results", "message": "未找到符合条件的餐厅，建议放宽条件重试。"}

        return {
            "status": "success",
            "count": len(results),
            "restaurants": [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "type": r["type"],
                    "tags": r["tags"],
                    "price_per_person": r["price_per_person"],
                    "rating": r["rating"],
                    "location": r["location"],
                    "distance_km": r["distance_km"],
                    "wait_time_min": r["wait_time_min"],
                    "opening_hours": r["opening_hours"],
                    "kid_friendly": r.get("kid_friendly", False),
                    "child_friendly": r.get("kid_friendly", False),
                    "group_suitable": r.get("group_suitable", False),
                    "healthy": r.get("healthy", False),
                    "is_favorited": r.get("is_favorited", False),
                    "mall": r.get("mall"),
                }
                for r in results
            ],
        }

    def check_availability(self, restaurant_id: str, time_str: str, people_count: int) -> Dict[str, Any]:
        """Check if a restaurant has available seats (deterministic for testing)."""
        return check_restaurant_availability(restaurant_id, time_str, people_count)

    def get_details(self, restaurant_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed info of a restaurant."""
        restaurant = next((r for r in RESTAURANTS if r["id"] == restaurant_id), None)
        if not restaurant:
            return None
        return dict(restaurant)
