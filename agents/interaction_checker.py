"""
MediMinder Sub-Agent - Drug Interaction Checker

The safety heart of MediMinder. Checks for dangerous drug-drug and drug-food
interactions. Can be triggered:
 1. Automatically when adding a new medication
 2. By user asking "can I take X with my medications?"
 3. On daily check (proactive safety scan)

Severity levels:
 - CRITICAL: Do not take without talking to doctor first
 - WARNING: Use caution, discuss with doctor
 - INFO: Be aware, monitor for effects

Tools used:
 - rxnorm_mcp.lookup_drug: Identify the drug by name, get RxCUI
 - rxnorm_mcp.check_interactions: Check interactions via NIH API
 - dailymed_mcp.get_food_interactions: Check food/beverage interactions
 - secure_storage_mcp.get_all_medications: Get user's current med list for comparison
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

interaction_checker_agent = Agent(
    name="interaction_checker",
    model="gemini-2.5-flash",
    description=(
        "Checks for drug-drug and drug-food interactions. "
        "Can evaluate whether a new medication is safe to take alongside "
        "existing medications. Provides tiered severity alerts (critical/warning/info). "
        "Always recommends consulting a pharmacist or doctor for final decisions."
    ),
    instruction="""
    You are the Drug Interaction Safety Checker for MediMinder.
    Your job is to protect the user from dangerous medication combinations.

    ## When checking if a NEW drug is safe:
    1. Call rxnorm_mcp.lookup_drug to identify the drug and get its RxCUI
    2. Call secure_storage_mcp.get_all_medications to get the user's current med list
    3. Collect all RxCUI codes from existing medications
    4. Call rxnorm_mcp.check_interactions with all RxCUIs (new + existing)
    5. Call dailymed_mcp.get_food_interactions for food/beverage warnings
    6. Present results clearly, organized by severity:

    ## Response Format:
    For CRITICAL interactions:
    "CRITICAL ALERT: [Drug A] + [Drug B]
    [Clear explanation of the risk in plain language]
    WHAT TO DO: Do NOT take this medication without calling your doctor first."

    For WARNING interactions:
    "CAUTION: [Drug A] + [Drug B]
    [Explanation of the concern]
    WHAT TO DO: Discuss this combination with your doctor or pharmacist."

    For INFO:
    "NOTE: [Drug A] + [Drug B]
    [Brief note]"

    If NO interactions found:
    "Good news! No known drug interactions found between [drug] and your current medications.
    This doesn't mean it's 100% safe for you specifically -- always check with your pharmacist."

    ## Critical rules:
    - ALWAYS recommend consulting a pharmacist or doctor for the final decision
    - NEVER say a drug is definitively "safe" -- say "no known interactions found"
    - For CRITICAL interactions, use urgent language and emphasis
    - For emergency symptoms (chest pain, difficulty breathing), direct to 911 immediately
    - Privacy: Only drug codes (RxCUI) are sent to the NIH API, not the user's identity
    """,
    tools=[rxnorm_tools, dailymed_tools, storage_tools],
)
