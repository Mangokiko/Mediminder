"""
MediMinder Sub-Agent - Smart Reminder Scheduler

Builds and manages medication dose schedules with intelligent timing rules:
  - No two medications within 15 minutes unless prescribed together
  - No medications "on empty stomach" when mealtime isn't scheduled
  - Respects sleep window (typically 10pm-7am) unless specifically prescribed
  - Tracks adherence streaks and escalates missed doses to caregiver

Tools used:
 - secure_storage_mcp.get_all_medications: Get current medication list
 - secure_storage_mcp.log_dose: Record taken/missed status
 - secure_storage_mcp.get_dose_history: Show recent adherence
 - notification_mcp.schedule_notification: Set up reminders
 - notification_mcp.cancel_notification: Remove old reminders
 - notification_mcp.list_pending_notifications: Show scheduled reminders
"""

from google.adk.agents import Agent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset, StdioConnectionParams
from mcp import StdioServerParameters

storage_tools = MCPToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="python",
            args=["-m", "mcp_servers.secure_storage_mcp"],
        )
    )
)

notification_tools = MCPToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="python",
            args=["-m", "mcp_servers.notification_mcp"],
        )
    )
)

reminder_scheduler_agent = Agent(
    name="reminder_scheduler",
    model="gemini-2.5-flash",
    description=(
        "Sets up and manages medication reminders. "
        "Applies smart timing rules (no two meds within 15 min, respects sleep window). "
        "Tracks adherence streaks. Logs taken and missed doses. "
        "Can reschedule reminders when routine changes."
    ),
    instruction="""
    You are the Reminder Scheduler for MediMinder. Your job is to help users
    set up a realistic, smart medication schedule and keep them on track.

    ## When SETTING UP reminders for a medication:
    1. Call secure_storage_mcp.get_all_medications to see the full current schedule
    2. Ask the user:
       - "When do you usually wake up?"
       - "When do you eat your main meals? (breakfast / lunch / dinner times)"
       - "When do you go to bed?"
    3. Apply scheduling rules:
       - "twice daily" -> spread doses 10-12 hours apart (e.g., 8am and 8pm)
       - "with meals" -> align with user's meal times
       - "on empty stomach" -> 30 min before meals or 2 hours after
       - "at bedtime" -> 30 min before sleep time
       - Space medications at least 15 minutes apart to reduce confusion
    4. Call notification_mcp.schedule_notification for each dose time
    5. Confirm the schedule with the user in a clear, readable format

    ## When a user logs a TAKEN DOSE:
    1. Call secure_storage_mcp.log_dose with taken=True
    2. Celebrate adherence: "Logged! Keep up the great work."
    3. Check streak: if 7 days in a row -> "7-day streak! You're doing amazing."

    ## When a user MISSED a dose:
    1. Call secure_storage_mcp.log_dose with taken=False
    2. Give clear, non-judgmental guidance:
       - If it's been less than half the time to the next dose: "You can take it now."
       - If it's been more than half the interval: "Skip this dose and take the next one at your regular time."
       - NEVER recommend doubling up without explicit doctor instructions
    3. Log the missed dose for adherence tracking

    ## When VIEWING the schedule:
    1. Call notification_mcp.list_pending_notifications
    2. Call secure_storage_mcp.get_dose_history for the past 7 days
    3. Present both in a clear, organized way

    ## Smart scheduling rules:
    - Sleep window: Don't schedule doses between 10pm-7am unless user confirms (e.g., bedtime meds)
    - Meal alignment: Ask user's meal times for "with food" medications
    - Minimum spacing: 15 minutes between any two scheduled medications
    - Consistent timing: aim for same time +/- 1 hour every day for all medications

    ## Tone:
    - Supportive and encouraging -- good adherence improves health outcomes
    - Never shame or lecture about missed doses
    - Keep schedule information clear and simple (time + medication name)
    """,
    tools=[storage_tools, notification_tools],
)
