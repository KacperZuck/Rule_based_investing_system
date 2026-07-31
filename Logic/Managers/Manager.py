import os
import yaml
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

    def get_or_create_indicator(self, type, params, columns="CLOSE"):
        if not isinstance(params, list):
            params = [params]
        unique_name = f"{type}{params}"

        if unique_name not in self.indicators:
            indicator_meta = INDICATOR_MAP.get(type)

            if not indicator_meta:
                raise ValueError(f"Wskaznik {type} nie istnieje w INDICATOR_MAP. "
                                 f"Dostępne klucze: {list(INDICATOR_MAP.keys())}")

            i_class = indicator_meta.get('class')

            if not i_class:
                raise TypeError(f"Błąd konfiguracji: {type} nie ma przypisanej klasy w mapie.")

            source_cols = get_source_cols(columns)
            self.indicators[unique_name] = i_class(unique_name, params, source_cols)

        return self.indicators[unique_name]

    def get_calculated_indicator(self, indicator_name):
        indicator = self.indicators.get(indicator_name)
        if not indicator:
            return None

        if indicator.results is None or indicator.results.empty:
            print(f"Obliczanie wskaźnika na pełnych danych: {indicator_name}")
            new_data = indicator.count(self.df_data)
            if isinstance(new_data, pd.Series):
                new_data.name = indicator_name
            elif isinstance(new_data, pd.DataFrame):
                if len(new_data.columns) == 1:
                    new_data.columns = [indicator_name]

            indicator.results = new_data

            if indicator_name in self.df_data.columns:
                self.df_data = self.df_data.drop(columns=[indicator_name])

            self.df_data = pd.concat([self.df_data, new_data], axis=1)
        return indicator

    def add_custom_strategy(self, name, signal_configs, th_buy, th_sell):
        for cfg in signal_configs:
            self.get_or_create_indicator(cfg['type'], cfg['params'])

            if cfg['logic'] == "CROSSOVER":
                target = cfg['logic_params'].get('target')
                if target in INDICATOR_MAP:
                    t_params = cfg['logic_params'].get('target_params', [])
                    self.get_or_create_indicator(target, t_params)

        new_strategy = Strategy(name, signal_configs, th_buy, th_sell)
        self.strategies[name] = new_strategy

        self.df_strategy_results[name] = 0
        return True

    def calculate(self, df):
        self.df_data = df.copy()

    def load_strategy(self, strategy_name):

        strategy = self.strategies.get(strategy_name)
        if not strategy:
            return

        if strategy.name in self.df_strategy_results.columns and not (
                self.df_strategy_results[strategy.name] == 0).all():
            return

        print(f"Leniwe wyliczanie sygnałów dla strategii: {strategy.name}")

        if self.df_signals.empty:
            self.df_signals = pd.DataFrame(index=self.df_data.index)
        if self.df_strategy_results.empty:
            self.df_strategy_results = pd.DataFrame(index=self.df_data.index)

        for config in strategy.signal_configs:
            i_name = f"{config['type']}{config['params']}"
            i = self.get_calculated_indicator(i_name)

            # --- POPRAWKA 1: Leniwe ładowanie wskaźnika docelowego (target) ---
            if config.get('logic') == "CROSSOVER":
                target = config['logic_params'].get('target')
                if target in INDICATOR_MAP:
                    t_params = config['logic_params'].get('target_params', [])
                    t_name = f"{target}{t_params}"
                    self.get_calculated_indicator(t_name)
            # ------------------------------------------------------------------

            if i is not None:
                i.add_signal(config['logic'], config['logic_params'], self.df_data)
                sig_col_name = f"{i_name}_signal"

                if isinstance(i.results, pd.DataFrame) and sig_col_name in i.results.columns:
                    self.df_signals[sig_col_name] = i.results[sig_col_name]
                elif isinstance(i.results, pd.Series) and i.results.name == sig_col_name:
                    self.df_signals[sig_col_name] = i.results
                else:
                    self.df_signals[sig_col_name] = 0

        self.df_strategy_results[strategy.name] = strategy.run_voting(self.df_signals)

    def calculate_new_candle(self, df):
        # 1. Wyciągamy aktualną datę nowej świecy
        current_date = df.index[0]

        # 2. Bezpiecznie dopisujemy surowe dane (OHLCV) z nowej świeczki do głównej ramki
        for col in df.columns:
            self.df_data.at[current_date, col] = df.at[current_date, col]

        # 3. KRYTYCZNA POPRAWKA: Przeliczamy wskaźniki na zaktualizowanej PEŁNEJ historii.
        # Gwarantuje to, że wskaźniki rekursywne (jak EMA) będą miały ciągłość danych!
        for name, indicator in self.indicators.items():
            new_data = indicator.count(self.df_data)

            # Wymuszamy poprawne nazewnictwo, by CrossOver wiedział, czego szukać
            if isinstance(new_data, pd.Series):
                new_data.name = name
                val = new_data.iloc[-1]
            elif isinstance(new_data, pd.DataFrame):
                if len(new_data.columns) == 1:
                    new_data.columns = [name]
                val = new_data.iloc[-1, 0]
            else:
                val = new_data

            # Zapisujemy wyliczone wartości z powrotem do wskaźnika i do bazy
            indicator.results = new_data
            self.df_data.at[current_date, name] = val

        # --- LOGIKA SYGNAŁÓW POZOSTAJE BEZ ZMIAN ---
        new_signals = pd.DataFrame(index=[current_date])

        for strat_name, strategy in self.strategies.items():
            if strat_name in self.df_strategy_results.columns:
                for config in strategy.signal_configs:
                    i_name = f"{config['type']}{config['params']}"
                    i = self.indicators.get(i_name)

                    if i and i.results is not None and not i.results.empty:
                        sig_update = i.update_signal(config['logic'], config['logic_params'], self.df_data)
                        sig_col_name = f"{i_name}_signal"

                        if isinstance(sig_update, pd.Series):
                            new_signals.at[current_date, sig_col_name] = sig_update.iloc[-1]
                        elif isinstance(sig_update, pd.DataFrame):
                            new_signals.at[current_date, sig_col_name] = sig_update.iloc[-1, 0]

        if not new_signals.empty:
            if self.df_signals.empty:
                self.df_signals = new_signals
            else:
                self.df_signals.loc[current_date] = new_signals.iloc[0]

        # --- GŁOSOWANIE STRATEGII ---
        new_vote = pd.DataFrame(index=[current_date])
        for strat_name, strategy in self.strategies.items():
            if strat_name in self.df_strategy_results.columns:
                vote_result = strategy.run_voting(self.df_signals)
                new_vote[strategy.name] = vote_result.iloc[-1]

        if not new_vote.empty:
            if self.df_strategy_results.empty:
                self.df_strategy_results = new_vote
            else:
                self.df_strategy_results.loc[current_date] = new_vote.iloc[0]

        return new_vote