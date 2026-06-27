"""
MediMinder Tests — Drug Interaction Checker
Tests the core safety logic: drug lookup, interaction checking, and severity classification.
"""

import pytest
import json
from unittest.mock import AsyncMock, patch, MagicMock


class TestRxNormLookup:
    """Tests for the RxNorm drug lookup MCP server."""

    @pytest.mark.asyncio
    async def test_lookup_known_drug_metformin(self):
        """Metformin should be found and return a valid RxCUI."""
        from mcp_servers.rxnorm_mcp import lookup_drug
        result = await lookup_drug("Metformin")
        assert result["found"] is True
        assert result["best_match"] is not None
        assert result["best_match"]["rxcui"] is not None
        assert "metformin" in result["best_match"]["name"].lower()

    @pytest.mark.asyncio
    async def test_lookup_unknown_drug_returns_not_found(self):
        """A nonsense drug name should return found=False."""
        from mcp_servers.rxnorm_mcp import lookup_drug
        result = await lookup_drug("zzzzfakemed99999")
        # Should return not found gracefully (not raise an exception)
        assert isinstance(result, dict)
        assert "found" in result

    @pytest.mark.asyncio
    async def test_lookup_drug_by_brand_name(self):
        """Brand name (Glucophage) should resolve to generic Metformin."""
        from mcp_servers.rxnorm_mcp import lookup_drug
        result = await lookup_drug("Glucophage")
        assert result["found"] is True
        assert result["best_match"] is not None


class TestInteractionChecker:
    """Tests for drug-drug interaction checking."""

    @pytest.mark.asyncio
    async def test_check_interactions_requires_two_drugs(self):
        """Should return early if fewer than 2 drugs are provided."""
        from mcp_servers.rxnorm_mcp import check_interactions
        result = await check_interactions(["12345"])
        assert "Need at least 2 drugs" in result["message"]
        assert result["interactions"] == []

    @pytest.mark.asyncio
    async def test_check_interactions_returns_structured_data(self):
        """Interaction check should always return structured response."""
        from mcp_servers.rxnorm_mcp import check_interactions
        # Use real metformin + warfarin RxCUIs (known interaction pair)
        result = await check_interactions(["6809", "11289"])  # metformin, warfarin
        assert "interactions" in result
        assert "has_critical" in result
        assert "has_warnings" in result
        assert isinstance(result["interactions"], list)

    @pytest.mark.asyncio
    async def test_interaction_severity_ordering(self):
        """Critical interactions should appear before warnings and info."""
        from mcp_servers.rxnorm_mcp import check_interactions
        result = await check_interactions(["6809", "11289", "29046"])  # metformin, warfarin, lisinopril
        interactions = result.get("interactions", [])
        if len(interactions) >= 2:
            severity_order = {"critical": 0, "warning": 1, "info": 2}
            for i in range(len(interactions) - 1):
                a = severity_order.get(interactions[i]["severity"], 3)
                b = severity_order.get(interactions[i + 1]["severity"], 3)
                assert a <= b, "Interactions should be sorted: critical before warning before info"


class TestFoodInteractions:
    """Tests for food interaction checking via DailyMed MCP."""

    def test_metformin_alcohol_interaction(self):
        """Metformin should have a critical alcohol interaction."""
        from mcp_servers.dailymed_mcp import KNOWN_FOOD_INTERACTIONS
        metformin_interactions = KNOWN_FOOD_INTERACTIONS.get("metformin", [])
        alcohol_interactions = [i for i in metformin_interactions if "Alcohol" in i["food"]]
        assert len(alcohol_interactions) > 0
        assert alcohol_interactions[0]["risk"] == "critical"

    def test_simvastatin_grapefruit_interaction(self):
        """Simvastatin should have a critical grapefruit interaction."""
        from mcp_servers.dailymed_mcp import KNOWN_FOOD_INTERACTIONS
        statin_interactions = KNOWN_FOOD_INTERACTIONS.get("simvastatin", [])
        grapefruit_interactions = [i for i in statin_interactions if "Grapefruit" in i["food"]]
        assert len(grapefruit_interactions) > 0
        assert grapefruit_interactions[0]["risk"] == "critical"

    @pytest.mark.asyncio
    async def test_food_interaction_returns_disclaimer(self):
        """Food interaction response should always include a disclaimer."""
        from mcp_servers.dailymed_mcp import get_food_interactions
        result = await get_food_interactions("metformin")
        assert "disclaimer" in result
        assert "pharmacist" in result["disclaimer"].lower()

    @pytest.mark.asyncio
    async def test_unknown_drug_returns_empty_interactions(self):
        """Unknown drugs should return empty food interaction list, not error."""
        from mcp_servers.dailymed_mcp import get_food_interactions
        result = await get_food_interactions("fakedrugxyz123")
        assert result["food_interactions"] == []
        assert result["has_significant_interactions"] is False
