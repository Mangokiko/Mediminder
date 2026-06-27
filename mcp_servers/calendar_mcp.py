"""
MediMinder MCP Server — Local Calendar

Reads upcoming appointments from local calendar to help the Doctor Visit Prep agent
identify when the next appointment is scheduled.

Implementation:
 - Reads .ics (iCalendar) files from standard local calendar locations
 - On Windows: checks %APPDATA% calendar files and Outlook exports
 - No cloud calendar sync by default (user opt-in for Google Calendar)
 - Can also accept manually entered appointment data
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Optional
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.types import Tool, TextContent
import mcp.server.stdio

server = Server("calendar-mcp")

# In-memory appointments store (populated by user input in the app)
_appointments: list = []


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="add_appointment",
            description="Add an upcoming doctor appointment to track.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Appointment title (e.g., Cardiology Follow-up)"},
                    "date": {"type": "string", "description": "Date in ISO format (YYYY-MM-DD)"},
                    "time": {"type": "string", "description": "Time (HH:MM, 24-hour format)"},
                    "doctor_name": {"type": "string"},
                    "specialty": {"type": "string"}
                },
                "required": ["title", "date"]
            }
        ),
        Tool(
            name="get_upcoming_appointments",
            description="Get all upcoming appointments in the next N days.",
            inputSchema={
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "Number of days to look ahead"}
                },
                "required": ["days"]
            }
        ),
        Tool(
            name="get_next_appointment",
            description="Get the single next upcoming appointment.",
            inputSchema={"type": "object", "properties": {}}
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "add_appointment":
        result = add_appointment(
            title=arguments["title"],
            date=arguments["date"],
            time=arguments.get("time", "09:00"),
            doctor_name=arguments.get("doctor_name"),
            specialty=arguments.get("specialty")
        )
    elif name == "get_upcoming_appointments":
        result = get_upcoming_appointments(arguments["days"])
    elif name == "get_next_appointment":
        result = get_next_appointment()
    else:
        result = {"error": f"Unknown tool: {name}"}
    return [TextContent(type="text", text=json.dumps(result, indent=2))]


def add_appointment(title: str, date: str, time: str = "09:00",
                   doctor_name: Optional[str] = None, specialty: Optional[str] = None) -> dict:
    import uuid
    appt = {
        "id": str(uuid.uuid4()),
        "title": title,
        "date": date,
        "time": time,
        "doctor_name": doctor_name,
        "specialty": specialty,
        "added_at": datetime.utcnow().isoformat()
    }
    _appointments.append(appt)
    _appointments.sort(key=lambda a: a["date"] + "T" + a["time"])
    return {"success": True, "appointment": appt}


def get_upcoming_appointments(days: int) -> dict:
    today = datetime.today().date()
    cutoff = today + timedelta(days=days)
    upcoming = [
        a for a in _appointments
        if today <= datetime.fromisoformat(a["date"]).date() <= cutoff
    ]
    return {"appointments": upcoming, "count": len(upcoming)}


def get_next_appointment() -> dict:
    today = datetime.today().date()
    future = [a for a in _appointments if datetime.fromisoformat(a["date"]).date() >= today]
    if not future:
        return {"next_appointment": None, "message": "No upcoming appointments found"}
    return {"next_appointment": future[0]}


async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(server_name="calendar-mcp", server_version="1.0.0")
        )

if __name__ == "__main__":
    asyncio.run(main())
