"""
MediMinder Data Models — User Profile
Stores user preferences and caregiver settings.
No personally identifiable information is required.
All data is stored encrypted locally.
"""

from pydantic import BaseModel, Field
from datetime import time, datetime
from typing import Optional, List
from enum import Enum


class NotificationChannel(str, Enum):
    """How the user wants to receive notifications."""
    SYSTEM = "system"    # OS-level push notification
    SOUND = "sound"      # Audio alert
    BOTH = "both"


class ThemePreference(str, Enum):
    """UI theme preference."""
    LIGHT = "light"
    DARK = "dark"
    SYSTEM = "system"    # Follow OS preference


class CaregiverSettings(BaseModel):
    """
    Optional caregiver coordination settings.
    Only activated with explicit user opt-in.
    Only adherence summary (percentages) is shared — no medication names
    or symptom details without explicit per-field consent.
    """
    enabled: bool = False
    caregiver_name: Optional[str] = None
    caregiver_email: Optional[str] = None  # For digest emails
    digest_frequency: str = "weekly"        # "daily" or "weekly"
    share_medication_names: bool = False    # Explicit consent required
    share_symptom_logs: bool = False        # Explicit consent required
    last_digest_sent: Optional[datetime] = None


class UserProfile(BaseModel):
    """
    User profile and preferences for MediMinder.
    Note: We do not require or store name, date of birth, or other PII.
    Users may optionally set a display name for a personal touch.
    """
    # Optional display name (not used for identification)
    display_name: Optional[str] = "Friend"  # Friendly default
    
    # Lifestyle preferences (used to optimize reminder timing)
    typical_wake_time: time = time(7, 0)    # Default 7:00 AM
    typical_sleep_time: time = time(22, 0)  # Default 10:00 PM
    typical_breakfast_time: time = time(8, 0)
    typical_lunch_time: time = time(12, 30)
    typical_dinner_time: time = time(18, 30)
    
    # Notification preferences
    notification_channel: NotificationChannel = NotificationChannel.BOTH
    snooze_minutes: int = 30
    missed_dose_follow_up_hours: int = 2    # Re-alert after 2 hours if not confirmed
    
    # UI preferences
    theme: ThemePreference = ThemePreference.SYSTEM
    font_size_large: bool = True            # Default large for accessibility
    voice_input_enabled: bool = True        # Web Speech API
    
    # Caregiver coordination (opt-in)
    caregiver: CaregiverSettings = Field(default_factory=CaregiverSettings)
    
    # Profile metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_active: datetime = Field(default_factory=datetime.utcnow)
    app_version: str = "1.0.0"
