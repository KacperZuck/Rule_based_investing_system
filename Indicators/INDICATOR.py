import numpy as np
import pandas as pd
from Logic.Static.maps import SIGNALS_MAP, BUY, SELL, NEUTRAL
from Logic.Static.maps import CANDLESTICK


class Indicator:
    def __init__(self, name, params, columns):
        self.name = name
        self.params = params
        self.columns = columns
        self.results = pd.DataFrame()  # do przechowywania dancyh
        self.last_signal = NEUTRAL

    def count(self, df):
        raise NotImplementedError(f"Indicator {self.name} not implemented")

    def update(self, new_data):
        raise NotImplementedError(f"Indicator {self.name}, lacking update function")

    def add_signal(self, logic_type, logic_params, all_results):
        logic_func = getattr(self, SIGNALS_MAP[logic_type])
        sig_col = f"{self.name}_signal"

        raw_state = logic_func(logic_params, all_results)

        # Filtrowanie duplikatów stanu
        final_signals = raw_state.replace(NEUTRAL, np.nan).ffill().fillna(NEUTRAL)

        if not final_signals.empty:
            self.last_signal = final_signals.iloc[-1]
        else:
            self.last_signal = NEUTRAL

            # 4. Zapis
        if self.results is None or self.results.empty:
            self.results = pd.DataFrame({self.name: all_results[self.name]}, index=all_results.index)

        self.results[sig_col] = final_signals.astype(int)

        return self.results[[sig_col]]

    def update_signal(self, logic_type, logic_params, all_results):
        sig_col = f"{self.name}_signal"
        logic_func = getattr(self, SIGNALS_MAP[logic_type])

        # Pobierz surowy stan (obecna strefa) na NAJNOWSZEJ świecy
        raw_val = logic_func(logic_params, all_results).iloc[-1]

        # Logika State Live: Jeśli pojawił się nowy, konkretny sygnał (1 lub -1), nadpisz stan.
        # W przeciwnym razie (gdy raw_val == 0), TRZYMAMY POPRZEDNI STAN.
        if raw_val != NEUTRAL:
            self.last_signal = raw_val

        # final_val to teraz nasz ciągły stan
        final_val = self.last_signal
        last_idx = all_results.index[-1]

        if self.results is None or self.results.empty:
            self.results = pd.DataFrame({self.name: [all_results[self.name].iloc[-1]], sig_col: [final_val]},
                                        index=[last_idx])
        else:
            if sig_col not in self.results.columns:
                self.results[sig_col] = NEUTRAL
            self.results.loc[last_idx, sig_col] = final_val

        return self.results[[sig_col]].iloc[[-1]]

    def logic_threshold(self, p, all_results):
        s = all_results[self.name]
        low_val = float(p.get('low')) if p.get('low') is not None else -np.inf
        high_val = float(p.get('high')) if p.get('high') is not None else np.inf

        if low_val == high_val and low_val not in [-np.inf, np.inf]:
            cond_buy = s > low_val
            cond_sell = s < high_val
        else:
            cond_buy = s < low_val
            cond_sell = s > high_val

        return pd.Series(np.select([cond_buy, cond_sell], [BUY, SELL], default=NEUTRAL), index=all_results.index)

    def logic_crossover(self, p, all_results):
        a = all_results[self.name]

        target_base = p.get('target')
        target_params = p.get('target_params', [])
        target_full_name = f"{target_base}{target_params}" if target_base else None

        is_price_target = False

        if target_full_name in all_results.columns:
            b = all_results[target_full_name]
        else:
            b = all_results[CANDLESTICK['CLOSE']]
            is_price_target = True

        if isinstance(b, pd.Series):
            b = b.reindex(a.index)

        if self.name.startswith("BB"):
            bb_mid = all_results[f"{self.name}_MID"]
            b = all_results[CANDLESTICK['CLOSE']]
            buy = b > bb_mid
            sell = b < bb_mid

            return pd.Series(np.select([buy, sell], [BUY, SELL], default=NEUTRAL), index=all_results.index)

        if is_price_target:
            buy = b > a
            sell = b < a
        else:
            buy = a > b
            sell = a < b

        return pd.Series(np.select([buy, sell], [BUY, SELL], default=NEUTRAL), index=all_results.index)