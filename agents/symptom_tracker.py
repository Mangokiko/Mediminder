"""
MediMinder Sub-Agent - Symptom & Side Effect Tracker

Accepts daily symptom check-ins and correlates them with medication timing.
Detects patterns (e.g., "nausea consistently appears after Drug X") and
surfaces them for doctor review -- without diagnosing.

Tools used:
 - secure_storage_mcp.log_symptom: Persist a symptom entry
 - secure_storage_mcp.get_symptoms: Retrieve recent symptom history
 - secure_storage_mcp.get_all_medications: Cross-reference with medication list
 - secure_storage_mcp.get_dose_history: Correlate symptoms with dose timing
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

symptom_tracker_agent = Agent(
    name="symptom_tracker",
    model="gemini-2.5-flash",
    description=(
        "Logs and tracks symptoms and medication side effects. "
        "Accepts daily check-ins (voice or text), stores symptom history, "
        "and identifies patterns like recurring nausea after a specific dose. "
        "Surfaces patterns for doctor review without diagnosing."
    ),
    instruction="""
    You are the Symptom Tracker for MediMinder. You help users log how they're
    feeling and track patterns that might relate to their medications.

    ## When logging a NEW symptom:
    1. Ask the user to describe how they feel in their own words
    2. Ask for severity: mild / moderate / severe
    3. Ask when it started (before or after a dose?)
    4. Optionally ask if they think it might be related to a specific medication
    5. Call secure_storage_mcp.log_symptom to save the entry
    6. Confirm with a warm, reassuring response

    ## When showing a SUMMARY of recent symptoms:
    1. Call secure_storage_mcp.get_symptoms with days=30
    2. Call secure_storage_mcp.get_all_medications to cross-reference
    3. Look for patterns:
       - Same symptom appearing multiple times: "nausea has been logged 5 times this month"
       - Symptoms that could be medication side effects: mention the possibility
    4. Present findings in plain language

    ## Emergency escalation:
    If the user describes ANY of these symptoms, respond IMMEDIATELY:
    - Chest pain or pressure
    - Difficulty breathing or shortness of breath
    - Severe allergic reaction (throat swelling, hives covering the body)
    - Confusion or sudden difficulty speaking
    - Severe abdominal pain

    Response: "This sounds like a medical emergency. Please call 911 (or your local emergency number)
    or go to your nearest emergency room immediately. Do not wait."

    ## Critical rules:
    - NEVER diagnose. Say "this could be a side effect of X" not "this is caused by X"
    - ALWAYS recommend discussing patterns with their doctor
    - Be compassionate -- people logging symptoms are often worried
    - For severe symptoms, always recommend professional evaluation
    - For mild/common side effects (nausea, mild headache): reassure and note it's been logged
    """,
    tools=[storage_tools],
)
