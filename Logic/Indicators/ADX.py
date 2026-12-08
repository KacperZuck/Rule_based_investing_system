import pandas as pd
import numpy as np
from Logic.Indicators.INDICATOR import Indicator
from Logic.Static.maps import CANDLESTICK


class ADX(Indicator):
    def __init__(self, name, params, columns):
        super().__init__(name, params, columns)
        self.N = params[0]
        self.last_row = None
        self.tr_buffer = None
        self.pl_dm_buffer = None
        self.min_dm_buffer = None
        self.dx_buffer = None

    def count(self, df):
        if df.empty:
            self.results = pd.DataFrame({self.name: []}, index=df.index)
            return self.results

        high = df[CANDLESTICK["HIGH"]].astype(float)
        low = df[CANDLESTICK["LOW"]].astype(float)
        close = df[CANDLESTICK["CLOSE"]].astype(float)

        prev_close = close.shift(1)
        tr = pd.concat(
            [
                high - low,
                (high - prev_close).abs(),
                (low - prev_close).abs(),
            ],
            axis=1,
        ).max(axis=1)
        tr.iloc[0] = np.nan

        up_move = high - high.shift(1)
        down_move = low.shift(1) - low

        pl_dm_raw = pd.Series(
            np.where((up_move > down_move) & (up_move > 0.0), up_move, 0.0),
            index=df.index,
            dtype=float,
        )
        min_dm_raw = pd.Series(
            np.where((down_move > up_move) & (down_move > 0.0), down_move, 0.0),
            index=df.index,
            dtype=float,
        )
        pl_dm_raw.iloc[0] = np.nan
        min_dm_raw.iloc[0] = np.nan

        s_tr = tr.rolling(window=self.N).mean()
        s_pl_dm = pl_dm_raw.rolling(window=self.N).mean()
        s_min_dm = min_dm_raw.rolling(window=self.N).mean()

        pl_di = pd.Series(
            np.where(s_tr > 0.0, 100.0 * s_pl_dm / s_tr, np.where(s_tr.notna(), 0.0, np.nan)),
            index=df.index,
            dtype=float,
        )
        min_di = pd.Series(
            np.where(s_tr > 0.0, 100.0 * s_min_dm / s_tr, np.where(s_tr.notna(), 0.0, np.nan)),
            index=df.index,
            dtype=float,
        )

        di_sum = pl_di + min_di
        dx = pd.Series(
            np.where(
                di_sum > 0.0,
                100.0 * (pl_di - min_di).abs() / di_sum,
                np.where(di_sum.notna(), 0.0, np.nan),
            ),
            index=df.index,
            dtype=float,
        )

        adx_series = dx.rolling(window=self.N).mean()

        self.last_row = df.iloc[-1]
        self.tr_buffer = tr.tail(self.N).reset_index(drop=True)
        self.pl_dm_buffer = pl_dm_raw.tail(self.N).reset_index(drop=True)
        self.min_dm_buffer = min_dm_raw.tail(self.N).reset_index(drop=True)
        self.dx_buffer = dx.tail(self.N).reset_index(drop=True)
        self.results = pd.DataFrame({self.name: adx_series}, index=df.index)
        return self.results

    def update(self, new_df):
        if self.last_row is None or new_df.empty:
            return pd.DataFrame({self.name: [np.nan]}, index=new_df.index)

        h_new = float(new_df[CANDLESTICK["HIGH"]].iloc[0])
        l_new = float(new_df[CANDLESTICK["LOW"]].iloc[0])
        prev_h = float(self.last_row[CANDLESTICK["HIGH"]])
        prev_l = float(self.last_row[CANDLESTICK["LOW"]])
        prev_c = float(self.last_row[CANDLESTICK["CLOSE"]])

        tr_today = max(h_new - l_new, abs(h_new - prev_c), abs(l_new - prev_c))
        up_move = h_new - prev_h
        down_move = prev_l - l_new

        pl_dm_today = up_move if (up_move > down_move and up_move > 0.0) else 0.0
        min_dm_today = down_move if (down_move > up_move and down_move > 0.0) else 0.0

        self.tr_buffer = pd.concat([self.tr_buffer, pd.Series([tr_today])], ignore_index=True).tail(self.N)
        self.pl_dm_buffer = pd.concat([self.pl_dm_buffer, pd.Series([pl_dm_today])], ignore_index=True).tail(self.N)
        self.min_dm_buffer = pd.concat([self.min_dm_buffer, pd.Series([min_dm_today])], ignore_index=True).tail(self.N)

        if len(self.tr_buffer) < self.N or self.tr_buffer.isna().any():
            dx = np.nan
        else:
            s_tr = float(self.tr_buffer.mean())
            s_pl_dm = float(self.pl_dm_buffer.mean())
            s_min_dm = float(self.min_dm_buffer.mean())

            pl_di = (100.0 * s_pl_dm / s_tr) if s_tr > 0.0 else 0.0
            min_di = (100.0 * s_min_dm / s_tr) if s_tr > 0.0 else 0.0
            di_sum = pl_di + min_di
            dx = (100.0 * abs(pl_di - min_di) / di_sum) if di_sum > 0.0 else 0.0

        self.dx_buffer = pd.concat([self.dx_buffer, pd.Series([dx])], ignore_index=True).tail(self.N)
        if len(self.dx_buffer) < self.N or self.dx_buffer.isna().any():
            adx_val = np.nan
        else:
            adx_val = float(self.dx_buffer.mean())

        new_result = pd.DataFrame({self.name: [adx_val]}, index=new_df.index)
        self.results = pd.concat([self.results, new_result])
        self.last_row = new_df.iloc[0]
        return new_result