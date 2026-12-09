import pandas as pd
from Logic.Indicators.INDICATOR import Indicator


class EMA(Indicator):
    def __init__(self, name, params, columns):
        super().__init__(name, params, columns)
        self.period = int(params[0]) if len(params) > 0 else 14
        self.buffer = None

    def count(self, df):
        series = df[self.columns[0]].astype(float)
        ema_vals = series.ewm(span=self.period, adjust=False).mean()

        self.results = pd.DataFrame({self.name: ema_vals}, index=df.index)
        self.buffer = series
        return self.results

    def update(self, new_data):
        series = new_data[self.columns[0]].astype(float)
        history = pd.concat([self.buffer, series]) if self.buffer is not None else series

        ema_vals = history.ewm(span=self.period, adjust=False).mean()
        new_candle = pd.DataFrame(
            {self.name: ema_vals.iloc[-len(series):].to_numpy()},
            index=new_data.index,
        )

        self.results = pd.concat([self.results, new_candle]) if self.results is not None else new_candle
        self.buffer = history
        return new_candle