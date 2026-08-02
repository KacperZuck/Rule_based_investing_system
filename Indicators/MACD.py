import pandas as pd
from Indicators.INDICATOR import Indicator
from Indicators.SMA import SMA


class MACD(Indicator):
    def __init__(self, name, params, source):
        super().__init__(name, params, source)
        self.buffer = None
        self.last_close = None
        self.fast_ema = params[0]
        self.slow_ema = params[1]
        self.signal = params[2]

    def count(self, df):

        close = df[self.columns[0]]
        ema_fast = close.ewm(span=self.fast_ema, adjust=False).mean()
        ema_slow = close.ewm(span=self.slow_ema, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=self.signal, adjust=False).mean()

        self.results = pd.DataFrame({
            self.name: macd_line,
            f"{self.name}_SLINE": signal_line,
        }, index=df.index)

        self.buffer = close
        return self.results

    def update(self, new_data):
        close = new_data[self.columns[0]]
        history = pd.concat([self.buffer, close])

        ema_fast = history.ewm(span=self.fast_ema, adjust=False).mean()
        ema_slow = history.ewm(span=self.slow_ema, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=self.signal, adjust=False).mean()

        new_row = pd.DataFrame({
            self.name: [macd_line.iloc[-1]],
            f"{self.name}_SLINE": [signal_line.iloc[-1]],
        }, index=new_data.index)

        self.results = pd.concat([self.results, new_row])
        self.buffer = history
        return new_row

