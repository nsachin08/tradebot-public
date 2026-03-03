from datetime import date, timedelta
from decimal import Decimal
from typing import List

from pydantic import BaseModel, Field, validator

from api.middleware.exception import BadRequestException
from constants.constants import (
    BB_WITH_VOL_OSC,
    DONCHIAN_BREAKOUT,
    FIBONACCI_SWING,
    GAIN_X,
    ICHIMOKU,
    MEAN_REVERSION,
    MULTI_INDICATOR,
    PIVOT_INTRADAY,
    RSI_MACD,
    SMA,
    SUPERTREND,
    TREND_RIDER,
    VOLUME_FLOW,
    VWAP_RSI,
)


# Base schema (inheritance for different strategies)
class BaseTradeRequest(BaseModel):
    stock_name: str = Field(..., example="AAPL")
    trade_date: date = Field(default_factory=date.today, example="2024-03-20")
    start_date: date = Field(
        default=lambda: date.today() - timedelta(days=180), example="2024-01-01"
    )
    end_date: date = Field(default_factory=date.today, example="2024-03-20")


# Strategy 1: SMA Strategy
class SMAStrategyRequest(BaseTradeRequest):
    periods: List[int] = Field(..., example=[50, 100, 200])
    smas_line_diff_threshold: int = Field(..., example=2)
    trade_date: date = Field(..., example="2024-03-20")

    @validator("periods", pre=True)
    def parse_periods(cls, v):
        if isinstance(v, str):
            return [int(item.strip()) for item in v.split(",")]
        return v


# Strategy 2: GAINX Strategy
class GAINXStrategyRequest(BaseTradeRequest):
    gainx: Decimal = Field(..., example=20.0)
    bounce: int = Field(..., example=2)


# Strategy 3: BBWithVolOsc Strategy
class BBWithVolOscStrategyRequest(BaseTradeRequest):
    window: int = Field(..., example=22)
    std_dev: float = Field(..., example=2.0)
    short_period: int = Field(..., example=5)
    long_period: int = Field(..., example=10)
    volm_thresholds: List[float] = Field(..., example=[1.5, 2.0])

    @validator("volm_thresholds", pre=True)
    def parse_volm_thresholds(cls, v):
        if isinstance(v, str):
            return [float(item.strip()) for item in v.split(",")]
        return v


# Strategy 4: RSI + MACD Strategy
class RSIMACDStrategyStatusRequest(BaseTradeRequest):
    rsi_period: int = Field(default=14, example=14)
    rsi_overbought: float = Field(default=70.0, example=70.0)
    rsi_oversold: float = Field(default=30.0, example=30.0)
    macd_fast: int = Field(default=12, example=12)
    macd_slow: int = Field(default=26, example=26)
    macd_signal: int = Field(default=9, example=9)


# Strategy 5: SuperTrend Strategy
class SuperTrendStrategyStatusRequest(BaseTradeRequest):
    atr_period: int = Field(default=10, example=10)
    multiplier: float = Field(default=3.0, example=3.0)


# Strategy 6: Ichimoku Strategy
class IchimokuStrategyStatusRequest(BaseTradeRequest):
    tenkan_period: int = Field(default=9, example=9)
    kijun_period: int = Field(default=26, example=26)
    senkou_b_period: int = Field(default=52, example=52)


# Strategy 7: VWAP + RSI Strategy
class VWAPRSIStrategyStatusRequest(BaseTradeRequest):
    rsi_period: int = Field(default=14, example=14)
    rsi_overbought: float = Field(default=65.0, example=65.0)
    rsi_oversold: float = Field(default=35.0, example=35.0)


# Strategy 8: Multi-Indicator Confluence Strategy
class MultiIndicatorStatusRequest(BaseTradeRequest):
    min_agreement: int = Field(default=5, example=5)


# Strategy 9: Donchian Breakout (Turtle Trading)
class DonchianBreakoutStatusRequest(BaseTradeRequest):
    donchian_period: int = Field(default=20, example=20)
    exit_period: int = Field(default=10, example=10)
    ema_period: int = Field(default=50, example=50)


# Strategy 10: Mean Reversion
class MeanReversionStatusRequest(BaseTradeRequest):
    cci_period: int = Field(default=20, example=20)
    stoch_k: int = Field(default=14, example=14)
    williams_period: int = Field(default=14, example=14)
    min_agreement: int = Field(default=3, example=3)


# Strategy 11: Volume Flow (Smart Money)
class VolumeFlowStatusRequest(BaseTradeRequest):
    cmf_period: int = Field(default=20, example=20)
    mfi_period: int = Field(default=14, example=14)
    min_agreement: int = Field(default=3, example=3)


# Strategy 12: Trend Rider
class TrendRiderStatusRequest(BaseTradeRequest):
    adx_period: int = Field(default=14, example=14)
    adx_threshold: float = Field(default=25.0, example=25.0)
    ema_period: int = Field(default=50, example=50)


# Strategy 13: Fibonacci Swing
class FibonacciSwingStatusRequest(BaseTradeRequest):
    fib_lookback: int = Field(default=50, example=50)
    stoch_k: int = Field(default=14, example=14)
    ema_period: int = Field(default=50, example=50)


# Strategy 14: Pivot Point Intraday
class PivotIntradayStatusRequest(BaseTradeRequest):
    pivot_method: str = Field(default="standard", example="standard")
    rsi_period: int = Field(default=14, example=14)
    ema_period: int = Field(default=21, example=21)


# Function to get the appropriate schema
def get_status_request_validator(strategy_name: str):
    strategy_mapping = {
        SMA: SMAStrategyRequest,
        GAIN_X: GAINXStrategyRequest,
        BB_WITH_VOL_OSC: BBWithVolOscStrategyRequest,
        RSI_MACD: RSIMACDStrategyStatusRequest,
        SUPERTREND: SuperTrendStrategyStatusRequest,
        ICHIMOKU: IchimokuStrategyStatusRequest,
        VWAP_RSI: VWAPRSIStrategyStatusRequest,
        MULTI_INDICATOR: MultiIndicatorStatusRequest,
        DONCHIAN_BREAKOUT: DonchianBreakoutStatusRequest,
        MEAN_REVERSION: MeanReversionStatusRequest,
        VOLUME_FLOW: VolumeFlowStatusRequest,
        TREND_RIDER: TrendRiderStatusRequest,
        FIBONACCI_SWING: FibonacciSwingStatusRequest,
        PIVOT_INTRADAY: PivotIntradayStatusRequest,
    }
    if strategy_name not in strategy_mapping:
        raise BadRequestException(detail="Strategy not found")
    return strategy_mapping.get(strategy_name, BaseTradeRequest)
