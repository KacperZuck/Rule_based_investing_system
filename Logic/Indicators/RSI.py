import numpy as np
import pandas as pd

from Logic.Indicators.INDICATOR import Indicator


class RSI(Indicator):
    def __init__(self, name, params, columns):
        super().__init__(name, params, columns)
        self.last_price = None
        self.gain_buffer = None
        self.loss_buffer = None
        self.N = params[0]

    def _get_col_name(self):
        return self.columns[0] if isinstance(self.columns, list) else self.columns

    def count(self, df):
        if df.empty:
            self.results = pd.DataFrame({self.name: []}, index=df.index)
            return self.results

        col_name = self._get_col_name()
        data = df[col_name].astype(float)
        delta = data.diff()

        gain = delta.clip(lower=0.0)
        loss = -delta.clip(upper=0.0)

        avg_gain = gain.rolling(window=self.N).mean()
        avg_loss = loss.rolling(window=self.N).mean()

        valid = avg_gain.notna() & avg_loss.notna()
        safe_loss = avg_loss.replace(0.0, np.nan)
        rs = avg_gain / safe_loss
        calc_rsi = 100.0 - (100.0 / (1.0 + rs))

        series = pd.Series(np.nan, index=df.index, dtype=float)
        series[valid & (avg_loss > 0.0)] = calc_rsi[valid & (avg_loss > 0.0)]
        series[valid & (avg_loss == 0.0) & (avg_gain > 0.0)] = 100.0
        series[valid & (avg_loss == 0.0) & (avg_gain == 0.0)] = 50.0

        self.last_price = float(data.iloc[-1])
        self.gain_buffer = gain.tail(self.N).reset_index(drop=True)
        self.loss_buffer = loss.tail(self.N).reset_index(drop=True)
        self.results = pd.DataFrame({self.name: series}, index=df.index)
        return self.results

    def update(self, df):
        col_name = self._get_col_name()
        current_price = float(df[col_name].iloc[0])

        if self.last_price is None:
            self.last_price = current_price
            new_rsi = np.nan
        else:
            delta = current_price - self.last_price
            gain_today = max(delta, 0.0)
            loss_today = max(-delta, 0.0)

            self.gain_buffer = pd.concat(
                [self.gain_buffer, pd.Series([gain_today])], ignore_index=True
            ).tail(self.N)
            self.loss_buffer = pd.concat(
                [self.loss_buffer, pd.Series([loss_today])], ignore_index=True
            ).tail(self.N)

            if len(self.gain_buffer) < self.N or self.gain_buffer.isna().any() or self.loss_buffer.isna().any():
                new_rsi = np.nan
            else:
                avg_gain = float(self.gain_buffer.mean())
                avg_loss = float(self.loss_buffer.mean())

                if avg_loss == 0.0:
                    new_rsi = 100.0 if avg_gain > 0.0 else 50.0
                else:
                    rs = avg_gain / avg_loss
                    new_rsi = 100.0 - (100.0 / (1.0 + rs))

        result = pd.DataFrame({self.name: [new_rsi]}, index=df.index)
        self.results = pd.concat([self.results, result])
        self.last_price = current_price
        return result