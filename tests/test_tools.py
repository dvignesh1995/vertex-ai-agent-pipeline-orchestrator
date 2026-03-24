"""Unit tests for agent tools."""

import json
import os
import sys
import pytest

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from discount_agent.tools.validation_tools import validate_discount


class TestValidateDiscount:
    def test_valid_discount(self):
        result = validate_discount(15, 5, 25)
        assert result["valid"] is True

    def test_discount_at_min_boundary(self):
        result = validate_discount(5, 5, 25)
        assert result["valid"] is True

    def test_discount_at_max_boundary(self):
        result = validate_discount(25, 5, 25)
        assert result["valid"] is True

    def test_discount_below_min(self):
        result = validate_discount(3, 5, 25)
        assert result["valid"] is False
        assert "below" in result["message"].lower()

    def test_discount_above_max(self):
        result = validate_discount(30, 5, 25)
        assert result["valid"] is False
        assert "exceeds" in result["message"].lower()

    def test_decimal_discount(self):
        result = validate_discount(12.5, 5, 25)
        assert result["valid"] is True


class TestGcsToolsMockMode:
    @pytest.fixture(autouse=True)
    def setup_mock_env(self, monkeypatch):
        monkeypatch.setenv("USE_LOCAL_MOCKS", "true")

    def test_read_discount_constraints(self):
        from discount_agent.tools.gcs_tools import read_discount_constraints
        result = read_discount_constraints()
        assert "min_discount_pct" in result
        assert "max_discount_pct" in result
        assert result["min_discount_pct"] == 5
        assert result["max_discount_pct"] == 25


class TestPipelineToolsMockMode:
    @pytest.fixture(autouse=True)
    def setup_mock_env(self, monkeypatch):
        monkeypatch.setenv("USE_LOCAL_MOCKS", "true")

    def test_run_pipeline_mock(self):
        from discount_agent.tools.pipeline_tools import run_discount_pipeline
        result = run_discount_pipeline(15.0, "")
        assert result["status"] == "completed"
        assert "10 products" in result["message"]

    def test_run_pipeline_with_overrides(self):
        from discount_agent.tools.pipeline_tools import run_discount_pipeline
        overrides = json.dumps({"BEV001": 20, "SNK001": 5})
        result = run_discount_pipeline(15.0, overrides)
        assert result["status"] == "completed"

    def test_check_pipeline_status_mock(self):
        from discount_agent.tools.pipeline_tools import check_pipeline_status
        result = check_pipeline_status("local-mock-job")
        assert result["state"] == "PIPELINE_STATE_SUCCEEDED"

    def test_read_pipeline_results_after_run(self):
        from discount_agent.tools.pipeline_tools import run_discount_pipeline
        from discount_agent.tools.gcs_tools import read_pipeline_results

        run_discount_pipeline(10.0, "")
        result = read_pipeline_results()
        assert "products" in result
        assert len(result["products"]) == 10
        # With 10% overall, each product should have closest to 10%
        for product in result["products"]:
            assert product["discount_pct"] == 10
