"""Review summary tool for venues."""
import random
from typing import Dict, List, Any


# Mock reviews keyed by venue id
REVIEWS_DB = {
    "r001": {
        "highlights": ["沙拉非常新鲜", "减肥期间也能吃饱", "环境安静适合聊天"],
        "complaints": ["份量偏小", "上菜稍慢"],
        "rating_dist": {"5星": 120, "4星": 45, "3星": 15, "2星": 5, "1星": 3},
    },
    "r002": {
        "highlights": ["东坡肉入口即化", "茶香鸡香气浓郁", "性价比超高"],
        "complaints": ["高峰期排队久", "环境略嘈杂"],
        "rating_dist": {"5星": 200, "4星": 60, "3星": 20, "2星": 8, "1星": 4},
    },
    "r003": {
        "highlights": ["味道正宗", "性价比很高", "适合朋友聚餐"],
        "complaints": ["有点辣", "等位时间长"],
        "rating_dist": {"5星": 180, "4星": 80, "3星": 30, "2星": 12, "1星": 6},
    },
    "r004": {
        "highlights": ["口味清淡养生", "食材新鲜", "适合带老人孩子"],
        "complaints": ["菜品偏少", "份量一般"],
        "rating_dist": {"5星": 150, "4星": 70, "3星": 20, "2星": 5, "1星": 2},
    },
    "r005": {
        "highlights": ["披萨芝士拉丝", "儿童餐丰富", "上菜速度快"],
        "complaints": ["周末孩子多略吵", "沙拉份量小"],
        "rating_dist": {"5星": 220, "4星": 50, "3星": 15, "2星": 3, "1星": 1},
    },
    "r006": {
        "highlights": ["芋泥波波奶茶超好喝", "新品更新快", "拍照很出片"],
        "complaints": ["高峰期等位", "座位少"],
        "rating_dist": {"5星": 160, "4星": 55, "3星": 18, "2星": 7, "1星": 3},
    },
    "r007": {
        "highlights": ["食材新鲜空运", "师傅手艺精湛", "仪式感满满"],
        "complaints": ["价格昂贵", "需提前预约", "分量精致"],
        "rating_dist": {"5星": 100, "4星": 80, "3星": 40, "2星": 15, "1星": 8},
    },
    "r008": {
        "highlights": ["热量标注清晰", "适合健身人群", "外卖很快"],
        "complaints": ["堂食位置少", "口味偏淡"],
        "rating_dist": {"5星": 90, "4星": 40, "3星": 15, "2星": 5, "1星": 2},
    },
    "r009": {
        "highlights": ["菠萝包酥到掉渣", "奶茶丝滑浓郁", "烧鹅肥而不腻"],
        "complaints": ["高峰期等位", "服务态度一般"],
        "rating_dist": {"5星": 110, "4星": 35, "3星": 10, "2星": 3, "1星": 1},
    },
    "a001": {
        "highlights": ["光影效果震撼", "沉浸感极强", "拍照非常出片"],
        "complaints": ["门票较贵", "周末人多", "单次体验时间有限"],
        "rating_dist": {"5星": 300, "4星": 80, "3星": 20, "2星": 5, "1星": 2},
    },
    "a002": {
        "highlights": ["展览质量高", "拍照很出片", "适合文艺青年"],
        "complaints": ["门票贵", "讲解器另外收费"],
        "rating_dist": {"5星": 140, "4星": 60, "3星": 25, "2星": 8, "1星": 3},
    },
    "a003": {
        "highlights": ["小吃种类丰富", "老北京氛围", "适合拍照"],
        "complaints": ["商业化严重", "人多拥挤"],
        "rating_dist": {"5星": 200, "4星": 100, "3星": 50, "2星": 20, "1星": 10},
    },
    "a004": {
        "highlights": ["夜景漂亮", "购物方便", "适合饭后散步"],
        "complaints": ["停车费贵", "品牌溢价高"],
        "rating_dist": {"5星": 180, "4星": 70, "3星": 20, "2星": 5, "1星": 2},
    },
    "a005": {
        "highlights": ["空气好", "适合骑行", "空间大不拥挤"],
        "complaints": ["距离较远", "餐饮选择少"],
        "rating_dist": {"5星": 250, "4星": 60, "3星": 15, "2星": 4, "1星": 1},
    },
    "a006": {
        "highlights": ["VR体验震撼", "科技感强", "孩子很喜欢"],
        "complaints": ["设备偶有故障", "单次时间短"],
        "rating_dist": {"5星": 130, "4星": 50, "3星": 20, "2星": 8, "1星": 3},
    },
    "a007": {
        "highlights": ["教练专业", "设施新", "有成就感"],
        "complaints": ["体力要求高", "手套另外收费"],
        "rating_dist": {"5星": 100, "4星": 40, "3星": 15, "2星": 5, "1星": 2},
    },
    "a008": {
        "highlights": ["选择多", "价格实惠", "氛围热闹"],
        "complaints": ["座位难找", "油烟大"],
        "rating_dist": {"5星": 170, "4星": 75, "3星": 30, "2星": 10, "1星": 4},
    },
    "r010": {
        "highlights": ["食材新鲜空运", "师傅手艺精湛", "仪式感满满"],
        "complaints": ["价格昂贵", "需提前预约", "分量精致"],
        "rating_dist": {"5星": 280, "4星": 40, "3星": 10, "2星": 2, "1星": 1},
    },
    "r011": {
        "highlights": ["牛肉汉堡汁水足", "芝士薯条必点", "奶昔浓郁"],
        "complaints": ["价格偏贵", "座位紧张"],
        "rating_dist": {"5星": 150, "4星": 80, "3星": 40, "2星": 15, "1星": 8},
    },
    "r012": {
        "highlights": ["咖啡香醇", "阅读氛围好", "环境安静舒适"],
        "complaints": ["位置偏", "限时消费"],
        "rating_dist": {"5星": 120, "4星": 70, "3星": 35, "2星": 12, "1星": 6},
    },
    "r013": {
        "highlights": ["氛围浪漫", "红酒品质好", "服务贴心", "适合纪念日"],
        "complaints": ["价格较高", "需要正装", "上菜较慢"],
        "rating_dist": {"5星": 240, "4星": 50, "3星": 12, "2星": 3, "1星": 1},
    },
    "r014": {
        "highlights": ["服务无敌", "美甲擦鞋一条龙", "锅底浓郁", "适合聚餐"],
        "complaints": ["排队久", "价格中等偏上", "略吵"],
        "rating_dist": {"5星": 300, "4星": 80, "3星": 25, "2星": 8, "1星": 4},
    },
    "r015": {
        "highlights": ["粥品绵软", "小菜清爽", "老人小孩都适合", "价格良心"],
        "complaints": ["环境朴素", "品种不多", "高峰期等位"],
        "rating_dist": {"5星": 110, "4星": 60, "3星": 25, "2星": 8, "1星": 3},
    },
    "a009": {
        "highlights": ["小吃种类丰富", "价格实惠", "氛围热闹"],
        "complaints": ["座位难找", "油烟大", "周末拥挤"],
        "rating_dist": {"5星": 200, "4星": 90, "3星": 30, "2星": 10, "1星": 5},
    },
    "a010": {
        "highlights": ["音响效果好", "曲库全", "包厢宽敞", "适合聚会"],
        "complaints": ["酒水贵", "周末涨价", "服务员推销多"],
        "rating_dist": {"5星": 130, "4星": 70, "3星": 35, "2星": 15, "1星": 7},
    },
    "a011": {
        "highlights": ["冰面质量好", "有教练指导", "孩子学得快", "装备新"],
        "complaints": ["场地略小", "节假日拥挤", "手套另收费"],
        "rating_dist": {"5星": 140, "4星": 60, "3星": 25, "2星": 8, "1星": 3},
    },
    "a012": {
        "highlights": ["文物丰富", "涨知识", "空调足", "适合带孩子长见识"],
        "complaints": ["需要预约", "人太多", "讲解器另收费"],
        "rating_dist": {"5星": 260, "4星": 70, "3星": 20, "2星": 5, "1星": 2},
    },
    "a013": {
        "highlights": ["猫咪可爱", "咖啡好喝", "环境温馨", "拍照出片"],
        "complaints": ["猫毛多", "位置少", "限时2小时"],
        "rating_dist": {"5星": 180, "4星": 55, "3星": 18, "2星": 6, "1星": 2},
    },
    "a014": {
        "highlights": ["教练耐心", "设备专业", "解压", "有成就感"],
        "complaints": ["手臂酸", "护具老旧", "场地通风一般"],
        "rating_dist": {"5星": 120, "4星": 50, "3星": 20, "2星": 7, "1星": 3},
    },
}


class ReviewTool:
    """Tool for summarizing user reviews of venues."""

    name = "review_tool"
    description = "查看餐厅/活动的用户评价摘要、好评亮点和差评提醒。"
    parameters = {
        "type": "object",
        "properties": {
            "venue_id": {"type": "string", "description": " venue ID"},
            "venue_type": {"type": "string", "enum": ["restaurant", "activity"], "description": "类型"},
        },
        "required": ["venue_id"],
    }

    # Generic review templates by venue type (expanded for diversity)
    _GENERIC_REVIEWS = {
        "火锅": {
            "highlights": ["锅底浓郁", "食材新鲜", "适合聚餐"],
            "complaints": ["排队久", "味道大"],
            "rating_dist": {"5星": 200, "4星": 80, "3星": 30, "2星": 10, "1星": 5},
        },
        "烧烤": {
            "highlights": ["烤串入味", "烟火气足", "啤酒冰爽"],
            "complaints": ["环境嘈杂", "油烟大"],
            "rating_dist": {"5星": 180, "4星": 70, "3星": 25, "2星": 8, "1星": 4},
        },
        "日料": {
            "highlights": ["食材新鲜", "师傅手艺好", "仪式感强"],
            "complaints": ["价格贵", "分量精致"],
            "rating_dist": {"5星": 220, "4星": 60, "3星": 15, "2星": 5, "1星": 2},
        },
        "西餐": {
            "highlights": ["氛围浪漫", "摆盘精致", "适合约会"],
            "complaints": ["上菜慢", "价格较高"],
            "rating_dist": {"5星": 200, "4星": 70, "3星": 20, "2星": 6, "1星": 2},
        },
        "披萨": {
            "highlights": ["芝士拉丝", "饼底酥脆", "孩子喜欢"],
            "complaints": ["等位久", "高峰期 noisy"],
            "rating_dist": {"5星": 160, "4星": 80, "3星": 30, "2星": 10, "1星": 5},
        },
        "咖啡馆": {
            "highlights": ["咖啡香醇", "环境安静", "适合聊天"],
            "complaints": ["座位少", "周末人多"],
            "rating_dist": {"5星": 180, "4星": 70, "3星": 20, "2星": 5, "1星": 2},
        },
        "书店": {
            "highlights": ["选书有品位", "阅读氛围好", "咖啡不错"],
            "complaints": ["位置偏", "限时消费"],
            "rating_dist": {"5星": 170, "4星": 65, "3星": 20, "2星": 6, "1星": 2},
        },
        "公园": {
            "highlights": ["空气好", "适合散步", "空间大"],
            "complaints": ["设施老旧", "餐饮少"],
            "rating_dist": {"5星": 250, "4星": 60, "3星": 15, "2星": 4, "1星": 1},
        },
        "博物馆": {
            "highlights": ["文物丰富", "涨知识", "空调足"],
            "complaints": ["需要预约", "人太多"],
            "rating_dist": {"5星": 260, "4星": 70, "3星": 20, "2星": 5, "1星": 2},
        },
        "电影院": {
            "highlights": ["IMAX效果好", "座椅舒适", "音效震撼"],
            "complaints": ["票价贵", "停车难"],
            "rating_dist": {"5星": 200, "4星": 90, "3星": 30, "2星": 10, "1星": 5},
        },
        "KTV": {
            "highlights": ["音响好", "曲库全", "适合聚会"],
            "complaints": ["酒水贵", "周末涨价"],
            "rating_dist": {"5星": 130, "4星": 70, "3星": 35, "2星": 15, "1星": 7},
        },
        "展览": {
            "highlights": ["展览质量高", "拍照出片", "有收获"],
            "complaints": ["门票贵", "人太多"],
            "rating_dist": {"5星": 180, "4星": 70, "3星": 25, "2星": 8, "1星": 3},
        },
        "演出": {
            "highlights": ["演员专业", "现场氛围好", "值得二刷"],
            "complaints": ["票价波动大", "散场交通堵"],
            "rating_dist": {"5星": 220, "4星": 60, "3星": 15, "2星": 5, "1星": 2},
        },
        "亲子乐园": {
            "highlights": ["孩子玩得开心", "设施安全", "家长可休息"],
            "complaints": ["周末人多", "价格偏贵"],
            "rating_dist": {"5星": 200, "4星": 60, "3星": 20, "2星": 8, "1星": 4},
        },
        "室内娱乐": {
            "highlights": ["好玩刺激", "设备新", "适合朋友"],
            "complaints": ["单次时间短", "周末排队"],
            "rating_dist": {"5星": 160, "4星": 70, "3星": 30, "2星": 10, "1星": 5},
        },
        "美食街": {
            "highlights": ["选择多", "价格实惠", "氛围热闹"],
            "complaints": ["座位难找", "油烟大"],
            "rating_dist": {"5星": 170, "4星": 75, "3星": 30, "2星": 10, "1星": 4},
        },
        "运动": {
            "highlights": ["设施专业", "教练耐心", "解压"],
            "complaints": ["体力要求高", "另收费项目多"],
            "rating_dist": {"5星": 150, "4星": 60, "3星": 25, "2星": 8, "1星": 3},
        },
        "DIY体验": {
            "highlights": ["手作有趣", "成品可带走", "适合情侣亲子"],
            "complaints": ["耗时较长", "价格偏贵"],
            "rating_dist": {"5星": 190, "4星": 65, "3星": 20, "2星": 6, "1星": 2},
        },
        "景观": {
            "highlights": ["夜景漂亮", "拍照出片", "免费"],
            "complaints": ["人多", "季节性限制"],
            "rating_dist": {"5星": 220, "4星": 60, "3星": 15, "2星": 5, "1星": 2},
        },
        "酒吧": {
            "highlights": ["氛围好", "酒水品质高", "音乐棒"],
            "complaints": ["消费高", "声音大"],
            "rating_dist": {"5星": 160, "4星": 70, "3星": 30, "2星": 10, "1星": 5},
        },
        # Expanded templates for more venue types
        "川菜": {
            "highlights": ["麻辣鲜香", "分量足", "下饭"],
            "complaints": ["太辣", "油重"],
            "rating_dist": {"5星": 190, "4星": 75, "3星": 25, "2星": 8, "1星": 4},
        },
        "粤菜": {
            "highlights": ["清淡养生", "食材新鲜", "老少皆宜"],
            "complaints": ["口味淡", "价格偏高"],
            "rating_dist": {"5星": 210, "4星": 70, "3星": 20, "2星": 5, "1星": 2},
        },
        "轻食": {
            "highlights": ["低卡健康", "食材新鲜", "减肥友好"],
            "complaints": ["份量小", "价格贵"],
            "rating_dist": {"5星": 170, "4星": 65, "3星": 20, "2星": 8, "1星": 3},
        },
        "茶餐厅": {
            "highlights": ["上菜快", "选择多", "性价比高"],
            "complaints": ["环境吵", "服务一般"],
            "rating_dist": {"5星": 180, "4星": 80, "3星": 25, "2星": 10, "1星": 5},
        },
        "北京菜": {
            "highlights": ["地道京味", "烤鸭正宗", "文化气息浓"],
            "complaints": ["排队久", "价格贵"],
            "rating_dist": {"5星": 200, "4星": 70, "3星": 20, "2星": 6, "1星": 2},
        },
        "泰国菜": {
            "highlights": ["酸辣开胃", "冬阴功正宗", "香料丰富"],
            "complaints": ["口味重", "等位久"],
            "rating_dist": {"5星": 180, "4星": 70, "3星": 25, "2星": 8, "1星": 4},
        },
        "亲子餐厅": {
            "highlights": ["儿童餐丰富", "有游乐区", "解放家长"],
            "complaints": ["价格贵", "周末拥挤"],
            "rating_dist": {"5星": 190, "4星": 60, "3星": 20, "2星": 8, "1星": 3},
        },
        "密室": {
            "highlights": ["剧情精彩", "机关巧妙", "沉浸感强"],
            "complaints": ["恐怖元素多", "体力消耗大"],
            "rating_dist": {"5星": 170, "4星": 65, "3星": 20, "2星": 8, "1星": 3},
        },
        "剧本杀": {
            "highlights": ["推理烧脑", "角色饱满", "社交性强"],
            "complaints": ["耗时久", "新手难入门"],
            "rating_dist": {"5星": 160, "4星": 70, "3星": 25, "2星": 10, "1星": 5},
        },
        "default": {
            "highlights": ["整体体验不错", "服务热情", "环境舒适"],
            "complaints": ["高峰期等位", "价格略高"],
            "rating_dist": {"5星": 180, "4星": 70, "3星": 25, "2星": 8, "1星": 3},
        },
    }

    def _match_generic_review(self, venue_type: str, tags: List[str]) -> Dict[str, Any]:
        """Find the best matching generic review template by type or tags."""
        # Try exact type match first
        if venue_type in self._GENERIC_REVIEWS:
            return self._GENERIC_REVIEWS[venue_type]
        # Try partial type match (e.g. "亲子餐厅" -> "亲子")
        for key in self._GENERIC_REVIEWS:
            if key != "default" and key in venue_type:
                return self._GENERIC_REVIEWS[key]
        # Try tag-based match
        for tag in tags:
            if tag in self._GENERIC_REVIEWS:
                return self._GENERIC_REVIEWS[tag]
            # Partial tag match
            for key in self._GENERIC_REVIEWS:
                if key != "default" and key in tag:
                    return self._GENERIC_REVIEWS[key]
        # Fallback to default with slight randomization for variety
        default = self._GENERIC_REVIEWS["default"]
        return default

    def run(self, params: Dict[str, Any]) -> Dict[str, Any]:
        venue_id = params.get("venue_id")
        data = REVIEWS_DB.get(venue_id)
        if not data:
            # Try to generate generic review from venue type/tags
            venue_type = params.get("venue_type", "")
            tags = params.get("tags", [])
            data = self._match_generic_review(venue_type, tags)

        highlights = data.get("highlights", [])
        complaints = data.get("complaints", [])
        rating_dist = data.get("rating_dist", {})
        total = sum(rating_dist.values())

        # Generate summary
        summary_parts = []
        if highlights:
            summary_parts.append("用户好评：" + "、".join(highlights[:3]) + "。")
        if complaints:
            summary_parts.append("需要注意：" + "、".join(complaints[:2]) + "。")

        return {
            "status": "success",
            "venue_id": venue_id,
            "total_reviews": total,
            "summary": "".join(summary_parts),
            "highlights": highlights,
            "complaints": complaints,
            "recommendation_rate": round((rating_dist.get("5星", 0) + rating_dist.get("4星", 0)) / total * 100, 1) if total else 0,
        }

    def batch_summarize(self, venue_ids: List[str]) -> List[Dict[str, Any]]:
        """Summarize reviews for multiple venues."""
        return [self.run({"venue_id": vid}) for vid in venue_ids]
