import pandas as pd
import numpy as np
from Logic.Indicators.INDICATOR import Indicator
from Logic.Static.maps import CANDLESTICK


class MFI(Indicator):
    def __init__(self, name, params, columns):
        super().__init__(name, params, columns)
        self.period = int(params[0]) if len(params) > 0 else 14
        self.N = self.period
        self.last_tp = None
        self.surplus_flow_buffer = None
        self.negative_flow_buffer = None

    @staticmethod
    def _compute_mfi_scalar(sum_surplus: float, sum_negative: float) -> float:
        if sum_negative == 0.0:
            return 100.0 if sum_surplus > 0.0 else 50.0
        mr = sum_surplus / sum_negative
        return 100.0 - (100.0 / (1.0 + mr))

    def count(self, df):
        high = df[CANDLESTICK["HIGH"]].astype(float)
        low = df[CANDLESTICK["LOW"]].astype(float)
        close = df[CANDLESTICK["CLOSE"]].astype(float)
        volume = df[CANDLESTICK["VOLUME"]].astype(float)

        tp = (high + low + close) / 3.0
        rmf = tp * volume
        tp_diff = tp.diff()

        surplus_flow = pd.Series(np.where(tp_diff > 0, rmf, 0.0), index=df.index, dtype=float)
        negative_flow = pd.Series(np.where(tp_diff < 0, rmf, 0.0), index=df.index, dtype=float)

        pos_sum = surplus_flow.rolling(window=self.N, min_periods=self.N).sum()
        neg_sum = negative_flow.rolling(window=self.N, min_periods=self.N).sum()

        valid_mask = pos_sum.notna() & neg_sum.notna()
        mfi_vals = np.full(len(df), np.nan, dtype=float)

        zero_neg = valid_mask & (neg_sum == 0.0)
        both_zero = zero_neg & (pos_sum == 0.0)
        only_pos = zero_neg & (pos_sum > 0.0)
        regular = valid_mask & (neg_sum > 0.0)

        mfi_vals[both_zero.to_numpy()] = 50.0
        mfi_vals[only_pos.to_numpy()] = 100.0
        if regular.any():
            mr = pos_sum[regular] / neg_sum[regular]
            mfi_vals[regular.to_numpy()] = 100.0 - (100.0 / (1.0 + mr.to_numpy()))

        self.results = pd.DataFrame({self.name: mfi_vals}, index=df.index)
        self.last_tp = float(tp.iloc[-1]) if len(tp) > 0 else None
        self.surplus_flow_buffer = surplus_flow.tail(self.N).reset_index(drop=True)
        self.negative_flow_buffer = negative_flow.tail(self.N).reset_index(drop=True)

        return self.results

    def update(self, df):
        if self.surplus_flow_buffer is None:
            self.surplus_flow_buffer = pd.Series(dtype=float)
        if self.negative_flow_buffer is None:
            self.negative_flow_buffer = pd.Series(dtype=float)

        new_vals = []
        for i in range(len(df)):
            high = float(df[CANDLESTICK["HIGH"]].iloc[i])
            low = float(df[CANDLESTICK["LOW"]].iloc[i])
            close = float(df[CANDLESTICK["CLOSE"]].iloc[i])
            volume = float(df[CANDLESTICK["VOLUME"]].iloc[i])

            tp = (high + low + close) / 3.0
            rmf = tp * volume

            if self.last_tp is None:
                sf, nf = 0.0, 0.0
            elif tp > self.last_tp:
                sf, nf = rmf, 0.0
            elif tp < self.last_tp:
                sf, nf = 0.0, rmf
            else:
                sf, nf = 0.0, 0.0

            self.surplus_flow_buffer = pd.concat(
                [self.surplus_flow_buffer, pd.Series([sf], dtype=float)], ignore_index=True
            ).tail(self.N)
            self.negative_flow_buffer = pd.concat(
                [self.negative_flow_buffer, pd.Series([nf], dtype=float)], ignore_index=True
            ).tail(self.N)

            if len(self.surplus_flow_buffer) < self.N:
                mfi = np.nan
            else:
                mfi = self._compute_mfi_scalar(
                    float(self.surplus_flow_buffer.sum()),
                    float(self.negative_flow_buffer.sum()),
                )

            new_vals.append(mfi)
            self.last_tp = tp

        result = pd.DataFrame({self.name: new_vals}, index=df.index)
        self.results = pd.concat([self.results, result]) if self.results is not None else result
        return result