"""Schémas Pydantic des réponses de l’agent financier."""

import re
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    StringConstraints,
    field_validator,
    model_validator,
)

# Conventions de ce jeu de données. Montants en USD, sans facteur d'échelle.
METRIC_UNITS = {
    "revenue": "USD",
    "net_income": "USD",
    "close_price": "USD",
    "average_close_price": "USD",
    "net_profit_margin": "percent",
    "total_return": "percent",
    "volatility": "percent",
    "max_drawdown": "percent",
    "volume": "shares",
    "company_count": "count",
}

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Figure(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric: str = Field(description="Allowed metrics: " + ", ".join(METRIC_UNITS))
    value: FiniteFloat = Field(description="Full numeric value in the stated unit.")
    unit: Literal["USD", "percent", "count", "shares"]

    @model_validator(mode="after")
    def validate_metric_unit(self) -> Self:
        expected_unit = METRIC_UNITS.get(self.metric)