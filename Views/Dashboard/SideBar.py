import ast
import copy
import streamlit as st
from Logic.Static.indicator_map import INDICATOR_MAP
from Logic.Static.maps import CANDLESTICK
from Logic.Managers.PortfolioManager import fmt_space


def render_sidebar_controls(ticker):
    st.sidebar.subheader("Ustawienia Danych")

    max_candles = 2000
    min_candles = 50
    if 'df_ticker' in st.session_state and not st.session_state.df_ticker.empty:
        max_candles = len(st.session_state.df_ticker)
    elif 'market_repo' in st.session_state:
        try:
            temp_df = st.session_state.market_repo.get_candles(ticker)
            if not temp_df.empty:
                max_candles = len(temp_df)
        except:
            pass

    max_candles = max(min_candles, max_candles)
    user_data_range = st.sidebar.number_input(
        "Ilość pobranych serii czasowych",
        min_value=min_candles, max_value=max_candles, value=min(1000, max_candles), step=25
    )

    user_sim_range = st.session_state.get('user_sim_range', 90)
    st.sidebar.divider()
    return user_data_range, user_sim_range


def _render_common_sim_inputs():
    """Wspólne pola kwoty inwestycji, zakresu symulacji oraz prędkości dla obu trybów."""
    inv_val = float(st.session_state.get('investing_money', 100.0))
    st.session_state.investing_money = st.sidebar.number_input(
        "Zadeklaruj inwestowaną kwotę ($)",
        value=inv_val,
        min_value=1.0,
        step=100.0
    )
    st.sidebar.caption(f"Aktywny kapitał w tabeli: **{fmt_space(st.session_state.investing_money, 2, prefix='$')}**")

    max_sim_candles = 1999
    if 'df_ticker' in st.session_state and not st.session_state.df_ticker.empty:
        max_sim_candles = len(st.session_state.df_ticker)

    st.sidebar.number_input(
        "Ilość świec do symulacji",
        min_value=10,
        max_value=max(10, max_sim_candles),
        value=min(800, max(10, max_sim_candles - 1)),
        step=5,
        key="user_sim_range"
    )


def render_sidebar():
    st.sidebar.header("Zarządzanie strategią")
    u_manager = st.session_state.user_manager

    available_strats = list(u_manager.strategies.keys())
    if not available_strats:
        st.sidebar.warning("Brak strategii")
        st.stop()

    selected = st.sidebar.selectbox("Wybierz dostępne strategie", available_strats)
    custom_strategy_name = st.sidebar.text_input("Dostosuj nazwę (dla Twojego portfela)", value=f"{selected}")

    strat_obj = u_manager.strategies[selected]
    default_t_buy = float(strat_obj.threshold_buy) if strat_obj.threshold_buy is not None else 0.5
    default_t_sell = float(strat_obj.threshold_sell) if strat_obj.threshold_sell is not None else 0.5

    # --- SEKCJA WŁĄCZANIA / WYŁĄCZANIA WSKAŹNIKÓW SYGNAŁOWYCH ---
    st.sidebar.markdown("##### 🎯 Aktywne wskaźniki sygnałowe")
    st.sidebar.caption("Odznacz wybrany wskaźnik, aby pominąć go na wykresie i w symulacji:")

    config_changed = False
    for idx, sig_cfg in enumerate(strat_obj.signal_configs):
        sig_label = f"{sig_cfg['type']}{sig_cfg['params']} ({sig_cfg['logic']})"
        current_enabled = sig_cfg.get('enabled', True)
        chk_key = f"sig_toggle_{selected}_{idx}_{sig_cfg['type']}_{sig_cfg['params']}"

        new_enabled = st.sidebar.checkbox(sig_label, value=current_enabled, key=chk_key)
        if new_enabled != current_enabled:
            sig_cfg['enabled'] = new_enabled
            config_changed = True

    active_count = sum(1 for c in strat_obj.signal_configs if c.get('enabled', True))
    if active_count == 0:
        st.sidebar.warning("Uwaga: Wszystkie sygnały są wyłączone – strategia nie wygeneruje transakcji.")

    _render_common_sim_inputs()

    user_t_buy = st.sidebar.number_input("Własny próg kupna (Threshold Buy)", value=default_t_buy, step=0.05,
                                         min_value=0.5, max_value=1.0, key=f"tbuy_{selected}")
    user_t_sell = st.sidebar.number_input("Własny próg sprzedaży (Threshold Sell)", value=default_t_sell, step=0.05,
                                          min_value=0.5, max_value=1.0, key=f"tsell_{selected}")

    if abs(strat_obj.threshold_buy - user_t_buy) > 1e-5 or abs(strat_obj.threshold_sell - user_t_sell) > 1e-5:
        strat_obj.threshold_buy = float(user_t_buy)
        strat_obj.threshold_sell = float(user_t_sell)
        config_changed = True

    # Jeśli użytkownik odznaczył wskaźnik lub zmienił progi, natychmiast przeliczamy wektor głosowania!
    if config_changed:
        u_manager.recalculate_strategy_voting(selected)
        if st.session_state.get('in_simulation_mode', False) and not st.session_state.get('simulation_running', False):
            # Jeśli symulacja była zakończona (np. po 'Pomiń do końca'), przeliczamy ją od razu dla nowych ustawień
            st.session_state.simulation_step = 0
            st.session_state.portfolio.initial_cash = float(st.session_state.get('investing_money', 100.0))
            st.session_state.portfolio.reset()
            st.session_state.skip_simulation = True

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
            quantity=st.session_state.investing_money / current_price,
            avaregePrice=current_price,
            relocated_money=st.session_state.investing_money,
            threshold_buy=user_t_buy,
            threshold_sell=user_t_sell
        )
        if success:
            st.sidebar.success(f"Strategia {selected} zapisana w Twoim Portfelu")
        else:
            st.sidebar.warning("Strategia nie została dodana")

    st.sidebar.divider()
    st.sidebar.subheader("Symulacja")
    speed = st.sidebar.slider("Prędkość [data/s]", 0.25, 5.0, 1.0, 0.25, key="sim_speed_slider")
    return selected, speed


def render_simulation_controls(init_sim_callback):
    def _on_pause():
        st.session_state.simulation_running = False

    def _on_resume():
        st.session_state.simulation_running = True

    def _on_skip_now():
        # Natychmiast zatrzymuje pętlę krokową i włącza wektorowe dokończenie symulacji!
        st.session_state.simulation_running = False
        st.session_state.skip_simulation = True

    def _on_restart():
        st.session_state.simulation_running = False
        st.session_state.skip_simulation = False
        st.session_state.simulation_step = 0
        invested_money = float(st.session_state.get('investing_money', 100.0))
        st.session_state.portfolio.initial_cash = invested_money
        st.session_state.portfolio.reset()

    def _on_exit_sim():
        st.session_state.in_simulation_mode = False
        st.session_state.simulation_running = False
        st.session_state.skip_simulation = False
        df = st.session_state.get('full_df')
        if df is not None:
            st.session_state.simulation_step = min(st.session_state.get('sim_range', len(df)), len(df))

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
            col1.button("Pauza ⏸ ", on_click=_on_pause, use_container_width=True)
        else:
            col1.button("Wznów ▶ ", on_click=_on_resume, use_container_width=True)

        col2.button("Od nowa 🔄 ", on_click=_on_restart, use_container_width=True)
        st.sidebar.button("Pomiń symulacje ⏩ ", on_click=_on_skip_now, use_container_width=True)
        st.sidebar.button("Zakończ ❌ (Pełny widok)", on_click=_on_exit_sim, use_container_width=True)


def render_creator_sidebar():
    st.sidebar.subheader("Kreator Strategii (Podgląd na żywo)")

    if 'temp_signals' not in st.session_state:
        st.session_state.temp_signals = []
    if 'memory_strategies' not in st.session_state:
        st.session_state.memory_strategies = {}

    new_strat_name = st.sidebar.text_input("Nazwa nowej strategii", placeholder="wpisz nazwe...")
    t_buy = st.sidebar.number_input("Własny próg kupna (Threshold Buy)", value=0.5, step=0.05,
                                    min_value=0.5, max_value=1.0, key="creator_tbuy")
    t_sell = st.sidebar.number_input("Własny próg sprzedaży (Threshold Sell)", value=0.5, step=0.05,
                                     min_value=0.5, max_value=1.0, key="creator_tsell")

    st.sidebar.divider()

    # DODAWANIE NOWEGO SYGNAŁU
    st.sidebar.markdown("#### ➕ Dodaj nowy sygnał")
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
            logic_params["low"] = st.sidebar.number_input("Próg Kupna (Low)", value=30.0, format="%.2f")
            logic_params["high"] = st.sidebar.number_input("Próg Sprzedaży (High)", value=70.0, format="%.2f")

            if logic_params["low"] == logic_params["high"]:
                st.sidebar.caption("ℹ️ Progi są równe - sygnał będzie przecięciem (logika CROSSOVER)")

        elif logic_type == "CROSSOVER":
            st.sidebar.write("Sygnał dla przecięcia linii")
            try:
                bounds_map = st.session_state.market_repo.get_indicators_bounds()
                targets = ["CLOSE"] + [k for k in INDICATOR_MAP.keys() if not bounds_map.get(k, False)]
            except:
                targets = ["CLOSE"] + list(INDICATOR_MAP.keys())
            logic_params["target"] = st.sidebar.selectbox("Przecięcie z:", targets)

            if logic_params["target"] != "CLOSE":
                logic_params["target_params"] = st.sidebar.text_input(
                    "Parametry celu (np. [26])",
                    value="[26]",
                    help="Wpisz parametry wskaźnika docelowego jako listę"
                )

    if st.sidebar.button("Dodaj sygnał do kreatora", use_container_width=True):
        if len(st.session_state.temp_signals) >= 5:
            st.sidebar.error("Możesz dodać maksymalnie 5 sygnałów do jednej strategii")
        else:
            t_params_raw = logic_params.get("target_params", "[]")
            try:
                parsed_target_params = ast.literal_eval(t_params_raw) if isinstance(t_params_raw, str) else t_params_raw
            except:
                parsed_target_params = []

            new_signal_cfg = {
                "type": selected_ind_key,
                "params": current_params,
                "logic": logic_type,
                "logic_params": {
                    **logic_params,
                    "target_params": parsed_target_params
                },
                "enabled": True
            }

            st.session_state.temp_signals.append(new_signal_cfg)
            st.rerun()

    st.sidebar.divider()

    # LISTA DODANYCH SYGNAŁÓW Z MOŻLIWOŚCIĄ ODZNACZANIA I SYMULACJI W PAMIĘCI RAM
    if st.session_state.temp_signals:
        st.sidebar.markdown(f"**🎯 Obecne sygnały ({len(st.session_state.temp_signals)}/5) – odznacz, aby wyłączyć:**")
        for i, sig in enumerate(st.session_state.temp_signals):
            lbl = f"{i + 1}. {sig['type']}{sig['params']} | {sig['logic']}"
            sig['enabled'] = st.sidebar.checkbox(
                lbl,
                value=sig.get('enabled', True),
                key=f"creator_sig_chk_{i}_{sig['type']}_{sig['params']}"
            )

        if st.sidebar.button("🗑 Wyczyść listę sygnałów", key="clear_sigs", use_container_width=True):
            st.session_state.temp_signals = []
            st.session_state.in_simulation_mode = False
            st.session_state.simulation_running = False
            st.rerun()

        st.sidebar.divider()

        # Rejestrujemy tymczasową strategię w pamięci RAM Managera, aby wykres i symulacja działały od razu!
        preview_strat_name = new_strat_name.strip() if new_strat_name.strip() else "Podgląd_Kreatora (RAM)"
        u_manager = st.session_state.user_manager
        u_manager.upsert_memory_strategy(
            name=preview_strat_name,
            signal_configs=copy.deepcopy(st.session_state.temp_signals),
            th_buy=float(t_buy),
            th_sell=float(t_sell)
        )
        st.session_state.memory_strategies[preview_strat_name] = {
            "signal_configs": copy.deepcopy(st.session_state.temp_signals),
            "th_buy": float(t_buy),
            "th_sell": float(t_sell)
        }

        if st.sidebar.button("💾 Zapisz Strategię do Bazy", use_container_width=True):
            if not new_strat_name.strip():
                st.sidebar.error("Wymagane jest podanie nazwy przed zapisem do bazy!")
            else:
                repo = st.session_state.strategy_repo
                strat_id = repo.add_strategy(
                    name=new_strat_name.strip(),
                    public=False,
                    thresholdBuy=float(t_buy),
                    thresholdSell=float(t_sell)
                )

                if strat_id:
                    success_all = True
                    for sig in st.session_state.temp_signals:
                        id_ind = repo.get_indicator_id_by_code(sig["type"])
                        id_logic = repo.get_logic_id_by_type(sig["logic"])

                        target_id = None
                        if sig["logic"] == "CROSSOVER":
                            target = sig["logic_params"].get("target")
                            if target and target != "CLOSE":
                                target_id = repo.get_indicator_id_by_code(target)

                        low = sig["logic_params"].get("low")
                        high = sig["logic_params"].get("high")

                        if id_ind and id_logic:
                            saved = repo.save_signal_config(
                                id_strategy=strat_id,
                                id_indicator=id_ind,
                                id_logic=id_logic,
                                threshold_low=low,
                                threshold_high=high,
                                target_indicator_id=target_id
                            )
                            if not saved:
                                success_all = False
                        else:
                            st.sidebar.error(
                                f"Nie znaleziono w bazie mapowania dla wskaźnika: {sig['type']} lub logiki: {sig['logic']}")
                            success_all = False

                    if success_all:
                        st.sidebar.success(f"Strategia '{new_strat_name.strip()}' została zapisana w bazie!")
                    else:
                        st.sidebar.error("Zapisano strategię, ale wystąpił błąd przy konfiguracji jej sygnałów.")
                else:
                    st.sidebar.error("Błąd podczas tworzenia strategii w bazie danych (być może nazwa już istnieje?).")

        st.sidebar.divider()
        st.sidebar.subheader("Symulacja (w pamięci RAM)")
        _render_common_sim_inputs()
        speed = st.sidebar.slider("Prędkość [data/s]", 0.25, 5.0, 1.0, 0.25, key="creator_sim_speed")
        return preview_strat_name, speed

    return None, 1.0


def dashboard_sidebar():
    mode = st.sidebar.segmented_control(
        "Strategie",
        options=["Symulacja", "Tworzenie"],
        default="Symulacja"
    )
    if mode == "Symulacja":
        return render_sidebar()
    else:
        return render_creator_sidebar()