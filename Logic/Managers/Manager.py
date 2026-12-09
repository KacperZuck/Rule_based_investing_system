
from Logic.Static.maps import get_source_cols
from Logic.Static.indicator_map import INDICATOR_MAP
from Logic.Managers.Strategy import Strategy
import pandas as pd


class Manager():
    def __init__(self, path=None, config=None):
        self.indicators = {}
        self.strategies = {}
        self.df_data = pd.DataFrame()
        self.df_signals = pd.DataFrame()
        self.df_strategy_results = pd.DataFrame()

        self._full_df_data = pd.DataFrame()
        self._full_df_signals = pd.DataFrame()
        self._full_df_strategy_results = pd.DataFrame()
        self._sim_start_idx = 0

    def get_or_create_indicator(self, type, params, columns="CLOSE"):
        if not isinstance(params, list):
            params = [params]
        unique_name = f"{type}{params}"

        if unique_name not in self.indicators:
            indicator_meta = INDICATOR_MAP.get(type)
            if not indicator_meta:
                raise ValueError(f"Wskaznik {type} nie istnieje w INDICATOR_MAP.")

            i_class = indicator_meta.get('class')
            if not i_class:
                raise TypeError(f"Błąd konfiguracji: {type} nie ma przypisanej klasy w mapie.")

            source_cols = get_source_cols(columns)
            self.indicators[unique_name] = i_class(unique_name, params, source_cols)

        return self.indicators[unique_name]

    def get_calculated_indicator(self, indicator_name, force=False):
        indicator = self.indicators.get(indicator_name)
        if not indicator:
            return None

        if force or indicator.results is None or indicator.results.empty or len(indicator.results) != len(self.df_data):
            new_data = indicator.count(self.df_data)
            if isinstance(new_data, pd.Series):
                new_data.name = indicator_name
            elif isinstance(new_data, pd.DataFrame):
                if len(new_data.columns) == 1:
                    new_data.columns = [indicator_name]

            indicator.results = new_data

            if isinstance(new_data, pd.DataFrame):
                cols_to_drop = [c for c in new_data.columns if c in self.df_data.columns]
                if cols_to_drop:
                    self.df_data = self.df_data.drop(columns=cols_to_drop)
            elif indicator_name in self.df_data.columns:
                self.df_data = self.df_data.drop(columns=[indicator_name])

            self.df_data = pd.concat([self.df_data, new_data], axis=1)
        return indicator

    def add_custom_strategy(self, name, signal_configs, th_buy, th_sell):
        for cfg in signal_configs:
            self.get_or_create_indicator(cfg['type'], cfg['params'])

            if cfg.get('logic') == "CROSSOVER":
                target = cfg.get('logic_params', {}).get('target')
                if target in INDICATOR_MAP:
                    t_params = cfg.get('logic_params', {}).get('target_params', [])
                    self.get_or_create_indicator(target, t_params)

        new_strategy = Strategy(name, signal_configs, th_buy, th_sell)
        self.strategies[name] = new_strategy
        self.df_strategy_results[name] = 0
        return True

    def upsert_memory_strategy(self, name, signal_configs, th_buy, th_sell):
        """Dodaje lub aktualizuje strategię tymczasową w pamięci RAM (tryb Tworzenie) i wymusza przeliczenie."""
        self.add_custom_strategy(name, signal_configs, th_buy, th_sell)
        if name in self._full_df_strategy_results.columns:
            self._full_df_strategy_results = self._full_df_strategy_results.drop(columns=[name])
        if name in self.df_strategy_results.columns:
            self.df_strategy_results[name] = 0

    def recalculate_strategy_voting(self, strategy_name):
        """
        przelicza samo głosowanie strategii po odznaczeniu/zaznaczeniu wskaźnika
        lub zmianie progów Threshold Buy/Sell
        """
        strategy = self.strategies.get(strategy_name)
        if not strategy:
            return

        start_idx = getattr(self, "_sim_start_idx", 0)
        if not self._full_df_signals.empty:
            full_votes = strategy.run_voting(self._full_df_signals, start_idx=start_idx)
            self._full_df_strategy_results[strategy_name] = full_votes
            current_len = len(self.df_data)
            self.df_strategy_results[strategy_name] = full_votes.iloc[:current_len]
        elif not self.df_signals.empty:
            self.df_strategy_results[strategy_name] = strategy.run_voting(self.df_signals, start_idx=start_idx)

    def calculate(self, df):
        self.df_data = df.copy()
        self._full_df_data = pd.DataFrame()
        self._full_df_signals = pd.DataFrame()
        self._full_df_strategy_results = pd.DataFrame()

    def load_strategy(self, strategy_name, force=False, start_idx=None):
        strategy = self.strategies.get(strategy_name)
        if not strategy:
            return

        if not force and strategy.name in self.df_strategy_results.columns and not (
                self.df_strategy_results[strategy.name] == 0).all():
            return

        if self.df_signals.empty or len(self.df_signals) != len(self.df_data):
            self.df_signals = pd.DataFrame(index=self.df_data.index)
        if self.df_strategy_results.empty or len(self.df_strategy_results) != len(self.df_data):
            self.df_strategy_results = pd.DataFrame(index=self.df_data.index)

        for config in strategy.signal_configs:
            i_name = f"{config['type']}{config['params']}"
            i = self.get_calculated_indicator(i_name, force=force)

            if config.get('logic') == "CROSSOVER":
                target = config.get('logic_params', {}).get('target')
                if target in INDICATOR_MAP:
                    t_params = config.get('logic_params', {}).get('target_params', [])
                    t_name = f"{target}{t_params}"
                    self.get_calculated_indicator(t_name, force=force)

            if i is not None:
                i.add_signal(config['logic'], config['logic_params'], self.df_data)
                sig_col_name = f"{i_name}_signal"

                if isinstance(i.results, pd.DataFrame) and sig_col_name in i.results.columns:
                    self.df_signals[sig_col_name] = i.results[sig_col_name]
                elif isinstance(i.results, pd.Series) and i.results.name == sig_col_name:
                    self.df_signals[sig_col_name] = i.results
                else:
                    self.df_signals[sig_col_name] = 0

        eff_start = self._sim_start_idx if start_idx is None else int(start_idx)
        self.df_strategy_results[strategy.name] = strategy.run_voting(self.df_signals, start_idx=eff_start)

    def ensure_precalculated(self, full_df: pd.DataFrame, strategy_name: str, sim_start_idx: int = 0):
        """Wywoływane na starcie. Wektorowo przelicza cały okres i buforuje w pamięci RAM."""
        sim_start_idx = max(0, int(sim_start_idx))
        needs_recalc = (
                self._full_df_data.empty
                or len(self._full_df_data) != len(full_df)
                or strategy_name not in self._full_df_strategy_results.columns
        )

        if needs_recalc:
            self._sim_start_idx = sim_start_idx
            current_len = len(self.df_data) if not self.df_data.empty else len(full_df)

            self.df_data = full_df.copy()
            self.load_strategy(strategy_name, force=True, start_idx=sim_start_idx)

            self._full_df_data = self.df_data.copy()
            self._full_df_signals = self.df_signals.copy()
            self._full_df_strategy_results = self.df_strategy_results.copy()

            for ind in self.indicators.values():
                if ind.results is not None:
                    ind._full_results = ind.results.copy()

            self.set_simulation_slice(current_len)
        elif self._sim_start_idx != sim_start_idx:
            # Zmieniło się samo okno symulacji -> błyskawicznie przelicz tylko głosowanie
            self._sim_start_idx = sim_start_idx
            self.recalculate_strategy_voting(strategy_name)

    def set_simulation_slice(self, end_idx: int):
        """Błyskawicznie ustawia wycinek widocznych danych do kroku end_idx (O(1))."""
        if self._full_df_data.empty:
            return

        self.df_data = self._full_df_data.iloc[:end_idx]
        self.df_signals = self._full_df_signals.iloc[:end_idx]
        self.df_strategy_results = self._full_df_strategy_results.iloc[:end_idx]

        for ind in self.indicators.values():
            if hasattr(ind, '_full_results') and ind._full_results is not None:
                ind.results = ind._full_results.iloc[:end_idx]

    def calculate_new_candle(self, df, strategy_name=None):
        """Metoda zachowana dla wstecznej kompatybilności, obsługiwana przez slice."""
        current_date = df.index[0]
        if current_date in self._full_df_data.index:
            idx = self._full_df_data.index.get_loc(current_date)
            self.set_simulation_slice(idx + 1)

        strat_to_check = strategy_name if strategy_name else (list(self.strategies.keys())[0] if self.strategies else None)

        if strat_to_check and not self.df_strategy_results.empty and strat_to_check in self.df_strategy_results.columns:
            return self.df_strategy_results.loc[[current_date]]
        return pd.DataFrame()