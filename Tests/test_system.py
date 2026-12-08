"""
Zestaw testów jednostkowych i integracyjnych systemu inwestycyjnego.
Uruchamianie z katalogu głównego projektu:
    pytest -v
"""
import numpy as np
import pandas as pd
import pytest

from Logic.Indicators.INDICATOR import Indicator
from Logic.Managers.Manager import Manager
from Logic.Managers.PortfolioManager import PortfolioManager
from Logic.Static.maps import BUY, SELL, NEUTRAL, CANDLESTICK

try:
    from Logic.Managers.Strategy import Strategy
except ImportError:
    from Logic.Managers.Manager import Strategy


# POMOCNICZE KLASY I DANE TESTOWE
class DummyIndicator(Indicator):
    """Lekki wskaźnik pomocniczy do deterministycznych testów jednostkowych."""
    def __init__(self, name, values_series):
        super().__init__(name=name, params=[], columns=[CANDLESTICK['CLOSE']])
        self._values = values_series

    def count(self, df):
        return pd.DataFrame({self.name: self._values.reindex(df.index)}, index=df.index)


def make_ohlcv_df(close_prices, start_date="2024-01-01"):
    dates = pd.bdate_range(start=start_date, periods=len(close_prices))
    close_arr = np.asarray(close_prices, dtype=float)
    df = pd.DataFrame({
        CANDLESTICK['OPEN']: close_arr * 0.995,
        CANDLESTICK['HIGH']: close_arr * 1.01,
        CANDLESTICK['LOW']: close_arr * 0.99,
        CANDLESTICK['CLOSE']: close_arr,
    }, index=dates)
    if 'VOLUME' in CANDLESTICK:
        df[CANDLESTICK['VOLUME']] = 100_000
    return df


class TestIndicatorLogic:

    def test_logic_threshold_oscillator_bounds(self):
        """Weryfikacja klasycznej logiki progowej (np. RSI z progami 30 i 70)."""
        dates = pd.bdate_range("2024-01-01", periods=5)
        df = pd.DataFrame({"RSI[14]": [25.0, 30.0, 50.0, 70.0, 80.0]}, index=dates)
        ind = DummyIndicator("RSI[14]", df["RSI[14]"])

        res = ind.logic_threshold({"low": 30, "high": 70}, df)
        expected = [BUY, NEUTRAL, NEUTRAL, NEUTRAL, SELL]
        assert res.tolist() == expected

    def test_logic_threshold_single_zero_level(self):
        """Weryfikacja przypadku low == high (np. histogram MACD względem 0.0)."""
        dates = pd.bdate_range("2024-01-01", periods=5)
        df = pd.DataFrame({"MACD[12, 26, 9]": [-1.5, -0.01, 0.0, 0.05, 2.0]}, index=dates)
        ind = DummyIndicator("MACD[12, 26, 9]", df["MACD[12, 26, 9]"])

        res = ind.logic_threshold({"low": 0.0, "high": 0.0}, df)
        expected = [SELL, SELL, NEUTRAL, BUY, BUY]
        assert res.tolist() == expected

    def test_logic_crossover_two_indicators(self):
        """Weryfikacja przecięcia dwóch wskaźników (EMA 50 vs EMA 200)."""
        dates = pd.bdate_range("2024-01-01", periods=4)
        df = pd.DataFrame({
            "EMA[50]": [95.0, 100.0, 105.0, 99.0],
            "EMA[200]": [100.0, 100.0, 100.0, 100.0],
            CANDLESTICK['CLOSE']: [96.0, 101.0, 106.0, 98.0],
        }, index=dates)
        ind = DummyIndicator("EMA[50]", df["EMA[50]"])

        res = ind.logic_crossover({"target": "EMA", "target_params": [200]}, df)
        assert res.tolist() == [SELL, BUY, BUY, SELL]

    def test_logic_crossover_price_target(self):
        """Weryfikacja przecięcia ceny zamknięcia ze wskaźnikiem (target = CLOSE)."""
        dates = pd.bdate_range("2024-01-01", periods=3)
        df = pd.DataFrame({
            "SMA[20]": [100.0, 100.0, 100.0],
            CANDLESTICK['CLOSE']: [105.0, 100.0, 95.0],
        }, index=dates)
        ind = DummyIndicator("SMA[20]", df["SMA[20]"])

        res = ind.logic_crossover({"target": "CLOSE", "target_params": []}, df)
        assert res.tolist() == [BUY, NEUTRAL, SELL]

    def test_logic_crossover_bollinger_bands(self):
        """Weryfikacja logiki wyjścia ceny poza wstęgi Bollingera (BB_LOW / BB_UP)."""
        dates = pd.bdate_range("2024-01-01", periods=3)
        df = pd.DataFrame({
            "BB[20, 2]": [100.0, 100.0, 100.0],
            "BB[20, 2]_LOW": [90.0, 90.0, 90.0],
            "BB[20, 2]_UP": [110.0, 110.0, 110.0],
            CANDLESTICK['CLOSE']: [88.0, 102.0, 115.0],
        }, index=dates)
        ind = DummyIndicator("BB[20, 2]", df["BB[20, 2]"])

        res = ind.logic_crossover({"target": "CLOSE", "target_params": []}, df)
        assert res.tolist() == [BUY, NEUTRAL, SELL]


class TestStrategyVotingAndFSM:

    def test_fsm_edge_detection_no_duplicate_orders(self):
        """Maszyna stanów utrzymuje trend (ffill), ale impuls występuje tylko raz na zmianę stanu."""
        dates = pd.bdate_range("2024-01-01", periods=6)
        signals_df = pd.DataFrame({
            "MACD[12, 26, 9]_signal": [0, 1, 1, 0, -1, -1]
        }, index=dates)

        strat = Strategy(
            name="TestMACD",
            signal_configs=[{"type": "MACD", "params": [12, 26, 9], "enabled": True}],
            threshold_buy=0.8,
            threshold_sell=0.8
        )
        impulses = strat.run_voting(signals_df)
        # Impuls BUY tylko w dniu 1, impuls SELL tylko w dniu 4
        assert impulses.tolist() == [0, 1, 0, 0, -1, 0]

    def test_tie_breaking_blocks_conflicting_signal(self):
        """Przy remisie 50/50 (1 głos BUY, 1 głos SELL, progi 0.5) decyzja zostaje zablokowana."""
        dates = pd.bdate_range("2024-01-01", periods=4)
        signals_df = pd.DataFrame({
            "EMA[50]_signal": [1, 1, -1, -1],
            "RSI[14]_signal": [-1, 1, 1, -1],
        }, index=dates)

        strat = Strategy(
            name="TieTest",
            signal_configs=[
                {"type": "EMA", "params": [50], "enabled": True},
                {"type": "RSI", "params": [14], "enabled": True},
            ],
            threshold_buy=0.5,
            threshold_sell=0.5
        )
        impulses = strat.run_voting(signals_df)
        # Dzień 0: remis -> 0; Dzień 1: 2x BUY -> 1; Dzień 2: remis (utrzymany stan 1) -> 0; Dzień 3: 2x SELL -> -1
        assert impulses.tolist() == [0, 1, 0, -1]

    def test_disabling_indicator_changes_voting_result(self):
        """Wyłączenie wskaźnika (enabled=False) usuwa jego wpływ na wynik głosowania."""
        dates = pd.bdate_range("2024-01-01", periods=3)
        signals_df = pd.DataFrame({
            "EMA[50]_signal": [1, 1, -1],
            "RSI[14]_signal": [0, 0, 0],  # Blokowałby jednomyślność 1.0
        }, index=dates)

        strat = Strategy(
            name="ToggleTest",
            signal_configs=[
                {"type": "EMA", "params": [50], "enabled": True},
                {"type": "RSI", "params": [14], "enabled": False},
            ],
            threshold_buy=1.0,
            threshold_sell=1.0
        )
        impulses = strat.run_voting(signals_df)
        assert impulses.tolist() == [1, 0, -1]


class TestPortfolioManager:

    def test_buy_sell_cycle_pnl_and_no_negative_cash(self):
        """Weryfikacja pełnego cyklu BUY->SELL, poprawności PnL/ROI oraz ochrony salda gotówki."""
        pm = PortfolioManager(initial_cash=100.0)

        # Zakup po 50 USD
        pm.process_signal(1, 50.0, "2024-01-02")
        assert pm.cash == pytest.approx(0.0)
        assert pm.asset == pytest.approx(2.0)

        # Próba ponownego zakupu przy braku gotówki
        pm.process_signal(1, 55.0, "2024-01-03")
        assert pm.cash == pytest.approx(0.0)
        assert pm.asset == pytest.approx(2.0)

        # Sprzedaż po 60 USD -> wartość 120.0 USD, zysk +20.0 USD (+20%)
        pm.process_signal(-1, 60.0, "2024-01-04")
        assert pm.cash == pytest.approx(120.0)
        assert pm.asset == pytest.approx(0.0)

        comp_df = pm.get_comparison_df()
        assert len(comp_df) == 2
        assert comp_df[('Wartość Inwestycji ($)', 'Strategia')].iloc[-1] == pytest.approx(120.0)
        assert comp_df[('Stopa Zwrotu ROI (%)', 'Strategia')].iloc[-1] == pytest.approx(20.0)

    def test_fast_forward_vectorized_matches_step_by_step(self):
        """Zgodność wyników między metodą krokową a przyspieszoną fast_forward_vectorized."""
        prices = [100.0, 105.0, 95.0, 110.0, 120.0, 115.0]
        signals = [0, 1, 0, -1, 1, -1]
        dates = pd.bdate_range("2024-01-01", periods=len(prices))

        pm_step = PortfolioManager(initial_cash=1000.0)
        for d, p, s in zip(dates, prices, signals):
            d_str = d.strftime("%Y-%m-%d")
            pm_step.process_signal(s, p, d_str)
            pm_step.update_current_value(d_str, p)

        pm_fast = PortfolioManager(initial_cash=1000.0)
        pm_fast.fast_forward_vectorized(
            dates,
            pd.Series(prices, index=dates),
            pd.Series(signals, index=dates)
        )

        assert pm_step.cash == pytest.approx(pm_fast.cash)
        assert pm_step.asset == pytest.approx(pm_fast.asset)
        assert len(pm_step.value_history) == len(pm_fast.value_history)
        assert pm_step.max_dd_strat == pytest.approx(pm_fast.max_dd_strat)

class TestManagerIntegration:

    def test_precalculation_causality_no_lookahead_bias(self):
        """
        Weryfikacja przyczynowości: sygnały wyliczone na pełnych 300 świecach i przycięte
        do indeksu k=150 są identyczne z obliczeniami wykonanymi wyłącznie na 150 świecach.
        """
        rng = np.random.default_rng(seed=42)
        returns = rng.normal(loc=0.0005, scale=0.015, size=300)
        prices = 100.0 * np.cumprod(1.0 + returns)
        df_full = make_ohlcv_df(prices)

        sig_cfg = [
            {
                "type": "EMA",
                "params": [10],
                "logic": "CROSSOVER",
                "logic_params": {"target": "EMA", "target_params": [30]}
            }
        ]

        # Wariant A: pre-kalkulacja na pełnych 300 świecach i wycinek do 150
        m_full = Manager()
        m_full.add_custom_strategy("CausalityStrat", sig_cfg, th_buy=1.0, th_sell=1.0)
        m_full.ensure_precalculated(df_full, "CausalityStrat")
        m_full.set_simulation_slice(150)

        # Wariant B: niezależne obliczenie wyłącznie na pierwszych 150 świecach
        m_partial = Manager()
        m_partial.add_custom_strategy("CausalityStrat", sig_cfg, th_buy=1.0, th_sell=1.0)
        m_partial.ensure_precalculated(df_full.iloc[:150], "CausalityStrat")

        pd.testing.assert_series_equal(
            m_full.df_strategy_results["CausalityStrat"],
            m_partial.df_strategy_results["CausalityStrat"],
            check_names=False
        )

from Logic.Indicators.ADX import ADX
from Logic.Indicators.RSI import RSI
from Logic.Static.maps import CANDLESTICK


class TestIndicatorEdgeCases:

    def test_adx_regular_downtrend_70_bars_and_batch_update_consistency(self):
        dates = pd.bdate_range("2024-01-01", periods=70)
        close = 200.0 - np.arange(70) * 1.5
        df = pd.DataFrame({
            CANDLESTICK["OPEN"]: close + 0.5,
            CANDLESTICK["HIGH"]: close + 1.0,
            CANDLESTICK["LOW"]: close - 1.0,
            CANDLESTICK["CLOSE"]: close,
        }, index=dates)

        adx_batch = ADX("ADX[14]", [14], [CANDLESTICK["OPEN"], CANDLESTICK["HIGH"], CANDLESTICK["LOW"], CANDLESTICK["CLOSE"]])
        res_batch = adx_batch.count(df)["ADX[14]"]

        # Po oknie rozgrzewki (2*N - 1 = 27) wszystkie wartości muszą być niepuste i równe 100.0 dla czystego trendu spadkowego
        valid = res_batch.dropna()
        assert len(valid) == 43
        assert np.allclose(valid.to_numpy(), 100.0)

        # Zgodność ścieżki wsadowej count() i przyrostowej update()
        adx_inc = ADX("ADX[14]", [14], [CANDLESTICK["OPEN"], CANDLESTICK["HIGH"], CANDLESTICK["LOW"], CANDLESTICK["CLOSE"]])
        adx_inc.count(df.iloc[:35])
        for k in range(35, 70):
            adx_inc.update(df.iloc[k:k + 1])
        assert np.allclose(res_batch.iloc[27:], adx_inc.results["ADX[14]"].iloc[27:])

    def test_rsi_constant_price_batch_equals_incremental(self):
        dates = pd.bdate_range("2024-01-01", periods=40)
        df = pd.DataFrame({CANDLESTICK["CLOSE"]: [100.0] * 40}, index=dates)

        rsi_batch = RSI("RSI[14]", [14], [CANDLESTICK["CLOSE"]]).count(df)["RSI[14]"]
        rsi_inc = RSI("RSI[14]", [14], [CANDLESTICK["CLOSE"]])
        rsi_inc.count(df.iloc[:20])
        for k in range(20, 40):
            rsi_inc.update(df.iloc[k:k + 1])

        assert np.allclose(rsi_batch.iloc[14:], 50.0)
        assert np.allclose(rsi_inc.results["RSI[14]"].iloc[14:], 50.0)

    def test_adx_flat_price_no_zero_division(self):
        dates = pd.bdate_range("2024-01-01", periods=40)
        df = pd.DataFrame({
            CANDLESTICK["OPEN"]: [100.0] * 40,
            CANDLESTICK["HIGH"]: [100.0] * 40,
            CANDLESTICK["LOW"]: [100.0] * 40,
            CANDLESTICK["CLOSE"]: [100.0] * 40,
        }, index=dates)

        adx_batch = ADX("ADX[14]", [14], [CANDLESTICK["OPEN"], CANDLESTICK["HIGH"], CANDLESTICK["LOW"], CANDLESTICK["CLOSE"]]).count(df)["ADX[14]"]
        assert np.allclose(adx_batch.dropna().to_numpy(), 0.0)