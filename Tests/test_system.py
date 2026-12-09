"""
Zestaw testów jednostkowych i integracyjnych systemu inwestycyjnego.
Uruchamianie z katalogu głównego projektu:
    pytest -v
"""
import numpy as np
import pandas as pd
import pytest

from Logic.Indicators.INDICATOR import Indicator
from Logic.Indicators.ADX import ADX
from Logic.Indicators.RSI import RSI
from Logic.Managers.Manager import Manager
from Logic.Managers.PortfolioManager import PortfolioManager
from Logic.Static.indicator_map import INDICATOR_MAP
from Logic.Static.maps import BUY, SELL, NEUTRAL, CANDLESTICK

try:
    from Logic.Managers.Strategy import Strategy
except ImportError:
    from Logic.Managers.Manager import Strategy


CLOSE_COLS = [CANDLESTICK["CLOSE"]]
OHLC_COLS = [CANDLESTICK["OPEN"], CANDLESTICK["HIGH"], CANDLESTICK["LOW"], CANDLESTICK["CLOSE"]]
OHLCV_COLS = [
    CANDLESTICK["HIGH"],
    CANDLESTICK["LOW"],
    CANDLESTICK["CLOSE"],
    CANDLESTICK.get("VOLUME", "volume"),
]


class DummyIndicator(Indicator):
    """Lekki wskaźnik pomocniczy do deterministycznych testów jednostkowych."""

    def __init__(self, name, values_series):
        super().__init__(name=name, params=[], columns=CLOSE_COLS)
        self._values = values_series

    def count(self, df):
        return pd.DataFrame({self.name: self._values.reindex(df.index)}, index=df.index)


def make_ohlcv_df(close_prices, start_date="2024-01-01", highs=None, lows=None, opens=None, volumes=None):
    close_arr = np.asarray(close_prices, dtype=float)
    n = len(close_arr)
    dates = pd.bdate_range(start=start_date, periods=n)

    df = pd.DataFrame(
        {
            CANDLESTICK["OPEN"]: close_arr * 0.995 if opens is None else np.asarray(opens, dtype=float),
            CANDLESTICK["HIGH"]: close_arr * 1.01 if highs is None else np.asarray(highs, dtype=float),
            CANDLESTICK["LOW"]: close_arr * 0.99 if lows is None else np.asarray(lows, dtype=float),
            CANDLESTICK["CLOSE"]: close_arr,
        },
        index=dates,
    )
    vol_col = CANDLESTICK.get("VOLUME", "volume")
    df[vol_col] = np.full(n, 100_000.0, dtype=float) if volumes is None else np.asarray(volumes, dtype=float)
    return df


def _assert_batch_equals_incremental(ind_cls, name, params, columns, df, split_idx=40, col_to_check=None):
    """Porównuje wynik wsadowy count() z aktualizacją przyrostową update() świeca po świecy."""
    col = col_to_check or name

    ind_batch = ind_cls(name, params, columns)
    res_batch = ind_batch.count(df)

    ind_inc = ind_cls(name, params, columns)
    ind_inc.count(df.iloc[:split_idx])
    for i in range(split_idx, len(df)):
        ind_inc.update(df.iloc[i : i + 1])
    res_inc = ind_inc.results

    s_batch = res_batch[col].iloc[split_idx:].to_numpy(dtype=float)
    s_inc = res_inc[col].iloc[split_idx:].to_numpy(dtype=float)
    assert np.allclose(s_batch, s_inc, equal_nan=True, atol=1e-6), (
        f"Rozbieżność count() vs update() dla {name} (kolumna {col})"
    )

def _get_indicator_cls(code: str):
    entry = INDICATOR_MAP[code]
    if isinstance(entry, dict):
        for val in entry.values():
            if isinstance(val, type) and issubclass(val, Indicator):
                return val
        raise TypeError(f"Brak klasy Indicator w INDICATOR_MAP[{code!r}]: {entry!r}")
    return entry


class TestIndicatorLogic:

    def test_logic_threshold_oscillator_bounds(self):
        """Weryfikacja klasycznej logiki progowej (np. RSI z progami 30 i 70)."""
        dates = pd.bdate_range("2024-01-01", periods=5)
        df = pd.DataFrame({"RSI[14]": [25.0, 30.0, 50.0, 70.0, 80.0]}, index=dates)
        ind = DummyIndicator("RSI[14]", df["RSI[14]"])

        res = ind.logic_threshold({"low": 30, "high": 70}, df)
        assert res.tolist() == [BUY, NEUTRAL, NEUTRAL, NEUTRAL, SELL]

    def test_logic_threshold_single_zero_level(self):
        """Weryfikacja przypadku low == high (linia MACD względem 0.0)."""
        dates = pd.bdate_range("2024-01-01", periods=5)
        df = pd.DataFrame({"MACD[12, 26, 9]": [-1.5, -0.01, 0.0, 0.05, 2.0]}, index=dates)
        ind = DummyIndicator("MACD[12, 26, 9]", df["MACD[12, 26, 9]"])

        res = ind.logic_threshold({"low": 0.0, "high": 0.0}, df)
        assert res.tolist() == [SELL, SELL, NEUTRAL, BUY, BUY]

    def test_logic_crossover_two_indicators(self):
        """Weryfikacja przecięcia dwóch wskaźników (EMA 50 vs EMA 200)."""
        dates = pd.bdate_range("2024-01-01", periods=4)
        df = pd.DataFrame(
            {
                "EMA[50]": [95.0, 100.0, 105.0, 99.0],
                "EMA[200]": [100.0, 100.0, 100.0, 100.0],
                CANDLESTICK["CLOSE"]: [96.0, 101.0, 106.0, 98.0],
            },
            index=dates,
        )
        ind = DummyIndicator("EMA[50]", df["EMA[50]"])

        res = ind.logic_crossover({"target": "EMA", "target_params": [200]}, df)
        assert res.tolist() == [SELL, BUY, BUY, SELL]

    def test_logic_crossover_price_target(self):
        """Weryfikacja przecięcia ceny zamknięcia ze wskaźnikiem (target = CLOSE)."""
        dates = pd.bdate_range("2024-01-01", periods=3)
        df = pd.DataFrame(
            {
                "SMA[20]": [100.0, 100.0, 100.0],
                CANDLESTICK["CLOSE"]: [105.0, 100.0, 95.0],
            },
            index=dates,
        )
        ind = DummyIndicator("SMA[20]", df["SMA[20]"])

        res = ind.logic_crossover({"target": "CLOSE", "target_params": []}, df)
        assert res.tolist() == [BUY, NEUTRAL, SELL]

    def test_logic_crossover_bollinger_bands(self):
        """Weryfikacja logiki wyjścia ceny poza wstęgi Bollingera (BB_LOW / BB_UP)."""
        dates = pd.bdate_range("2024-01-01", periods=3)
        df = pd.DataFrame(
            {
                "BB[20, 2]": [100.0, 100.0, 100.0],
                "BB[20, 2]_LOW": [90.0, 90.0, 90.0],
                "BB[20, 2]_UP": [110.0, 110.0, 110.0],
                CANDLESTICK["CLOSE"]: [88.0, 102.0, 115.0],
            },
            index=dates,
        )
        ind = DummyIndicator("BB[20, 2]", df["BB[20, 2]"])

        res = ind.logic_crossover({"target": "CLOSE", "target_params": []}, df)
        assert res.tolist() == [BUY, NEUTRAL, SELL]


class TestStrategyVotingAndFSM:

    def test_fsm_edge_detection_no_duplicate_orders(self):
        """Maszyna stanów utrzymuje trend (ffill), ale impuls występuje tylko raz na zmianę stanu."""
        dates = pd.bdate_range("2024-01-01", periods=6)
        signals_df = pd.DataFrame({"MACD[12, 26, 9]_signal": [0, 1, 1, 0, -1, -1]}, index=dates)

        strat = Strategy(
            name="TestMACD",
            signal_configs=[{"type": "MACD", "params": [12, 26, 9], "enabled": True}],
            threshold_buy=0.8,
            threshold_sell=0.8,
        )
        impulses = strat.run_voting(signals_df)
        assert impulses.tolist() == [0, 1, 0, 0, -1, 0]

    def test_tie_breaking_blocks_conflicting_signal(self):
        """Przy remisie 50/50 (1 głos BUY, 1 głos SELL, progi 0.5) decyzja zostaje zablokowana."""
        dates = pd.bdate_range("2024-01-01", periods=4)
        signals_df = pd.DataFrame(
            {
                "EMA[50]_signal": [1, 1, -1, -1],
                "RSI[14]_signal": [-1, 1, 1, -1],
            },
            index=dates,
        )

        strat = Strategy(
            name="TieTest",
            signal_configs=[
                {"type": "EMA", "params": [50], "enabled": True},
                {"type": "RSI", "params": [14], "enabled": True},
            ],
            threshold_buy=0.5,
            threshold_sell=0.5,
        )
        impulses = strat.run_voting(signals_df)
        assert impulses.tolist() == [0, 1, 0, -1]

    def test_disabling_indicator_changes_voting_result(self):
        """Wyłączenie wskaźnika (enabled=False) usuwa jego wpływ na wynik głosowania."""
        dates = pd.bdate_range("2024-01-01", periods=3)
        signals_df = pd.DataFrame(
            {
                "EMA[50]_signal": [1, 1, -1],
                "RSI[14]_signal": [0, 0, 0],
            },
            index=dates,
        )

        strat = Strategy(
            name="ToggleTest",
            signal_configs=[
                {"type": "EMA", "params": [50], "enabled": True},
                {"type": "RSI", "params": [14], "enabled": False},
            ],
            threshold_buy=1.0,
            threshold_sell=1.0,
        )
        impulses = strat.run_voting(signals_df)
        assert impulses.tolist() == [1, 0, -1]

    def test_fsm_start_idx_ignores_warmup_and_enters_active_trend(self):
        """Sygnał BUY z okresu rozgrzewki nie blokuje otwarcia pozycji na starcie okna symulacji."""
        dates = pd.bdate_range("2024-01-01", periods=8)
        signals_df = pd.DataFrame(
            {"EMA[50]_signal": [0, 1, 1, 1, 1, 1, -1, -1]},
            index=dates,
        )

        strat = Strategy(
            name="WarmupResetTest",
            signal_configs=[{"type": "EMA", "params": [50], "enabled": True}],
            threshold_buy=1.0,
            threshold_sell=1.0,
        )
        impulses = strat.run_voting(signals_df, start_idx=4)
        assert impulses.tolist() == [0, 0, 0, 0, 1, 0, -1, 0]

class TestPortfolioManager:

    def test_buy_sell_cycle_pnl_and_no_negative_cash(self):
        """Weryfikacja pełnego cyklu BUY->SELL, poprawności PnL/ROI oraz ochrony salda gotówki."""
        pm = PortfolioManager(initial_cash=100.0)

        pm.process_signal(1, 50.0, "2024-01-02")
        assert pm.cash == pytest.approx(0.0)
        assert pm.asset == pytest.approx(2.0)

        pm.process_signal(1, 55.0, "2024-01-03")
        assert pm.cash == pytest.approx(0.0)
        assert pm.asset == pytest.approx(2.0)

        pm.process_signal(-1, 60.0, "2024-01-04")
        assert pm.cash == pytest.approx(120.0)
        assert pm.asset == pytest.approx(0.0)

        comp_df = pm.get_comparison_df()
        assert len(comp_df) == 2
        assert comp_df[("Wartość Inwestycji ($)", "Strategia")].iloc[-1] == pytest.approx(120.0)
        assert comp_df[("Stopa Zwrotu ROI (%)", "Strategia")].iloc[-1] == pytest.approx(20.0)

    def test_fast_forward_vectorized_matches_step_by_step(self):
        """Zgodność wyników oraz zapisanych sygnałów między trybem krokowym a fast_forward_vectorized."""
        prices = [100.0, 105.0, 95.0, 110.0, 120.0, 115.0]
        signals = [0, 1, 0, -1, 1, -1]
        dates = pd.bdate_range("2024-01-01", periods=len(prices))

        pm_step = PortfolioManager(initial_cash=1000.0)
        for d, p, s in zip(dates, prices, signals):
            d_str = d.strftime("%Y-%m-%d")
            pm_step.process_signal(s, p, d_str)
            pm_step.update_current_value(d_str, p, current_signal=s)

        pm_fast = PortfolioManager(initial_cash=1000.0)
        pm_fast.fast_forward_vectorized(
            dates,
            pd.Series(prices, index=dates),
            pd.Series(signals, index=dates),
        )

        assert pm_step.cash == pytest.approx(pm_fast.cash)
        assert pm_step.asset == pytest.approx(pm_fast.asset)
        assert len(pm_step.value_history) == len(pm_fast.value_history)
        assert pm_step.max_dd_strat == pytest.approx(pm_fast.max_dd_strat)
        assert pm_fast.get_daily_comparison_df()["Sygnał"].tolist() == signals


class TestManagerIntegration:

    def test_precalculation_causality_no_lookahead_bias(self):
        """
        Weryfikacja spójności prefiksowej: sygnały wyliczone na pełnych 300 świecach i przycięte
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
                "logic_params": {"target": "EMA", "target_params": [30]},
            }
        ]

        m_full = Manager()
        m_full.add_custom_strategy("CausalityStrat", sig_cfg, th_buy=1.0, th_sell=1.0)
        m_full.ensure_precalculated(df_full, "CausalityStrat")
        m_full.set_simulation_slice(150)

        m_partial = Manager()
        m_partial.add_custom_strategy("CausalityStrat", sig_cfg, th_buy=1.0, th_sell=1.0)
        m_partial.ensure_precalculated(df_full.iloc[:150], "CausalityStrat")

        pd.testing.assert_series_equal(
            m_full.df_strategy_results["CausalityStrat"],
            m_partial.df_strategy_results["CausalityStrat"],
            check_names=False,
        )


class TestIndicatorEdgeCases:

    def test_adx_regular_downtrend_70_bars_and_batch_update_consistency(self):
        close = 200.0 - np.arange(70) * 1.5
        df = make_ohlcv_df(close, opens=close + 0.5, highs=close + 1.0, lows=close - 1.0)

        adx_batch = ADX("ADX[14]", [14], OHLC_COLS)
        res_batch = adx_batch.count(df)["ADX[14]"]

        valid = res_batch.dropna()
        assert len(valid) == 43
        assert np.allclose(valid.to_numpy(), 100.0)

        _assert_batch_equals_incremental(ADX, "ADX[14]", [14], OHLC_COLS, df, split_idx=35)

    def test_rsi_constant_price_batch_equals_incremental(self):
        flat = [100.0] * 40
        df = make_ohlcv_df(flat, opens=flat, highs=flat, lows=flat)

        rsi_batch = RSI("RSI[14]", [14], CLOSE_COLS).count(df)["RSI[14]"]
        assert np.allclose(rsi_batch.iloc[14:], 50.0)
        _assert_batch_equals_incremental(RSI, "RSI[14]", [14], CLOSE_COLS, df, split_idx=20)

    def test_adx_flat_price_no_zero_division(self):
        flat = [100.0] * 40
        df = make_ohlcv_df(flat, opens=flat, highs=flat, lows=flat)

        adx_batch = ADX("ADX[14]", [14], OHLC_COLS).count(df)["ADX[14]"]
        assert np.allclose(adx_batch.dropna().to_numpy(), 0.0)

    def test_sma_constant_exact_and_batch_update_consistency(self):
        sma_cls = _get_indicator_cls("SMA")
        flat = [50.0] * 30
        df_flat = make_ohlcv_df(flat, opens=flat, highs=flat, lows=flat)
        res = sma_cls("SMA[5]", [5], CLOSE_COLS).count(df_flat)["SMA[5]"]
        assert res.iloc[:4].isna().all()
        assert np.allclose(res.iloc[4:].to_numpy(dtype=float), 50.0)

        prices = 100.0 + np.sin(np.linspace(0, 6, 60)) * 10.0
        df = make_ohlcv_df(prices)
        _assert_batch_equals_incremental(sma_cls, "SMA[10]", [10], CLOSE_COLS, df, split_idx=30)

    def test_ema_constant_and_batch_update_consistency(self):
        ema_cls = _get_indicator_cls("EMA")
        flat = [123.45] * 40
        df_flat = make_ohlcv_df(flat, opens=flat, highs=flat, lows=flat)
        res = ema_cls("EMA[12]", [12], CLOSE_COLS).count(df_flat)["EMA[12]"]
        assert np.allclose(res.dropna().to_numpy(dtype=float), 123.45)

        prices = 100.0 + np.linspace(0, 25, 70) + np.cos(np.linspace(0, 10, 70)) * 3.0
        df = make_ohlcv_df(prices)
        _assert_batch_equals_incremental(ema_cls, "EMA[12]", [12], CLOSE_COLS, df, split_idx=35)

    def test_macd_constant_zero_and_batch_update_consistency(self):
        macd_cls = _get_indicator_cls("MACD")
        flat = [100.0] * 50
        df_flat = make_ohlcv_df(flat, opens=flat, highs=flat, lows=flat)
        res = macd_cls("MACD[12, 26, 9]", [12, 26, 9], CLOSE_COLS).count(df_flat)
        assert np.allclose(res["MACD[12, 26, 9]"].dropna().to_numpy(dtype=float), 0.0, atol=1e-9)
        assert np.allclose(res["MACD[12, 26, 9]_SLINE"].dropna().to_numpy(dtype=float), 0.0, atol=1e-9)

        prices = 100.0 + np.sin(np.linspace(0, 8, 80)) * 15.0 + np.linspace(0, 10, 80)
        df = make_ohlcv_df(prices)
        _assert_batch_equals_incremental(
            macd_cls, "MACD[12, 26, 9]", [12, 26, 9], CLOSE_COLS, df, split_idx=45, col_to_check="MACD[12, 26, 9]"
        )
        _assert_batch_equals_incremental(
            macd_cls, "MACD[12, 26, 9]", [12, 26, 9], CLOSE_COLS, df, split_idx=45, col_to_check="MACD[12, 26, 9]_SLINE"
        )

    def test_bollinger_bands_flat_price_ordering_and_consistency(self):
        bb_cls = _get_indicator_cls("BB")
        flat = [80.0] * 40
        df_flat = make_ohlcv_df(flat, opens=flat, highs=flat, lows=flat)
        bb = bb_cls("BB[20, 2]", [20, 2], CLOSE_COLS)
        res_flat = bb.count(df_flat).iloc[19:]
        assert np.allclose(res_flat["BB[20, 2]_UP"].to_numpy(dtype=float), 80.0)
        assert np.allclose(res_flat["BB[20, 2]_MID"].to_numpy(dtype=float), 80.0)
        assert np.allclose(res_flat["BB[20, 2]_LOW"].to_numpy(dtype=float), 80.0)

        prices = 100.0 + np.sin(np.linspace(0, 9, 70)) * 12.0
        df = make_ohlcv_df(prices)
        res = bb.count(df).iloc[19:]
        assert (res["BB[20, 2]_LOW"] <= res["BB[20, 2]_MID"]).all()
        assert (res["BB[20, 2]_MID"] <= res["BB[20, 2]_UP"]).all()

        for suffix in ("_UP", "_MID", "_LOW"):
            _assert_batch_equals_incremental(
                bb_cls, "BB[20, 2]", [20, 2], CLOSE_COLS, df, split_idx=35, col_to_check=f"BB[20, 2]{suffix}"
            )

    def test_mfi_rising_falling_flat_and_tp_vs_mf_direction_consistency(self):
        mfi_cls = _get_indicator_cls("MFI")

        # 1. Ceny ściśle rosnące -> brak ujemnego przepływu -> MFI == 100.0
        rising = np.linspace(100.0, 150.0, 40)
        df_up = make_ohlcv_df(rising, highs=rising + 1.0, lows=rising - 1.0, volumes=np.full(40, 5000.0))
        res_up = mfi_cls("MFI[14]", [14], OHLCV_COLS).count(df_up)["MFI[14]"].iloc[14:]
        assert np.allclose(res_up.to_numpy(dtype=float), 100.0)
        _assert_batch_equals_incremental(mfi_cls, "MFI[14]", [14], OHLCV_COLS, df_up, split_idx=25)

        # 2. Ceny ściśle spadające -> MFI == 0.0
        falling = np.linspace(150.0, 100.0, 40)
        df_dn = make_ohlcv_df(falling, highs=falling + 1.0, lows=falling - 1.0, volumes=np.full(40, 5000.0))
        res_dn = mfi_cls("MFI[14]", [14], OHLCV_COLS).count(df_dn)["MFI[14]"].iloc[14:]
        assert np.allclose(res_dn.to_numpy(dtype=float), 0.0)
        _assert_batch_equals_incremental(mfi_cls, "MFI[14]", [14], OHLCV_COLS, df_dn, split_idx=25)

        # 3. Stała cena -> brak dzielenia przez zero -> MFI == 50.0
        flat = np.full(40, 100.0)
        df_flat = make_ohlcv_df(flat, opens=flat, highs=flat, lows=flat, volumes=np.full(40, 5000.0))
        res_flat = mfi_cls("MFI[14]", [14], OHLCV_COLS).count(df_flat)["MFI[14]"].iloc[14:]
        assert np.allclose(res_flat.to_numpy(dtype=float), 50.0)
        _assert_batch_equals_incremental(mfi_cls, "MFI[14]", [14], OHLCV_COLS, df_flat, split_idx=25)

        # 4. Test regresyjny: TP stale rośnie, ale wolumen skacze góra/dół (RMF spada mimo wzrostu TP)
        prices = np.linspace(100.0, 130.0, 50)
        volumes = np.where(np.arange(50) % 2 == 0, 10000.0, 1000.0)
        df_div = make_ohlcv_df(prices, highs=prices + 1.0, lows=prices - 1.0, volumes=volumes)
        res_div = mfi_cls("MFI[14]", [14], OHLCV_COLS).count(df_div)["MFI[14]"].iloc[14:]
        assert np.allclose(res_div.to_numpy(dtype=float), 100.0)
        _assert_batch_equals_incremental(mfi_cls, "MFI[14]", [14], OHLCV_COLS, df_div, split_idx=30)

class TestPasswordSecurity:

    def test_password_hashing_uses_salt_and_verifies_correctly(self):
        from Reposietories.User import hash_password, verify_password

        plain = "HasloTestowe123!"
        h1 = hash_password(plain)
        h2 = hash_password(plain)

        assert plain not in h1
        assert h1 != h2
        assert verify_password(plain, h1) is True
        assert verify_password("ZleHaslo", h1) is False
        assert verify_password(plain, plain) is False  # jawny tekst nie może zostać zaakceptowany