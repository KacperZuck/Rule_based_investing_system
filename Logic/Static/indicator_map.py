from pygments.styles import default
from Logic.Indicators.SMA import SMA
from Logic.Indicators.EMA import EMA
from Logic.Indicators.RSI import RSI
from Logic.Indicators.BB import BB
from Logic.Indicators.MFI import MFI
from Logic.Indicators.TRIX import TRIX
from Logic.Indicators.BOP import BOP
from Logic.Indicators.ATR import ATR
from Logic.Indicators.ADX import ADX
from Logic.Indicators.ROC import ROC
from Logic.Indicators.ULT import ULT
from Logic.Indicators.STOCH import STOCH
from Logic.Indicators.William_pR import William_pR
from Logic.Indicators.MACD import MACD

INDICATOR_MAP = {
    "SMA": {
        "class": SMA,
        "display_name": "Simple Moving Average",
        "params": {
            "N":{"type": "int", "min": 2, "max": 201, "default": 12}
        },
        "logic": ["CROSSOVER"]
    },
    "EMA": {
        "class": EMA,
        "display_name": "Exponential Moving Average",
        "params": {
            "N": {"type": "int", "min": 2, "max": 201, "default": 14}
        },
        "logic": ["CROSSOVER"]
    },
    "RSI": {
        "class": RSI,
        "display_name": "Relative Strength Index",
        "params": {
            "N": {"type": "int", "min": 0, "max": 100, "default": 14}
        },
        "logic": ["THRESHOLD"]
    },
    "MACD": {
        "class": MACD,
        "display_name": "Moving Average Convergence Divergence",
        "params": {
            "fast_ema": {"type": "int", "min": 2, "max": 50, "default": 12},
            "slow_ema": {"type": "int", "min": 2, "max": 100, "default": 26},
            "signal": {"type": "int", "min": 2, "max": 50, "default": 9}
        },
        "logic": ["THRESHOLD"]
    },
    "ADX": {
        "class": ADX,
        "display_name": "Average Directional Index",
        "params":{
            "N": {"type": "int", "min": 2, "max": 100, "default": 14}
        },
        "source": "OHLC",
        "logic": ["THRESHOLD"]
    },
    "STOCH": {
        "class": STOCH,
        "display_name": "Stochastic Oscillator",
        "params": {
            "K": {"type": "int", "min": 1, "max": 100, "default": 14},
            "D": {"type": "int", "min": 1, "max": 50, "default": 3},
            "smooth": {"type": "int", "min": 1, "max": 50, "default": 3}
        },
        "source": "OHLC",
        "logic": ["THRESHOLD", "CROSSOVER"]
    },
    "ATR": {
        "class": ATR,
        "display_name": "ATR",
        "params": {
            "N": {"type": "int", "min": 2, "max": 100, "default": 14},
        }
    },
    "ROC": {
        "class": ROC,
        "display_name": "ATR",
        "params": {
            "N": {"type": "int", "min": 2, "max": 100, "default": 10},
        }
    },
    "William_pR": {
        "class": William_pR,
        "display_name": "William_pR",
        "params": {
            "N": {"type": "int", "min": 2, "max": 100, "default": 14},
        }
    },
    "ULT": {
        "class": ULT,
        "display_name": "ATR",
        "params": {
            "p1": {"type": "int", "min": 1, "max": 50, "default": 7},
            "p2": {"type": "int", "min": 5, "max": 100, "default": 14},
            "p3": {"type": "int", "min": 10, "max": 300, "default": 28},
        }
    },
    "MFI": {
        "class": MFI,
        "display_name": "Money Flow Index",
        "params": {
            "period": {"type": "int", "min": 2, "max": 100, "default": 14}
        },
        "source": "ALL" # Wymaga OHLCV
    },
    "TRIX": {
        "class": TRIX,
        "display_name": "ATR",
        "params": {
            "N": {"type": "int", "min": 2, "max": 100, "default": 18},
        }
    },
    "BOP": {
        "class": BOP,
        "display_name": "ATR",
        "params": {
            "N": {"type": "int", "min": 2, "max": 100, "default": 14},
        }
    },
    "BB": {
        "class": BB,
        "display_name": "Bollinger Bands",
        "params": {
            "N": {"type": "int", "min": 5, "max": 100, "default": 20},
            "K": {"type": "float", "min": 0.1, "max": 5.0, "default": 2.0}
        },
        "logic": ["CROSSOVER"]
    }
}