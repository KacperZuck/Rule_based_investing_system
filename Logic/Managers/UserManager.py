import os

import pandas as pd
import yaml

from Logic.Managers.Manager import Manager


class UserManager(Manager):
    def __init__(self, strategy_repo, asset_data: pd.DataFrame = None, ticker: str = None):
        super().__init__()
        # self.user_id = "admin"
        self.df = asset_data
        self.ticker = ticker
        self.strategy_repo = strategy_repo

        self.config_db = {}
        self.load_config()

    def load_config(self):
        self.df_strategies = self.strategy_repo.get_strategies_main_page()

        # TODO: Przetłumaczenie wierszy DataFrame z SQL na parametry Python (add_custom_strategy)
        # Będzie to wymagało wyciągnięcia konfiguracji sygnałów dla każdego ID strategii.
        pass

    def calculate_init(self):

        #TODO NARAZIE __ ALE DO PRZEROBIENIA
        if self.df is None or self.df.empty:
            print("Brak danych (self.df) do inicjalizacji w UserManager.")
            return

        print(f"Inicjalizacja środowiska dla {len(self.df)} świec (leniwe liczenie na żądanie).")
        self.calculate(self.df)
        self.calculate_signals(self.df)

    def get_strategies_config(self):
        """Wyrzuca słownik obecnego stanu, gotowy do wysłania do SQL (AssetRepository)."""
        return [
            {
                "name": strategy.name,
                "signals": strategy.signal_configs,
                "threshold_buy": strategy.threshold_buy,
                "threshold_sell": strategy.threshold_sell
            } for strategy in self.df_strategies.values()
        ]