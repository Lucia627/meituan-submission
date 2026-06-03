"""Message sending tool."""
from datetime import datetime
from typing import Dict, Any


class MessageTool:
    """Tool for sending messages to contacts."""

    name = "message_tool"
    description = "发送消息给指定联系人，支持发送活动计划摘要。"
    parameters = {
        "type": "object",
        "properties": {
            "contact": {"type": "string", "description": "联系人名称"},
            "message": {"type": "string", "description": "消息内容"},
            "plan_summary": {"type": "boolean", "description": "是否发送计划摘要", "default": False},
        },
        "required": ["contact", "message"],
    }

    def run(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Send a message."""
        contact = params.get("contact", "")
        message = params.get("message", "")

        if not contact or not message:
            return {"status": "error", "message": "联系人和消息内容不能为空"}

        return {
            "status": "success",
            "contact": contact,
            "message": message,
            "sent_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "summary": f"已发送消息给 {contact}：{message[:50]}{'...' if len(message) > 50 else ''}",
        }
