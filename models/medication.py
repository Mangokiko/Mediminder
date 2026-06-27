"""
MediMinder Data Models — Medication
Defines all data structures for medication management.
All models are Pydantic-based for validation and serialization.
"""

from pydantic import BaseModel, Field, validator
from datetime import datetime, time
from typing import Optional, List
from enum import Enum
import uuid


class FrequencyUnit(str, Enum):
    """How often a medication is taken."""
    DAILY = "daily"
    TWICE_DAILY = "twice_daily"
    THREE_TIMES_DAILY = "three_times_daily"
    FOUR_TIMES_DAILY = "four_times_daily"
    EVERY_OTHER_DAY = "every_other_day"
    WEEKLY = "weekly"
    AS_NEEDED = "as_needed"
    CUSTOM = "custom"


class WithFoodRequirement(str, Enum):
    """Food requirement for taking the medication."""
    WITH_FOOD = "with_food"
    WITHOUT_FOOD = "without_food"
    NO_RESTRICTION = "no_restriction"
    WITH_WATER = "with_water"


class MedicationStatus(str, Enum):
    """Whether the medication is currently active."""
    ACTIVE = "active"
    PAUSED = "paused"
    DISCONTINUED = "discontinued"


class InteractionSeverity(str, Enum):
    """Severity level of a drug interaction."""
    CRITICAL = "critical"   # Do not take without doctor approval
    WARNING = "warning"     # Use caution, discuss with doctor
    INFO = "info"           # Be aware, monitor for effects


class DrugInteraction(BaseModel):
    """Represents a known interaction between two drugs."""
    drug_a_rxcui: str
    drug_a_name: str
    drug_b_rxcui: str
    drug_b_name: str
    severity: InteractionSeverity
    description: str
    recommendation: str


class ScheduledDose(BaseModel):
    """A single scheduled dose time."""
    dose_time: time                          # Time of day for the dose
    dose_amount: float                       # Amount (e.g., 1.0 tablet, 0.5 ml)
    with_food: WithFoodRequirement = WithFoodRequirement.NO_RESTRICTION
    notes: Optional[str] = None              # Special instructions


class MedicationRecord(BaseModel):
    """Complete record of a medication in the user's regimen."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str                                # Common name (e.g., "Metformin")
    generic_name: Optional[str] = None      # Generic/scientific name
    brand_name: Optional[str] = None        # Brand name (e.g., "Glucophage")
    rxcui: Optional[str] = None             # NIH RxNorm concept ID
    strength: str                            # e.g., "500mg", "10mg/5ml"
    dosage_form: Optional[str] = None       # e.g., "tablet", "capsule", "liquid"
    drug_class: Optional[str] = None        # e.g., "biguanide", "ACE inhibitor"
    
    # Prescriber information
    prescriber: Optional[str] = None        # Doctor's name
    pharmacy: Optional[str] = None          # Pharmacy name
    rx_number: Optional[str] = None         # Prescription number
    
    # Schedule
    frequency: FrequencyUnit = FrequencyUnit.DAILY
    scheduled_doses: List[ScheduledDose] = []
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None      # None = indefinite
    
    # Refill tracking
    current_pill_count: Optional[int] = None
    pills_per_dose: float = 1.0
    refill_alert_days: int = 7              # Alert when this many days of supply remain
    
    # Metadata
    status: MedicationStatus = MedicationStatus.ACTIVE
    added_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    notes: Optional[str] = None
    
    # Cached drug info (from NIH APIs, refreshed periodically)
    food_interactions: List[str] = []
    common_side_effects: List[str] = []
    storage_instructions: Optional[str] = None

    def days_of_supply_remaining(self) -> Optional[int]:
        """Calculate remaining days of supply based on pill count and schedule."""
        if self.current_pill_count is None:
            return None
        doses_per_day = len(self.scheduled_doses) if self.scheduled_doses else 1
        daily_pill_usage = doses_per_day * self.pills_per_dose
        if daily_pill_usage == 0:
            return None
        return int(self.current_pill_count / daily_pill_usage)

    def needs_refill_alert(self) -> bool:
        """Return True if a refill alert should be triggered."""
        days_remaining = self.days_of_supply_remaining()
        if days_remaining is None:
            return False
        return days_remaining <= self.refill_alert_days


class DoseLog(BaseModel):
    """Records a single dose event (taken or missed)."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    medication_id: str
    scheduled_time: datetime               # When it was supposed to be taken
    logged_time: datetime = Field(default_factory=datetime.utcnow)  # When logged
    taken: bool                            # True = taken, False = missed/skipped
    notes: Optional[str] = None           # e.g., "Felt nauseous after"
    delayed_minutes: Optional[int] = None  # How late the dose was taken


class AdherenceStats(BaseModel):
    """Adherence statistics for a medication over a period."""
    medication_id: str
    medication_name: str
    period_days: int
    total_scheduled: int
    total_taken: int
    total_missed: int
    adherence_percentage: float
    avg_delay_minutes: Optional[float] = None
    streak_days: int = 0                   # Current consecutive days with full adherence
