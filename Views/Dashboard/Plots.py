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

        is_threshold = any(s.get('logic') == 'THRESHOLD' for s in strategy_config.signal_configs)

        # --- ZBIERANIE WSZYSTKICH WSKAŹNIKÓW DO NARYSOWANIA ---
        indicators_to_plot = set()
        for config in strategy_config.signal_configs:
            ind_name = f"{config['type']}{config['params']}"
            indicators_to_plot.add(ind_name)

            # Dodawanie wskaźników docelowych (jeśli istnieją w CROSSOVER)
            if config.get('logic') == "CROSSOVER":
                target = config['logic_params'].get('target')
                if target and target != "CLOSE" and target in INDICATOR_MAP:
                    t_params = config['logic_params'].get('target_params', [])
                    t_name = f"{target}{t_params}"
                    indicators_to_plot.add(t_name)

        # Filtrujemy tylko te, które faktycznie wyliczono w danych
        indicators_to_plot = [i for i in indicators_to_plot if i in df_data.columns]

        # Paleta kolorów dla linii wskaźników
        colors = ['#00ff00', '#ff00ff', '#00ffff', '#ffff00', '#ff8800', '#8888ff']

        # --- WYKRES DLA STRATEGII PROGOWEJ (np. RSI) ---
        if is_threshold:
            fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05, row_heights=[0.7, 0.3])

            if CANDLESTICK["CLOSE"] in df_data.columns:
                fig.add_trace(go.Candlestick(
                    x=x_dates, open=df_data[CANDLESTICK["OPEN"]], high=df_data[CANDLESTICK["HIGH"]],
                    low=df_data[CANDLESTICK["LOW"]], close=df_data[CANDLESTICK["CLOSE"]], name="Cena"
                ), row=1, col=1)

            for idx, ind_name in enumerate(indicators_to_plot):
                c = colors[idx % len(colors)]
                fig.add_trace(go.Scatter(
                    x=x_dates, y=df_data[ind_name], name=ind_name, line=dict(color=c, width=2)
                ), row=2, col=1)

            if self.show_signals:
                for config in strategy_config.signal_configs:
                    if config.get('logic') == 'THRESHOLD':
                        low = config['logic_params'].get('low')
                        high = config['logic_params'].get('high')
                        if low is not None: fig.add_hline(y=low, line_dash="dash", line_color="green", row=2, col=1)
                        if high is not None: fig.add_hline(y=high, line_dash="dash", line_color="red", row=2, col=1)

                self._render_signals(fig, df_data, df_res, y_axis_data=None, row=1, col=1)

        # --- WYKRES STANDARDOWY (np. EMA, SMA) ---
        else:
            fig = make_subplots(rows=1, cols=1)
            if CANDLESTICK["CLOSE"] in df_data.columns:
                fig.add_trace(go.Candlestick(
                    x=x_dates, open=df_data[CANDLESTICK["OPEN"]], high=df_data[CANDLESTICK["HIGH"]],
                    low=df_data[CANDLESTICK["LOW"]], close=df_data[CANDLESTICK["CLOSE"]], name="Cena"
                ), row=1, col=1)

            # Rysowanie wszystkich zebranych wskaźników nałożonych na cenę
            for idx, ind_name in enumerate(indicators_to_plot):
                c = colors[idx % len(colors)]
                fig.add_trace(go.Scatter(
                    x=x_dates, y=df_data[ind_name], name=ind_name, line=dict(color=c, width=2)
                ), row=1, col=1)

            if self.show_signals:
                self._render_signals(fig, df_data, df_res, y_axis_data=None, row=1, col=1)

        fig.update_layout(height=800 if is_threshold else 600, template="plotly_dark", xaxis_rangeslider_visible=False)
        if is_threshold:
            fig.update_layout(xaxis2_rangeslider_visible=False)

        fig.update_xaxes(type='category', categoryorder='category ascending', nticks=10)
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
                                     marker=dict(symbol='triangle-up', size=12, color='#00ff00'), name="Buy"), row=row,
                          col=col)
        if not sell.empty:
            fig.add_trace(go.Scatter(x=sell_dates, y=y_sell, mode='markers',
                                     marker=dict(symbol='triangle-down', size=12, color='#ff0000'), name="Sell"),
                          row=row, col=col)