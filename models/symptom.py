"""
MediMinder Data Models — Symptoms
Defines data structures for symptom tracking and health logs.
All symptom data is stored locally only — never transmitted externally.
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List
from enum import Enum
import uuid


class SymptomSeverity(str, Enum):
    """Self-reported severity of a symptom."""
    MILD = "mild"         # Noticeable but not limiting
    MODERATE = "moderate" # Limiting daily activities
    SEVERE = "severe"     # Very limiting, consider calling doctor
    CRITICAL = "critical" # Call 911 / emergency services


class SymptomCategory(str, Enum):
    """Category to help identify potential drug-related symptoms."""
    GASTROINTESTINAL = "gastrointestinal"   # Nausea, vomiting, stomach pain
    CARDIOVASCULAR = "cardiovascular"       # Heart palpitations, chest pain
    NEUROLOGICAL = "neurological"           # Headache, dizziness, confusion
    DERMATOLOGICAL = "dermatological"       # Rash, itching, hives
    MUSCULOSKELETAL = "musculoskeletal"     # Muscle pain, weakness, cramps
    RESPIRATORY = "respiratory"             # Shortness of breath, cough
    GENERAL = "general"                     # Fatigue, fever, chills
    OTHER = "other"


class SymptomRecord(BaseModel):
    """A single symptom log entry."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    logged_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Symptom details
    symptom_name: str                       # e.g., "nausea", "dizziness"
    category: SymptomCategory = SymptomCategory.GENERAL
    severity: SymptomSeverity
    description: Optional[str] = None      # Free-text description
    
    # Context — helps identify if medication-related
    related_medication_ids: List[str] = [] # Which meds might be causing this
    minutes_after_dose: Optional[int] = None  # How long after a dose it appeared
    
    # Duration
    duration_minutes: Optional[int] = None  # How long the symptom lasted
    resolved: bool = False
    resolved_at: Optional[datetime] = None
    
    # Emergency flag
    flagged_for_doctor: bool = False
    notes: Optional[str] = None


class SymptomTrend(BaseModel):
    """Aggregated trend data for a symptom over time."""
    symptom_name: str
    occurrences_last_7_days: int
    occurrences_last_30_days: int
    avg_severity: str
    most_common_time_of_day: Optional[str] = None  # e.g., "morning", "evening"
    likely_related_medication: Optional[str] = None
    recommendation: Optional[str] = None  # e.g., "Consider discussing with doctor"
