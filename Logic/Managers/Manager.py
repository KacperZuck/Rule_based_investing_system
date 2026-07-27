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
        """Leniwe ładowanie: oblicza i dokleja wyniki wskaźnika tylko, jeśli nie były wcześniej policzone."""
        indicator = self.indicators.get(indicator_name)
        if not indicator:
            return None

        # Oblicz tylko wtedy, gdy wyniki są puste
        if indicator.results is None or indicator.results.empty:
            print(f"Obliczanie wskaźnika na pełnych danych: {indicator_name}")
            new_data = indicator.count(self.df_data)
            self.df_data = pd.concat([self.df_data, new_data], axis=1)

        return indicator

    def add_custom_strategy(self, name, signal_configs, th_buy, th_sell):
        """
        Tworzy strategię na podstawie listy konfiguracji sygnałów.
        signal_configs to lista słowników: {"type", "params", "logic", "logic_params"}
        """
        for cfg in signal_configs:
            self.get_or_create_indicator(cfg['type'], cfg['params'])

            if cfg['logic'] == "CROSSOVER":
                target = cfg['logic_params'].get('target')
                if target in INDICATOR_MAP:
                    t_params = cfg['logic_params'].get('target_params', [])
                    self.get_or_create_indicator(target, t_params)

        # Przekazujemy progi do konstruktora Strategy
        new_strategy = Strategy(name, signal_configs, th_buy, th_sell)
        self.strategies[name] = new_strategy

        self.df_strategy_results[name] = 0
        return True

    def calculate(self, df):
        self.df_data = df.copy()

    def calculate_strategy(self, df):
        """Aktualizuje wskaźniki w czasie symulacji, ale tylko te zainicjowane."""
        active_indicator_names = set()
        for strategy in self.strategies.values():
            for config in strategy.signal_configs:
                active_indicator_names.add(f"{config['type']}{config['params']}")

        new_values = []
        for name in active_indicator_names:
            if name in self.indicators:
                ind = self.indicators[name]
                # Zabezpieczenie: Aktualizujemy tylko te wskaźniki, które zostały wcześniej załadowane
                if ind.results is not None and not ind.results.empty:
                    new_values.append(ind.update(df))

        new_candle = pd.concat([df] + new_values, axis=1)
        self.df_data = pd.concat([self.df_data, new_candle], axis=0).sort_index()

        new_signals = pd.DataFrame(index=df.index)

        for strat_name, strategy in self.strategies.items():
            # Pomijamy przeliczanie sygnałów dla strategii, które nie zostały wywołane
            if strat_name not in self.df_strategy_results.columns:
                continue

            for config in strategy.signal_configs:
                i_name = f"{config['type']}{config['params']}"
                i = self.indicators.get(i_name)

                if i and i.results is not None and not i.results.empty:
                    signal_update = i.update_signal(config['logic'], config['logic_params'], self.df_data)
                    new_signals.at[df.index[0], f"{i_name}_signal"] = signal_update.iat[0, 0]

        if not new_signals.empty:
            self.df_signals = pd.concat([self.df_signals, new_signals], axis=0)

        new_vote = pd.DataFrame(index=df.index)
        for strat_name, strategy in self.strategies.items():
            if strat_name in self.df_strategy_results.columns:
                vote_result = strategy.run_voting(self.df_signals)
                new_vote[strategy.name] = vote_result.iloc[-1]

        if not new_vote.empty:
            self.df_strategy_results = pd.concat([self.df_strategy_results, new_vote], axis=0)

        return new_vote

    def calculate_new_candle(self, df):
        active_indicator_names = set()
        for strategy in self.strategies.values():
            for config in strategy.signal_configs:
                i_name = f"{config['type']}{config['params']}"
                active_indicator_names.add(i_name)

        new_values = []
        for name in active_indicator_names:
            if name in self.indicators:
                new_values.append(self.indicators[name].update(df))

        new_candle = pd.concat([df] + new_values, axis=1)

        self.df_data = pd.concat(
            [self.df_data, new_candle],axis=0
        ).sort_index()

        new_signals = pd.DataFrame(index=df.index)

        for strat_name, strategy in self.strategies.items():

            for config in strategy.signal_configs:
                i_name = f"{config['type']}{config['params']}"
                i = self.indicators[i_name]

                signal_update = i.update_signal(
                    config['logic'],
                    config['logic_params'],
                    self.df_data
                )
                signal_name = f"{i_name}_signal"
                new_signals.at[
                    df.index[0],
                    signal_name
                ] = signal_update.iat[0, 0]
                print(f"    {signal_name}__:")

        self.df_signals = pd.concat(
            [self.df_signals, new_signals],
            axis=0
        )

        new_vote = pd.DataFrame(index=df.index)

        for strat_name, strategy in self.strategies.items():
            vote_result = strategy.run_voting(
                self.df_signals
            )

            new_vote[strategy.name] = vote_result.iloc[-1]

        self.df_strategy_results = pd.concat(
            [self.df_strategy_results, new_vote],
            axis=0)

        print(f"        {self.df_signals}")
        print(f"        {self.df_strategy_results}")
        return new_vote
