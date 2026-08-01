import os

import pandas as pd
import yaml
import logging
import streamlit as st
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
        self.config_db = self.strategy_repo.get_config_tables()

        if not self.config_db:
            print("Brak danych konfiguracyjnych w bazie.")
            return

        df_strat = self.config_db['Strategy']
        df_sig = self.config_db['SignalConfig']
        df_ind = self.config_db['Indicator']
        df_param = self.config_db['IndicatorParameter']
        df_logic = self.config_db['Logic']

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
                params_list = params_df.sort_values('id_parameter')['value'].tolist()

                logging.info(f"params_df{params_df}")
                logging.info(f"params{params_list}")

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

            self.add_custom_strategy(
                name=strat_name,
                signal_configs=signal_configs_list,
                th_buy=t_buy,
                th_sell=t_sell
            )

        print(f"Pomyślnie zbudowano {len(self.strategies)} strategii")


    #TODO __ USTAWIC GLOBALNE ST oraz zamienic metode na transakcyjna
    def save_strategy_to_db(self, user_id, strategy_name, id_instrument, user_repo, asset_repo, strategy_repo, relocated_money=100.0,
                            threshold_buy=1.0, threshold_sell=1.0):
        """Waliduje środki i używa repozytoriów do zapisu nowej prywatnej strategii."""

        current_balance = user_repo.get_wallet(user_id)  # lub asset_repo.get_wallet_balance(user_id)

        if current_balance < relocated_money:
            import streamlit as st
            st.error(f"Brak wystarczających środków! Masz {current_balance:.2f} $, a koszt strategii to {relocated_money:.2f} $.")
            return False

        try:
            strat_config = None
            for s in self.strategies.values():
                if s.name == strategy_name:
                    strat_config = s
                    break

            if not strat_config:
                import streamlit as st
                st.error("Nie znaleziono konfiguracji strategii do zapisu.")
                return False

            # 2. Zapis strategii jako prywatnej za pomocą metody z repozytorium
            # Repozytorium (add_strategy) automatycznie obsłuży INSERT i zwróci wygenerowane ID
            custom_name = f"{strategy_name} [User_{user_id}]" #TODO W PRZYSZLOSCI NA USER NAME
            new_strat_id = strategy_repo.add_strategy(
                name=custom_name,
                public=False,
                thresholdBuy=threshold_buy,  # Pobierane z UI
                thresholdSell=threshold_sell  # Pobierane z UI
            )

            if not new_strat_id:
                import streamlit as st
                st.error("Błąd bazy: Nie udało się zapisać głównej strategii.")
                return False

            # 3. Zapis powiązanych konfiguracji sygnałów w pełni oparty o metody repozytorium
            for cfg in strat_config.signal_configs:
                # Wykorzystujemy nowe metody, unikając czystego SQL w menedżerze
                main_ind_id = strategy_repo.get_indicator_id_by_code(cfg['type'])
                logic_id = strategy_repo.get_logic_id_by_type(cfg['logic'])

                if not main_ind_id or not logic_id:
                    continue

                l_low = cfg['logic_params'].get('low', None)
                l_high = cfg['logic_params'].get('high', None)

                target_ind_id = None
                target_code = cfg['logic_params'].get('target', None)
                if target_code:
                    target_ind_id = strategy_repo.get_indicator_id_by_code(target_code)

                strategy_repo.save_signal_config(
                    id_strategy=new_strat_id,
                    id_indicator=main_ind_id,
                    id_logic=logic_id,
                    threshold_low=l_low,
                    threshold_high=l_high,
                    target_indicator_id=target_ind_id
                )

            success_allocation = asset_repo.allocate_funds_to_Asset(
                id_user=user_id,
                id_instrument=id_instrument,
                id_strategy=new_strat_id,
                amount=relocated_money
            )

            if not success_allocation:
                import streamlit as st
                st.error("Wystąpił błąd podczas alokacji środków do portfela (Assets).")
                return False

            import streamlit as st
            st.success("🎉 Strategia została pomyślnie opłacona, skonfigurowana i zapisana na Twoim koncie!")
            return True

        except Exception as e:
            import streamlit as st
            st.error(f"Wystąpił błąd podczas delegowania zapisu do repozytorium: {e}")
            return False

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