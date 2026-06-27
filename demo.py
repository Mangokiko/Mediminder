"""MediMinder live demo — exercises all MCP servers end-to-end."""

import asyncio
import json
import uuid
from datetime import datetime, timedelta

from mcp_servers.rxnorm_mcp import lookup_drug, check_interactions
from mcp_servers.dailymed_mcp import get_food_interactions
from mcp_servers.secure_storage_mcp import (
    save_medication, get_all_medications, log_dose, get_adherence_stats, log_symptom, get_symptoms
)


async def main():
    SEP = "=" * 62

    print(SEP)
    print("  MediMinder -- Live Demo")
    print(SEP)

    # ── 1. Drug lookup ────────────────────────────────────────────
    print("\n[1] NIH RxNorm: Lookup Metformin")
    r = await lookup_drug("Metformin")
    m = r["best_match"]
    print(f"    Found: {m['name']}  (RxCUI: {m['rxcui']}, type: {m['tty']})")

    print("\n[2] NIH RxNorm: Resolve brand name Glucophage -> generic")
    r2 = await lookup_drug("Glucophage")
    m2 = r2["best_match"]
    print(f"    Resolved: {m2['name']}  (RxCUI: {m2['rxcui']})")

    print("\n[3] NIH RxNorm: Lookup unknown drug (should return not-found)")
    r3 = await lookup_drug("zzzzfakemed99999")
    print(f"    Found: {r3['found']}  (graceful not-found response)")

    # ── 2. Drug-drug interaction check ───────────────────────────
    print("\n[4] NIH Interaction API: Warfarin (11289) + Aspirin (1191)")
    ix = await check_interactions(["11289", "1191"])
    print(f"    Interactions found: {len(ix['interactions'])}")
    print(f"    Has critical: {ix['has_critical']}  Has warnings: {ix['has_warnings']}")
    if ix["interactions"]:
        top = ix["interactions"][0]
        desc = top["description"][:90] + "..." if len(top["description"]) > 90 else top["description"]
        print(f"    Top [{top['severity'].upper()}]: {top['drug_a']} + {top['drug_b']}")
        print(f"      {desc}")

    print("\n[5] NIH Interaction API: 3-drug check (Metformin + Warfarin + Lisinopril)")
    ix2 = await check_interactions(["6809", "11289", "29046"])
    print(f"    Interactions found: {len(ix2['interactions'])}")

    print("\n[6] Edge case: fewer than 2 drugs -> should explain requirement")
    ix3 = await check_interactions(["6809"])
    print(f"    Message: {ix3['message']}")

    # ── 3. Food interactions ──────────────────────────────────────
    print("\n[7] DailyMed: Food interactions for Simvastatin")
    fi = await get_food_interactions("simvastatin")
    crit = [i for i in fi["food_interactions"] if i["risk"] == "critical"]
    print(f"    Total interactions: {len(fi['food_interactions'])}  Critical: {len(crit)}")
    if crit:
        print(f"    Critical -> {crit[0]['food']}")
        print(f"      {crit[0]['effect'][:80]}...")

    print("\n[8] DailyMed: Metformin + alcohol (critical warning)")
    fi2 = await get_food_interactions("Metformin")
    alcohol = [i for i in fi2["food_interactions"] if "Alcohol" in i["food"]]
    print(f"    Alcohol interaction risk: {alcohol[0]['risk'] if alcohol else 'not found'}")
    if alcohol:
        print(f"    Advice: {alcohol[0]['advice']}")

    print("\n[9] DailyMed: Unknown drug (graceful empty response)")
    fi3 = await get_food_interactions("fakedrugxyz123")
    print(f"    Interactions: {fi3['food_interactions']}  Has significant: {fi3['has_significant_interactions']}")

    # ── 4. Local database operations ─────────────────────────────
    print("\n[10] Secure Storage: Save 3 medications to local database")
    now = datetime.utcnow().isoformat()
    meds = [
        {"id": str(uuid.uuid4()), "name": "Metformin", "strength": "500mg", "rxcui": "6809",
         "frequency": "twice_daily", "status": "active", "current_pill_count": 60,
         "pills_per_dose": 1.0, "refill_alert_days": 7, "scheduled_doses": [],
         "food_interactions": [], "common_side_effects": [], "added_at": now},
        {"id": str(uuid.uuid4()), "name": "Lisinopril", "strength": "10mg", "rxcui": "29046",
         "frequency": "once_daily", "status": "active", "current_pill_count": 30,
         "pills_per_dose": 1.0, "refill_alert_days": 7, "scheduled_doses": [],
         "food_interactions": [], "common_side_effects": [], "added_at": now},
        {"id": str(uuid.uuid4()), "name": "Atorvastatin", "strength": "20mg", "rxcui": "301542",
         "frequency": "once_daily", "status": "active", "current_pill_count": 90,
         "pills_per_dose": 1.0, "refill_alert_days": 7, "scheduled_doses": [],
         "food_interactions": [], "common_side_effects": [], "added_at": now},
    ]
    for med in meds:
        result = save_medication(json.dumps(med))
        print(f"    Saved: {med['name']} {med['strength']}  (id: {result['id'][:8]}...)")

    all_meds = get_all_medications()
    print(f"    Total active medications in DB: {len(all_meds['medications'])}")

    # ── 5. Dose logging ───────────────────────────────────────────
    print("\n[11] Secure Storage: Log dose history for Metformin")
    metformin_id = meds[0]["id"]
    for i in range(7):
        dt = (datetime.utcnow() - timedelta(days=i)).isoformat()
        log_dose(metformin_id, dt, taken=True)
    log_dose(metformin_id, (datetime.utcnow() - timedelta(days=7)).isoformat(), taken=False)

    lisinopril_id = meds[1]["id"]
    for i in range(5):
        dt = (datetime.utcnow() - timedelta(days=i)).isoformat()
        log_dose(lisinopril_id, dt, taken=True)
    for i in range(5, 8):
        dt = (datetime.utcnow() - timedelta(days=i)).isoformat()
        log_dose(lisinopril_id, dt, taken=False)

    # ── 6. Adherence stats ────────────────────────────────────────
    print("\n[12] Secure Storage: Compute adherence statistics (30-day window)")
    stats = get_adherence_stats(days=30)
    for s in stats["medications"]:
        pct = s["adherence_percentage"]
        bar_len = int(pct / 10)
        bar = "#" * bar_len + "-" * (10 - bar_len)
        flag = "OK" if pct >= 80 else "LOW"
        print(f"    {s['medication_name']:<14}  {pct:5.1f}%  [{bar}]  {s['total_taken']}/{s['total_scheduled']} doses  [{flag}]")

    # ── 7. Symptom logging ────────────────────────────────────────
    print("\n[13] Secure Storage: Log symptoms")
    log_symptom("nausea", severity="mild", notes="30 min after Metformin dose", medication_id=metformin_id)
    log_symptom("headache", severity="mild", notes="mid-afternoon")
    log_symptom("dizziness", severity="moderate", notes="standing up quickly", medication_id=lisinopril_id)

    symptoms = get_symptoms(days=7)
    print(f"    Symptoms logged: {len(symptoms['symptoms'])}")
    for s in symptoms["symptoms"]:
        print(f"    - {s['symptom_name']} ({s['severity']})  note: {s['notes']}")

    print("\n" + SEP)
    print("  Demo complete! All MCP servers operational.")
    print()
    print("  To start the full agent UI:")
    print("    1. cp .env.example .env")
    print("    2. Add your GEMINI_API_KEY to .env")
    print("    3. python main.py")
    print("    4. Open http://localhost:8000 in your browser")
    print(SEP)


if __name__ == "__main__":
    asyncio.run(main())
