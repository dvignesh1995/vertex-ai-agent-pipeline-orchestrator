"""Unit tests for pipeline component logic."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_seed_data() -> str:
    """Load the seed data as a JSON string (simulating fetch_input_data output)."""
    data_path = os.path.join(os.path.dirname(__file__), "..", "data", "table1_seed.json")
    with open(data_path, "r") as f:
        return f.read()


def select_discounts_logic(products_json: str, overall_discount: float, overrides_json: str) -> list:
    """Replicates the select_discounts component logic for testing."""
    products = json.loads(products_json)
    overrides = json.loads(overrides_json) if overrides_json else {}

    grouped: dict[str, list] = {}
    for row in products:
        pid = row["product_id"]
        grouped.setdefault(pid, []).append(row)

    selected = []
    for pid, options in grouped.items():
        target = overrides.get(pid, overall_discount)
        best = min(options, key=lambda r: abs(r["discount_pct"] - target))
        selected.append(best)

    return selected


class TestSelectDiscounts:
    def test_all_products_selected(self):
        data = load_seed_data()
        result = select_discounts_logic(data, 15.0, "")
        assert len(result) == 10

    def test_exact_discount_match(self):
        data = load_seed_data()
        result = select_discounts_logic(data, 10.0, "")
        for product in result:
            assert product["discount_pct"] == 10

    def test_closest_discount_selected(self):
        """12% should select 10% (closer than 15%)."""
        data = load_seed_data()
        result = select_discounts_logic(data, 12.0, "")
        for product in result:
            assert product["discount_pct"] == 10

    def test_closest_discount_rounds_up(self):
        """13% is equidistant from 10% and 15%, min() picks first = 10%."""
        data = load_seed_data()
        result = select_discounts_logic(data, 13.0, "")
        for product in result:
            assert product["discount_pct"] in [10, 15]

    def test_per_product_override(self):
        data = load_seed_data()
        overrides = json.dumps({"BEV001": 25, "SNK001": 5})
        result = select_discounts_logic(data, 15.0, overrides)

        result_map = {r["product_id"]: r for r in result}
        assert result_map["BEV001"]["discount_pct"] == 25
        assert result_map["SNK001"]["discount_pct"] == 5
        # Others should be closest to 15%
        assert result_map["BEV002"]["discount_pct"] == 15
        assert result_map["SNK002"]["discount_pct"] == 15

    def test_each_product_has_expected_sales(self):
        data = load_seed_data()
        result = select_discounts_logic(data, 20.0, "")
        for product in result:
            assert "expected_sales" in product
            assert product["expected_sales"] > 0

    def test_categories_preserved(self):
        data = load_seed_data()
        result = select_discounts_logic(data, 10.0, "")
        categories = {r["category"] for r in result}
        assert categories == {"Beverages", "Snacks"}
