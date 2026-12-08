import pandas as pd
import numpy as np


def fmt_space(val, decimals=2, prefix="", suffix="", signed=False):
    """Formatuje liczbę z separatorem tysięcy jako spacją (np. 1 000.00, 1 000 000.00)."""
    if val is None or val == '-' or pd.isna(val) or not isinstance(val, (int, float, np.number)):
        return "—" if val is None or pd.isna(val) else str(val)
    sign_str = "+" if signed else ""
    num_str = f"{float(val):{sign_str},.{decimals}f}".replace(",", " ")
    return f"{prefix}{num_str}{suffix}"


class PortfolioManager:
    def __init__(self, initial_cash=100.0):
        self.initial_cash = float(initial_cash)
        self.reset()

    def reset(self):
        self.cash = float(self.initial_cash)
        self.asset = 0.0
        self.trades = []
        self.PNL = 0.0
        self.buy_cost = 0.0
        self.value_history = []

        self.bh_shares = 0.0
        self.is_bh_initialized = False
        self.comparison_trades = []
        self.peak_strat_val = float(self.initial_cash)
        self.peak_bh_val = float(self.initial_cash)
        self.max_dd_strat = 0.0
        self.max_dd_bh = 0.0
        self.closed_trades_count = 0
        self.winning_trades_count = 0

    def _init_bh(self, current_price):
        if not getattr(self, 'is_bh_initialized', False) and current_price > 0:
            self.bh_shares = self.initial_cash / current_price
            self.peak_strat_val = float(self.initial_cash)
            self.peak_bh_val = float(self.initial_cash)
            self.is_bh_initialized = True

    def process_signal(self, signal, current_price, current_date):
        self._init_bh(current_price)
        action_label = None
        single_trade_roi = None

        # 1. Logika Kupna (Sygnał 1)
        if signal == 1 and self.cash > 0:
            bought_amount = self.cash / current_price
            self.buy_cost = self.cash
            action_label = 'KUPNO (BUY)'

            total_pnl = self.cash - self.initial_cash
            total_roi = (total_pnl / self.initial_cash * 100) if self.initial_cash > 0 else 0.0

            self.trades.append({
                'Data': current_date,
                'Reposietories': current_date,
                'Akcja': 'KUPNO',
                'Kapitał początkowy ($)': fmt_space(self.initial_cash, 2),
                'Kurs ($)': fmt_space(current_price, 2),
                'Ilość jednostek': fmt_space(bought_amount, 4),
                'Wartość pozycji ($)': fmt_space(self.cash, 2),
                'Zysk z transakcji ($)': '—',
                'Zwrot z transakcji (%)': '—',
                'Skumulowany PnL ($)': fmt_space(total_pnl, 2, signed=True),
                'Skumulowane ROI (%)': fmt_space(total_roi, 2, signed=True)
            })

            self.asset = bought_amount
            self.cash = 0.0

        # 2. Logika Sprzedaży (Sygnał -1)
        elif signal == -1 and self.asset > 0:
            sold_value = self.asset * current_price
            pnl = sold_value - self.buy_cost
            pnl_pr = (pnl / self.buy_cost * 100) if self.buy_cost > 0 else 0.0

            action_label = 'SPRZEDAŻ (SELL)'
            single_trade_roi = round(pnl_pr, 2)

            self.closed_trades_count += 1
            if pnl > 0:
                self.winning_trades_count += 1

            total_pnl = sold_value - self.initial_cash
            total_roi = (total_pnl / self.initial_cash * 100) if self.initial_cash > 0 else 0.0

            self.trades.append({
                'Data': current_date,
                'Reposietories': current_date,
                'Akcja': 'SPRZEDAŻ',
                'Kapitał początkowy ($)': fmt_space(self.initial_cash, 2),
                'Kurs ($)': fmt_space(current_price, 2),
                'Ilość jednostek': fmt_space(0.0, 4),
                'Wartość pozycji ($)': fmt_space(sold_value, 2),
                'Zysk z transakcji ($)': fmt_space(pnl, 2, signed=True),
                'Zwrot z transakcji (%)': fmt_space(pnl_pr, 2, signed=True),
                'Skumulowany PnL ($)': fmt_space(total_pnl, 2, signed=True),
                'Skumulowane ROI (%)': fmt_space(total_roi, 2, signed=True)
            })

            self.cash = sold_value
            self.asset = 0.0
            self.buy_cost = 0.0

        # 3. Zapis wiersza w tabeli porównawczej (Benchmark vs Strategia)
        if action_label is not None:
            strat_val = self.cash + (self.asset * current_price)
            bh_val = self.bh_shares * current_price

            self.peak_strat_val = max(self.peak_strat_val, strat_val)
            self.peak_bh_val = max(self.peak_bh_val, bh_val)

            dd_strat = ((strat_val - self.peak_strat_val) / self.peak_strat_val * 100) if self.peak_strat_val > 0 else 0.0
            dd_bh = ((bh_val - self.peak_bh_val) / self.peak_bh_val * 100) if self.peak_bh_val > 0 else 0.0

            strat_pnl = strat_val - self.initial_cash
            bh_pnl = bh_val - self.initial_cash

            if self.initial_cash > 0:
                strat_roi = (strat_pnl / self.initial_cash) * 100
                bh_roi = (bh_pnl / self.initial_cash) * 100
            else:
                strat_roi = 0.0
                bh_roi = 0.0

            diff_val = strat_val - bh_val
            diff_pct = strat_roi - bh_roi

            self.comparison_trades.append({
                ('Szczegóły Transakcji', 'Data'): current_date,
                ('Szczegóły Transakcji', 'Sygnał'): action_label,
                ('Szczegóły Transakcji', 'Kapitał pocz. ($)'): round(self.initial_cash, 2),
                ('Szczegóły Transakcji', 'Kurs ($)'): round(current_price, 2),
                ('Szczegóły Transakcji', 'Zwrot z poz. (%)'): single_trade_roi,
                ('Wartość Inwestycji ($)', 'Benchmark'): round(bh_val, 2),
                ('Wartość Inwestycji ($)', 'Strategia'): round(strat_val, 2),
                ('Zysk / Strata Netto ($)', 'Benchmark'): round(bh_pnl, 2),
                ('Zysk / Strata Netto ($)', 'Strategia'): round(strat_pnl, 2),
                ('Stopa Zwrotu ROI (%)', 'Benchmark'): round(bh_roi, 2),
                ('Stopa Zwrotu ROI (%)', 'Strategia'): round(strat_roi, 2),
                ('Obsunięcie DD (%)', 'Benchmark'): round(dd_bh, 2),
                ('Obsunięcie DD (%)', 'Strategia'): round(dd_strat, 2),
                ('Przewaga Strategii (Alfa)', 'Kwotowa ($)'): round(diff_val, 2),
                ('Przewaga Strategii (Alfa)', 'Względna (p.p.)'): round(diff_pct, 2),
            })

    def update_current_value(self, current_date, current_price, current_signal=0):
        """
        Zapisuje dla KAŻDEJ ŚWIECY pełną wycenę portfela strategii oraz benchmarku B&H,
        wraz ze stopą zwrotu (ROI), zyskiem netto (PnL), przewagą i obsunięciem kapitału (DD).
        """
        self._init_bh(current_price)
        current_value = self.cash + (self.asset * current_price)
        bh_value = self.bh_shares * current_price

        self.peak_strat_val = max(self.peak_strat_val, current_value)
        self.peak_bh_val = max(self.peak_bh_val, bh_value)

        dd_strat = ((
                                current_value - self.peak_strat_val) / self.peak_strat_val * 100) if self.peak_strat_val > 0 else 0.0
        dd_bh = ((bh_value - self.peak_bh_val) / self.peak_bh_val * 100) if self.peak_bh_val > 0 else 0.0

        self.max_dd_strat = min(self.max_dd_strat, dd_strat)
        self.max_dd_bh = min(self.max_dd_bh, dd_bh)

        strat_pnl = current_value - self.initial_cash
        bh_pnl = bh_value - self.initial_cash

        if self.initial_cash > 0:
            strat_roi = (strat_pnl / self.initial_cash) * 100
            bh_roi = (bh_pnl / self.initial_cash) * 100
        else:
            strat_roi = 0.0
            bh_roi = 0.0

        diff_val = current_value - bh_value
        diff_pct = strat_roi - bh_roi
        pozycja_str = "Pozycja" if self.asset > 0 else "Gotówka"

        self.value_history.append({
            'Data': current_date,
            'Reposietories': current_date,  # zachowane dla wykresów w PortfolioView
            'Kurs ($)': round(current_price, 2),
            'Sygnał': int(current_signal),
            'Pozycja': pozycja_str,
            'Ilość jednostek': round(self.asset, 4),
            'Wartość Portfela': round(current_value, 2),  # używane przez wykresy Plotly
            'Wartość B&H': round(bh_value, 2),  # używane przez wykresy Plotly
            'Wartość Strategii ($)': round(current_value, 2),
            'Wartość B&H ($)': round(bh_value, 2),
            'Strat PnL ($)': round(strat_pnl, 2),
            'B&H PnL ($)': round(bh_pnl, 2),
            'Strat ROI (%)': round(strat_roi, 2),
            'B&H ROI (%)': round(bh_roi, 2),
            'Przewaga ($)': round(diff_val, 2),
            'Przewaga (p.p.)': round(diff_pct, 2),
            'Drawdown Strategii (%)': round(dd_strat, 2),
            'Drawdown B&H (%)': round(dd_bh, 2)
        })

    def fast_forward_vectorized(self, dates_index, prices_series: pd.Series, signals_series: pd.Series):

        if prices_series.empty:
            return

        prices_arr = prices_series.to_numpy(dtype=float)
        signals_arr = signals_series.to_numpy(dtype=int)
        if hasattr(dates_index, 'strftime'):
            dates_arr = dates_index.strftime('%Y-%m-%d').to_numpy()
        else:
            dates_arr = dates_index.astype(str).to_numpy()

        self._init_bh(float(prices_arr[0]))

        for idx in range(len(prices_arr)):
            sig = int(signals_arr[idx])
            price = float(prices_arr[idx])
            d_str = str(dates_arr[idx])

            if sig != 0:
                self.process_signal(sig, price, d_str)
            self.update_current_value(d_str, price, current_signal=sig)

    def get_daily_comparison_df(self):
        """
        Zwraca 4. tabelę do Panelu Obliczeń: pełne zestawienie świeca po świecy
        (Wartość Strategii vs. Wartość B&H dla każdej serii czasowej badanego okresu).
        """
        if not self.value_history:
            return pd.DataFrame()

        df_daily = pd.DataFrame(self.value_history)
        cols_order = [
            'Data',
            'Kurs ($)',
            'Sygnał',
            'Pozycja',
            'Ilość jednostek',
            'Wartość Strategii ($)',
            'Wartość B&H ($)',
            'Strat PnL ($)',
            'B&H PnL ($)',
            'Strat ROI (%)',
            'B&H ROI (%)',
            'Przewaga ($)',
            'Przewaga (p.p.)',
            'Drawdown Strategii (%)',
            'Drawdown B&H (%)'
        ]
        existing_cols = [c for c in cols_order if c in df_daily.columns]
        return df_daily[existing_cols].set_index('Data')

    def fast_forward_vectorized(self, dates_index, prices_series: pd.Series, signals_series: pd.Series):
        """
        Błyskawicznie przelicza pozostały zakres symulacji (dla przycisku 'Pomiń do końca')
        na czystych tablicach NumPy bez narzutu indeksowania Pandas (.iloc).
        """
        if prices_series.empty:
            return

        prices_arr = prices_series.to_numpy(dtype=float)
        signals_arr = signals_series.to_numpy(dtype=int)
        if hasattr(dates_index, 'strftime'):
            dates_arr = dates_index.strftime('%Y-%m-%d').to_numpy()
        else:
            dates_arr = dates_index.astype(str).to_numpy()

        self._init_bh(float(prices_arr[0]))

        for idx in range(len(prices_arr)):
            sig = int(signals_arr[idx])
            price = float(prices_arr[idx])
            d_str = str(dates_arr[idx])

            if sig != 0:
                self.process_signal(sig, price, d_str)
            self.update_current_value(d_str, price)

    def get_history_df(self):
        return pd.DataFrame(self.trades)

    def get_value_history_df(self):
        return pd.DataFrame(self.value_history)

    def get_comparison_df(self):
        if not self.comparison_trades:
            return pd.DataFrame()
        df = pd.DataFrame(self.comparison_trades)
        df.columns = pd.MultiIndex.from_tuples(df.columns)
        return df

    def get_styled_comparison_df(self):
        df = self.get_comparison_df()
        if df.empty:
            return df

        benchmark_cols = [col for col in df.columns if col[1] == 'Benchmark']
        strategy_cols = [col for col in df.columns if col[1] == 'Strategia']
        alfa_cols = [col for col in df.columns if col[0] == 'Przewaga Strategii (Alfa)']

        def color_alfa_text(val):
            if pd.isna(val) or not isinstance(val, (int, float, np.number)):
                return ''
            if val > 0:
                return 'color: #2ecc71; font-weight: 600;'
            elif val < 0:
                return 'color: #ff4b4b; font-weight: 600;'
            return ''

        styler = (
            df.style
            .set_properties(subset=benchmark_cols, **{'background-color': 'rgba(0, 191, 255, 0.14)'})
            .set_properties(subset=strategy_cols, **{'background-color': 'rgba(0, 255, 0, 0.12)'})
        )

        if hasattr(styler, 'map'):
            styler = styler.map(color_alfa_text, subset=alfa_cols)
        else:
            styler = styler.applymap(color_alfa_text, subset=alfa_cols)

        styler = styler.format({
            ('Szczegóły Transakcji', 'Kapitał pocz. ($)'): lambda x: fmt_space(x, 2),
            ('Szczegóły Transakcji', 'Kurs ($)'): lambda x: fmt_space(x, 2),
            ('Szczegóły Transakcji', 'Zwrot z poz. (%)'): lambda x: fmt_space(x, 2, signed=True),
            ('Wartość Inwestycji ($)', 'Benchmark'): lambda x: fmt_space(x, 2),
            ('Wartość Inwestycji ($)', 'Strategia'): lambda x: fmt_space(x, 2),
            ('Zysk / Strata Netto ($)', 'Benchmark'): lambda x: fmt_space(x, 2, signed=True),
            ('Zysk / Strata Netto ($)', 'Strategia'): lambda x: fmt_space(x, 2, signed=True),
            ('Stopa Zwrotu ROI (%)', 'Benchmark'): lambda x: fmt_space(x, 2, signed=True),
            ('Stopa Zwrotu ROI (%)', 'Strategia'): lambda x: fmt_space(x, 2, signed=True),
            ('Obsunięcie DD (%)', 'Benchmark'): lambda x: fmt_space(x, 2),
            ('Obsunięcie DD (%)', 'Strategia'): lambda x: fmt_space(x, 2),
            ('Przewaga Strategii (Alfa)', 'Kwotowa ($)'): lambda x: fmt_space(x, 2, signed=True),
            ('Przewaga Strategii (Alfa)', 'Względna (p.p.)'): lambda x: fmt_space(x, 2, suffix=" p.p.", signed=True),
        }, na_rep="—")

        return styler

    def get_summary(self):
        return {
            'cash': round(self.cash, 2),
            'asset': round(self.asset, 4)
        }

    def get_period_summary(self) -> dict:
        """Wyznacza metryki końcowe całego okresu symulacji (do ostatniej świecy)."""
        val_df = self.get_value_history_df()
        if val_df is None or val_df.empty:
            return {}
        if "Wartość Portfela" not in val_df.columns or "Wartość B&H" not in val_df.columns:
            return {}

        strat_vals = pd.to_numeric(val_df["Wartość Portfela"], errors="coerce").dropna().to_numpy(dtype=float)
        bh_vals = pd.to_numeric(val_df["Wartość B&H"], errors="coerce").dropna().to_numpy(dtype=float)

        if len(strat_vals) == 0 or len(bh_vals) == 0 or self.initial_cash <= 0:
            return {}

        strat_peaks = np.maximum.accumulate(strat_vals)
        strat_mdd = float(np.min((strat_vals - strat_peaks) / strat_peaks) * 100.0)

        bh_peaks = np.maximum.accumulate(bh_vals)
        bh_mdd = float(np.min((bh_vals - bh_peaks) / bh_peaks) * 100.0)

        final_strat = float(strat_vals[-1])
        final_bh = float(bh_vals[-1])
        roi_strat = (final_strat / self.initial_cash - 1.0) * 100.0
        roi_bh = (final_bh / self.initial_cash - 1.0) * 100.0

        n_sessions = len(val_df) - 1
        if n_sessions <= 0:
            exposure_pct = 0.0
        else:
            trades_df = self.get_history_df()
            date_col = next((c for c in ["Data", "Date", "Reposietories"] if c in val_df.columns), None)
            if (
                    trades_df is not None
                    and not trades_df.empty
                    and date_col
                    and date_col in trades_df.columns
                    and "Akcja" in trades_df.columns
            ):
                actions_by_date = dict(zip(trades_df[date_col], trades_df["Akcja"]))
                buy_labels = {"BUY", "KUPNO", "KUPNO (BUY)"}
                sell_labels = {"SELL", "SPRZEDAŻ", "SPRZEDAŻ (SELL)"}

                holding = False
                days_in_market = 0
                for idx, d in enumerate(val_df[date_col]):
                    if idx > 0 and holding:
                        days_in_market += 1
                    act = actions_by_date.get(d)
                    if act in buy_labels:
                        holding = True
                    elif act in sell_labels:
                        holding = False
                exposure_pct = (days_in_market / n_sessions) * 100.0
            else:
                days_in_market = int(np.sum(np.abs(np.diff(strat_vals)) > 1e-9))
                exposure_pct = (days_in_market / n_sessions) * 100.0

        return {
            "final_strat": round(final_strat, 2),
            "final_bh": round(final_bh, 2),
            "roi_strat": round(roi_strat, 2),
            "roi_bh": round(roi_bh, 2),
            "alpha_pp": round(roi_strat - roi_bh, 2),
            "mdd_strat": round(strat_mdd, 2),
            "mdd_bh": round(bh_mdd, 2),
            "exposure_pct": round(exposure_pct, 1),
        }