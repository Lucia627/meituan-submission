"""Shared utilities for agent modules to eliminate circular imports."""
from typing import Dict, List, Any


def refresh_stage_titles(stages: List[Dict[str, Any]]) -> None:
    """Re-assign order numbers and human-readable titles for stages."""
    for i, stage in enumerate(stages):
        stage["order"] = i + 1
        stage["title"] = _stage_title(stage["type"], i + 1)


def _stage_title(stage_type: str, order: int) -> str:
    type_names = {
        "activity": "游玩",
        "activity2": "第二活动",
        "meal": "用餐",
        "extra": "附加活动/收尾",
        "rest": "休息/缓冲",
    }
    return f"第{order}站：{type_names.get(stage_type, '活动')}"


def extract_mall(venue: Dict[str, Any]) -> str:
    """Extract mall/complex name from venue data.

    Priority:
      1. venue['mall'] if explicitly set
      2. Fallback to location string parsing

    Examples:
      '朝阳区大悦城6层' -> '大悦城'
      '朝阳区三里屯太古里北区' -> '三里屯太古里'
      '朝阳区合生汇B2' -> '合生汇'
    """
    if venue and "mall" in venue:
        return venue["mall"]

    location = venue.get("location", "") if venue else ""
    if not location:
        return ""

    loc = location
    for prefix in ["朝阳区", "东城区", "西城区", "海淀区", "丰台区"]:
        if loc.startswith(prefix):
            loc = loc[len(prefix):]
            break

    mall_keywords = [
        "三里屯太古里", "三里屯SOHO", "三里屯",
        "朝阳大悦城", "西单大悦城", "大悦城",
        "合生汇", "万达广场", "国贸商城", "望京SOHO",
        "蓝色港湾", "798艺术区", "奥林匹克公园",
        "朝阳公园", "工体", "东直门", "簋街",
        "劲松", "潘家园", "大望路银泰", "银泰中心",
        "亮马桥", "太阳宫", "前门大街", "科荟路",
        "南锣鼓巷", "光华路SOHO", "SOHO现代城",
        "酒仙桥", "雍和宫", "北辰东路", "奥体中心",
        "温榆河", "百子湾", "顺白路", "姚家园",
    ]
    for kw in mall_keywords:
        if kw in loc:
            return kw
    return loc[:3] if len(loc) >= 3 else loc
