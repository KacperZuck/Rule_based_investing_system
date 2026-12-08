
import streamlit as st
import pandas as pd
import time
from Views.DataUploadView import render_data_upload_panel

from IPython.core.magics import display

from Reposietories.Database import Database
from Reposietories.Market import MarketRepository
from Reposietories.User import UserRepository
from Reposietories.Assets import AssetsRepository
from Reposietories.Strategies import StrategiesRepository
from Logic.Managers.UserManager import UserManager


def render_dashboard():

    df_instruments = st.session_state.market_repo.get_instruments_main_page()
    df_strategies = st.session_state.strategy_repo.get_strategies_main_page()
    df_indicators = st.session_state.strategy_repo.get_indicators_main_page()
    user_id = st.session_state.logged_user_id

    st.title("RBIS - Regułowy system inwestycyjny")
    with st.sidebar:

        if st.button("Wyloguj", help="Wyloguj się z systemu", width='stretch'):
            st.session_state.logged_user_id = None
            st.rerun()

        st.header("Portfel")
        balance = st.session_state.user_repo.get_wallet(user_id)
        st.metric("Aktualne środki", f"{balance:.2f} $") # TODO __ WALUTA
        st.divider()
        st.subheader("Twoje pozycje i strategie")

        user_assets = st.session_state.asset_repo.get_portfolio_dashboard(user_id)
        asset_tab = st.tabs(["Pozycje", "Strategie"])

        with asset_tab[0]:
            if not user_assets.empty:
                for _, row in user_assets.iterrows():
                    with st.container(border=True):
                        asset_id = row.get('id_assets')
                        ticker_val = row.get('ticker', 'Brak')
                        name_val = row.get('name', '')

                        st.markdown(f"**{ticker_val}** - {name_val}")

                        raw_alloc = row.get('allocatedBalance', 0.0)
                        alloc = 0.0 if pd.isna(raw_alloc) or raw_alloc is None else float(raw_alloc)
                        st.markdown(f"Przeznaczony budżet: **{alloc:.2f} $**")

                        raw_active = row.get('active', 1)
                        is_active = bool(raw_active)

                        new_active_status = st.toggle(
                            label="Aktywna" if is_active else "Wyłączona",
                            value=is_active,
                            key=f"toggle_asset_{asset_id}"
                        )

                        if new_active_status != is_active:
                            success = st.session_state.asset_repo.toggle_asset_status(asset_id, new_active_status)
                            if success:
                                st.rerun()
                        col1, col2 = st.columns(2)
                        raw_qty = row.get('quantity', 0.0)
                        qty = 0.0 if pd.isna(raw_qty) or raw_qty is None else float(raw_qty)

                        raw_price = row.get('averagePrice', 0.0)
                        price = 0.0 if pd.isna(raw_price) or raw_price is None else float(raw_price)

                        col1.metric("Ilość", f"{qty:.4f}")
                        col2.metric("Śr. Cena", f"{price:.2f} $")

                        managed_by = row.get('managed_by')
                        if pd.notna(managed_by) and managed_by:
                            st.caption(f"Zarządzane przez: **{managed_by}**")

                        ticker = row.get('ticker', 'UNKNOWN')
                        current_price = row.get('averagePrice', 0.0) #TODO __ NARAZIE TAK, DOCELOWO AKUALNA CENA

                        if st.button(f"Sprzedaj po {current_price:.2f} $", key=f"sell_btn_{ticker}_{_}_{row}"):
                            #TODO
                            # Wywołanie logiki sprzedaży w  PortfolioManagerze
                            # st.session_state.portfolio.close_position(ticker, current_price)
                            st.toast(f"Pomyślnie sprzedano {ticker} po cenie {current_price}$!", icon="✅")
                            st.rerun()
            else:
                st.info("Brak aktywnych pozycji w portfelu.")
        with asset_tab[1]:
            try:
                # Wczytywanie strategii przypisanych/stworzonych przez użytkownika
                df_user_strats = st.session_state.asset_repo.get_user_private_strategies(user_id)
                if not df_user_strats.empty:
                    # Wyświetlanie strategii jako minimalistycznych Kafelków
                    for _, row in df_user_strats.iterrows():
                        with st.container(border=True):
                            st.markdown(f"**🧩 {row['name']}**")
                            col1, col2 = st.columns(2)
                            col1.caption(f"⬆️ Kupno: **{row['thresholdBuy']}**")
                            col2.caption(f"⬇️ Sprzedaż: **{row['thresholdSell']}**")
                else:
                    st.info("Brak Twoich własnych zapisanych strategii.")
            except Exception:
                st.info("Brak zapisanych strategii.")

    st.subheader("Główny widok")

    tab_instrument, tab_strategy, tab_portfolio, tab_import = st.tabs([
        "📈 Instrumenty", "🎯 Strategie", "📊 Wskaźniki techniczne", "📥 Import danych"
    ])

    with tab_instrument:
        st.write("Dostępne instrumenty")
        if not df_instruments.empty:
            cols_to_drop = [col for col in df_instruments.columns if 'id' in col.lower()]
            df_display = df_instruments.drop(columns=cols_to_drop)
            st.dataframe(df_display, width='stretch', hide_index=True)
            st.divider()

            # TODO __ NARAZIE __ WERSJA TESTOWA
            st.write("#### Wybierz instrument do analizy:")

            # Generowanie kafelków z przyciskami na podstawie bazy
            col1, col2, col3 = st.columns(3)
            for idx, row in df_instruments.iterrows():
                ticker = row['ticker']
                name = row['name']

                with [col1, col2, col3][idx % 3]:
                    with st.container(border=True):
                        st.write(f"**{ticker}**")
                        st.caption(name)
                        if st.button(f"Analizuj {ticker}", key=f"btn_analyze_{ticker}"):
                            if (st.session_state.get("selected_ticker") != ticker):
                                st.session_state.selected_ticker = ticker
                                # df = st.session_state.market_repo.get_candles(ticker)
                                # st.session_state.full_df = df
                                st.session_state.current_page = "Dashbord"
                                st.rerun()
        else:
            st.warning("Brak zdefiniowanych instrumentów w tabeli [Instrument].")

    with tab_strategy:
        st.write("### Zdefiniowane Strategie w bazie")
        if not df_strategies.empty:
            # Zamiast płaskiej tabeli, dla każdej strategii tworzymy rozwijany panel
            for _, row in df_strategies.iterrows():
                # Bezpieczne pobieranie wartości (jeśli kolumny nie ma, wstawi wartość domyślną)
                strat_name = row.get('name', 'Brak nazwy')
                signals_count = row.get('signals', row.get('Signals', 0))  # Sprawdza małą i wielką literę
                t_buy = row.get('thresholdBuy', row.get('threshold_buy', 0.0))
                t_sell = row.get('thresholdSell', row.get('threshold_sell', 0.0))
                id_strat = row.get('id_strategy')

                expander_title = f"{strat_name}"

                with st.expander(expander_title):
                    # Wyświetlanie głównych parametrów strategii
                    c1, c2 = st.columns(2)
                    c1.metric("Próg Kupna (Threshold Buy)", t_buy)
                    c2.metric("Próg Sprzedaży (Threshold Sell)", t_sell)

                    st.write("Użyte wskaźniki jako sygnały:")
                    # Pobieranie przetłumaczonej sub-tabeli dla danego id_strategy
                    if id_strat is not None:
                        df_sub = st.session_state.strategy_repo.get_signal_config_details(id_strat)

                        if not df_sub.empty:
                            # dropna usuwa kolumny, które są całkowicie puste
                            st.dataframe(df_sub.dropna(axis=1, how='all'), width='stretch', hide_index=True)
                        else:
                            st.info("Brak skonfigurowanych warunków sygnałów w tabeli SignalConfig.")
                    else:
                        st.error("Błąd: Brak ID strategii do pobrania konfiguracji.")
        else:
            st.warning("Brak zdefiniowanych strategii w tabeli [Strategy].")

    with tab_portfolio:
        st.write("### Dostępne wskaźniki techniczne")
        if not df_indicators.empty:
            # Jeżeli w df_indicators znajduje się jakieś ID, usuwamy je z widoku
            if 'id_indicator' in df_indicators.columns:
                df_indicators = df_indicators.drop(columns=['id_indicator'])
            st.dataframe(df_indicators, width='stretch', hide_index=True)
        else:
            st.warning("Brak wskaźników w tabeli [Indicator].")

    with tab_import:
        render_data_upload_panel()