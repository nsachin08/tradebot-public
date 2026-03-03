GMAIL_IMAP = "imap.gmail.com"

# Strategy Names
BB_WITH_VOL_OSC = "bbwithvolosc"
GAIN_X = "gainx"
SMA = "sma"
RSI_MACD = "rsi_macd"
SUPERTREND = "supertrend"
ICHIMOKU = "ichimoku"
VWAP_RSI = "vwap_rsi"
MULTI_INDICATOR = "multi_indicator"
DONCHIAN_BREAKOUT = "donchian_breakout"
MEAN_REVERSION = "mean_reversion"
VOLUME_FLOW = "volume_flow"
TREND_RIDER = "trend_rider"
FIBONACCI_SWING = "fibonacci_swing"
PIVOT_INTRADAY = "pivot_intraday"

# Strategy display names for emails/notifications
STRATEGY_DISPLAY_NAMES = {
    BB_WITH_VOL_OSC: "Bollinger Bands + Volume Oscillator",
    GAIN_X: "GainX Momentum",
    SMA: "Simple Moving Average Crossover",
    RSI_MACD: "RSI + MACD Confluence",
    SUPERTREND: "SuperTrend",
    ICHIMOKU: "Ichimoku Cloud",
    VWAP_RSI: "VWAP + RSI",
    MULTI_INDICATOR: "Multi-Indicator Confluence (12 Indicators)",
    DONCHIAN_BREAKOUT: "Donchian Breakout (Turtle Trading)",
    MEAN_REVERSION: "Mean Reversion (CCI+Stoch+WilliamsR)",
    VOLUME_FLOW: "Smart Money Volume Flow",
    TREND_RIDER: "Trend Rider (SAR+ADX+Keltner)",
    FIBONACCI_SWING: "Fibonacci Swing Trading",
    PIVOT_INTRADAY: "Pivot Point Intraday",
}

# Indian Market Constants
NSE_SUFFIX = ".NS"
BSE_SUFFIX = ".BO"
MARKET_OPEN_HOUR = 9
MARKET_OPEN_MINUTE = 15
MARKET_CLOSE_HOUR = 15
MARKET_CLOSE_MINUTE = 30

# Default Risk Parameters
DEFAULT_PROFIT_TARGET = 0.10  # 10%
DEFAULT_LOSS_THRESHOLD = 0.04  # 4%
DEFAULT_TRAILING_STOP = 0.05  # 5%
DEFAULT_INITIAL_CAPITAL = 100000  # 1 Lakh INR
