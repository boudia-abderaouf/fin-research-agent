
from typing import Literal
from datetime import date

from pydantic import (
    BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints,
    field_validator, model_validator,
)

from evals.scoring import is_close

METRIC_UNITS = {
    "revenue": "USD",
    "net_income": "USD",
    "close_price": "USD",
    "net_profit_margin": "percent",
    "total_return": "percent",
    "volatility": "percent",
    "volume": "shares",
    "company_count": "count"
}


class Figure(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: str
    value: FiniteFloat
    unit: Literal["USD", "percent", "count", "shares"]

    @model_validator(mode="after")
    def validate_metric_unit(self):
        expected_unit = METRIC_UNITS.get(self.metric)
        
        if expected_unit is None:
            raise ValueError(
                f"Unsupported metric: {self.metric!r}"
                )

        if self.unit != expected_unit:
            raise ValueError(
                f"Metric {self.metric!r} requires "
                f"{expected_unit!r}, got {self.unit!r}"
            )


        return self
     

class Period(BaseModel):

    model_config = ConfigDict(extra="forbid")
    start: date
    end: date

    @model_validator(mode="after")
    def validate_period(self):

        if self.start > self.end : 
            raise ValueError(
                  "Start date must be before or equal to end date"
                )

        return self     
   
class FinanceAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    figures: list[Figure] = Field(min_length=1)
    period: Period
    sources: list[str] = Field(min_length=1)
    tools: list[str] = Field(min_length=1)

if __name__ == "__main__":
    import math
    import unittest

    from pydantic import ValidationError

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

        def test_invalid_inputs(self):
            for change, code in [
                ({"unit": "pizza"}, "literal_error"),
                ({"value": float("inf")}, "finite_number"),
                ({"value": float("nan")}, "finite_number"),
                ({"unit": "percent"}, "value_error"),
                ({"confidence": 0.9}, "extra_forbidden"),
                ({"metric": "market_cap"}, "value_error"),
            ]:
                with self.subTest(change=change):
                    with self.assertRaises(ValidationError) as err:
                        Figure.model_validate({**REVENUE, **change})
                    self.assertEqual(err.exception.errors()[0]["type"], code)

        def test_percentage(self):
            figure = Figure(metric="net_profit_margin", value=25.5, unit="percent")
            self.assertEqual(figure.unit, "percent")

        def test_wrong_amount_passes_schema_but_fails_numeric_check(self):
            parsed = Figure.model_validate({**REVENUE, "value": 38_328_500_000})
            # Même tolérance que is_close de evals.scoring, sans dépendance à DuckDB.
            self.assertFalse(math.isclose(parsed.value, REVENUE["value"], rel_tol=0.005))

    class TestPeriod(unittest.TestCase):
        def test_full_year(self):
            self.assertEqual(Period.model_validate(YEAR_2024).end, date(2024, 12, 31))

        def test_inverted_dates(self):
            with self.assertRaises(ValidationError):
                Period(start="2024-12-31", end="2024-01-01")

        def test_impossible_day(self):
            with self.assertRaises(ValidationError):
                Period(start="2024-02-30", end="2024-12-31")

        def test_one_day(self):
            day = Period(start="2024-01-02", end="2024-01-02")
            self.assertEqual(day.start, day.end)

        def test_valid_period_but_wrong_year_for_market_007(self):
            actual = Period(start="2023-01-01", end="2023-12-31")
            expected = Period.model_validate(YEAR_2024)
            self.assertNotEqual(actual, expected)

        def test_date_format_and_unknown_field(self):
            for change in [{"start": 0}, {"end": "2024-12-31T00:00:00"}, {"extra": 1}]:
                with self.subTest(change=change), self.assertRaises(ValidationError):
                    Period.model_validate({**YEAR_2024, **change})

    class TestFinanceAnswer(unittest.TestCase):
        def test_nested_object(self):
            parsed = FinanceAnswer.model_validate(EXAMPLE)
            self.assertIsInstance(parsed.figures[0], Figure)
            self.assertIsInstance(parsed.period, Period)
            self.assertEqual(FinanceAnswer.model_validate_json(parsed.model_dump_json()), parsed)

        def test_empty_or_unexpected_fields(self):
            for change in [
                {"figures": []}, {"sources": []}, {"tools": []},
                {"sources": ["   "]}, {"tools": [""]}, {"confidence": 0.9},
            ]:
                with self.subTest(change=change), self.assertRaises(ValidationError):
                    FinanceAnswer.model_validate({**EXAMPLE, **change})

        def test_nested_validation(self):
            for change in [
                {"period": {"start": "2024-12-31", "end": "2024-01-01"}},
                {"figures": [{**REVENUE, "unit": "percent"}]},
            ]:
                with self.subTest(change=change), self.assertRaises(ValidationError):
                    FinanceAnswer.model_validate({**EXAMPLE, **change})

    unittest.main(verbosity=2)



# if __name__ == "__main__":

#     test_cases = [
#     {
#         "metric": "revenue",
#         "value": 383_285_000_000,
#         "unit": "USD"
#     },
#     {
#         "metric": "revenue",
#         "value": 383_285_000_000,
#         "unit": "pizza"
#     },
#     {
#         "metric": "revenue",
#         "value": float("inf"),
#         "unit": "USD"
#     },
#     {
#         "metric": "revenue",
#         "value": float("nan"),
#         "unit": "USD"
#     },
#     {
#         "metric": "revenue",
#         "value": 383_285_000_000,
#         "unit": "percent"
#     },
#     {
#         "metric": "revenue",
#         "value": 383_285_000_000,
#         "unit": "USD",
#         "confidence": 0.9
#     }
# ]
#     expected_value = 383_285_000_000


#     for response in test_cases:


#         schema_valid = False
#         numerical_accuracy = None

#         try:
#             # Validation Pydantic
#             parsed = Figure.model_validate(response)
#             schema_valid = True

#             # Validation numérique
#             numerical_accuracy = is_close(
#                 parsed.value,
#                 expected_value
#             )

#         except ValidationError as e:
#             error = e.errors()[0]
        
#             print({
#                 "field": error["loc"],
#                 "error_type": error["type"],
#                 "message": error["msg"]
#             })
            
            
#         print({
#             "value": response['value'],
#             "schema_valid": schema_valid,
#             "numerical_accuracy": numerical_accuracy
#         })
        
        