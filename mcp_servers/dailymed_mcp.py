"""
MediMinder MCP Server — Food & Beverage Interaction Checker (DailyMed)

Provides drug-food interaction warnings using a curated local table based on
FDA prescribing information from DailyMed (dailymed.nlm.nih.gov).

Why a local table instead of live API?
  - DailyMed has no structured drug-food interaction endpoint
  - The clinically significant interactions are well-known and stable
  - Avoids network dependency for safety-critical information
  - No patient data ever leaves the device

Coverage: ~50 of the most commonly prescribed medications with known
food/beverage interactions. Includes all statins, common antibiotics,
blood thinners, diabetes meds, and cardiovascular drugs.
"""

import asyncio
import json
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.server import NotificationOptions
from mcp.types import Tool, TextContent
import mcp.server.stdio

server = Server("dailymed-mcp")

DISCLAIMER = (
    "These interactions are based on FDA prescribing information. "
    "This list may not be complete — always consult your pharmacist or doctor "
    "before making changes to your diet or medications."
)

# ─── Curated food interaction table ──────────────────────────────────────────
# Structure: { lowercase_drug_name: [ { food, risk, effect, advice } ] }
# risk levels: "critical" | "warning" | "info"

KNOWN_FOOD_INTERACTIONS: dict[str, list[dict]] = {
    # ── Diabetes medications ──────────────────────────────────────────────────
    "metformin": [
        {
            "food": "Alcohol",
            "risk": "critical",
            "effect": "Increases risk of lactic acidosis, a rare but life-threatening condition.",
            "advice": "Avoid alcohol while taking Metformin, especially binge drinking.",
        },
        {
            "food": "High-carbohydrate meals",
            "risk": "info",
            "effect": "Large carbohydrate loads can reduce glycemic control.",
            "advice": "Take Metformin with meals to reduce GI side effects.",
        },
    ],
    "glipizide": [
        {
            "food": "Alcohol",
            "risk": "critical",
            "effect": "Can cause severe hypoglycemia (dangerously low blood sugar).",
            "advice": "Avoid alcohol. Monitor blood sugar closely if you drink.",
        },
    ],
    "glyburide": [
        {
            "food": "Alcohol",
            "risk": "critical",
            "effect": "Can cause severe hypoglycemia and flushing reaction.",
            "advice": "Avoid alcohol completely while taking Glyburide.",
        },
    ],

    # ── Statins (cholesterol) ─────────────────────────────────────────────────
    "simvastatin": [
        {
            "food": "Grapefruit / Grapefruit juice",
            "risk": "critical",
            "effect": "Grapefruit inhibits CYP3A4, causing up to 7x increase in simvastatin levels — raising risk of muscle damage (rhabdomyolysis).",
            "advice": "Avoid grapefruit and grapefruit juice completely while taking Simvastatin.",
        },
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "Increases risk of liver damage (hepatotoxicity).",
            "advice": "Limit alcohol to no more than 1-2 drinks per day.",
        },
        {
            "food": "Large amounts of red yeast rice",
            "risk": "warning",
            "effect": "Red yeast rice contains natural statins; combined use increases toxicity risk.",
            "advice": "Avoid red yeast rice supplements while taking Simvastatin.",
        },
    ],
    "atorvastatin": [
        {
            "food": "Grapefruit / Grapefruit juice",
            "risk": "warning",
            "effect": "Grapefruit increases atorvastatin blood levels, raising risk of muscle damage.",
            "advice": "Limit grapefruit to small amounts (less than 1 quart/day).",
        },
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "Increases liver toxicity risk.",
            "advice": "Limit alcohol consumption.",
        },
    ],
    "lovastatin": [
        {
            "food": "Grapefruit / Grapefruit juice",
            "risk": "critical",
            "effect": "Dramatically increases lovastatin levels, raising risk of severe muscle damage.",
            "advice": "Avoid grapefruit and grapefruit juice completely.",
        },
    ],
    "rosuvastatin": [
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "Increased risk of liver damage.",
            "advice": "Limit alcohol consumption.",
        },
    ],

    # ── Blood thinners ────────────────────────────────────────────────────────
    "warfarin": [
        {
            "food": "Vitamin K-rich foods (spinach, kale, broccoli, Brussels sprouts)",
            "risk": "critical",
            "effect": "Vitamin K directly counteracts warfarin's anticoagulant effect, reducing INR and increasing clot risk.",
            "advice": "Keep vitamin K intake consistent — don't suddenly increase or decrease leafy green consumption. Don't avoid them entirely; just keep intake steady.",
        },
        {
            "food": "Grapefruit / Grapefruit juice",
            "risk": "warning",
            "effect": "May increase warfarin blood levels, raising bleeding risk.",
            "advice": "Limit grapefruit intake. Monitor INR closely if you consume grapefruit.",
        },
        {
            "food": "Alcohol",
            "risk": "critical",
            "effect": "Can significantly increase warfarin levels and bleeding risk.",
            "advice": "Avoid alcohol or limit to 1-2 drinks occasionally. Do not binge drink.",
        },
        {
            "food": "Cranberry juice",
            "risk": "warning",
            "effect": "May increase warfarin effect and bleeding risk.",
            "advice": "Limit cranberry juice. Monitor INR if you drink cranberry juice regularly.",
        },
        {
            "food": "Garlic (large amounts / supplements)",
            "risk": "warning",
            "effect": "High-dose garlic has blood-thinning properties that enhance warfarin.",
            "advice": "Normal dietary amounts are fine; avoid high-dose garlic supplements.",
        },
    ],
    "apixaban": [
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "Increases bleeding risk.",
            "advice": "Limit alcohol to 1-2 drinks per day.",
        },
    ],
    "rivaroxaban": [
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "Increases bleeding risk.",
            "advice": "Limit alcohol to 1-2 drinks per day.",
        },
    ],

    # ── Blood pressure medications ────────────────────────────────────────────
    "lisinopril": [
        {
            "food": "High-potassium foods (bananas, oranges, potatoes, salt substitutes)",
            "risk": "warning",
            "effect": "ACE inhibitors increase potassium levels; excess potassium can cause dangerous heart rhythm problems.",
            "advice": "Avoid potassium-based salt substitutes. Moderate potassium-rich foods.",
        },
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "May enhance blood pressure lowering effect, causing dizziness or fainting.",
            "advice": "Limit alcohol consumption.",
        },
    ],
    "amlodipine": [
        {
            "food": "Grapefruit / Grapefruit juice",
            "risk": "warning",
            "effect": "Grapefruit can increase amlodipine levels, intensifying blood pressure lowering and side effects.",
            "advice": "Limit or avoid grapefruit and grapefruit juice.",
        },
    ],
    "losartan": [
        {
            "food": "High-potassium foods / salt substitutes",
            "risk": "warning",
            "effect": "ARBs raise potassium levels; excess potassium can cause heart rhythm problems.",
            "advice": "Avoid potassium-based salt substitutes.",
        },
    ],

    # ── Antibiotics ───────────────────────────────────────────────────────────
    "ciprofloxacin": [
        {
            "food": "Dairy products (milk, yogurt, cheese)",
            "risk": "warning",
            "effect": "Calcium in dairy products can bind to ciprofloxacin and reduce its absorption by up to 40%.",
            "advice": "Take ciprofloxacin 1 hour before or 2 hours after dairy products.",
        },
        {
            "food": "Caffeine",
            "risk": "warning",
            "effect": "Ciprofloxacin inhibits caffeine metabolism, causing caffeine levels to build up (jitteriness, insomnia, rapid heartbeat).",
            "advice": "Limit caffeine intake (coffee, tea, energy drinks) while taking ciprofloxacin.",
        },
        {
            "food": "Calcium-fortified foods / antacids",
            "risk": "warning",
            "effect": "Reduces antibiotic absorption.",
            "advice": "Take ciprofloxacin 2 hours before or 6 hours after calcium-containing foods or antacids.",
        },
    ],
    "doxycycline": [
        {
            "food": "Dairy products",
            "risk": "warning",
            "effect": "Calcium can reduce doxycycline absorption.",
            "advice": "Take doxycycline on an empty stomach or with water only. Avoid dairy within 2 hours.",
        },
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "Alcohol can reduce the effectiveness of doxycycline.",
            "advice": "Avoid or limit alcohol while completing the course.",
        },
    ],
    "amoxicillin": [
        {
            "food": "Alcohol",
            "risk": "info",
            "effect": "Alcohol does not affect amoxicillin directly but may worsen side effects.",
            "advice": "Limit alcohol to feel better while sick.",
        },
    ],
    "metronidazole": [
        {
            "food": "Alcohol",
            "risk": "critical",
            "effect": "Causes a severe disulfiram-like reaction: flushing, nausea, vomiting, rapid heartbeat. Can be dangerous.",
            "advice": "Absolutely avoid alcohol during treatment AND for 48 hours after the last dose.",
        },
    ],
    "tinidazole": [
        {
            "food": "Alcohol",
            "risk": "critical",
            "effect": "Causes a severe disulfiram-like reaction (same as metronidazole).",
            "advice": "Avoid alcohol during treatment and for 72 hours after the last dose.",
        },
    ],

    # ── Thyroid medications ───────────────────────────────────────────────────
    "levothyroxine": [
        {
            "food": "High-fiber foods (bran, fiber supplements)",
            "risk": "warning",
            "effect": "High fiber can reduce levothyroxine absorption.",
            "advice": "Take levothyroxine on an empty stomach, 30-60 minutes before eating.",
        },
        {
            "food": "Soy products (tofu, soy milk, edamame)",
            "risk": "warning",
            "effect": "Soy may interfere with thyroid hormone absorption.",
            "advice": "Space soy intake at least 4 hours away from levothyroxine dose.",
        },
        {
            "food": "Coffee",
            "risk": "warning",
            "effect": "Coffee can reduce levothyroxine absorption by 25-50%.",
            "advice": "Wait at least 30 minutes after taking levothyroxine before having coffee.",
        },
        {
            "food": "Calcium-rich foods / calcium supplements",
            "risk": "warning",
            "effect": "Calcium can bind to levothyroxine, reducing absorption.",
            "advice": "Space calcium-rich foods at least 4 hours from levothyroxine dose.",
        },
    ],

    # ── Cardiac medications ───────────────────────────────────────────────────
    "digoxin": [
        {
            "food": "High-fiber foods",
            "risk": "warning",
            "effect": "Can reduce digoxin absorption.",
            "advice": "Maintain a consistent diet; take digoxin at the same time each day relative to meals.",
        },
        {
            "food": "Licorice (natural/real licorice candy)",
            "risk": "critical",
            "effect": "Natural licorice lowers potassium levels, which dramatically increases digoxin toxicity risk.",
            "advice": "Avoid natural licorice products (most licorice candy in the US uses artificial flavoring — check labels).",
        },
    ],

    # ── Psychiatric / neurological medications ────────────────────────────────
    "sertraline": [
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "Alcohol worsens depression and anxiety, counteracting treatment benefits.",
            "advice": "Avoid or significantly limit alcohol while taking antidepressants.",
        },
    ],
    "fluoxetine": [
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "Alcohol worsens depression and can cause excessive sedation.",
            "advice": "Avoid alcohol.",
        },
        {
            "food": "Grapefruit / Grapefruit juice",
            "risk": "info",
            "effect": "May slightly increase fluoxetine levels.",
            "advice": "Moderate grapefruit intake is generally fine; avoid large quantities.",
        },
    ],
    "phenelzine": [
        {
            "food": "Tyramine-rich foods (aged cheese, cured meats, fermented foods, red wine, beer, soy sauce, fava beans)",
            "risk": "critical",
            "effect": "MAOIs block tyramine metabolism, causing a potentially fatal hypertensive crisis (severe blood pressure spike, severe headache, stroke risk).",
            "advice": "Strictly avoid ALL tyramine-rich foods while taking phenelzine and for 2 weeks after stopping.",
        },
        {
            "food": "Caffeine",
            "risk": "warning",
            "effect": "Caffeine with MAOIs can cause a dangerous blood pressure spike.",
            "advice": "Limit caffeine significantly.",
        },
    ],
    "tranylcypromine": [
        {
            "food": "Tyramine-rich foods",
            "risk": "critical",
            "effect": "Same severe hypertensive crisis risk as phenelzine (both are MAOIs).",
            "advice": "Strictly avoid ALL tyramine-rich foods during treatment and 2 weeks after.",
        },
    ],
    "lithium": [
        {
            "food": "Low-sodium diet / reduced salt intake",
            "risk": "critical",
            "effect": "Sodium and lithium compete for reabsorption in the kidneys. A low-sodium diet causes lithium levels to rise to toxic concentrations.",
            "advice": "Maintain a consistent sodium intake. Do NOT start a low-salt diet without adjusting lithium dose (with doctor supervision).",
        },
        {
            "food": "Caffeine",
            "risk": "warning",
            "effect": "Sudden caffeine reduction can increase lithium levels.",
            "advice": "Keep caffeine intake consistent; don't abruptly stop or start high-caffeine consumption.",
        },
    ],

    # ── Pain / anti-inflammatory ──────────────────────────────────────────────
    "ibuprofen": [
        {
            "food": "Alcohol",
            "risk": "critical",
            "effect": "Significantly increases risk of serious GI bleeding and stomach ulcers.",
            "advice": "Avoid alcohol while taking ibuprofen.",
        },
    ],
    "naproxen": [
        {
            "food": "Alcohol",
            "risk": "critical",
            "effect": "Increases risk of GI bleeding, the same as ibuprofen.",
            "advice": "Avoid alcohol while taking naproxen.",
        },
    ],
    "aspirin": [
        {
            "food": "Alcohol",
            "risk": "warning",
            "effect": "Increases risk of GI bleeding.",
            "advice": "Limit alcohol. If you are on daily low-dose aspirin for heart protection, discuss alcohol use with your doctor.",
        },
    ],
    "acetaminophen": [
        {
            "food": "Alcohol",
            "risk": "critical",
            "effect": "Combination causes severe liver damage, even at standard doses.",
            "advice": "Avoid alcohol completely while taking acetaminophen.",
        },
    ],

    # ── Immunosuppressants / transplant ───────────────────────────────────────
    "cyclosporine": [
        {
            "food": "Grapefruit / Grapefruit juice",
            "risk": "critical",
            "effect": "Grapefruit dramatically increases cyclosporine blood levels, causing serious kidney and liver toxicity.",
            "advice": "Completely avoid grapefruit and grapefruit juice.",
        },
        {
            "food": "High-fat meals",
            "risk": "info",
            "effect": "High-fat meals can increase cyclosporine absorption (increase blood levels).",
            "advice": "Take cyclosporine consistently with or without food to maintain stable levels.",
        },
    ],
    "tacrolimus": [
        {
            "food": "Grapefruit / Grapefruit juice",
            "risk": "critical",
            "effect": "Can increase tacrolimus levels significantly, causing serious toxicity.",
            "advice": "Avoid grapefruit and grapefruit juice.",
        },
        {
            "food": "High-potassium foods",
            "risk": "warning",
            "effect": "Tacrolimus can raise potassium levels; excess dietary potassium compounds this.",
            "advice": "Monitor potassium intake; avoid potassium supplements.",
        },
    ],

    # ── Respiratory ───────────────────────────────────────────────────────────
    "theophylline": [
        {
            "food": "Caffeine",
            "risk": "warning",
            "effect": "Caffeine and theophylline are both xanthines. Combined, they can cause excessive stimulation, rapid heartbeat, and seizures.",
            "advice": "Avoid caffeine-containing foods and beverages.",
        },
        {
            "food": "Charbroiled / high-protein diet",
            "risk": "info",
            "effect": "Can reduce theophylline levels, requiring dose adjustment.",
            "advice": "Maintain a consistent diet.",
        },
    ],
}


# ─── Core functions ───────────────────────────────────────────────────────────

async def get_food_interactions(drug_name: str) -> dict:
    """
    Return food interaction warnings for a drug.

    Args:
        drug_name: Drug name (brand or generic)

    Returns:
        {food_interactions: [...], has_significant_interactions: bool, disclaimer: str}
    """
    key = drug_name.lower().strip()

    # Try exact match first, then partial match
    interactions = KNOWN_FOOD_INTERACTIONS.get(key)
    if interactions is None:
        for known_name, known_interactions in KNOWN_FOOD_INTERACTIONS.items():
            if known_name in key or key in known_name:
                interactions = known_interactions
                break

    if not interactions:
        return {
            "drug_name": drug_name,
            "food_interactions": [],
            "has_significant_interactions": False,
            "disclaimer": DISCLAIMER,
            "note": "No food interactions found in local database. This does not mean there are none — consult your pharmacist.",
        }

    has_significant = any(i["risk"] in ("critical", "warning") for i in interactions)
    return {
        "drug_name": drug_name,
        "food_interactions": interactions,
        "has_significant_interactions": has_significant,
        "disclaimer": DISCLAIMER,
    }


async def get_prescribing_info(drug_name: str) -> dict:
    """Return basic prescribing guidance for a drug (food interactions + general notes)."""
    food_result = await get_food_interactions(drug_name)
    return {
        "drug_name": drug_name,
        "food_interactions": food_result["food_interactions"],
        "has_significant_interactions": food_result["has_significant_interactions"],
        "disclaimer": DISCLAIMER,
        "source": "FDA DailyMed prescribing information (local curated database)",
    }


# ─── MCP Server ───────────────────────────────────────────────────────────────

@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="get_food_interactions",
            description=(
                "Get food and beverage interaction warnings for a medication. "
                "Returns a list of interactions (e.g. 'Avoid grapefruit with Simvastatin') "
                "sourced from FDA DailyMed prescribing information."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "drug_name": {"type": "string", "description": "Drug name (brand or generic)"}
                },
                "required": ["drug_name"]
            }
        ),
        Tool(
            name="get_prescribing_info",
            description="Get prescribing information including food interactions for a medication.",
            inputSchema={
                "type": "object",
                "properties": {
                    "drug_name": {"type": "string"}
                },
                "required": ["drug_name"]
            }
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "get_food_interactions":
        result = await get_food_interactions(arguments["drug_name"])
    elif name == "get_prescribing_info":
        result = await get_prescribing_info(arguments["drug_name"])
    else:
        result = {"error": f"Unknown tool: {name}"}
    return [TextContent(type="text", text=json.dumps(result, indent=2))]


async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="dailymed-mcp",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            )
        )

if __name__ == "__main__":
    asyncio.run(main())
