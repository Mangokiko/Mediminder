"""
MediMinder Security — Authentication
Manages PIN-based app authentication with lockout protection and session management.

Security properties:
 - PIN is NEVER stored — only a salted hash is stored for verification
 - Account locks after MAX_ATTEMPTS failed tries (default 5)
 - Sessions automatically expire after configurable timeout
 - PIN hash uses the same PBKDF2 function as the database key derivation
"""

import os
import json
import time
import hashlib
import secrets
from pathlib import Path
from typing import Optional
from datetime import datetime, timedelta
from dotenv import load_dotenv

from .encryption import derive_key, get_or_create_salt, MEDIMINDER_DIR

load_dotenv()

# ─── Constants ────────────────────────────────────────────────────────────────

AUTH_CONFIG_FILE = MEDIMINDER_DIR / "auth.json"   # Stores PIN hash + lockout state
MAX_ATTEMPTS = int(os.getenv("MAX_PIN_ATTEMPTS", 5))
SESSION_TIMEOUT_MINUTES = int(os.getenv("SESSION_TIMEOUT_MINUTES", 10))


class AuthManager:
    """
    Manages user authentication for MediMinder.
    
    Uses a simple PIN (4-8 digits) for authentication.
    The PIN is hashed with PBKDF2 and never stored in plaintext.
    The same PIN also derives the database encryption key.
    """

    def __init__(self):
        MEDIMINDER_DIR.mkdir(parents=True, exist_ok=True)
        self._session_key: Optional[bytes] = None    # In-memory AES key
        self._session_expires: Optional[datetime] = None
        self._load_auth_config()

    def _load_auth_config(self):
        """Load auth config (PIN hash, lockout state) from disk."""
        if AUTH_CONFIG_FILE.exists():
            with open(AUTH_CONFIG_FILE, "r") as f:
                self._config = json.load(f)
        else:
            # Fresh install — no PIN set yet
            self._config = {
                "pin_hash": None,
                "failed_attempts": 0,
                "locked_until": None,
                "setup_complete": False,
            }

    def _save_auth_config(self):
        """Persist auth config to disk."""
        MEDIMINDER_DIR.mkdir(parents=True, exist_ok=True)
        with open(AUTH_CONFIG_FILE, "w") as f:
            json.dump(self._config, f)

    @property
    def is_setup(self) -> bool:
        """True if user has completed initial PIN setup."""
        return self._config.get("setup_complete", False)

    @property
    def is_locked(self) -> bool:
        """True if account is temporarily locked due to too many failed attempts."""
        locked_until = self._config.get("locked_until")
        if locked_until is None:
            return False
        return datetime.utcnow() < datetime.fromisoformat(locked_until)

    @property
    def is_authenticated(self) -> bool:
        """True if there is an active, non-expired session."""
        if self._session_key is None or self._session_expires is None:
            return False
        return datetime.utcnow() < self._session_expires

    @property
    def session_key(self) -> Optional[bytes]:
        """Returns the current session's AES encryption key, or None if not authenticated."""
        if not self.is_authenticated:
            return None
        return self._session_key

    def setup_pin(self, pin: str) -> bool:
        """
        Sets up the initial PIN on first run.
        Hashes the PIN with PBKDF2 and stores the hash.
        
        Args:
            pin: 4-8 digit PIN string
        
        Returns:
            True if setup successful
        
        Raises:
            ValueError: If PIN format is invalid
        """
        if not pin.isdigit() or not (4 <= len(pin) <= 8):
            raise ValueError("PIN must be 4-8 digits")
        salt = get_or_create_salt()
        key = derive_key(pin, salt)
        # Store hash of the key (not the PIN itself) for verification
        pin_hash = hashlib.sha256(key).hexdigest()
        self._config.update({
            "pin_hash": pin_hash,
            "failed_attempts": 0,
            "locked_until": None,
            "setup_complete": True,
        })
        self._save_auth_config()
        # Auto-authenticate on setup
        self._start_session(key)
        return True

    def authenticate(self, pin: str) -> bool:
        """
        Verifies the PIN and starts a session if correct.
        Increments failed attempt counter and locks account after MAX_ATTEMPTS.
        
        Args:
            pin: PIN string entered by user
        
        Returns:
            True if authentication successful
        """
        if self.is_locked:
            return False
        salt = get_or_create_salt()
        key = derive_key(pin, salt)
        pin_hash = hashlib.sha256(key).hexdigest()
        if pin_hash == self._config.get("pin_hash"):
            self._config["failed_attempts"] = 0
            self._config["locked_until"] = None
            self._save_auth_config()
            self._start_session(key)
            return True
        else:
            self._config["failed_attempts"] = self._config.get("failed_attempts", 0) + 1
            if self._config["failed_attempts"] >= MAX_ATTEMPTS:
                # Lock for 15 minutes
                locked_until = datetime.utcnow() + timedelta(minutes=15)
                self._config["locked_until"] = locked_until.isoformat()
            self._save_auth_config()
            return False

    def _start_session(self, key: bytes):
        """Start an authenticated session with the given key."""
        self._session_key = key
        self._session_expires = datetime.utcnow() + timedelta(minutes=SESSION_TIMEOUT_MINUTES)

    def refresh_session(self):
        """Extend the session timeout (call on user activity)."""
        if self._session_key is not None:
            self._session_expires = datetime.utcnow() + timedelta(minutes=SESSION_TIMEOUT_MINUTES)

    def logout(self):
        """End the current session and clear the encryption key from memory."""
        self._session_key = None
        self._session_expires = None

    def failed_attempts_remaining(self) -> int:
        """Returns how many attempts remain before lockout."""
        return MAX_ATTEMPTS - self._config.get("failed_attempts", 0)
