"""
MediMinder ADK entry point.
ADK discovers this file and loads root_agent from it.
"""

from agents.orchestrator import root_agent

__all__ = ["root_agent"]
