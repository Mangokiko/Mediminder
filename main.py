"""
MediMinder — Application Entry Point

Starts the MediMinder agent server using Google ADK.
Handles startup authentication, database initialization, and launching
the web-based UI that connects to the ADK agent backend.

Usage:
  python main.py                  # Start with default settings
  python main.py --port 8080      # Custom port
  python main.py --no-browser     # Don't auto-open browser

Security startup sequence:
  1. Check if PIN is set up (first run → setup wizard)
  2. Authenticate user with PIN
  3. Derive database encryption key from PIN
  4. Initialize encrypted database connection
  5. Start ADK agent server
  6. Launch web UI
"""

import argparse
import os
import sys
import webbrowser
import threading
import time
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Validate required environment variables before starting
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    print("[X] ERROR: GEMINI_API_KEY not found in environment.")
    print("   Create a .env file from .env.example and add your Gemini API key.")
    print("   Get a key at: https://aistudio.google.com/app/apikey")
    sys.exit(1)

# Set the API key for Google ADK
os.environ["GOOGLE_API_KEY"] = GEMINI_API_KEY

from google.adk.cli.fast_api import get_fast_api_app
from security.auth import AuthManager
from security.encryption import get_database_key_hex
from mcp_servers.secure_storage_mcp import set_database_key

# ─── Constants ────────────────────────────────────────────────────────────────

DEFAULT_PORT = 8000
FRONTEND_URL = f"http://localhost:{DEFAULT_PORT}"
APP_NAME = "MediMinder"
APP_VERSION = "1.0.0"


def print_banner():
    """Print the MediMinder startup banner."""
    print(f"""
+----------------------------------------------------------+
|                                                          |
|   [MED]  MediMinder v{APP_VERSION}                             |
|          Your Personal Medication Concierge              |
|                                                          |
|   [LOCK] Privacy-first: All data stays on your device   |
|   [AI]   Powered by Google ADK + Gemini                 |
|                                                          |
+----------------------------------------------------------+
""")


def setup_wizard(auth: AuthManager) -> str:
    """
    First-run setup wizard.
    Creates a PIN and initializes the encrypted database.
    Returns the PIN for key derivation.
    """
    print("\n[NEW] Welcome to MediMinder! Let's set up your secure PIN.\n")
    print("Your PIN protects all your health data with AES-256 encryption.")
    print("Choose a 4-8 digit PIN you'll remember.\n")

    while True:
        pin = input("Enter your new PIN (4-8 digits): ").strip()
        if not pin.isdigit() or not (4 <= len(pin) <= 8):
            print("[X] PIN must be 4-8 digits. Please try again.")
            continue
        confirm = input("Confirm your PIN: ").strip()
        if pin != confirm:
            print("[X] PINs don't match. Please try again.\n")
            continue
        auth.setup_pin(pin)
        print(f"\n[OK] PIN set up successfully!")
        print("[LOCK] Your medication database has been encrypted with your PIN.\n")
        return pin


def authenticate(auth: AuthManager) -> str:
    """
    Prompts for PIN and authenticates the user.
    Returns the PIN for key derivation after successful auth.
    """
    print("\n[LOCK] MediMinder is locked. Please enter your PIN to continue.\n")
    while True:
        if auth.is_locked:
            print("[BLOCKED] Too many failed attempts. Account locked for 15 minutes.")
            print("   Please try again later.")
            sys.exit(1)

        remaining = auth.failed_attempts_remaining()
        if remaining < 3:
            print(f"[WARN]  Warning: {remaining} attempt(s) remaining before lockout.")

        pin = input("Enter your PIN: ").strip()
        if auth.authenticate(pin):
            print("[OK] Authenticated successfully!\n")
            return pin
        else:
            print(f"[X] Incorrect PIN. {auth.failed_attempts_remaining()} attempt(s) remaining.\n")


def main():
    """Main entry point for MediMinder."""
    parser = argparse.ArgumentParser(description="MediMinder - AI Medication Concierge")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Server port")
    parser.add_argument("--no-browser", action="store_true", help="Don't auto-open browser")
    parser.add_argument("--pin", type=str, default=None, help="PIN for demo/automated launch")
    args = parser.parse_args()

    print_banner()

    # ─── Step 1: Authentication ────────────────────────────────────────────────
    auth = AuthManager()

    # Support --pin flag or MEDIMINDER_PIN env var for automated/demo launches
    auto_pin = args.pin or os.getenv("MEDIMINDER_PIN")

    if auto_pin:
        if not auth.is_setup:
            auth.setup_pin(auto_pin)
            print(f"[Demo] PIN set to: {auto_pin}")
        pin = auto_pin
        print("[Demo] Authenticated with provided PIN.\n")
    elif not auth.is_setup:
        # First run — guide user through PIN setup
        pin = setup_wizard(auth)
    else:
        # Returning user — authenticate with existing PIN
        pin = authenticate(auth)

    # ─── Step 2: Initialize Encrypted Database ────────────────────────────────
    print("Initializing encrypted medication database...")
    db_key_hex = get_database_key_hex(pin)
    set_database_key(db_key_hex)
    # Clear PIN from memory after key derivation
    pin = None
    print("Database ready.\n")

    # ─── Step 3: Start ADK Agent Server ───────────────────────────────────────
    print(f"Starting MediMinder agent (Gemini 2.5 Flash)...")
    print(f"Interface: http://localhost:{args.port}")
    print(f"\nTip: Open http://localhost:{args.port} in your browser to start chatting.")
    print("   Press Ctrl+C to stop MediMinder.\n")

    # Auto-open browser after 2 seconds (give server time to start)
    if not args.no_browser:
        def open_browser():
            time.sleep(2)
            webbrowser.open(f"http://localhost:{args.port}")
        threading.Thread(target=open_browser, daemon=True).start()

    # Import and run ADK app
    # The root_agent is imported here (after key setup) to avoid circular imports
    from agents.orchestrator import root_agent
    app = get_fast_api_app(
        agents_dir=str(Path(__file__).parent),
        session_service_uri=None,
        allow_origins=["http://localhost:3000", f"http://localhost:{args.port}"],
        web=True,
    )

    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
