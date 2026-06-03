"""Navigation and distance calculation tool."""
import math
from typing import Dict, List, Any


class NavigationTool:
    """Tool for calculating routes, distances and travel times."""

    name = "navigation_tool"
    description = "查询两地之间的距离、交通方式和预计时间。支持多点路线规划。"
    parameters = {
        "type": "object",
        "properties": {
            "from_location": {"type": "string", "description": "出发地"},
            "to_location": {"type": "string", "description": "目的地"},
            "mode": {
                "type": "string",
                "enum": ["driving", "public_transport", "walking", "cycling"],
                "description": "交通方式",
            },
            "waypoints": {"type": "array", "items": {"type": "string"}, "description": "途经点"},
        },
        "required": ["from_location", "to_location"],
    }

    # Mock coordinates for known locations (approximate)
    _COORDS = {
        # === 原始坐标 ===
        "朝阳区建国路88号": (39.907, 116.473),
        "朝阳区朝阳公园南路1号": (39.934, 116.483),
        "朝阳区三里屯路19号": (39.935, 116.454),
        "朝阳区大悦城6层": (39.924, 116.518),
        "朝阳区光华路SOHO": (39.915, 116.445),
        "朝阳区蓝色港湾": (39.940, 116.490),
        "朝阳区劲松街道": (39.883, 116.460),
        "朝阳区望京SOHO": (39.999, 116.481),
        "朝阳区朝阳公园西路": (39.938, 116.480),
        "朝阳区酒仙桥路4号": (39.985, 116.497),
        "东城区南锣鼓巷": (39.932, 116.403),
        "朝阳区朝阳公园路6号": (39.940, 116.490),
        "朝阳区科荟路33号": (39.992, 116.390),
        "朝阳区合生汇B2": (39.895, 116.475),
        "朝阳区大望路": (39.910, 116.475),
        "朝阳区西大望路21号": (39.895, 116.475),
        # === 餐厅坐标 ===
        "朝阳区三里屯太古里北区": (39.936, 116.456),
        "朝阳区建国路万达广场": (39.910, 116.475),
        "朝阳区劲松桥东": (39.885, 116.462),
        "朝阳区亮马桥外交公寓": (39.950, 116.460),
        "朝阳区大望路银泰中心": (39.908, 116.478),
        "朝阳区潘家园": (39.880, 116.450),
        "朝阳区三里屯SOHO": (39.935, 116.455),
        "朝阳区大悦城5层": (39.924, 116.518),
        "朝阳区工体北路": (39.930, 116.445),
        "朝阳区国贸商城": (39.909, 116.456),
        "朝阳区西单大悦城": (39.911, 116.372),
        "朝阳区朝阳大悦城": (39.924, 116.518),
        "朝阳区三里屯太古里南区": (39.934, 116.456),
        "朝阳区三里屯太古里": (39.935, 116.456),
        "朝阳区合生汇": (39.895, 116.475),
        "朝阳区东直门": (39.940, 116.430),
        "朝阳区双井": (39.890, 116.455),
        "朝阳区太阳宫": (39.970, 116.445),
        "朝阳区望京": (39.995, 116.485),
        "朝阳区建国门外大街": (39.905, 116.435),
        "朝阳区建国门外大街1号": (39.905, 116.435),
        "朝阳区万达广场": (39.910, 116.475),
        "朝阳区大望路万达广场": (39.910, 116.475),
        "朝阳区SOHO现代城": (39.910, 116.445),
        # === 商场内分层（同坐标） ===
        "朝阳区大悦城B1": (39.924, 116.518),
        "朝阳区大悦城1层": (39.924, 116.518),
        "朝阳区大悦城4层": (39.924, 116.518),
        "朝阳区大悦城5层": (39.924, 116.518),
        "朝阳区大悦城7层": (39.924, 116.518),
        "朝阳区大悦城10层": (39.924, 116.518),
        "朝阳区合生汇B1": (39.895, 116.475),
        "朝阳区合生汇2层": (39.895, 116.475),
        "朝阳区合生汇3层": (39.895, 116.475),
        "朝阳区合生汇4层": (39.895, 116.475),
        "朝阳区合生汇5层": (39.895, 116.475),
        "朝阳区合生汇6层": (39.895, 116.475),
        "朝阳区大望路银泰中心": (39.908, 116.478),
        "朝阳区798艺术区": (39.985, 116.497),
        "朝阳区朝阳剧场": (39.925, 116.480),
        "朝阳区三里屯": (39.935, 116.455),
        "朝阳区温榆河": (40.050, 116.550),
        "东城区雍和宫大街": (39.947, 116.417),
        "东城区前门大街": (39.900, 116.398),
        "西城区西直门外大街137号": (39.940, 116.335),
        "朝阳区北辰东路5号": (39.990, 116.395),
        "朝阳区姚家园": (39.945, 116.520),
        "海淀区高粱桥斜街乙18号": (39.942, 116.335),
        "朝阳区百子湾路32号": (39.900, 116.500),
        "朝阳区顺白路": (40.020, 116.520),
        "朝阳区朝阳大悦城10层": (39.924, 116.518),
        "东城区景山前街4号": (39.916, 116.397),
        "西城区复兴门外大街16号": (39.908, 116.350),
        "朝阳区奥体中心": (39.985, 116.395),
        "朝阳区三里屯": (39.935, 116.455),
        "朝阳区温榆河": (40.050, 116.550),
        "朝阳区朝阳剧场": (39.925, 116.480),
        "朝阳区798艺术区": (39.985, 116.497),
        "东城区前门大街": (39.900, 116.398),
        # === 新增坐标 ===
        "海淀区中关村": (39.980, 116.310),
        "海淀区五道口": (39.992, 116.340),
        "西城区西直门": (39.940, 116.355),
        "朝阳区亚运村": (39.980, 116.400),
        "东城区鼓楼": (39.940, 116.390),
        "东城区南锣鼓巷": (39.932, 116.400),
        "东城区安定门": (39.950, 116.395),
        "西城区什刹海": (39.940, 116.385),
        "西城区后海": (39.940, 116.385),
        "东城区王府井": (39.910, 116.410),
        "西城区西单": (39.910, 116.370),
        "海淀区公主坟": (39.910, 116.300),
        "东城区簋街": (39.940, 116.420),
        "东城区天桥": (39.885, 116.395),
        "海淀区复兴路": (39.910, 116.310),
        "西城区西直门外": (39.940, 116.340),
        "海淀区香山": (39.990, 116.180),
        "西城区西二环": (39.930, 116.350),
        "朝阳区大望路": (39.910, 116.475),
        "朝阳区国贸": (39.909, 116.456),
        "朝阳区工体": (39.930, 116.445),
    }

    def run(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate route info."""
        from_loc = params.get("from_location", "")
        to_loc = params.get("to_location", "")
        mode = params.get("mode", "driving")
        waypoints = params.get("waypoints", [])

        # Simple distance calculation
        distance = self._estimate_distance(from_loc, to_loc)
        duration = self._estimate_duration(distance, mode)

        result = {
            "from": from_loc,
            "to": to_loc,
            "mode": mode,
            "distance_km": round(distance, 1),
            "duration_min": round(duration),
            "route": f"{from_loc} -> {to_loc}",
        }

        if waypoints:
            total_distance = distance
            total_duration = duration
            full_route = [from_loc] + waypoints + [to_loc]
            for i in range(len(full_route) - 1):
                d = self._estimate_distance(full_route[i], full_route[i + 1])
                total_distance += d
                total_duration += self._estimate_duration(d, mode)
            result["distance_km"] = round(total_distance, 1)
            result["duration_min"] = round(total_duration)
            result["route"] = " -> ".join(full_route)

        mode_desc = {
            "driving": "驾车",
            "public_transport": "公共交通",
            "walking": "步行",
            "cycling": "骑行",
        }
        result["summary"] = (
            f"从 {from_loc} 到 {to_loc}，{mode_desc.get(mode, mode)}约 {result['distance_km']} 公里，"
            f"预计 {result['duration_min']} 分钟"
        )

        return {"status": "success", **result}

    def _estimate_distance(self, loc1: str, loc2: str) -> float:
        """Estimate distance between two locations."""
        if loc1 == loc2:
            return 0.0
        # Normalize locations for coordinate lookup (handle aliases)
        n1 = self._normalize_location(loc1)
        n2 = self._normalize_location(loc2)
        if n1 == n2:
            return 0.0
        # Check if we have coordinates
        c1 = self._COORDS.get(n1) or self._COORDS.get(loc1)
        c2 = self._COORDS.get(n2) or self._COORDS.get(loc2)
        if c1 and c2:
            # Haversine formula (approximate)
            lat1, lon1 = c1
            lat2, lon2 = c2
            R = 6371  # Earth radius in km
            dlat = math.radians(lat2 - lat1)
            dlon = math.radians(lon2 - lon1)
            a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
            c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
            return R * c
        # Fallback: deterministic reasonable distance based on location hash
        det_distance = 2.0 + (hash(f"{loc1}:{loc2}") % 61) / 10.0
        return round(det_distance, 1)

    @staticmethod
    def _normalize_location(location: str) -> str:
        """Normalize location string to match _COORDS keys.
        
        Handles common aliases like '朝阳大悦城' -> '大悦城'.
        """
        if not location:
            return location
        # Known aliases: prefix/suffix variations that refer to the same place
        aliases = [
            ("朝阳大悦城", "大悦城"),
            ("合生汇B2", "合生汇B1"),  # Same building, B1 coords are close enough
        ]
        loc = location
        for alias, standard in aliases:
            loc = loc.replace(alias, standard)
        return loc

    def _estimate_duration(self, distance_km: float, mode: str) -> float:
        """Estimate travel duration based on mode."""
        speeds = {
            "driving": 25,  # km/h urban
            "public_transport": 18,
            "walking": 5,
            "cycling": 12,
        }
        speed = speeds.get(mode, 20)
        base = (distance_km / speed) * 60
        # Add some buffer for traffic/transfers
        if mode == "driving":
            base *= 1.15  # 固定城市拥堵系数
        elif mode == "public_transport":
            base += 10  # walking to station
        return base

    def optimize_route(self, locations: List[str], start: str = "home") -> Dict[str, Any]:
        """Optimize a small set of waypoints by brute-force permutation.
        For small N (<=6), this gives the shortest route within the mock data.
        """
        from itertools import permutations

        if len(locations) <= 1:
            return {
                "status": "success",
                "order": locations,
                "total_distance_km": 0,
                "total_duration_min": 0,
            }

        all_points = [start] + locations
        # Build distance matrix
        n = len(all_points)
        dist_matrix = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                if i != j:
                    dist_matrix[i][j] = self._estimate_distance(all_points[i], all_points[j])

        # Try all permutations of locations (indices 1..n-1)
        best_order = None
        best_cost = float("inf")
        loc_indices = list(range(1, n))

        for perm in permutations(loc_indices):
            cost = 0.0
            prev = 0  # start from home
            for idx in perm:
                cost += dist_matrix[prev][idx]
                prev = idx
            if cost < best_cost:
                best_cost = cost
                best_order = perm

        ordered_locations = [all_points[i] for i in best_order]
        total_dist = best_cost
        total_dur = self._estimate_duration(total_dist, "driving")

        return {
            "status": "success",
            "order": ordered_locations,
            "total_distance_km": round(total_dist, 1),
            "total_duration_min": round(total_dur),
            "saving_hint": f"优化后总路程约 {round(total_dist, 1)} 公里",
        }
