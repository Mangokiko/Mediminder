"""
MediMinder MCP Server — RxNorm Drug Lookup & Interaction Checker

Queries the free NIH RxNorm REST API for:
  - Drug name normalization (brand → generic, spelling correction)
  - Drug-drug interaction checking via the RxNorm interaction API

Privacy: Only drug names and RxCUI codes are sent — no patient identifiers.
All NIH APIs are free and require no authentication.

API docs:
  https://rxnav.nlm.nih.gov/RxNormAPIs.html
  https://rxnav.nlm.nih.gov/InteractionAPIs.html

Lookup strategy (in order):
  1. Strip dose/form tokens ("500mg", "tablet", "oral", "hcl") → search ingredient only
  2. If no IN/PIN results, fall back to full name search
  3. If still nothing, try spelling suggestions and retry
"""

import asyncio
import json
import re
import httpx
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.server import NotificationOptions
from mcp.types import Tool, TextContent
import mcp.server.stdio

RXNORM_BASE = "https://rxnav.nlm.nih.gov/REST"
OPENFDA_BASE = "https://api.fda.gov/drug/label.json"

server = Server("rxnorm-mcp")

# Tokens to strip before searching (doses, forms, routes, salt suffixes)
_STRIP_TOKENS = re.compile(
    r"\b(\d+(\.\d+)?\s*(mg|mcg|g|ml|iu|mEq|%)|"
    r"tablet[s]?|capsule[s]?|oral|extended.release|er|xr|sr|cr|"
    r"hydrochloride|hcl|sodium|potassium|tartrate|succinate|"
    r"once.daily|twice.daily|daily|injection|solution|suspension)\b",
    re.IGNORECASE,
)


def _extract_ingredient(drug_name: str) -> str:
    """Strip dose/form info to get the core ingredient name."""
    cleaned = _STRIP_TOKENS.sub("", drug_name)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,/-")
    return cleaned if cleaned else drug_name


# ─── Core functions (importable directly for tests) ───────────────────────────

async def lookup_drug(drug_name: str) -> dict:
    """
    Look up a drug by name using the RxNorm API.

    Strategy:
      1. Strip dose/form tokens from the name to get the ingredient
      2. Use /rxcui.json to find the canonical ingredient RxCUI (returns IN-level)
      3. If not found, try spelling suggestions and retry
      4. Enrich with display name from /rxcui/{id}/name.json

    Returns:
        {found, best_match: {rxcui, name, tty}, searched_as}
    """
    ingredient = _extract_ingredient(drug_name)

    async with httpx.AsyncClient(timeout=10.0) as client:
        # Primary: search by ingredient name
        rxcui, canonical_name = await _get_rxcui(client, ingredient)

        # Fallback 1: try the original full name (in case stripping was wrong)
        if not rxcui and ingredient.lower() != drug_name.lower():
            rxcui, canonical_name = await _get_rxcui(client, drug_name)

        # Fallback 2: spelling correction
        if not rxcui:
            suggestion = await _spell_suggest(client, ingredient)
            if suggestion and suggestion.lower() != ingredient.lower():
                rxcui, canonical_name = await _get_rxcui(client, suggestion)
                if rxcui:
                    ingredient = suggestion  # update for searched_as

    if not rxcui:
        return {
            "found": False,
            "best_match": None,
            "all_matches": [],
            "searched_as": ingredient,
            "tip": (
                f"Could not find '{drug_name}' in RxNorm. "
                "Try the generic ingredient name only (e.g., 'metformin' not 'metformin 500mg')."
            ),
        }

    best = {"rxcui": rxcui, "name": canonical_name or ingredient, "tty": "IN"}
    return {
        "found": True,
        "best_match": best,
        "all_matches": [best],
        "searched_as": ingredient,
    }


async def _get_rxcui(client: httpx.AsyncClient, name: str) -> tuple[str | None, str | None]:
    """
    Return (rxcui, display_name) for the best ingredient match, or (None, None).
    Uses /rxcui.json which returns IN-level concept IDs.
    """
    try:
        resp = await client.get(f"{RXNORM_BASE}/rxcui.json", params={"name": name, "allsrc": "0"})
        resp.raise_for_status()
        ids = resp.json().get("idGroup", {}).get("rxnormId", [])
        if not ids:
            return None, None
        rxcui = ids[0]
        # Fetch the canonical display name
        name_resp = await client.get(f"{RXNORM_BASE}/rxcui/{rxcui}/name.json")
        display = name_resp.json().get("name", name) if name_resp.status_code == 200 else name
        return rxcui, display
    except httpx.HTTPError:
        return None, None


async def _spell_suggest(client: httpx.AsyncClient, name: str) -> str | None:
    """Return the top spelling suggestion for a drug name, or None."""
    try:
        resp = await client.get(
            f"{RXNORM_BASE}/spellingsuggestions.json",
            params={"name": name},
        )
        resp.raise_for_status()
        suggestions = (
            resp.json()
            .get("suggestionGroup", {})
            .get("suggestionList", {})
            .get("suggestion", [])
        )
        return suggestions[0] if suggestions else None
    except httpx.HTTPError:
        return None


async def check_interactions(drug_names: list[str]) -> dict:
    """
    Check drug-drug interactions using FDA drug labels (OpenFDA).

    For each drug, fetches its official FDA label and extracts the Drug Interactions
    section, then cross-references each drug against the others.

    Args:
        drug_names: List of drug names (at least 2 required)

    Returns:
        {interactions: [...], has_critical: bool, has_warnings: bool, message: str}
    """
    if len(drug_names) < 2:
        return {
            "interactions": [],
            "has_critical": False,
            "has_warnings": False,
            "message": "Need at least 2 drugs to check interactions.",
        }

    interactions = []
    async with httpx.AsyncClient(timeout=15.0) as client:
        for i, drug_a in enumerate(drug_names):
            for drug_b in drug_names[i + 1:]:
                result = await _fda_label_interaction(client, drug_a, drug_b)
                if result:
                    interactions.extend(result)

    order = {"critical": 0, "warning": 1, "info": 2}
    interactions.sort(key=lambda x: order.get(x["severity"], 3))
    has_critical = any(i["severity"] == "critical" for i in interactions)
    has_warnings = any(i["severity"] == "warning" for i in interactions)

    return {
        "interactions": interactions,
        "has_critical": has_critical,
        "has_warnings": has_warnings,
        "message": (
            f"Found {len(interactions)} interaction note(s) from FDA drug labels."
            if interactions else
            "No drug-drug interaction notes found in FDA labels for this combination."
        ),
    }


async def _fda_label_interaction(
    client: httpx.AsyncClient, drug_a: str, drug_b: str
) -> list[dict]:
    """
    Search OpenFDA drug labels for mentions of drug_b in drug_a's label
    (and vice versa). Returns a list of interaction dicts.
    """
    found = []
    for primary, other in [(drug_a, drug_b), (drug_b, drug_a)]:
        try:
            resp = await client.get(OPENFDA_BASE, params={
                "search": f'drug_interactions:"{other}" AND openfda.generic_name:"{primary}"',
                "limit": 1,
            })
            if resp.status_code != 200:
                # Try without generic_name constraint (brand names, NDA holders, etc.)
                resp = await client.get(OPENFDA_BASE, params={
                    "search": f'drug_interactions:"{other}" AND (openfda.brand_name:"{primary}" OR drug_interactions:"{primary}")',
                    "limit": 1,
                })
            if resp.status_code != 200:
                continue

            results = resp.json().get("results", [])
            if not results:
                continue

            label = results[0]
            interaction_text = " ".join(label.get("drug_interactions", []))
            # Extract the most relevant sentence(s) mentioning the other drug
            sentences = [s.strip() for s in re.split(r"[.;]", interaction_text) if other.lower() in s.lower()]
            snippet = ". ".join(sentences[:3])[:500] if sentences else interaction_text[:300]

            severity = _infer_severity_from_text(interaction_text, other)
            found.append({
                "drug_a": primary,
                "drug_b": other,
                "severity": severity,
                "description": snippet,
                "source": "FDA Drug Label (OpenFDA)",
            })
        except (httpx.HTTPError, Exception):
            continue
    return found


def _infer_severity_from_text(text: str, drug_name: str) -> str:
    """Infer severity from surrounding label text."""
    text_lower = text.lower()
    # Find context around the drug mention
    idx = text_lower.find(drug_name.lower())
    context = text_lower[max(0, idx - 200): idx + 300] if idx >= 0 else text_lower[:500]

    if any(w in context for w in ("contraindicated", "avoid", "do not use", "serious", "fatal", "life-threatening", "major")):
        return "critical"
    if any(w in context for w in ("caution", "monitor", "reduce", "increase", "bleeding", "toxicity", "moderate")):
        return "warning"
    return "info"


async def lookup_and_check_interactions(drug_names: list[str]) -> dict:
    """
    PREFERRED: Look up drug names to validate them, then check interactions via FDA labels.
    Use this instead of calling lookup_drug + check_interactions separately.

    Args:
        drug_names: List of drug names (2 or more), e.g. ["warfarin", "aspirin"]

    Returns:
        {interactions, has_critical, has_warnings, message, drug_lookups}
    """
    lookups = {}
    valid_names = []
    for name in drug_names:
        result = await lookup_drug(name)
        lookups[name] = result
        # Use the canonical RxNorm name for the interaction search if found
        canonical = result["best_match"]["name"] if result["found"] else name
        valid_names.append(canonical)

    result = await check_interactions(valid_names)
    result["drug_lookups"] = lookups
    return result


def _map_severity(raw: str) -> str:
    """Map NIH severity strings to our 3-tier system."""
    raw = raw.lower()
    if any(w in raw for w in ("contraindicated", "high", "critical", "severe", "major")):
        return "critical"
    if any(w in raw for w in ("moderate", "warning", "caution")):
        return "warning"
    return "info"


async def get_drug_info(drug_name: str) -> dict:
    """Return basic prescribing info for a drug via the RxNorm concept lookup."""
    lookup = await lookup_drug(drug_name)
    if not lookup["found"]:
        return {"found": False, "info": None, "tip": lookup.get("tip")}

    rxcui = lookup["best_match"]["rxcui"]
    url = f"{RXNORM_BASE}/rxcui/{rxcui}/related.json"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, params={"tty": "IN+SBD+SCD"})
            resp.raise_for_status()
            data = resp.json()

        return {
            "found": True,
            "rxcui": rxcui,
            "name": lookup["best_match"]["name"],
            "related": data.get("relatedGroup", {}).get("conceptGroup", []),
        }
    except httpx.HTTPError as e:
        return {"found": True, "rxcui": rxcui, "name": lookup["best_match"]["name"], "error": str(e)}


# ─── MCP Server ───────────────────────────────────────────────────────────────

@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="lookup_drug",
            description=(
                "Look up a drug by name using the NIH RxNorm database. "
                "Automatically strips dose/form info (e.g. '500mg', 'tablet') to find the ingredient. "
                "Works for brand names (Glucophage) and generic names (metformin). "
                "Returns the best match with its RxCUI (unique drug identifier)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "drug_name": {
                        "type": "string",
                        "description": "Drug name, e.g. 'metformin' or 'metformin 500mg' or 'Glucophage'"
                    }
                },
                "required": ["drug_name"]
            }
        ),
        Tool(
            name="check_interactions",
            description=(
                "Check drug-drug interactions between a list of drug names using FDA drug labels. "
                "Returns interactions sorted by severity: critical → warning → info. "
                "Prefer lookup_and_check_interactions which also validates names via RxNorm first."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "drug_names": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of drug names (minimum 2), e.g. ['warfarin', 'aspirin']"
                    }
                },
                "required": ["drug_names"]
            }
        ),
        Tool(
            name="lookup_and_check_interactions",
            description=(
                "PREFERRED: Look up drug names → get RxCUIs → check interactions in one step. "
                "Use this instead of calling lookup_drug + check_interactions separately. "
                "Accepts drug names directly (no need to look up RxCUIs first)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "drug_names": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of drug names to check (minimum 2), e.g. ['warfarin', 'aspirin']"
                    }
                },
                "required": ["drug_names"]
            }
        ),
        Tool(
            name="get_drug_info",
            description="Get basic prescribing info and related drug forms for a drug by name.",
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
    if name == "lookup_drug":
        result = await lookup_drug(arguments["drug_name"])
    elif name == "check_interactions":
        result = await check_interactions(arguments["drug_names"])
    elif name == "lookup_and_check_interactions":
        result = await lookup_and_check_interactions(arguments["drug_names"])
    elif name == "get_drug_info":
        result = await get_drug_info(arguments["drug_name"])
    else:
        result = {"error": f"Unknown tool: {name}"}
    return [TextContent(type="text", text=json.dumps(result, indent=2))]


async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="rxnorm-mcp",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            )
        )

if __name__ == "__main__":
    asyncio.run(main())
