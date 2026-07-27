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
        """Ładuje kopie tabel do RAM i buduje strategie w pamięci."""
        print("Pobieranie bazy konfiguracyjnej do pamięci (RAM)...")
        self.config_db = self.strategy_repo.get_config_tables()

        if not self.config_db:
            print("Brak danych konfiguracyjnych w bazie.")
            return

        df_strat = self.config_db['Strategy']
        df_sig = self.config_db['SignalConfig']
        df_ind = self.config_db['Indicator']
        df_param = self.config_db['IndicatorParameter']
        df_logic = self.config_db['Logic']

        # Iterujemy przez każdą strategię z tabeli Strategy
        for _, strat_row in df_strat.iterrows():
            strat_id = strat_row['id_strategy']
            strat_name = strat_row['name']
            t_buy = strat_row['thresholdBuy']
            t_sell = strat_row['thresholdSell']

            strat_signals = df_sig[df_sig['id_strategy'] == strat_id]
            signal_configs_list = []

            for _, sig_row in strat_signals.iterrows():
                # 1. Odzyskiwanie nazwy logiki ("THRESHOLD", "CROSSOVER" itp.)
                logic_row = df_logic[df_logic['id_logic'] == sig_row['id_logic']]
                logic_type = logic_row.iloc[0]['type'] if not logic_row.empty else None

                # 2. Odzyskiwanie danych Wskaźnika Głównego
                ind_row = df_ind[df_ind['id_indicator'] == sig_row['id_indicator']]
                ind_type = ind_row.iloc[0]['code'] if not ind_row.empty else None
                ind_source = ind_row.iloc[0]['source_type'] if not ind_row.empty else "CLOSE"

                # 3. Odzyskiwanie Parametrów Wskaźnika Głównego
                params_df = df_param[df_param['id_indicator'] == sig_row['id_indicator']]
                # Zakładamy kolejność rosnącą po id_parameter
                params_list = params_df.sort_values('id_parameter')['value'].tolist()

                # 4. Parametry Logiki (thresholds)
                logic_params = {}
                if pd.notna(sig_row['thresholdLow']):
                    logic_params['low'] = sig_row['thresholdLow']
                if pd.notna(sig_row['thresholdHigh']):
                    logic_params['high'] = sig_row['thresholdHigh']

                # 5. Odzyskiwanie Wskaźnika Celu (jeśli występuje targetIdicatorId)
                if pd.notna(sig_row['targetIndicatorId']):
                    t_ind_id = sig_row['targetIndicatorId']
                    t_ind_row = df_ind[df_ind['id_indicator'] == t_ind_id]
                    if not t_ind_row.empty:
                        logic_params['target'] = t_ind_row.iloc[0]['code']

                        t_params_df = df_param[df_param['id_indicator'] == t_ind_id]
                        logic_params['target_params'] = t_params_df.sort_values('id_parameter')['value'].tolist()

                # Składamy docelowy słownik sygnału
                signal_cfg = {
                    "type": ind_type,
                    "params": params_list,
                    "logic": logic_type,
                    "logic_params": logic_params,
                    "source": ind_source
                }
                signal_configs_list.append(signal_cfg)

            # Rejestracja odbudowanej strategii w dziedziczonym Managerze
            self.add_custom_strategy(
                name=strat_name,
                signal_configs=signal_configs_list,
                th_buy=t_buy,
                th_sell=t_sell
            )

        print(f"Pomyślnie zbudowano {len(self.strategies)} strategii")

    def calculate_init(self):
        """Inicjuje główną ramkę BEZ obliczania sygnałów i wskaźników."""
        if self.df is None or self.df.empty:
            return

        self.calculate(self.df)

    def get_strategies_config(self):
        """Generuje słownik obecnego stanu, gotowy do zapisania w bazie/systemie."""
        return [
            {
                "name": strategy.name,
                "signals": strategy.signal_configs,
                "threshold_buy": strategy.threshold_buy,
                "threshold_sell": strategy.threshold_sell
            } for strategy in self.strategies.values()
        ]