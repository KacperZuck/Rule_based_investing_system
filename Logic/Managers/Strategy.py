import copy
import pandas as pd


class Strategy:
    def __init__(self, name, signal_configs, threshold_buy=1.0, threshold_sell=1.0):
        self.name = name
        self.signal_configs = []

        for cfg in signal_configs:
            c_copy = copy.deepcopy(cfg)
            c_copy.setdefault('enabled', True)
            self.signal_configs.append(c_copy)

        self.threshold_sell = float(threshold_sell) if threshold_sell is not None else 0.5
        self.threshold_buy = float(threshold_buy) if threshold_buy is not None else 0.5
        self.results = pd.Series(dtype=int)

    def run_voting(self, manager_df: pd.DataFrame, start_idx: int = 0) -> pd.Series:
        active_configs = [conf for conf in self.signal_configs if conf.get('enabled', True)]
        if not active_configs or manager_df.empty:
            self.results = pd.Series(0, index=manager_df.index)
            return self.results

        sig_cols = [f"{conf['type']}{conf['params']}_signal" for conf in active_configs]
        existing_cols = [col for col in sig_cols if col in manager_df.columns]
        if not existing_cols:
            self.results = pd.Series(0, index=manager_df.index)
            return self.results

        signals_count = len(active_configs)
        votes = manager_df[existing_cols]

        buy_sum = (votes == 1).sum(axis=1)
        sell_sum = (votes == -1).sum(axis=1)

        cond_buy = ((buy_sum / signals_count) >= self.threshold_buy) & (buy_sum > 0)
        cond_sell = ((sell_sum / signals_count) >= self.threshold_sell) & (sell_sum > 0)
        is_tie = cond_buy & cond_sell

        result = pd.Series(0, index=manager_df.index)
        result[cond_buy & ~is_tie] = 1
        result[cond_sell & ~is_tie] = -1

        if start_idx > 0:
            result.iloc[:start_idx] = 0
        set_state = result.replace(0, pd.NA).ffill().fillna(0)

        impulses = pd.Series(0, index=manager_df.index)
        impulses[(set_state == 1) & (set_state.shift(1) != 1)] = 1
        impulses[(set_state == -1) & (set_state.shift(1) != -1)] = -1

        self.results = impulses
        return self.results