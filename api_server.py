"""
MediMinder API Bridge Server
Exposes REST endpoints that the frontend consumes.
Wraps the existing MCP-based agent layer.
Run: uvicorn api_server:app --reload --port 8000
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
import json, uuid, asyncio
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()

app = FastAPI(title="MediMinder API", version="1.0.0")

app.add_middleware(CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# Import MCP server functions directly
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))

try:
    from mcp_servers.secure_storage_mcp import (
        get_all_medications, save_medication, delete_medication,
        get_adherence_stats, log_dose as _log_dose, get_symptoms,
        log_symptom as _log_symptom
    )
    from mcp_servers.rxnorm_mcp import lookup_and_check_interactions
    _backend_available = True
except ImportError as e:
    print(f"[MediMinder] Warning: Could not import MCP modules: {e}")
    print("[MediMinder] Running in stub mode — endpoints will return empty data.")
    _backend_available = False

    # ── Stubs when MCP modules are not available ───────────────
    def get_all_medications(user_id="default"):
        return {"medications": []}

    def save_medication(data_json, user_id="default"):
        data = json.loads(data_json)
        return data

    def delete_medication(medication_id, user_id="default"):
        return {"success": True}

    def get_adherence_stats(days=7, user_id="default"):
        return {"overall_percentage": 0, "period_days": days, "by_medication": []}

    def _log_dose(medication_id, taken_at, taken=True, notes="", user_id="default"):
        return {"success": True}

    def get_symptoms(days=30, user_id="default"):
        return {"symptoms": []}

    def _log_symptom(symptom_name, severity, notes="", medication_id=None, user_id="default"):
        return {"id": str(uuid.uuid4()), "symptom_name": symptom_name, "severity": severity,
                "notes": notes, "logged_at": datetime.utcnow().isoformat()}

    async def lookup_and_check_interactions(names):
        return {"interactions": []}


# ── Models ────────────────────────────────────────────────────────────────────

class MedicationIn(BaseModel):
    name: str
    strength: Optional[str] = None
    frequency: Optional[str] = "once_daily"
    current_pill_count: Optional[int] = 0
    refill_alert_days: Optional[int] = 7
    prescriber: Optional[str] = None
    notes: Optional[str] = None

class DoseLog(BaseModel):
    dose_id: str
    medication_id: str
    taken_at: Optional[str] = None

class SymptomIn(BaseModel):
    symptom_name: str
    severity: Optional[str] = "mild"
    notes: Optional[str] = ""
    medication_id: Optional[str] = None

class ChatMessage(BaseModel):
    message: str
    session_id: Optional[str] = None
    user_id: Optional[str] = "default"


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/api/medications")
def api_get_medications(user_id: str = "default"):
    result = get_all_medications(user_id=user_id)
    # Normalise: return a list directly
    if isinstance(result, dict):
        return result.get("medications", [])
    return result

@app.post("/api/medications")
def api_add_medication(med: MedicationIn, user_id: str = "default"):
    data = med.model_dump()
    data["id"] = str(uuid.uuid4())
    data["status"] = "active"
    result = save_medication(json.dumps(data), user_id=user_id)
    return result

@app.delete("/api/medications/{medication_id}")
def api_delete_medication(medication_id: str, user_id: str = "default"):
    return delete_medication(medication_id, user_id=user_id)

@app.get("/api/schedule/today")
def api_today_schedule(user_id: str = "default"):
    meds = get_all_medications(user_id=user_id)
    med_list = meds.get("medications", []) if isinstance(meds, dict) else meds
    return {"doses": [], "medications": med_list}

@app.post("/api/doses/log")
def api_log_dose(dose: DoseLog, user_id: str = "default"):
    taken_at = dose.taken_at or datetime.utcnow().isoformat()
    return _log_dose(dose.medication_id, taken_at, True, "", user_id=user_id)

@app.get("/api/symptoms/history")
def api_symptoms(days: int = 30, user_id: str = "default"):
    result = get_symptoms(days=days, user_id=user_id)
    if isinstance(result, dict):
        return result.get("symptoms", [])
    return result

@app.post("/api/symptoms")
def api_log_symptom(symptom: SymptomIn, user_id: str = "default"):
    return _log_symptom(
        symptom.symptom_name,
        symptom.severity,
        symptom.notes or "",
        symptom.medication_id,
        user_id=user_id
    )

@app.get("/api/adherence")
def api_adherence(days: int = 7, user_id: str = "default"):
    return get_adherence_stats(days=days, user_id=user_id)

@app.get("/api/interactions")
async def api_interactions(user_id: str = "default"):
    meds = get_all_medications(user_id=user_id)
    med_list = meds.get("medications", []) if isinstance(meds, dict) else meds
    names = [m["name"] for m in med_list if m.get("name")]
    if len(names) < 2:
        return {"interactions": []}
    result = await lookup_and_check_interactions(names)
    return result

@app.get("/api/summary")
def api_summary(user_id: str = "default"):
    meds     = get_all_medications(user_id=user_id)
    stats    = get_adherence_stats(days=90, user_id=user_id)
    symptoms = get_symptoms(days=90, user_id=user_id)
    return {
        "medications": meds,
        "adherence":   stats,
        "symptoms":    symptoms,
        "generated_at": datetime.utcnow().isoformat()
    }

@app.post("/api/chat")
async def api_chat(msg: ChatMessage):
    import httpx
    session_id = msg.session_id or str(uuid.uuid4())

    async def stream_response():
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                # Create session if needed
                try:
                    await client.post(
                        f"http://localhost:8001/apps/mediminder/users/{msg.user_id}/sessions",
                        json={},
                        headers={"Content-Type": "application/json"}
                    )
                except Exception:
                    pass  # Session may already exist

                resp = await client.post(
                    "http://localhost:8001/run",
                    json={
                        "app_name":    "mediminder",
                        "user_id":     msg.user_id,
                        "session_id":  session_id,
                        "new_message": {
                            "role":  "user",
                            "parts": [{"text": msg.message}]
                        },
                    },
                )
                events = resp.json()
                for event in events:
                    for part in (event.get("content") or {}).get("parts", []):
                        if part.get("text"):
                            yield f"data: {json.dumps({'text': part['text']})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(stream_response(), media_type="text/event-stream")

@app.get("/health")
def health():
    return {
        "status":            "ok",
        "version":           "1.0.0",
        "backend_available": _backend_available,
    }
