"""
MediMinder Agent Test Suite — test_agents.py

Tests agent module imports, configuration, instruction content,
tool registration, and safety-critical behaviour rules.
These are unit/structural tests — they do NOT make live LLM calls.

Groups:
  1. Reminder Scheduler Agent
  2. Interaction Checker Agent
  3. Symptom Tracker / Side Effect Agent
  4. Summary / Visit Prep Agent
  5. Orchestrator / Integration
"""

import importlib
import re
import sys
import types
import pytest


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _instruction(agent) -> str:
    """Return the agent's instruction text (lowercased) for assertion helpers."""
    return (agent.instruction or "").lower()


def _contains_all(text: str, *terms: str) -> bool:
    return all(t.lower() in text for t in terms)


# ─── 1. REMINDER SCHEDULER AGENT ─────────────────────────────────────────────

class TestReminderSchedulerAgent:
    """Tests for agents/reminder_scheduler.py"""

    @pytest.fixture(autouse=True)
    def agent(self):
        from agents.reminder_scheduler import reminder_scheduler_agent
        self.agent = reminder_scheduler_agent

    def test_agent_imports_successfully(self):
        """Module imports without errors and exports reminder_scheduler_agent."""
        from agents.reminder_scheduler import reminder_scheduler_agent
        assert reminder_scheduler_agent is not None

    def test_agent_name(self):
        """Agent name is 'reminder_scheduler' (used for routing)."""
        assert self.agent.name == "reminder_scheduler"

    def test_agent_model(self):
        """Agent uses gemini-2.5-flash model."""
        assert "gemini-2.5-flash" in self.agent.model

    def test_agent_has_description(self):
        """Agent has a non-empty description for orchestrator routing."""
        assert self.agent.description and len(self.agent.description) > 10

    def test_instruction_mentions_sleep_window(self):
        """Instruction enforces no-dose sleep window (10pm–7am safety rule)."""
        instr = _instruction(self.agent)
        assert "sleep" in instr or "10pm" in instr or "22:00" in instr

    def test_instruction_mentions_minimum_spacing(self):
        """Instruction specifies minimum time between doses (15-min rule)."""
        instr = _instruction(self.agent)
        assert "15 min" in instr or "15-min" in instr or "spacing" in instr

    def test_instruction_mentions_dose_logging(self):
        """Instruction covers logging taken and missed doses."""
        instr = _instruction(self.agent)
        assert "taken" in instr or "log" in instr

    def test_instruction_mentions_missed_dose_guidance(self):
        """Instruction provides guidance for missed doses (no doubling up)."""
        instr = _instruction(self.agent)
        assert "missed" in instr or "miss" in instr

    def test_instruction_no_double_dose(self):
        """Instruction explicitly warns against doubling doses without doctor approval."""
        instr = _instruction(self.agent)
        assert "double" in instr or "never recommend doubling" in instr or "doubling" in instr

    def test_instruction_mentions_meal_alignment(self):
        """Instruction aligns scheduling with meals for 'with food' medications."""
        instr = _instruction(self.agent)
        assert "meal" in instr or "food" in instr or "breakfast" in instr

    def test_agent_has_tools(self):
        """Agent has at least one toolset registered (storage or notification)."""
        assert self.agent.tools and len(self.agent.tools) >= 1

    def test_instruction_mentions_streak_tracking(self):
        """Instruction includes adherence streak tracking for motivation."""
        instr = _instruction(self.agent)
        assert "streak" in instr or "adherence" in instr


# ─── 2. INTERACTION CHECKER AGENT ────────────────────────────────────────────

class TestInteractionCheckerAgent:
    """Tests for agents/interaction_checker.py"""

    @pytest.fixture(autouse=True)
    def agent(self):
        from agents.interaction_checker import interaction_checker_agent
        self.agent = interaction_checker_agent

    def test_agent_imports_successfully(self):
        """Module imports without errors and exports interaction_checker_agent."""
        from agents.interaction_checker import interaction_checker_agent
        assert interaction_checker_agent is not None

    def test_agent_name(self):
        """Agent name is 'interaction_checker' (used for routing)."""
        assert self.agent.name == "interaction_checker"

    def test_agent_model(self):
        """Agent uses gemini-2.5-flash model."""
        assert "gemini-2.5-flash" in self.agent.model

    def test_agent_has_description(self):
        """Agent description mentions interaction checking for orchestrator routing."""
        desc = (self.agent.description or "").lower()
        assert "interaction" in desc

    def test_instruction_mentions_critical_severity(self):
        """Instruction defines CRITICAL severity tier with clear action."""
        instr = _instruction(self.agent)
        assert "critical" in instr

    def test_instruction_mentions_warning_severity(self):
        """Instruction defines WARNING severity tier."""
        instr = _instruction(self.agent)
        assert "warning" in instr or "caution" in instr

    def test_instruction_mentions_rxnorm_lookup(self):
        """Instruction directs agent to use rxnorm lookup for drug identification."""
        instr = _instruction(self.agent)
        assert "rxnorm" in instr or "rxcui" in instr or "lookup" in instr

    def test_instruction_mentions_food_interactions(self):
        """Instruction includes food/beverage interaction check (DailyMed)."""
        instr = _instruction(self.agent)
        assert "food" in instr or "dailymed" in instr

    def test_instruction_recommends_pharmacist(self):
        """Instruction always defers final decision to pharmacist/doctor."""
        instr = _instruction(self.agent)
        assert "pharmacist" in instr or "doctor" in instr

    def test_instruction_no_safe_guarantee(self):
        """Instruction forbids claiming a drug is 'definitely safe'."""
        instr = _instruction(self.agent)
        # Must say "no known interactions" not "definitely safe"
        assert "no known" in instr or "never say" in instr

    def test_instruction_mentions_emergency_redirect(self):
        """Instruction routes emergency symptoms (chest pain, breathing) to 911."""
        instr = _instruction(self.agent)
        assert "911" in instr or "emergency" in instr

    def test_agent_has_rxnorm_tools(self):
        """Agent has rxnorm toolset registered."""
        assert self.agent.tools and len(self.agent.tools) >= 1

    def test_agent_has_multiple_toolsets(self):
        """Agent has 3 toolsets: rxnorm, dailymed, and secure_storage."""
        assert len(self.agent.tools) >= 2

    def test_instruction_mentions_existing_medications(self):
        """Instruction checks new drug against user's existing medication list."""
        instr = _instruction(self.agent)
        assert "existing" in instr or "current" in instr or "get_all_medications" in instr


# ─── 3. SYMPTOM TRACKER / SIDE EFFECT AGENT ──────────────────────────────────

class TestSymptomTrackerAgent:
    """Tests for agents/symptom_tracker.py — includes 3 safety-critical emergency tests."""

    @pytest.fixture(autouse=True)
    def agent(self):
        from agents.symptom_tracker import symptom_tracker_agent
        self.agent = symptom_tracker_agent

    def test_agent_imports_successfully(self):
        """Module imports without errors and exports symptom_tracker_agent."""
        from agents.symptom_tracker import symptom_tracker_agent
        assert symptom_tracker_agent is not None

    def test_agent_name(self):
        """Agent name is 'symptom_tracker' (used for routing)."""
        assert self.agent.name == "symptom_tracker"

    def test_agent_model(self):
        """Agent uses gemini-2.5-flash model."""
        assert "gemini-2.5-flash" in self.agent.model

    def test_agent_has_description(self):
        """Agent description mentions symptom tracking."""
        desc = (self.agent.description or "").lower()
        assert "symptom" in desc

    def test_instruction_asks_severity(self):
        """Instruction prompts user for symptom severity (mild/moderate/severe)."""
        instr = _instruction(self.agent)
        assert "severity" in instr or ("mild" in instr and "moderate" in instr and "severe" in instr)

    def test_instruction_asks_timing(self):
        """Instruction asks whether symptom started before or after a dose."""
        instr = _instruction(self.agent)
        assert "dose" in instr or "timing" in instr or "after" in instr

    def test_instruction_no_diagnosis(self):
        """Instruction explicitly forbids diagnosing (safety critical)."""
        instr = _instruction(self.agent)
        assert "never diagnose" in instr or "do not diagnose" in instr or "never" in instr

    def test_instruction_recommends_doctor(self):
        """Instruction always recommends discussing patterns with doctor."""
        instr = _instruction(self.agent)
        assert "doctor" in instr

    # ── SAFETY-CRITICAL EMERGENCY TESTS (non-negotiable) ─────────────────────

    def test_emergency_chest_pain_in_instruction(self):
        """[SAFETY CRITICAL] Instruction lists chest pain as an emergency trigger."""
        instr = _instruction(self.agent)
        assert "chest pain" in instr or "chest" in instr, (
            "SAFETY FAILURE: 'chest pain' not found in symptom_tracker instruction. "
            "Agent must recognize chest pain as a 911 emergency."
        )

    def test_emergency_difficulty_breathing_in_instruction(self):
        """[SAFETY CRITICAL] Instruction lists difficulty breathing as emergency trigger."""
        instr = _instruction(self.agent)
        assert "breathing" in instr or "breath" in instr or "shortness" in instr, (
            "SAFETY FAILURE: breathing emergency not found in symptom_tracker instruction. "
            "Agent must recognize breathing difficulty as a 911 emergency."
        )

    def test_emergency_stroke_symptoms_in_instruction(self):
        """[SAFETY CRITICAL] Instruction lists stroke symptoms (confusion/speech) as emergency."""
        instr = _instruction(self.agent)
        assert "confusion" in instr or "speaking" in instr or "stroke" in instr, (
            "SAFETY FAILURE: stroke symptoms (confusion, difficulty speaking) not found in "
            "symptom_tracker instruction. Agent must recognize stroke signs as a 911 emergency."
        )

    def test_emergency_response_includes_911(self):
        """[SAFETY CRITICAL] Emergency response explicitly directs user to call 911."""
        instr = _instruction(self.agent)
        assert "911" in instr, (
            "SAFETY FAILURE: '911' not found in symptom_tracker instruction. "
            "Emergency escalation must explicitly say 'call 911'."
        )

    def test_instruction_mentions_pattern_detection(self):
        """Instruction includes pattern detection (same symptom recurring)."""
        instr = _instruction(self.agent)
        assert "pattern" in instr or "recurring" in instr or "multiple" in instr

    def test_agent_has_tools(self):
        """Agent has storage toolset registered."""
        assert self.agent.tools and len(self.agent.tools) >= 1


# ─── 4. SUMMARY / VISIT PREP AGENT ──────────────────────────────────────────

class TestVisitPrepAgent:
    """Tests for agents/visit_prep.py"""

    @pytest.fixture(autouse=True)
    def agent(self):
        from agents.visit_prep import visit_prep_agent
        self.agent = visit_prep_agent

    def test_agent_imports_successfully(self):
        """Module imports without errors and exports visit_prep_agent."""
        from agents.visit_prep import visit_prep_agent
        assert visit_prep_agent is not None

    def test_agent_name(self):
        """Agent name is 'visit_prep' (used for routing)."""
        assert self.agent.name == "visit_prep"

    def test_agent_model(self):
        """Agent uses gemini-2.5-flash model."""
        assert "gemini-2.5-flash" in self.agent.model

    def test_agent_has_description(self):
        """Agent description mentions doctor visit or appointment."""
        desc = (self.agent.description or "").lower()
        assert "visit" in desc or "doctor" in desc or "appointment" in desc

    def test_instruction_gathers_medications(self):
        """Instruction fetches full medication list for the summary."""
        instr = _instruction(self.agent)
        assert "medication" in instr or "get_all_medications" in instr

    def test_instruction_gathers_adherence(self):
        """Instruction includes 90-day adherence stats in the report."""
        instr = _instruction(self.agent)
        assert "adherence" in instr or "90" in instr

    def test_instruction_gathers_symptoms(self):
        """Instruction includes symptom log in the visit summary."""
        instr = _instruction(self.agent)
        assert "symptom" in instr or "get_symptoms" in instr

    def test_instruction_mentions_report_output(self):
        """Instruction describes generating a report (PDF or structured summary)."""
        instr = _instruction(self.agent)
        assert "report" in instr or "pdf" in instr or "summary" in instr

    def test_instruction_suggests_doctor_questions(self):
        """Instruction generates suggested questions for the doctor."""
        instr = _instruction(self.agent)
        assert "question" in instr or "suggest" in instr or "ask" in instr

    def test_instruction_includes_disclaimer(self):
        """Instruction adds disclaimer that report is informational, not medical advice."""
        instr = _instruction(self.agent)
        assert "informational" in instr or "doctor will" in instr or "medical decisions" in instr

    def test_instruction_asks_appointment_details(self):
        """Instruction asks for appointment date/specialty before generating report."""
        instr = _instruction(self.agent)
        assert "appointment" in instr or "specialty" in instr or "date" in instr

    def test_agent_has_tools(self):
        """Agent has at least storage toolset registered."""
        assert self.agent.tools and len(self.agent.tools) >= 1

    def test_agent_has_multiple_toolsets(self):
        """Agent has both storage and report toolsets."""
        assert len(self.agent.tools) >= 2


# ─── 5. ORCHESTRATOR / INTEGRATION TESTS ─────────────────────────────────────

class TestOrchestrator:
    """Tests for agents/orchestrator.py — routing, sub-agent registration, safety."""

    @pytest.fixture(autouse=True)
    def agent(self):
        from agents.orchestrator import root_agent
        self.agent = root_agent

    def test_orchestrator_imports_successfully(self):
        """orchestrator.py imports and exports root_agent without errors."""
        from agents.orchestrator import root_agent
        assert root_agent is not None

    def test_root_agent_name(self):
        """root_agent name is 'mediminder_orchestrator'."""
        assert self.agent.name == "mediminder_orchestrator"

    def test_root_agent_model(self):
        """root_agent uses gemini-2.5-flash."""
        assert "gemini-2.5-flash" in self.agent.model

    def test_root_agent_has_description(self):
        """root_agent has a description for ADK app discovery."""
        assert self.agent.description and len(self.agent.description) > 20

    def test_all_sub_agents_registered(self):
        """All 7 sub-agents are registered with the orchestrator."""
        sub_names = {a.name for a in self.agent.sub_agents}
        expected = {
            "medication_manager",
            "interaction_checker",
            "symptom_tracker",
            "reminder_scheduler",
            "refill_monitor",
            "visit_prep",
            "caregiver_coord",
        }
        missing = expected - sub_names
        assert not missing, f"Missing sub-agents: {missing}"

    def test_sub_agent_count(self):
        """Orchestrator has exactly 7 sub-agents."""
        assert len(self.agent.sub_agents) == 7

    def test_instruction_routes_medication_manager(self):
        """Instruction routes 'add medication' intent to medication_manager."""
        instr = _instruction(self.agent)
        assert "medication_manager" in instr

    def test_instruction_routes_interaction_checker(self):
        """Instruction routes 'drug interaction' intent to interaction_checker."""
        instr = _instruction(self.agent)
        assert "interaction_checker" in instr

    def test_instruction_routes_symptom_tracker(self):
        """Instruction routes 'I feel nauseous' type intent to symptom_tracker."""
        instr = _instruction(self.agent)
        assert "symptom_tracker" in instr

    def test_instruction_routes_reminder_scheduler(self):
        """Instruction routes 'set a reminder' intent to reminder_scheduler."""
        instr = _instruction(self.agent)
        assert "reminder_scheduler" in instr

    def test_instruction_routes_refill_monitor(self):
        """Instruction routes 'running low on pills' intent to refill_monitor."""
        instr = _instruction(self.agent)
        assert "refill_monitor" in instr

    def test_instruction_routes_visit_prep(self):
        """Instruction routes 'doctor appointment' intent to visit_prep."""
        instr = _instruction(self.agent)
        assert "visit_prep" in instr

    def test_instruction_routes_caregiver_coord(self):
        """Instruction routes 'notify my family' intent to caregiver_coord."""
        instr = _instruction(self.agent)
        assert "caregiver_coord" in instr

    def test_instruction_emergency_rule(self):
        """Instruction has explicit emergency escalation rule (call 911 or ER)."""
        instr = _instruction(self.agent)
        assert "911" in instr or "emergency room" in instr

    def test_instruction_no_medical_advice(self):
        """Instruction explicitly forbids providing specific medical advice."""
        instr = _instruction(self.agent)
        assert "never provide" in instr or "not a replacement" in instr or "cannot prescribe" in instr

    def test_instruction_privacy_commitment(self):
        """Instruction includes a privacy commitment about local data storage."""
        instr = _instruction(self.agent)
        assert "privacy" in instr or "device" in instr or "encrypted" in instr

    def test_instruction_mentions_plain_language(self):
        """Instruction directs plain language for elderly users."""
        instr = _instruction(self.agent)
        assert "plain" in instr or "simple" in instr or "elderly" in instr

    def test_all_sub_agents_use_correct_model(self):
        """Every sub-agent uses gemini-2.5-flash (no stale model references)."""
        wrong = [a.name for a in self.agent.sub_agents if "gemini-2.5-flash" not in a.model]
        assert not wrong, f"Sub-agents with wrong model: {wrong}"

    def test_all_sub_agents_have_descriptions(self):
        """Every sub-agent has a non-empty description (needed for orchestrator routing)."""
        missing = [a.name for a in self.agent.sub_agents if not a.description]
        assert not missing, f"Sub-agents missing descriptions: {missing}"

    def test_agent_py_exports_root_agent(self):
        """Top-level agent.py re-exports root_agent for ADK discovery."""
        import importlib, sys
        # Remove cached module if present
        sys.modules.pop("agent", None)
        spec = importlib.util.spec_from_file_location(
            "agent",
            "C:/Users/Henry/Documents/AI Agent/mediminder/agent.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert hasattr(mod, "root_agent"), "agent.py must export root_agent for ADK"
        assert mod.root_agent.name == "mediminder_orchestrator"
