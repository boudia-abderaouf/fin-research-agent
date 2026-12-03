from datetime import date
from pydantic import BaseModel, Field, AliasChoices
from typing import Literal 

class Period(BaseModel):
    start_date: str = Field(
        validation_alias=AliasChoices("start_date", "start"), 
        description="Start date in YYYY-MM-DD format"
    )
    start_date: str = Field(
        validation_alias=AliasChoices("end_date", "end"), 
        description="End date in YYYY-MM-DD format"
    )
    

class FinancialReport(BaseModel):
    """Financial analysis based on historical asset prices."""

    ticker : str = Field(
        description="Asset ticket symbol, for example BTC"
    )
    
    period : Period = Field(
        description="Actual period covered by historical data"
    ) 
    
    total_run_pct : float | None = Field(
        description = "Total run in percentage"
    )
    
    volatility : float | None = Field(
        ge=0,
        description= "Daily historical volatility in percentage"
    )
    
    max_drawdown_pct: float | None = Field(
        ge=-100,
        le=0,
        description="Maximum historical drawdown in percentage"
    )

    tools_used : list[     
        Literal[
            "get_returns",
            "get_volatility",
            "get_drawdown"
        ]
    ] = Field(
        description="Financial tools successfully executed"
    )