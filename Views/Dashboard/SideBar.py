import ast

import streamlit as st
from Logic.Static.indicator_map import INDICATOR_MAP
from Logic.Static.maps import CANDLESTICK


def render_sidebar_controls(ticker):
    st.sidebar.subheader("Ustawienia Danych")

    user_data_range = st.sidebar.number_input(
        "Ilość pobranych świec",
        min_value=50, max_value=2000, value=100, step=50
    )
    user_sim_range = st.session_state.get('user_sim_range', 40)

    if user_sim_range >= user_data_range:
        st.sidebar.error("Błąd: Ilość świec symulacji musi być mniejsza od całkowitej!")
        st.stop()

    st.sidebar.divider()
    return user_data_range, user_sim_range

def render_sidebar():
    st.sidebar.header("Zarządzanie strategią")
    u_manager = st.session_state.user_manager

    available_strats = list(u_manager.strategies.keys())
    if not available_strats:
        st.sidebar.warning("Brak strategii")
        st.stop()
    selected = st.sidebar.selectbox("Wybierz dostepne strategie", available_strats)
    custom_strategy_name = st.sidebar.text_input("Dostosuj nazwę (dla Twojego portfela)", value=f"{selected}")

    strat_obj = u_manager.strategies[selected] #TODO __ METODA W STRATEGY ::: get_signals_config
    default_t_buy = float(strat_obj.threshold_buy) if strat_obj.threshold_buy is not None else 0.5
    default_t_sell = float(strat_obj.threshold_sell) if strat_obj.threshold_sell is not None else 0.5

    st.session_state.investing_money = st.sidebar.number_input("Zadeklaruj inwestowaną kwotę ($)", value=100.0,
                                                               min_value=1.0)

    user_sim_range = st.sidebar.number_input(
        "Ilość świec do symulacji",
        min_value=0, max_value=1000, value=40, step=5,
        key="user_sim_range"
    )

    user_t_buy = st.sidebar.number_input("Własny próg kupna (Threshold Buy)", value=default_t_buy, step=0.05,
                                         min_value=0.1, max_value=1.0)
    user_t_sell = st.sidebar.number_input("Własny próg sprzedaży (Threshold Sell)", value=default_t_sell, step=0.05,
                                          min_value=0.1, max_value=1.0)

    if st.sidebar.button("Dodaj strategie do portfela", use_container_width=True):

        if 'full_df' in st.session_state and not st.session_state.full_df.empty:
            current_price = st.session_state.full_df[CANDLESTICK['CLOSE']].iloc[-1]
        else:
            st.sidebar.error("Błąd: Brak załadowanych danych cenowych.")
            st.stop()

        success = st.session_state.user_manager.save_strategy_to_db(
            user_id=st.session_state.logged_user_id,
            strategy_name=custom_strategy_name,
            origin_name=selected,
            id_instrument=st.session_state.market_repo.get_instrument_id(st.session_state.selected_ticker),
            user_repo=st.session_state.user_repo,
            asset_repo=st.session_state.asset_repo,
            strategy_repo=st.session_state.strategy_repo,
            quantity= st.session_state.investing_money/current_price,
            avaregePrice= current_price,
            relocated_money= st.session_state.investing_money,
            threshold_buy=user_t_buy,
            threshold_sell=user_t_sell
        )
        if success:
            st.sidebar.success(f"Strategia {selected} zapisana w Twoim Portfelu")
        else:
            st.sidebar.warning("Strategia nie zostałą dodana")

    st.sidebar.divider()

    st.sidebar.subheader("Symulacja")
    speed = st.sidebar.slider("Prędkość [data/s]", 0.25, 5.0, 1.0, 0.25)
    st.sidebar.subheader("")
    return selected, speed


def render_simulation_controls(init_sim_callback):
    if not st.session_state.in_simulation_mode:
        if st.sidebar.button("▶ Uruchom symulację", key="btn_start", use_container_width=True):
            init_sim_callback(skip=False)
            st.rerun()

        if st.sidebar.button("⏩ Pomiń do końca", key="btn_skip_pre", use_container_width=True):
            init_sim_callback(skip=True)
            st.rerun()
    else:
        st.sidebar.markdown("### Sterowanie Symulacją")
        col1, col2 = st.sidebar.columns(2)

        if st.session_state.simulation_running:
            if col1.button("Pauza ⏸ ", use_container_width=True):
                st.session_state.simulation_running = False
                st.rerun()
        else:
            if col1.button("Wznów ▶ ", use_container_width=True):
                st.session_state.simulation_running = True
                st.rerun()

        if col2.button("Od nowa 🔄 ", use_container_width=True):
            st.session_state.simulation_step = 0
            df = st.session_state.full_df
            sim_cutoff = max(1, len(df) - st.session_state.sim_range)
            st.session_state.asset_data = df.head(sim_cutoff).copy()

            _user = st.session_state.user_manager.__class__(
                strategy_repo=st.session_state.strategy_repo,
                asset_data=st.session_state.asset_data,
                ticker=st.session_state.selected_ticker
            )
            _user.calculate_init()
            st.session_state.user_manager = _user

            invested_money = st.session_state.get('investing_money', 100.0)
            st.session_state.portfolio.initial_cash = invested_money
            st.session_state.portfolio.reset()
            st.rerun()

        if st.sidebar.button("Pomiń symulacje ⏩ ", use_container_width=True):
            st.session_state.skip_simulation = True
            st.rerun()

        if st.sidebar.button("Zakończ ❌ (Pełny widok)", use_container_width=True):
            st.session_state.in_simulation_mode = False
            st.session_state.simulation_running = False
            st.session_state.force_reload = True
            st.rerun()

def render_creator_sidebar():
    st.sidebar.subheader("Kreator Strategii")
    new_strat_name = st.sidebar.text_input("Nazwa nowej strategii", placeholder="wpisz nazwe...")
    t_buy = st.sidebar.number_input("Własny próg kupna (Threshold Buy)", value=0.5, step=0.05,
                                         min_value=0.1, max_value=1.0)
    t_sell = st.sidebar.number_input("Własny próg sprzedaży (Threshold Sell)", value=0.5, step=0.05,
                                          min_value=0.1, max_value=1.0)

    st.sidebar.divider()

    selected_ind_key = st.sidebar.selectbox("Dodaj wskaźnik", list(INDICATOR_MAP.keys()))
    meta = INDICATOR_MAP[selected_ind_key]

    source_info = meta.get('source', 'CLOSE')
    st.sidebar.info(f"Źródło danych wskaźnika: {source_info}")

    current_params = []
    for p_name, p_config in meta["params"].items():
        if p_config["type"] == "int":
            val = st.sidebar.number_input(
                f"Parametr: {p_name}",
                p_config["min"], p_config["max"], p_config["default"]
            )
        elif p_config["type"] == "float":
            val = st.sidebar.slider(
                f"Parametr: {p_name}",
                float(p_config["min"]), float(p_config["max"]), float(p_config["default"])
            )
        current_params.append(val)

    logic_type = None
    logic_params = {}

    if "logic" in meta:
        logic_type = st.sidebar.selectbox("Logika sygnału", meta["logic"])

        if logic_type == "THRESHOLD":
            logic_params["low"] = st.sidebar.number_input("Próg Kupna (Low)", value=30)
            logic_params["high"] = st.sidebar.number_input("Próg Sprzedaży (High)", value=70)
        elif logic_type == "CROSSOVER":
            st.sidebar.write("Sygnał dla przecięcia lini")
            available_targets = ["CLOSE"] + list(INDICATOR_MAP.keys())
            logic_params["target"] = st.sidebar.selectbox("Przecięcie z:", available_targets)

            if logic_params["target"] != "CLOSE":
                logic_params["target_params"] = st.sidebar.text_input(
                    "Parametry celu (np. [26])",
                    value="[26]",
                    help="Wpisz parametry wskaźnika docelowego jako listę"
                )

    st.sidebar.divider()

    if st.sidebar.button("Dodaj Strategie"):
        if not new_strat_name:
            st.sidebar.error("Wymagane jest podanie nazwy")
        else:
            t_params_raw = logic_params.get("target_params", "[]")
            try:
                parsed_target_params = ast.literal_eval(t_params_raw)
            except:
                parsed_target_params = []

            new_signal_cfg = {
                "type": selected_ind_key,
                "params": current_params,  # lista [14]
                "logic": logic_type,
                "logic_params": {
                    **logic_params,
                    "target_params": parsed_target_params
                }
            }

            # Wykorzystujemy pobrane wartości new_t_buy i new_t_sell
            success = st.session_state.user_manager.add_custom_strategy(
                new_strat_name,
                [new_signal_cfg],
                th_buy=t_buy,
                th_sell=t_sell
            )

            if success:
                st.sidebar.success(f"Dodano strategię: {new_strat_name}")
                st.rerun()

    return None, 0

def dashboard_sidebar():
    mode = st.sidebar.segmented_control("Strategie",
        options=["Symulacja", "Tworzenie"],
        default="Symulacja"
    )
    if mode == "Symulacja":
        return render_sidebar()
    else:
        return render_creator_sidebar()