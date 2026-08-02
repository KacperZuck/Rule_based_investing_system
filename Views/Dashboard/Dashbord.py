import streamlit as st
import time
from Logic.Managers.UserManager import UserManager
from Views.Dashboard.Plots import StrategyPlot
from Views.Dashboard.SideBar import dashboard_sidebar, render_sidebar_controls, render_simulation_controls
from Views.Dashboard.PortfolioView import render_portfolio_components
from Logic.Managers.PortfolioManager import PortfolioManager
from Logic.Static.maps import CANDLESTICK

def render_dashbord():
    ticker = st.session_state.selected_ticker

    if st.button("⬅ Powrót do głównego widoku"):
        st.session_state.current_page = "MainPage"
        st.session_state.selected_ticker = None
        st.rerun()

    st.title(f"Analiza {ticker}")
    st.divider()

    # --- 1. USTAWIENIA W PASKU BOCZNYM ---
    user_data_range, user_sim_range = render_sidebar_controls(ticker)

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

    # --- 2. DOCINANIE WIDOKU ---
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

        working_df = master_df.tail(plot_range)
        st.session_state.full_df = working_df
        st.session_state.asset_data = working_df.copy()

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

    # --- 3. INICJALIZACJA PORTFELA ---
    invested_money = st.session_state.get('investing_money', 100.0)
    if 'portfolio' not in st.session_state:
        st.session_state.portfolio = PortfolioManager(invested_money)

    if st.session_state.get('force_reload', False):
        st.session_state.portfolio.initial_cash = invested_money
        st.session_state.portfolio.reset()

    if 'in_simulation_mode' not in st.session_state:
        st.session_state.in_simulation_mode = False
    if 'simulation_running' not in st.session_state:
        st.session_state.simulation_running = False

    selected_strat, time_speed = dashboard_sidebar()

    # Wykrywanie zmiany strategii, czyszczenie widoku
    if st.session_state.get('last_selected_strat') != selected_strat:
        st.session_state.last_selected_strat = selected_strat
        st.session_state.portfolio.initial_cash = invested_money
        st.session_state.portfolio.reset()
        st.session_state.simulation_running = False
        st.session_state.in_simulation_mode = False
        st.session_state.skip_simulation = False
        st.rerun()

    def init_simulation_mode(skip=False):
        st.session_state.in_simulation_mode = True
        st.session_state.simulation_running = not skip
        st.session_state.simulation_step = 0
        if skip:
            st.session_state.skip_simulation = True

        df = st.session_state.full_df
        sim_cutoff = max(1, len(df) - st.session_state.sim_range)
        st.session_state.asset_data = df.head(sim_cutoff).copy()

        _user = UserManager(
            strategy_repo=st.session_state.strategy_repo,
            asset_data=st.session_state.asset_data,
            ticker=ticker
        )
        _user.calculate_init()
        st.session_state.user_manager = _user
        st.session_state.portfolio.initial_cash = st.session_state.get('investing_money', 100.0)
        st.session_state.portfolio.reset()

    # Wywołanie kontrolek symulacji w sidebarze
    if not selected_strat:
        if st.sidebar.button("▶ Uruchom symulację", key="btn_start_err", use_container_width=True):
            st.sidebar.error("Zanim uruchomisz, wybierz strategię!")
    else:
        render_simulation_controls(init_simulation_mode)

    # --- 4. GŁÓWNA SEKCJA WYKRESÓW I TABEL ---
    if selected_strat:
        st.session_state.user_manager.load_strategy(selected_strat)

        if not st.session_state.simulation_running and not st.session_state.get('skip_simulation', False):
            st.session_state.portfolio.initial_cash = invested_money
            st.session_state.portfolio.reset()

            df_res = st.session_state.user_manager.df_strategy_results.get(selected_strat)
            if df_res is not None and not df_res.empty:
                df_prices = st.session_state.user_manager.df_data[CANDLESTICK["CLOSE"]]

                # Błyskawiczna symulacja statyczna
                for idx in df_res.index:
                    signal = df_res.loc[idx]
                    # Zabezpieczenie na wypadek braku ceny w danym indeksie
                    if idx in df_prices.index:
                        price = float(df_prices.loc[idx])
                        date_str = idx.strftime('%Y-%m-%d') if hasattr(idx, 'strftime') else str(idx)

                        st.session_state.portfolio.process_signal(signal, price, date_str)
                        st.session_state.portfolio.update_current_value(date_str, price)

        st.subheader("📈 Wykres instrumentu i Sygnały")
        plotter = StrategyPlot(selected_strat, st.session_state.user_manager, show_signals=st.session_state.in_simulation_mode)

        comp_header = st.empty()
        comp_table_placeholder = st.empty()
        comp_chart_placeholder = st.empty()

        table_header = st.empty()
        table_placeholder = st.empty()
        wallet_header = st.empty()
        wallet_chart = st.empty()

        def refresh_ui_components():
            render_portfolio_components(
                table_header, table_placeholder, wallet_header, wallet_chart,
                comp_header, comp_table_placeholder, comp_chart_placeholder
            )

        # Obsługa pętli symulacji
        if st.session_state.simulation_running or st.session_state.get('skip_simulation', False):
            u_manager = st.session_state.user_manager
            df = st.session_state.full_df

            start_sim_idx = len(df) - st.session_state.sim_range
            new_tick = start_sim_idx + st.session_state.simulation_step

            if new_tick < len(df):
                if st.session_state.get('skip_simulation', False):
                    for i in range(new_tick, len(df)):
                        new_candle = df.iloc[[i]]
                        u_manager.calculate_new_candle(new_candle)

                        latest_signal = u_manager.df_strategy_results[selected_strat].iloc[-1]
                        current_price = new_candle[CANDLESTICK["CLOSE"]].iloc[0]
                        current_date = new_candle.index[0].strftime('%Y-%m-%d')
                        st.session_state.portfolio.process_signal(latest_signal, current_price, current_date)
                        st.session_state.portfolio.update_current_value(current_date, current_price)
                        st.session_state.simulation_step += 1

                    st.session_state.skip_simulation = False
                    st.session_state.simulation_running = False
                    st.rerun()
                else:
                    for i in range(new_tick, len(df)):
                        if not st.session_state.simulation_running:
                            break

                        new_candle = df.iloc[[i]]
                        u_manager.calculate_new_candle(new_candle)

                        latest_signal = u_manager.df_strategy_results[selected_strat].iloc[-1]
                        current_price = new_candle[CANDLESTICK["CLOSE"]].iloc[0]
                        current_date = new_candle.index[0].strftime('%Y-%m-%d')
                        st.session_state.portfolio.process_signal(latest_signal, current_price, current_date)
                        st.session_state.portfolio.update_current_value(current_date, current_price)
                        st.session_state.simulation_step += 1

                        plotter.create()
                        refresh_ui_components()

                        if time_speed > 0:
                            time.sleep(1/time_speed)
        else:
            plotter.create()
            refresh_ui_components()
    else:
        st.warning("Wybierz strategię do analizy w panelu bocznym.")

    st.divider()
    st.subheader("Panel obliczeń - tabele danych")
    u_manager = st.session_state.user_manager
    col_d1, col_d2, col_d3 = st.columns(3)
    with col_d1:
        with st.expander("1. Surowe Dane + Wskaźniki"):
            st.dataframe(u_manager.df_data)
    with col_d2:
        with st.expander("2. Sygnały Cząstkowe"):
            st.dataframe(u_manager.df_signals)
    with col_d3:
        with st.expander("3. Wynik Głosowania"):
            st.dataframe(u_manager.df_strategy_results)