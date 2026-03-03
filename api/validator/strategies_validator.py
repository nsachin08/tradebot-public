from datetime import datetime, timedelta
from typing import List

from pydantic import BaseModel, Field, validator

from api.middleware.exception import BadRequestException


# Base schema (inheritance for different strategies)
class BaseTradeRequest(BaseModel):
    stock_name: str = Field(..., example="AAPL")
    initial_amount: float = Field(default=10000.0, example=10000.0)
    start_date: datetime = Field(
        default_factory=lambda: datetime.now() - timedelta(days=180),
        example="2024-01-01",
    )
    end_date: datetime = Field(default_factory=datetime.now, example="2024-03-20")
    profit_target: float = Field(..., example=2.0)
    loss_threshold: float = Field(..., example=2.0)


# Strategy 1: SMA Strategy
class SMAStrategyRequest(BaseTradeRequest):
    periods: List[int] = Field(..., example=[50, 100, 200])
    smas_line_diff_threshold: int = Field(..., example=2)
    trade_date: datetime = Field(..., example="2024-03-20")

    @validator("periods", pre=True)
    def parse_periods(cls, v):
        if isinstance(v, str):
            return [int(item.strip()) for item in v.split(",")]
        return v


# Strategy 2: GAINX Strategy
class GAINXStrategyRequest(BaseTradeRequest):
    gainx: float = Field(..., example=20.0)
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
class RSIMACDStrategyBacktestRequest(BaseTradeRequest):
    rsi_period: int = Field(default=14, example=14)
    rsi_overbought: float = Field(default=70.0, example=70.0)
    rsi_oversold: float = Field(default=30.0, example=30.0)
    macd_fast: int = Field(default=12, example=12)
    macd_slow: int = Field(default=26, example=26)
    macd_signal: int = Field(default=9, example=9)


# Strategy 5: SuperTrend Strategy
class SuperTrendStrategyBacktestRequest(BaseTradeRequest):
    atr_period: int = Field(default=10, example=10)
    multiplier: float = Field(default=3.0, example=3.0)


# Strategy 6: Ichimoku Strategy
class IchimokuStrategyBacktestRequest(BaseTradeRequest):
    tenkan_period: int = Field(default=9, example=9)
    kijun_period: int = Field(default=26, example=26)
    senkou_b_period: int = Field(default=52, example=52)


# Strategy 7: VWAP + RSI Strategy
class VWAPRSIStrategyBacktestRequest(BaseTradeRequest):
    rsi_period: int = Field(default=14, example=14)
    rsi_overbought: float = Field(default=65.0, example=65.0)
    rsi_oversold: float = Field(default=35.0, example=35.0)


# Strategy 8: Multi-Indicator Confluence Strategy
class MultiIndicatorBacktestRequest(BaseTradeRequest):
    min_agreement: int = Field(default=5, example=5)


# Strategy 9: Donchian Breakout
class DonchianBreakoutBacktestRequest(BaseTradeRequest):
    donchian_period: int = Field(default=20, example=20)
    exit_period: int = Field(default=10, example=10)
    ema_period: int = Field(default=50, example=50)


# Strategy 10: Mean Reversion
class MeanReversionBacktestRequest(BaseTradeRequest):
    cci_period: int = Field(default=20, example=20)
    stoch_k: int = Field(default=14, example=14)
    williams_period: int = Field(default=14, example=14)
    min_agreement: int = Field(default=3, example=3)


# Strategy 11: Volume Flow
class VolumeFlowBacktestRequest(BaseTradeRequest):
    cmf_period: int = Field(default=20, example=20)
    mfi_period: int = Field(default=14, example=14)
    min_agreement: int = Field(default=3, example=3)


# Strategy 12: Trend Rider
class TrendRiderBacktestRequest(BaseTradeRequest):
    adx_period: int = Field(default=14, example=14)
    adx_threshold: float = Field(default=25.0, example=25.0)
    ema_period: int = Field(default=50, example=50)


# Strategy 13: Fibonacci Swing
class FibonacciSwingBacktestRequest(BaseTradeRequest):
    fib_lookback: int = Field(default=50, example=50)
    stoch_k: int = Field(default=14, example=14)
    ema_period: int = Field(default=50, example=50)


# Strategy 14: Pivot Intraday
class PivotIntradayBacktestRequest(BaseTradeRequest):
    pivot_method: str = Field(default="standard", example="standard")
    rsi_period: int = Field(default=14, example=14)
    ema_period: int = Field(default=21, example=21)


# Function to get the appropriate schema
def get_strategy_request_validator(strategy_name: str):
    strategy_mapping = {
        "sma": SMAStrategyRequest,
        "gainx": GAINXStrategyRequest,
        "bbwithvolosc": BBWithVolOscStrategyRequest,
        "rsi_macd": RSIMACDStrategyBacktestRequest,
        "supertrend": SuperTrendStrategyBacktestRequest,
        "ichimoku": IchimokuStrategyBacktestRequest,
        "vwap_rsi": VWAPRSIStrategyBacktestRequest,
        "multi_indicator": MultiIndicatorBacktestRequest,
        "donchian_breakout": DonchianBreakoutBacktestRequest,
        "mean_reversion": MeanReversionBacktestRequest,
        "volume_flow": VolumeFlowBacktestRequest,
        "trend_rider": TrendRiderBacktestRequest,
        "fibonacci_swing": FibonacciSwingBacktestRequest,
        "pivot_intraday": PivotIntradayBacktestRequest,
    }
    if strategy_name not in strategy_mapping:
        raise BadRequestException(detail="Strategy not found")
    return strategy_mapping.get(strategy_name, BaseTradeRequest)
