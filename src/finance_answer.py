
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