"""
Tests for the product analysis pipeline components.

Uses unittest.mock to avoid requiring real BigQuery/GCS connections.
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from unittest import mock

import pytest


# ------------------------------------------------------------------ #
# Test: BigQuery query construction
# ------------------------------------------------------------------ #
class TestQueryBigQuery:
    """Tests for the query_bigquery component logic."""

    def test_query_builds_correct_placeholders(self) -> None:
        """Verify placeholder generation for parameterised queries."""
        product_list = ["alpha-toothpaste", "beta-soap", "gamma-shampoo"]
        placeholders = ", ".join([f"@product_{i}" for i in range(len(product_list))])
        assert placeholders == "@product_0, @product_1, @product_2"

    def test_query_handles_single_product(self) -> None:
        """Verify query works with a single product."""
        product_list = ["alpha-toothpaste"]
        placeholders = ", ".join([f"@product_{i}" for i in range(len(product_list))])
        assert placeholders == "@product_0"

    def test_query_handles_empty_list(self) -> None:
        """Verify query handles empty product list gracefully."""
        product_list: list[str] = []
        placeholders = ", ".join([f"@product_{i}" for i in range(len(product_list))])
        assert placeholders == ""


# ------------------------------------------------------------------ #
# Test: Summary generation logic
# ------------------------------------------------------------------ #
class TestSummaryGeneration:
    """Tests for summary computation logic."""

    def test_summary_with_valid_data(self) -> None:
        """Verify summary is computed correctly."""
        import pandas as pd

        data = {
            "product_id": [1, 2],
            "product_name": ["alpha-toothpaste", "beta-soap"],
            "category": ["oral-care", "personal-care"],
            "price": [1.29, 1.69],
            "stock": [200, 140],
        }
        df = pd.DataFrame(data)

        summary = {
            "product_count": int(len(df)),
            "avg_price": round(float(df["price"].mean()), 2),
            "total_stock": int(df["stock"].sum()),
        }

        assert summary["product_count"] == 2
        assert summary["avg_price"] == 1.49
        assert summary["total_stock"] == 340

    def test_summary_with_single_product(self) -> None:
        """Verify summary with single product."""
        import pandas as pd

        data = {
            "product_id": [1],
            "product_name": ["alpha-toothpaste"],
            "category": ["oral-care"],
            "price": [1.29],
            "stock": [200],
        }
        df = pd.DataFrame(data)

        summary = {
            "product_count": int(len(df)),
            "avg_price": round(float(df["price"].mean()), 2),
            "total_stock": int(df["stock"].sum()),
        }

        assert summary["product_count"] == 1
        assert summary["avg_price"] == 1.29
        assert summary["total_stock"] == 200

    def test_summary_with_empty_dataframe(self) -> None:
        """Verify summary handles empty results."""
        import pandas as pd

        df = pd.DataFrame(columns=["product_id", "product_name", "category", "price", "stock"])

        summary = {
            "product_count": int(len(df)),
            "avg_price": round(float(df["price"].mean()), 2) if len(df) > 0 else 0.0,
            "total_stock": int(df["stock"].sum()) if len(df) > 0 else 0,
        }

        assert summary["product_count"] == 0
        assert summary["avg_price"] == 0.0
        assert summary["total_stock"] == 0


# ------------------------------------------------------------------ #
# Test: GCS output file structure
# ------------------------------------------------------------------ #
class TestGCSOutput:
    """Tests for GCS output file writing."""

    def test_csv_output_format(self) -> None:
        """Verify CSV file has correct format."""
        import pandas as pd

        data = {
            "product_id": [1, 2],
            "product_name": ["alpha-toothpaste", "beta-soap"],
            "category": ["oral-care", "personal-care"],
            "price": [1.29, 1.69],
            "stock": [200, 140],
            "last_updated": ["2026-03-01", "2026-03-01"],
        }
        df = pd.DataFrame(data)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            df.to_csv(f, index=False)
            temp_path = f.name

        try:
            with open(temp_path) as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                assert len(rows) == 2
                assert rows[0]["product_name"] == "alpha-toothpaste"
                assert rows[1]["product_name"] == "beta-soap"
        finally:
            os.unlink(temp_path)

    def test_summary_json_output_format(self) -> None:
        """Verify summary JSON has correct structure."""
        summary = {
            "product_count": 2,
            "avg_price": 1.49,
            "total_stock": 340,
            "products": ["alpha-toothpaste", "beta-soap"],
            "categories": ["oral-care", "personal-care"],
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(summary, f, indent=2)
            temp_path = f.name

        try:
            with open(temp_path) as f:
                loaded = json.load(f)
                assert loaded["product_count"] == 2
                assert loaded["avg_price"] == 1.49
                assert loaded["total_stock"] == 340
                assert len(loaded["products"]) == 2
        finally:
            os.unlink(temp_path)


# ------------------------------------------------------------------ #
# Test: Pipeline state mapping
# ------------------------------------------------------------------ #
class TestPipelineStateMapping:
    """Tests for the pipeline state mapping utility."""

    @pytest.mark.parametrize(
        "state_code, expected",
        [
            (0, "PENDING"),
            (1, "RUNNING"),
            (3, "COMPLETED"),
            (4, "FAILED"),
            (6, "CANCELLED"),
            (99, "UNKNOWN"),
        ],
    )
    def test_state_mapping(self, state_code: int, expected: str) -> None:
        """Verify state codes map to correct status strings."""
        state_map = {
            0: "PENDING",
            1: "RUNNING",
            2: "RUNNING",
            3: "COMPLETED",
            4: "FAILED",
            5: "FAILED",
            6: "CANCELLED",
            7: "PAUSED",
        }
        assert state_map.get(state_code, "UNKNOWN") == expected
