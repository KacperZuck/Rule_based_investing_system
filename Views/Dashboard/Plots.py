import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from Logic.Static.maps import CANDLESTICK
from Logic.Static.indicator_map import INDICATOR_MAP


class StrategyPlot:
    def __init__(self, strategy_name, manager, show_signals=True):
        self.strategy_name = strategy_name
        self.manager = manager
        self.show_signals = show_signals
        self.container = st.empty()

    def create(self):
        df_data = self.manager.df_data
        df_res = self.manager.df_strategy_results

        x_dates = df_data.index.strftime('%Y-%m-%d') if hasattr(df_data.index, 'strftime') else df_data.index

        strategy_config = self.manager.strategies.get(self.strategy_name)
        if not strategy_config:
            st.warning("Oczekiwanie na inicjalizację strategii ..")
            return

        bounds_map = st.session_state.market_repo.get_indicators_bounds()

        overlays = []  # Wskaźniki nakładane na cenę (np. SMA)
        subplots_configs = []  # Wskaźniki z dolnego panelu (np. RSI) z limitami

        for config in strategy_config.signal_configs:
            base_type = config['type']
            ind_name = f"{base_type}{config['params']}"

            if ind_name not in df_data.columns:
                continue

            has_fixed = bounds_map.get(base_type, False)

            if has_fixed:
                # Wskaźnik na dolny panel (Pobieramy jego indywidualne progi!)
                low = config.get('logic_params', {}).get('low')
                high = config.get('logic_params', {}).get('high')
                subplots_configs.append({'name': ind_name, 'low': low, 'high': high})
            else:
                if base_type == "BB":
                    for suffix in ["_UP", "_LOW", "_MID"]:
                        band_name = f"{ind_name}{suffix}"
                        if band_name in df_data.columns and band_name not in overlays:
                            overlays.append(band_name)
                else:
                    if ind_name not in overlays:
                        overlays.append(ind_name)

                # Dodanie targetu (np. EMA jako cel przecięcia dla SMA)
                target = config.get('logic_params', {}).get('target')
                if target and target != "CLOSE":
                    t_name = f"{target}{config.get('logic_params', {}).get('target_params', '')}"
                    if t_name in df_data.columns and t_name not in overlays:
                        overlays.append(t_name)

        # Określanie wysokości wykresów
        num_subplots = len(subplots_configs)
        total_rows = 1 + num_subplots

        # Główny wykres świecowy ma zawsze proporcjonalnie najwięcej miejsca
        if num_subplots == 0:
            row_heights = [1.0]
        else:
            main_h = 0.6
            sub_h = 0.4 / num_subplots
            row_heights = [main_h] + [sub_h] * num_subplots

        colors = ['#00ff00', '#ff00ff', '#00ffff', '#ffff00', '#ff8800', '#8888ff']

        fig = make_subplots(
            rows=total_rows, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=row_heights
        )

        # ---------------- 1. GŁÓWNY WYKRES (RZĄD 1) ----------------
        if CANDLESTICK["CLOSE"] in df_data.columns:
            fig.add_trace(go.Candlestick(
                x=x_dates, open=df_data[CANDLESTICK["OPEN"]], high=df_data[CANDLESTICK["HIGH"]],
                low=df_data[CANDLESTICK["LOW"]], close=df_data[CANDLESTICK["CLOSE"]], name="Cena"
            ), row=1, col=1)

        # Nakładanie SMA, EMA na cenę
        for idx, o_name in enumerate(overlays):
            c = colors[idx % len(colors)]
            fig.add_trace(go.Scatter(x=x_dates, y=df_data[o_name], name=o_name, line=dict(color=c, width=1.5)), row=1,
                          col=1)

        # Nakładanie sygnałów KUP/SPRZEDAJ
        if self.show_signals:
            self._render_signals(fig, df_data, df_res, y_axis_data=None, row=1, col=1)

        # ---------------- 2. PODWYKRESY (RZĘDY 2+) ----------------
        for i, sub_conf in enumerate(subplots_configs):
            curr_row = i + 2
            ind_name = sub_conf['name']
            c = colors[(len(overlays) + i) % len(colors)]

            fig.add_trace(go.Scatter(
                x=x_dates, y=df_data[ind_name], name=ind_name, line=dict(color=c, width=1.5)
            ), row=curr_row, col=1)

            # Rysowanie indywidualnych linii progów tylko dla tego wskaźnika!
            if sub_conf['low'] is not None:
                fig.add_hline(y=float(sub_conf['low']), line_dash="dash", line_color="#00ff00", opacity=0.7,
                              row=curr_row, col=1)
            if sub_conf['high'] is not None:
                fig.add_hline(y=float(sub_conf['high']), line_dash="dash", line_color="#ff0000", opacity=0.7,
                              row=curr_row, col=1)

        # Formatowanie układu
        base_height = 500
        extra_height_per_subplot = 200
        fig.update_layout(
            height=base_height + (num_subplots * extra_height_per_subplot),
            template="plotly_dark",
            xaxis_rangeslider_visible=False,
            margin=dict(l=20, r=20, t=40, b=20)
        )

        # Wyłączenie rangeslidera dla wszystkich podwykresów (wymagane w Plotly przy shared_xaxes)
        for i in range(1, total_rows + 1):
            fig.update_xaxes(rangeslider_visible=False, row=i, col=1, type='category',
                             categoryorder='category ascending', nticks=10)

        self.container.plotly_chart(fig, use_container_width=True)

    def _render_signals(self, fig, df_data, df_res, y_axis_data=None, row=1, col=1):
        if df_res is None or df_res.empty or self.strategy_name not in df_res.columns:
            return

        current_res = df_res.loc[df_res.index.isin(df_data.index)]
        buy = df_res[current_res[self.strategy_name] == 1]
        sell = df_res[current_res[self.strategy_name] == -1]

        buy_dates = buy.index.strftime('%Y-%m-%d') if hasattr(buy.index, 'strftime') else buy.index
        sell_dates = sell.index.strftime('%Y-%m-%d') if hasattr(sell.index, 'strftime') else sell.index

        if y_axis_data is not None:
            y_buy = y_axis_data.loc[buy.index]
            y_sell = y_axis_data.loc[sell.index]
        else:
            if CANDLESTICK["CLOSE"] in df_data.columns:
                y_buy = df_data.loc[buy.index, CANDLESTICK["CLOSE"]]
                y_sell = df_data.loc[sell.index, CANDLESTICK["CLOSE"]]
            else:
                return

        if not buy.empty:
            fig.add_trace(go.Scatter(x=buy_dates, y=y_buy, mode='markers',
                                     marker=dict(symbol='triangle-up', size=16, color='#00ff00',
                                                 line=dict(width=2, color='DarkSlateGrey')), name="Buy Signal"),
                          row=row, col=col)
        if not sell.empty:
            fig.add_trace(go.Scatter(x=sell_dates, y=y_sell, mode='markers',
                                     marker=dict(symbol='triangle-down', size=16, color='#ff0000',
                line=dict(width=2, color='DarkSlateGrey')), name="Sell Signal"), row=row, col=col)