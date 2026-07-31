
BUY = 1
SELL = -1
NEUTRAL = 0

SIGNALS_MAP = {
    "THRESHOLD": "logic_threshold",
    "CROSSOVER": "logic_crossover",
    "POSITION": "logic_position" # np. cena powyżej średniej
}

CANDLESTICK ={
    "OPEN": "open",
    "HIGH": "high",
    "LOW": "low",
    "CLOSE": "close",
    "VOLUME": "volume",
    "TIME": "time_stamp"
}

def get_source_cols(source_type):
    mapping = {
        "HIGH": [CANDLESTICK["HIGH"]],
        "CLOSE": [CANDLESTICK["CLOSE"]],
        "OHLC": [CANDLESTICK["OPEN"], CANDLESTICK["HIGH"], CANDLESTICK["LOW"], CANDLESTICK["CLOSE"]],
        "HLC": [CANDLESTICK["HIGH"], CANDLESTICK["LOW"], CANDLESTICK["CLOSE"]],
        "ALL": [CANDLESTICK["OPEN"], CANDLESTICK["HIGH"], CANDLESTICK["LOW"], CANDLESTICK["CLOSE"],CANDLESTICK["VOLUME"]],
    }
    return mapping.get(source_type, [CANDLESTICK["CLOSE"]])
