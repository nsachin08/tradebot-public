from datetime import datetime, timedelta
from typing import List

from pydantic import BaseModel, Field, validator

from api.middleware.exception import BadRequestException
from constants.constants import BB_WITH_VOL_OSC


# Base schema for bulk trades
class BaseBulkTradeRequest(BaseModel):
    trade_date: datetime = Field(..., example="2024-03-20")
    start_date: datetime = Field(
        default_factory=lambda: datetime.now() - timedelta(days=180),
        example="2024-01-01",
    )
    end_date: datetime = Field(default_factory=datetime.now, example="2024-03-20")


# Strategy 1: SMA Strategy
class BulkSMAStrategyRequest(BaseBulkTradeRequest):
    periods: List[int] = Field(default=[50, 100, 200], example=[50, 100, 200])
    smas_line_diff_threshold: int = Field(default=5, example=2)

    @validator("periods", pre=True)
    def parse_periods(cls, v):
        if isinstance(v, str):
            return [int(item.strip()) for item in v.split(",")]
        return v


# Strategy 2: GAINX Strategy
class BulkGAINXStrategyRequest(BaseBulkTradeRequest):
    gainx: float = Field(default=20, example=20.0)
    bounce: int = Field(default=2, example=2)


# Strategy 3: BBWithVolOsc Strategy
class BulkBBWithVolOscStrategyRequest(BaseBulkTradeRequest):
    window: int = Field(default=22, example=22)
    std_dev: float = Field(default=2.0, example=2.0)
    short_period: int = Field(default=5, example=5)
    long_period: int = Field(default=10, example=10)
    volm_thresholds: List[float] = Field(default=[2, 5, 9], example=[1.5, 2.0])

    @validator("volm_thresholds", pre=True)
    def parse_volm_thresholds(cls, v):
        if isinstance(v, str):
            return [float(item.strip()) for item in v.split(",")]
        return v


# Function to get the appropriate schema
def get_bulk_strategy_request_validator(strategy_name: str):
    strategy_mapping = {
        "sma": BulkSMAStrategyRequest,
        "gainx": BulkGAINXStrategyRequest,
        BB_WITH_VOL_OSC: BulkBBWithVolOscStrategyRequest,
    }
    if strategy_name not in strategy_mapping:
        raise BadRequestException(detail="Strategy not found")
    return strategy_mapping.get(strategy_name, BaseBulkTradeRequest)
