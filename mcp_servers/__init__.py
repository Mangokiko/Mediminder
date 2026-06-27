"""
MediMinder MCP Servers Package

This package contains all MCP (Model Context Protocol) servers used by MediMinder.
Each server exposes a set of tools that the ADK agents can call.

Servers:
 - rxnorm_mcp: NIH RxNorm drug lookup and interaction checking
 - dailymed_mcp: NIH DailyMed prescribing information and food interactions
 - secure_storage_mcp: Encrypted local SQLite CRUD operations
 - notification_mcp: Local OS-level notification scheduling
 - report_mcp: PDF and report generation (fully local)

All servers that access health data (secure_storage_mcp, report_mcp) are local-only.
Only rxnorm_mcp and dailymed_mcp make external network calls, and they send
only anonymous drug codes — never patient identity or health context.
"""
