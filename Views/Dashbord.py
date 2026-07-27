import streamlit as st
import pandas as pd
import time
from Logic.Managers.UserManager import UserManager
from Logic.Plots import StrategyPlot
from Logic.SideBar import render_sidebar


def render_dashbord():
    ticker = st.session_state.selected_ticker

    if st.button("⬅ Powrót do głównego widoku"):
        st.session_state.current_page = "MainPage"
        st.session_state.selected_ticker = None
        st.rerun()

    st.title(f"Analiza {ticker}")
    st.divider()

    # --- USTAWIENIA W PASKU BOCZNYM ---
    st.sidebar.subheader("Ustawienia Danych")

    user_data_range = st.sidebar.number_input(
        "Całkowita ilość pobranych świec",
        min_value=50, max_value=2000, value=200, step=50
    )
    user_sim_range = st.sidebar.number_input(
        "Ilość świec do symulacji",
        min_value=10, max_value=1000, value=50, step=10
    )

    if user_sim_range >= user_data_range:
        st.sidebar.error("Błąd: Ilość świec symulacji musi być mniejsza od całkowitej!")
        st.stop()

    st.sidebar.divider()

    if 'df_ticker' not in st.session_state or st.session_state.get('last_ticker') != ticker:
        try:
            market_repo = st.session_state.market_repo
            full_history = market_repo.get_candles(ticker)

            if full_history.empty:
                st.error("Brak danych dla tickera w bazie")
                st.stop()

            st.session_state.df_ticker = full_history
            st.session_state.last_ticker = ticker
            st.session_state.force_reload = True
        except Exception as e:
            st.error(f"Błąd ładowania danych z bazy: {e}")
            st.stop()

    # --- 2. DOCINANIE WIDOKU (Wykonuje się przy zmianie suwaków) ---
    reload_needed = st.session_state.get('force_reload', False)
    if ('data_range' not in st.session_state or
            st.session_state.data_range != user_data_range or
            'sim_range' not in st.session_state or
            st.session_state.sim_range != user_sim_range or
            'user_manager' not in st.session_state):
        reload_needed = True

    if reload_needed:
        master_df = st.session_state.df_ticker
        plot_range = min(user_data_range, len(master_df))

        # Docinanie odpowiednich ramek na podstawie suwaków
        working_df = master_df.tail(plot_range)
        st.session_state.full_df = working_df
        st.session_state.asset_data = working_df.head(plot_range - user_sim_range)

        # Inicjalizacja instancji na obciętej ramce
        _user = UserManager(
            strategy_repo=st.session_state.strategy_repo,
            asset_data=st.session_state.asset_data,
            ticker=ticker
        )
        _user.calculate_init()

        st.session_state.user_manager = _user
        st.session_state.data_range = user_data_range
        st.session_state.sim_range = user_sim_range
        st.session_state.simulation_step = 0
        st.session_state.simulation_running = False
        st.session_state.force_reload = False

    # --- 3. PĘTLA SYMULACJI I WYKRES ---
    if 'simulation_running' not in st.session_state:
        st.session_state.simulation_running = False

    selected_strat, time_speed = render_sidebar()

    if not st.session_state.simulation_running:
        if st.sidebar.button("Uruchom symulacje", key="btn_start"):
            st.session_state.simulation_running = True
            st.rerun()
    else:
        if st.sidebar.button("Zatrzymaj symulacje", key="btn_stop"):
            st.session_state.simulation_running = False
            st.rerun()

    if selected_strat:
        st.session_state.user_manager.calculate_strategy(selected_strat)
        plotter = StrategyPlot(selected_strat, st.session_state.user_manager)

        if st.session_state.simulation_running:
            u_manager = st.session_state.user_manager
            df = st.session_state.full_df

            start_sim_idx = len(df) - st.session_state.sim_range
            new_tick = start_sim_idx + st.session_state.simulation_step

            if new_tick < len(df):
                for i in range(new_tick, len(df)):
                    if not st.session_state.simulation_running:
                        break

                    new_candle = df.iloc[[i]]
                    u_manager.calculate_new_candle(new_candle)
                    st.session_state.simulation_step += 1

                    plotter.create()
                    if time_speed > 0:
                        time.sleep(time_speed)
        else:
            plotter.create()
    else:
        st.warning("Wybierz strategię do analizy w panelu bocznym.")

    # --- DEBUG INFO ---
    st.write("### Debug Info")
    st.write(f"Liczba wskaźników: {len(st.session_state.user_manager.indicators)}")
    st.write(f"Dostępne strategie: {list(st.session_state.user_manager.strategies.keys())}")