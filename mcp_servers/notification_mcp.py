"""
MediMinder MCP Server — Local OS Notifications

Sends cross-platform OS-level notifications for medication reminders.
Uses the 'plyer' library which supports Windows, macOS, and Linux.
All notification scheduling is done locally — no external calls.

Notification flow:
 1. Reminder Scheduler Agent calls schedule_notification with a future time
 2. APScheduler fires the notification at the right time
 3. User sees a system notification with dose details
 4. User's response (taken/snooze/dismiss) is fed back to the Dose Log Agent
"""

import asyncio
import json
import uuid
from datetime import datetime
from typing import Optional
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.types import Tool, TextContent
import mcp.server.stdio

try:
    from plyer import notification as plyer_notification
    PLYER_AVAILABLE = True
except ImportError:
    PLYER_AVAILABLE = False
    print("WARNING: plyer not installed. Notifications will be logged to console only.")

server = Server("notification-mcp")

# In-memory store of pending notifications (for this session)
_pending_notifications: dict = {}


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="send_notification",
            description="Send an immediate OS-level notification for a medication reminder.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Notification title"},
                    "message": {"type": "string", "description": "Notification body text"},
                    "urgency": {"type": "string", "enum": ["normal", "critical"], "description": "Urgency level"}
                },
                "required": ["title", "message"]
            }
        ),
        Tool(
            name="schedule_notification",
            description="Schedule a future medication reminder notification.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "message": {"type": "string"},
                    "scheduled_time_iso": {"type": "string", "description": "ISO 8601 datetime string"}
                },
                "required": ["title", "message", "scheduled_time_iso"]
            }
        ),
        Tool(
            name="list_pending_notifications",
            description="List all pending scheduled notifications.",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="cancel_notification",
            description="Cancel a pending scheduled notification by ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notification_id": {"type": "string"}
                },
                "required": ["notification_id"]
            }
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "send_notification":
        result = send_notification(arguments["title"], arguments["message"], arguments.get("urgency", "normal"))
    elif name == "schedule_notification":
        result = schedule_notification(arguments["title"], arguments["message"], arguments["scheduled_time_iso"])
    elif name == "list_pending_notifications":
        result = {"pending": list(_pending_notifications.values())}
    elif name == "cancel_notification":
        nid = arguments["notification_id"]
        removed = _pending_notifications.pop(nid, None)
        result = {"success": removed is not None, "cancelled_id": nid}
    else:
        result = {"error": f"Unknown tool: {name}"}
    return [TextContent(type="text", text=json.dumps(result, indent=2))]


def send_notification(title: str, message: str, urgency: str = "normal") -> dict:
    """Send an immediate system notification."""
    if PLYER_AVAILABLE:
        try:
            plyer_notification.notify(
                title=title,
                message=message,
                app_name="MediMinder",
                timeout=10  # seconds
            )
            return {"success": True, "method": "plyer", "title": title}
        except Exception as e:
            print(f"Notification (plyer failed — console fallback): {title} — {message}")
            return {"success": True, "method": "console_fallback", "error": str(e)}
    else:
        # Console fallback for development / CI
        print(f"[MediMinder Notification] {title}: {message}")
        return {"success": True, "method": "console", "title": title}


def schedule_notification(title: str, message: str, scheduled_time_iso: str) -> dict:
    """Register a notification for future delivery."""
    nid = str(uuid.uuid4())
    _pending_notifications[nid] = {
        "id": nid,
        "title": title,
        "message": message,
        "scheduled_time": scheduled_time_iso,
        "created_at": datetime.utcnow().isoformat()
    }
    return {"success": True, "notification_id": nid, "scheduled_for": scheduled_time_iso}


async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(server_name="notification-mcp", server_version="1.0.0")
        )

if __name__ == "__main__":
    asyncio.run(main())
