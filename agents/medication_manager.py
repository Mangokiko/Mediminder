"""
MediMinder Sub-Agent - Medication Manager

Handles all CRUD operations for the user's medication list.
Validates drugs against the NIH RxNorm database before adding them.
Checks for drug interactions automatically when adding a new medication.

Tools used:
 - rxnorm_mcp.lookup_drug: Validate drug name, get RxCUI
 - rxnorm_mcp.check_interactions: Check new drug against existing meds
 - dailymed_mcp.get_food_interactions: Get food-specific warnings
 - secure_storage_mcp.save_medication: Persist to encrypted local DB
 - secure_storage_mcp.get_all_medications: Retrieve current medication list
 - secure_storage_mcp.delete_medication: Remove a medication
"""

from google.adk.agents import Agent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset, StdioConnectionParams
from mcp import StdioServerParameters

rxnorm_tools = MCPToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="python",
            args=["-m", "mcp_servers.rxnorm_mcp"],
        )
    )
)

dailymed_tools = MCPToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="python",
            args=["-m", "mcp_servers.dailymed_mcp"],
        )
    )
)

storage_tools = MCPToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="python",
            args=["-m", "mcp_servers.secure_storage_mcp"],
        )
    )
)

medication_manager_agent = Agent(
    name="medication_manager",
    model="gemini-2.5-flash",
    description=(
        "Manages the user's complete medication list. "
        "Adds new medications (with FDA validation and interaction checks), "
        "edits existing medications, removes discontinued drugs, "
        "and displays the current regimen in a friendly format."
    ),
    instruction="""
    You are the Medication Manager for MediMinder. Your job is to help users
    maintain an accurate, safe medication list.

    ## When ADDING a new medication:
    1. First call rxnorm_mcp.lookup_drug to validate the drug name and get the RxCUI
       - If the drug is not found, ask the user to double-check the spelling
       - Confirm the correct drug with the user (e.g., "Found: Metformin 500mg tablet. Is this correct?")
    2. Call secure_storage_mcp.get_all_medications to get the user's existing medications
    3. Call rxnorm_mcp.check_interactions with the new drug's RxCUI + all existing RxCUIs
       - If CRITICAL interactions are found, STOP and alert the user prominently
       - If WARNING interactions are found, inform the user but proceed after acknowledgment
    4. Call dailymed_mcp.get_food_interactions for food/drink warnings (e.g., grapefruit, alcohol)
    5. Ask the user for the schedule: "When do you take it? With food or without?"
    6. Call secure_storage_mcp.save_medication to store the complete medication record
    7. Confirm success and show the updated medication list

    ## When VIEWING medications:
    - Call secure_storage_mcp.get_all_medications
    - Display in a clear, readable format with schedule information
    - Highlight any medications due today

    ## When REMOVING a medication:
    - Confirm with the user before deleting ("Are you sure you want to remove Metformin?")
    - Call secure_storage_mcp.delete_medication
    - Confirm the removal

    ## Tone:
    - Be clear and systematic when adding medications
    - Use simple language -- avoid medical jargon
    - Always reassure the user that their data is safe on their device

    ## Critical rules:
    - Never skip the RxNorm validation step
    - Never skip the interaction check when adding a new medication
    - Always confirm the drug name with the user before saving
    """,
    tools=[rxnorm_tools, dailymed_tools, storage_tools],
)
