import pandas as pd


class PortfolioManager:
    def __init__(self, initial_cash=0.0):
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.asset = 0.0
        self.trades = []
        self.PNL = 0.0
        self.buy_cost = 0.0
        self.value_history = []

        # Buy i Hold
        self.bh_shares = 0.0
        self.is_bh_initialized = False
        self.comparison_trades = []

    def reset(self):
        self.cash = self.initial_cash
        self.asset = 0.0
        self.trades = []
        self.PNL = 0.0
        self.buy_cost = 0.0
        self.value_history = []

        self.bh_shares = 0.0
        self.is_bh_initialized = False
        self.comparison_trades = []

    def _init_bh(self, current_price):
        """Zabezpieczenie inicjalizujące udziały B&H przy pierwszej napotkanej cenie."""
        if not hasattr(self, 'is_bh_initialized'):
            self.is_bh_initialized = False

        if not self.is_bh_initialized:
            self.bh_shares = self.initial_cash / current_price
            self.is_bh_initialized = True

    def process_signal(self, signal, current_price, current_date):

        if not hasattr(self, 'buy_cost'):
            self.buy_cost = 0.0
        if not hasattr(self, 'value_history'):
            self.value_history = []

        if not hasattr(self, 'comparison_trades'): self.comparison_trades = []
        self._init_bh(current_price)
        action_str = None

        if signal == 1 and self.cash > 0:
            bought_amount = self.cash / current_price
            self.buy_cost = self.cash

            action_str = 'BUY'

            self.trades.append({
                'Data': current_date,
                'Akcja': 'BUY',
                'Cena ($)': round(current_price, 2),
                'Ilość': round(bought_amount, 4),
                'Wartość ($)': round(self.cash, 2),
                'PnL ($)': '-',
                'PnL (%)': '-',
                'Pnl Całkowity ($)': round(self.cash, 2) - self.initial_cash,
                'Pnl Całkowity (%)': (round(self.cash, 2) - self.initial_cash)/self.initial_cash * 100
            })

            self.asset = bought_amount
            self.cash = 0.0

        # Logika Sprzedaży (Sygnał -1)
        elif signal == -1 and self.asset > 0:
            sold_value = self.asset * current_price
            pnl = sold_value - self.buy_cost
            pnl_pr = (pnl / self.buy_cost * 100) if self.buy_cost > 0 else 0.0

            action_str = 'SELL'

            self.trades.append({
                'Data': current_date,
                'Akcja': 'SELL',
                'Cena ($)': round(current_price, 2),
                'Ilość': 0.0,
                'Wartość ($)': round(sold_value, 2),
                'PnL ($)': round(pnl,2),
                'PnL (%)': f"{round(pnl_pr, 2)}%",
                'Pnl Całkowity ($)': round(sold_value, 2) - self.initial_cash,
                'Pnl Całkowity (%)': (round(sold_value, 2) - self.initial_cash)/self.initial_cash * 100
            })

            self.cash = sold_value
            self.asset = 0.0
            self.buy_cost = 0.0

        if action_str in ['BUY', 'SELL']:
            strat_val = self.cash + (self.asset * current_price)
            bh_val = self.bh_shares * current_price

            strat_pnl = strat_val - self.initial_cash
            bh_pnl = bh_val - self.initial_cash

            if self.initial_cash > 0:
                strat_pnl_pct = (strat_pnl / self.initial_cash) * 100
                bh_pnl_pct = (bh_pnl / self.initial_cash) * 100
            else:
                strat_pnl_pct = 0.0
                bh_pnl_pct = 0.0

            diff_val = strat_val - bh_val
            diff_pct = strat_pnl_pct - bh_pnl_pct

            self.comparison_trades.append({
                'Data': current_date,
                'Akcja strategi': action_str,
                'Start ($)': round(self.initial_cash, 2),
                'Cena': round(current_price, 2),
                'B&H PnL ($)': round(bh_pnl, 2),
                'Strat PnL ($)': round(strat_pnl, 2),
                'B&H PnL (%)': f"{round(bh_pnl_pct, 2)}%",
                'Strat PnL (%)': f"{round(strat_pnl_pct, 2)}%",
                'Przewaga ($)': round(diff_val, 2),
                'Przewaga (%)': f"{round(diff_pct, 2)}%"
            })

    def update_current_value(self, current_date, current_price):
        """NOWE: Zapisuje codzienną łączną wartość portfela"""
        if not hasattr(self, 'value_history'):
            self.value_history = []

        current_value = self.cash + (self.asset * current_price)
        bh_value = self.bh_shares * current_price

        self.value_history.append({
            'Data': current_date,
            'Wartość Portfela': round(current_value, 2),
            'Wartość B&H': round(bh_value, 2)
        })

    def get_history_df(self):
        """Zwraca historię transakcji jako ramkę danych (DataFrame) dla interfejsu."""
        return pd.DataFrame(self.trades)

    def get_value_history_df(self):
        """NOWE: Zwraca ramkę do narysowania wykresu pod tabelą"""
        return pd.DataFrame(self.value_history)

    def get_comparison_df(self):
        return pd.DataFrame(self.comparison_trades)

    def get_summary(self):
        """Zwraca krótki słownik z podsumowaniem aktualnego stanu (przydatne do paneli statystyk)."""
        return {
            'cash': round(self.cash, 2),
            'asset': round(self.asset, 4)
        }