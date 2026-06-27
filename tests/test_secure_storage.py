"""
MediMinder Tests — Encrypted Local Storage
Tests the AES-256 encrypted SQLite database operations.
Uses an in-memory database for testing (no encryption key required in CI).
"""

import pytest
import json
import uuid
from datetime import datetime, timedelta
from unittest.mock import patch


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def use_test_db(tmp_path, monkeypatch):
    """
    Redirect all database operations to a temp directory for testing.
    This ensures tests don't touch the production database.
    """
    import mcp_servers.secure_storage_mcp as storage
    test_db_path = tmp_path / "test_vault.db"
    monkeypatch.setattr(storage, "DB_PATH", test_db_path)
    monkeypatch.setattr(storage, "ENCRYPTION_AVAILABLE", False)  # Plain SQLite in tests
    monkeypatch.setattr(storage, "_db_key", None)
    yield


def make_test_medication(name="Metformin", strength="500mg") -> dict:
    """Helper: create a test medication dict."""
    return {
        "id": str(uuid.uuid4()),
        "name": name,
        "strength": strength,
        "rxcui": "6809",
        "frequency": "twice_daily",
        "status": "active",
        "current_pill_count": 60,
        "pills_per_dose": 1.0,
        "refill_alert_days": 7,
        "scheduled_doses": [],
        "food_interactions": [],
        "common_side_effects": [],
        "added_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
    }


# ─── Medication CRUD Tests ────────────────────────────────────────────────────

class TestMedicationCRUD:
    """Tests for medication save/retrieve/delete operations."""

    def test_save_and_retrieve_medication(self):
        """Saved medication should be retrievable."""
        from mcp_servers.secure_storage_mcp import save_medication, get_all_medications
        med = make_test_medication("Metformin")
        result = save_medication(json.dumps(med))
        assert result["success"] is True
        assert result["id"] == med["id"]

        meds = get_all_medications()
        assert len(meds["medications"]) == 1
        assert meds["medications"][0]["name"] == "Metformin"

    def test_save_multiple_medications(self):
        """Should store and retrieve multiple medications."""
        from mcp_servers.secure_storage_mcp import save_medication, get_all_medications
        for name in ["Metformin", "Lisinopril", "Atorvastatin"]:
            save_medication(json.dumps(make_test_medication(name)))

        meds = get_all_medications()
        names = [m["name"] for m in meds["medications"]]
        assert "Metformin" in names
        assert "Lisinopril" in names
        assert "Atorvastatin" in names
        assert len(meds["medications"]) == 3

    def test_delete_medication(self):
        """Deleted medication should not appear in get_all_medications."""
        from mcp_servers.secure_storage_mcp import save_medication, get_all_medications, delete_medication
        med = make_test_medication("Metformin")
        save_medication(json.dumps(med))
        assert len(get_all_medications()["medications"]) == 1

        delete_medication(med["id"])
        assert len(get_all_medications()["medications"]) == 0

    def test_update_medication(self):
        """Saving a medication with the same ID should update it."""
        from mcp_servers.secure_storage_mcp import save_medication, get_all_medications
        med = make_test_medication("Metformin", "500mg")
        save_medication(json.dumps(med))

        # Update strength
        med["strength"] = "1000mg"
        save_medication(json.dumps(med))

        meds = get_all_medications()
        assert len(meds["medications"]) == 1  # Still just one
        assert meds["medications"][0]["strength"] == "1000mg"

    def test_only_active_medications_returned(self):
        """Discontinued medications should not appear in the active list."""
        from mcp_servers.secure_storage_mcp import save_medication, get_all_medications
        active_med = make_test_medication("Metformin")
        discontinued_med = make_test_medication("OldDrug")
        discontinued_med["status"] = "discontinued"

        save_medication(json.dumps(active_med))
        save_medication(json.dumps(discontinued_med))

        meds = get_all_medications()
        names = [m["name"] for m in meds["medications"]]
        assert "Metformin" in names
        assert "OldDrug" not in names  # Discontinued should be excluded


# ─── Dose Logging Tests ───────────────────────────────────────────────────────

class TestDoseLogging:
    """Tests for dose log recording and retrieval."""

    def test_log_taken_dose(self):
        """Should record a taken dose successfully."""
        from mcp_servers.secure_storage_mcp import save_medication, log_dose, get_dose_history
        med = make_test_medication("Metformin")
        save_medication(json.dumps(med))

        scheduled = datetime.utcnow().isoformat()
        result = log_dose(med["id"], scheduled, taken=True, notes="Took with breakfast")
        assert result["success"] is True

        history = get_dose_history(med["id"], days=1)
        assert len(history["dose_logs"]) == 1
        assert history["dose_logs"][0]["taken"] is True

    def test_log_missed_dose(self):
        """Should record a missed dose with taken=False."""
        from mcp_servers.secure_storage_mcp import save_medication, log_dose, get_dose_history
        med = make_test_medication("Lisinopril")
        save_medication(json.dumps(med))

        result = log_dose(med["id"], datetime.utcnow().isoformat(), taken=False)
        assert result["success"] is True

        history = get_dose_history(med["id"], days=1)
        assert history["dose_logs"][0]["taken"] is False

    def test_dose_history_date_filter(self):
        """Dose history should only return logs within the specified date range."""
        from mcp_servers.secure_storage_mcp import save_medication, log_dose, get_dose_history
        med = make_test_medication("Metformin")
        save_medication(json.dumps(med))

        # Log a dose 10 days ago
        old_date = (datetime.utcnow() - timedelta(days=10)).isoformat()
        log_dose(med["id"], old_date, taken=True)

        # Log a dose today
        log_dose(med["id"], datetime.utcnow().isoformat(), taken=True)

        # Only fetch last 7 days — should return only today's dose
        history = get_dose_history(med["id"], days=7)
        assert len(history["dose_logs"]) == 1


# ─── Adherence Stats Tests ────────────────────────────────────────────────────

class TestAdherenceStats:
    """Tests for adherence calculation accuracy."""

    def test_100_percent_adherence(self):
        """100% adherence when all doses are taken."""
        from mcp_servers.secure_storage_mcp import save_medication, log_dose, get_adherence_stats
        med = make_test_medication("Metformin")
        save_medication(json.dumps(med))

        for i in range(7):
            log_dose(med["id"], (datetime.utcnow() - timedelta(days=i)).isoformat(), taken=True)

        stats = get_adherence_stats(days=30)
        med_stat = next((s for s in stats["medications"] if s["medication_name"] == "Metformin"), None)
        assert med_stat is not None
        assert med_stat["adherence_percentage"] == 100.0

    def test_partial_adherence(self):
        """Should calculate correct percentage for mixed taken/missed doses."""
        from mcp_servers.secure_storage_mcp import save_medication, log_dose, get_adherence_stats
        med = make_test_medication("Lisinopril")
        save_medication(json.dumps(med))

        # 3 taken, 1 missed = 75%
        for i in range(3):
            log_dose(med["id"], (datetime.utcnow() - timedelta(days=i)).isoformat(), taken=True)
        log_dose(med["id"], (datetime.utcnow() - timedelta(days=4)).isoformat(), taken=False)

        stats = get_adherence_stats(days=30)
        med_stat = next((s for s in stats["medications"] if s["medication_name"] == "Lisinopril"), None)
        assert med_stat is not None
        assert med_stat["adherence_percentage"] == 75.0
