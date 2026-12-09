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

            st.session_state.df_ticker = full_history.sort_index()
            st.session_state.last_ticker = ticker
            st.session_state.force_reload = True
        except Exception as e:
            st.error(f"Błąd ładowania danych z bazy: {e}")
            st.stop()

    # --- 2. DOCINANIE WIDOKU ---
    reload_needed = st.session_state.get('force_reload', False)
    if ('data_range' not in st.session_state or
            st.session_state.data_range != user_data_range or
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

        # Przywracamy ewentualne strategie stworzone w pamięci RAM (w trybie 'Tworzenie')
        for mem_name, mem_cfg in st.session_state.get('memory_strategies', {}).items():
            _user.upsert_memory_strategy(
                mem_name, mem_cfg['signal_configs'], mem_cfg['th_buy'], mem_cfg['th_sell']
            )

        st.session_state.user_manager = _user
        st.session_state.data_range = user_data_range
        st.session_state.sim_range = user_sim_range

        effective_sim_range = min(user_sim_range, len(working_df))
        st.session_state.simulation_step = effective_sim_range

        st.session_state.simulation_running = False
        st.session_state.force_reload = False

    if st.session_state.get('sim_range') != user_sim_range:
        st.session_state.sim_range = user_sim_range
        if not st.session_state.get('in_simulation_mode', False):
            st.session_state.simulation_step = min(user_sim_range, len(st.session_state.full_df))
            if 'portfolio' in st.session_state:
                st.session_state.portfolio.reset()

    # --- 3. INICJALIZACJA I WYBÓR STRATEGII W PASKU BOCZNYM ---
    if 'in_simulation_mode' not in st.session_state:
        st.session_state.in_simulation_mode = False
    if 'simulation_running' not in st.session_state:
        st.session_state.simulation_running = False

    selected_strat, time_speed = dashboard_sidebar()

    # Automatyczne wykrywanie kwoty wpisanej do symulacji (investing_money)
    invested_money = float(st.session_state.get('investing_money', 100.0))
    if 'portfolio' not in st.session_state:
        st.session_state.portfolio = PortfolioManager(invested_money)
        st.session_state.last_invested_money = invested_money

    # Jeśli użytkownik zmienił kwotę inwestycji w pasku bocznym, aktualizujemy portfel i przeliczamy tabele
    if st.session_state.get('last_invested_money') != invested_money:
        st.session_state.last_invested_money = invested_money
        st.session_state.portfolio.initial_cash = invested_money
        if st.session_state.in_simulation_mode and not st.session_state.simulation_running:
            st.session_state.simulation_step = 0
            st.session_state.portfolio.reset()
            st.session_state.skip_simulation = True
        else:
            st.session_state.portfolio.reset()

    # Wykrywanie zmiany wybranej strategii
    if st.session_state.get('last_selected_strat') != selected_strat:
        st.session_state.last_selected_strat = selected_strat
        st.session_state.portfolio.initial_cash = invested_money
        st.session_state.portfolio.reset()
        st.session_state.simulation_running = False
        st.session_state.in_simulation_mode = False
        st.session_state.skip_simulation = False

    def init_simulation_mode(skip=False):
        """Inicjuje symulację na istniejącym UserManagerze w pamięci RAM (0 zapytań do SQL!)."""
        st.session_state.in_simulation_mode = True
        st.session_state.simulation_running = not skip
        st.session_state.simulation_step = 0
        st.session_state.skip_simulation = bool(skip)

        st.session_state.portfolio.initial_cash = float(st.session_state.get('investing_money', 100.0))
        st.session_state.portfolio.reset()

    # Wywołanie kontrolek symulacji w sidebarze
    if not selected_strat:
        st.sidebar.info("Dodaj przynajmniej jeden wskaźnik w kreatorze lub wybierz strategię, aby uruchomić symulację.")
    else:
        render_simulation_controls(init_simulation_mode)


    if selected_strat:
        u_manager = st.session_state.user_manager
        df = st.session_state.full_df

        if selected_strat:
            u_manager = st.session_state.user_manager
            df = st.session_state.full_df

            start_sim_idx = max(0, len(df) - st.session_state.sim_range)
            u_manager.ensure_precalculated(df, selected_strat, sim_start_idx=start_sim_idx)

        st.subheader(f"📈 Wykres instrumentu i Sygnały — {selected_strat}")
        plotter = StrategyPlot(selected_strat, u_manager, show_signals=st.session_state.in_simulation_mode)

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

        new_tick = start_sim_idx + st.session_state.simulation_step

        # Obsługa pętli symulacji
        if st.session_state.get('skip_simulation', False):
            # --- TRYB WEKTOROWY: POMIŃ DO KOŃCA (Działa od startu ORAZ w losowym momencie symulacji!) ---
            if new_tick < len(df):
                strat_signals = u_manager._full_df_strategy_results[selected_strat].iloc[new_tick:len(df)]
                close_prices = df[CANDLESTICK["CLOSE"]].iloc[new_tick:len(df)]
                dates_idx = df.index[new_tick:len(df)]

                st.session_state.portfolio.fast_forward_vectorized(dates_idx, close_prices, strat_signals)
                st.session_state.simulation_step = len(df) - start_sim_idx

            u_manager.set_simulation_slice(len(df))
            st.session_state.skip_simulation = False
            st.session_state.simulation_running = False

            plotter.create()
            refresh_ui_components()

        elif st.session_state.simulation_running:

            # --- TRYB: ANIMACJA KROK PO KROKU ---

            if new_tick < len(df):

                for i in range(new_tick, len(df)):

                    if not st.session_state.simulation_running or st.session_state.get('skip_simulation', False):
                        break

                    u_manager.set_simulation_slice(i + 1)

                    latest_signal = int(u_manager.df_strategy_results[selected_strat].iloc[-1])

                    current_price = float(df[CANDLESTICK["CLOSE"]].iloc[i])

                    current_date = df.index[i].strftime('%Y-%m-%d')

                    st.session_state.portfolio.process_signal(latest_signal, current_price, current_date)

                    st.session_state.portfolio.update_current_value(

                        current_date, current_price, current_signal=latest_signal

                    )

                    st.session_state.simulation_step += 1

                    plotter.create()

                    refresh_ui_components()

                    if time_speed > 0:
                        time.sleep(1.0 / time_speed)

                if start_sim_idx + st.session_state.simulation_step >= len(df):
                    st.session_state.simulation_running = False

            else:

                st.session_state.simulation_running = False

                u_manager.set_simulation_slice(len(df))

                plotter.create()

                refresh_ui_components()

        else:
            slice_end = min(len(df), max(new_tick, start_sim_idx + 10))

            if not st.session_state.in_simulation_mode:

                slice_end = len(df)

                # Wypełniamy historię dzienną dla całego badanego okresu, aby 4. tabela była od razu dostępna

                if st.session_state.portfolio.get_daily_comparison_df().empty:
                    strat_signals = u_manager._full_df_strategy_results[selected_strat].iloc[start_sim_idx:len(df)]

                    close_prices = df[CANDLESTICK["CLOSE"]].iloc[start_sim_idx:len(df)]

                    dates_idx = df.index[start_sim_idx:len(df)]

                    st.session_state.portfolio.fast_forward_vectorized(dates_idx, close_prices, strat_signals)

            u_manager.set_simulation_slice(slice_end)

            plotter.create()

            refresh_ui_components()
    else:
        st.info("Wybierz strategię w trybie 'Symulacja' lub dodaj pierwszy wskaźnik w trybie 'Tworzenie'.")

    st.divider()
    st.subheader("Panel obliczeń - tabele danych")
    u_manager = st.session_state.user_manager
    col_d1, col_d2, col_d3, col_d4 = st.columns(4)

    with col_d1:
        with st.expander("1. Surowe Dane + Wskaźniki"):
            st.dataframe(u_manager.df_data, use_container_width=True)
    with col_d2:
        with st.expander("2. Sygnały Cząstkowe"):
            st.dataframe(u_manager.df_signals, use_container_width=True)
    with col_d3:
        with st.expander("3. Wynik Głosowania"):
            st.dataframe(u_manager.df_strategy_results, use_container_width=True)
    with col_d4:
        with st.expander("4. Wycena Portfela"):
            if 'portfolio' in st.session_state:
                st.dataframe(st.session_state.portfolio.get_daily_comparison_df(), use_container_width=True)
            else:
                st.info("Brak danych portfelowych.")