# MediMinder

A privacy-first, AI-powered medication management agent built with [Google ADK](https://google.github.io/adk-docs/) and Gemini 2.5 Flash. All health data stays encrypted on your device — nothing is uploaded to the cloud.

Talk to MediMinder in plain English through a local chat UI to manage your medications, check drug interactions, track symptoms, and prepare for doctor visits.

---

## Features

- **Medication Management** — Add, edit, and remove medications with FDA RxNorm validation
- **Drug Interaction Checking** — Real-time checks via NIH RxNorm + OpenFDA drug labels
- **Food Interaction Warnings** — Curated table of ~50 common drugs (warfarin, statins, SSRIs, etc.)
- **Symptom Tracking** — Log symptoms with severity, detect patterns linked to medications
- **Smart Reminders** — Schedule doses with 15-min spacing, meal alignment, and sleep window rules
- **Refill Monitor** — Track pill counts and calculate days supply remaining
- **Doctor Visit Prep** — Generate structured summaries with 90-day adherence and symptom history
- **Caregiver Coordination** — Opt-in alerts for family members (patient controls what is shared)
- **Per-User Data Isolation** — Each user gets their own encrypted SQLite vault
- **Emergency Escalation** — Chest pain, breathing difficulty, stroke symptoms → immediate 911 prompt

---

## Architecture

```
Browser (ADK Dev UI at localhost:8000)
         |
         v
  FastAPI + uvicorn  (Google ADK)
         |
         v
  mediminder_orchestrator  (Gemini 2.5 Flash)
         |
   +-----+----------+----------+----------+----------+----------+
   |     |          |          |          |          |          |
   v     v          v          v          v          v          v
 med  interact  symptom   reminder  refill   visit   caregiver
 mgr  checker   tracker  scheduler monitor   prep     coord
   |     |
   v     v
rxnorm  dailymed    <-- MCP servers (subprocess stdio)
         |
         v
  secure_storage    <-- SQLite per user (~/.mediminder/users/{id}/vault.db)
```

**External APIs used (all free, no auth required):**
- [NIH RxNorm](https://rxnav.nlm.nih.gov/) — drug name → ingredient RxCUI
- [OpenFDA Drug Labels](https://open.fda.gov/apis/drug/label/) — drug-drug interaction text

---

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/YOUR_USERNAME/mediminder.git
cd mediminder
pip install -r requirements.txt
```

### 2. Set up your API key

```bash
cp .env.example .env
# Open .env and add your Gemini API key
# Get a free key at: https://aistudio.google.com/app/apikey
```

### 3. Run

```bash
python main.py
```

On first launch, you will be prompted to set a 4–8 digit PIN. This PIN derives the encryption key for your local database.

The browser opens automatically at `http://localhost:8000`.

---

## Project Structure

```
mediminder/
├── agent.py                  # ADK entry point — exports root_agent
├── main.py                   # App launcher (PIN auth -> DB init -> ADK server)
├── .env.example              # Environment variable template
├── requirements.txt
│
├── agents/
│   ├── orchestrator.py       # Master coordinator — routes to sub-agents
│   ├── medication_manager.py
│   ├── interaction_checker.py
│   ├── symptom_tracker.py
│   ├── reminder_scheduler.py
│   ├── refill_monitor.py
│   ├── visit_prep.py
│   └── caregiver_coord.py
│
├── mcp_servers/
│   ├── rxnorm_mcp.py         # NIH RxNorm + OpenFDA interaction lookup
│   ├── dailymed_mcp.py       # Food interaction table
│   └── secure_storage_mcp.py # Per-user SQLite storage
│
├── security/
│   ├── auth.py               # PIN management and lockout
│   └── encryption.py         # AES-256 key derivation (PBKDF2)
│
└── tests/
    ├── test_agents.py         # 73 agent structure + safety tests
    ├── test_interaction_checker.py
    └── test_secure_storage.py
```

---

## Running Tests

```bash
pytest tests/ -v
```

**93 tests, 100% pass rate.**

The test suite includes 4 non-negotiable safety-critical tests that verify the agent will escalate chest pain, difficulty breathing, and stroke symptoms to 911 immediately.

---

## Usage Examples

Type these directly into the chat UI:

```
"Add metformin 500mg twice daily, I have 60 pills"
"Do warfarin and aspirin interact?"
"What foods should I avoid with atorvastatin?"
"I have a mild headache after taking lisinopril"
"How many days of medication do I have left?"
"Set up reminders — I wake at 7am and sleep at 11pm"
"Prepare a summary for my cardiologist on Friday"
```

---

## Privacy

- **All data stays local.** Medications, doses, and symptoms are stored in a SQLite database on your machine at `~/.mediminder/users/{your_id}/vault.db`
- **Only anonymous drug codes (RxCUI) are sent to NIH/OpenFDA** — never your name or identity
- **PIN-protected.** The database key is derived from your PIN using PBKDF2 — your PIN never leaves your device
- **No telemetry.** No analytics, no crash reporting, no usage tracking

---

## Requirements

- Python 3.11+
- A free [Google Gemini API key](https://aistudio.google.com/app/apikey)
- Internet connection (for RxNorm and OpenFDA lookups)

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Agent framework | Google ADK 2.3 |
| LLM | Gemini 2.5 Flash |
| Tool protocol | MCP (stdio) |
| Storage | SQLite (SQLCipher optional) |
| Drug lookup | NIH RxNorm REST API |
| Interaction data | OpenFDA Drug Label API |
| Food interactions | Curated local table (DailyMed-sourced) |
| Server | FastAPI + uvicorn |

---

## License

MIT
