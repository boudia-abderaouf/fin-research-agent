"""Tests des schémas financiers, sans Ollama ni DuckDB.

Depuis la racine du dépôt, lancer
python -m unittest discover -s tests -p "test_structured_output.py" -v
"""

import math
import unittest
from datetime import date

from pydantic import ValidationError

from src.finance_answer import Figure, FinanceAnswer, Period


REVENUE = {"metric": "revenue", "value": 383_285_000_000, "unit": "USD"}
YEAR_2024 = {"start": "2024-01-01", "end": "2024-12-31"}
EXAMPLE = {
    "figures": [{"metric": "average_close_price", "value": 207.21, "unit": "USD"}],
    "period": YEAR_2024,
    "sources": ["prices.close_price"],
    "tools": ["market_sql_query"],
}


class TestFigure(unittest.TestCase):
    def test_valid_revenue(self):
        parsed = Figure.model_validate(REVENUE)
        self.assertEqual(parsed.value, REVENUE["value"])
        self.assertEqual(parsed.unit, "USD")

    def test_invalid_inputs(self):
        for change, expected_type in [
            ({"unit": "pizza"}, "literal_error"),
            ({"value": float("inf")}, "finite_number"),
            ({"value": float("-inf")}, "finite_number"),
            ({"value": float("nan")}, "finite_number"),
            ({"unit": "percent"}, "value_error"),
            ({"confidence": 0.9}, "extra_forbidden"),
            ({"metric": "market_cap"}, "value_error"),
        ]:
            with self.subTest(change=change):
                with self.assertRaises(ValidationError) as error:
                    Figure.model_validate({**REVENUE, **change})
                self.assertEqual(error.exception.errors()[0]["type"], expected_type)

    def test_percentage(self):
        figure = Figure(metric="net_profit_margin", value=25.5, unit="percent")
        self.assertEqual(figure.unit, "percent")