"""
Wielowymiarowy benchmark wydajności systemu:
1. Porównanie podejścia iteracyjnego O(T^2) vs wektorowego O(T).
2. Profilowanie czasu poszczególnych etapów silnika wektorowego.
3. Pomiar zużycia pamięci RAM buforów pre-kalkulacji.
4. Pomiar przepustowości warstwy danych (SQL Server + walidacja CSV).

Uruchamianie z katalogu głównego projektu:
    python -m Tests.benchmark_vectorization
"""
import platform
import statistics
import time
import numpy as np
import pandas as pd

from Logic.Managers.Manager import Manager
from Logic.Managers.PortfolioManager import PortfolioManager
from Logic.DataImporter import validate_ohlcv_dataframe
from Logic.Static.maps import CANDLESTICK


def generate_synthetic_ohlcv(n_candles: int, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    returns = rng.normal(loc=0.0004, scale=0.015, size=n_candles)
    close = 100.0 * np.cumprod(1.0 + returns)
    dates = pd.bdate_range(start="2000-01-01", periods=n_candles)
    df = pd.DataFrame({
        CANDLESTICK['OPEN']: close * rng.uniform(0.99, 1.01, size=n_candles),
        CANDLESTICK['HIGH']: close * rng.uniform(1.00, 1.02, size=n_candles),
        CANDLESTICK['LOW']: close * rng.uniform(0.98, 1.00, size=n_candles),
        CANDLESTICK['CLOSE']: close,
    }, index=dates)
    if 'VOLUME' in CANDLESTICK:
        df[CANDLESTICK['VOLUME']] = rng.integers(50_000, 500_000, size=n_candles)
    return df


STRATEGY_NAME = "Trend_Momentum_Bench"
STRATEGY_CONFIG = [
    {
        "type": "EMA",
        "params": [50],
        "logic": "CROSSOVER",
        "logic_params": {"target": "EMA", "target_params": [200]}
    },
    {
        "type": "MACD",
        "params": [12, 26, 9],
        "logic": "THRESHOLD",
        "logic_params": {"low": 0.0, "high": 0.0}
    }
]


def run_iterative_legacy(df_full: pd.DataFrame, warmup: int = 200) -> float:
    t0 = time.perf_counter()

    m = Manager()
    m.add_custom_strategy(STRATEGY_NAME, STRATEGY_CONFIG, th_buy=1.0, th_sell=1.0)
    m.calculate(df_full.iloc[:warmup].copy())
    m.load_strategy(STRATEGY_NAME, force=True)

    pm = PortfolioManager(initial_cash=100.0)
    close_col = CANDLESTICK['CLOSE']

    for i in range(warmup, len(df_full)):
        current_df = df_full.iloc[:i + 1].copy()
        m.df_data = current_df
        m.load_strategy(STRATEGY_NAME, force=True)

        sig = int(m.df_strategy_results[STRATEGY_NAME].iloc[-1])
        price = float(current_df[close_col].iloc[-1])
        d_str = current_df.index[-1].strftime("%Y-%m-%d")

        pm.process_signal(sig, price, d_str)
        pm.update_current_value(d_str, price)

    return (time.perf_counter() - t0) * 1000.0


def run_vectorized_optimized(df_full: pd.DataFrame, warmup: int = 200) -> float:
    t0 = time.perf_counter()

    m = Manager()
    m.add_custom_strategy(STRATEGY_NAME, STRATEGY_CONFIG, th_buy=1.0, th_sell=1.0)
    m.ensure_precalculated(df_full, STRATEGY_NAME)

    pm = PortfolioManager(initial_cash=100.0)
    strat_signals = m._full_df_strategy_results[STRATEGY_NAME].iloc[warmup:]
    close_prices = df_full[CANDLESTICK['CLOSE']].iloc[warmup:]
    dates_idx = df_full.index[warmup:]

    pm.fast_forward_vectorized(dates_idx, close_prices, strat_signals)
    m.set_simulation_slice(len(df_full))

    return (time.perf_counter() - t0) * 1000.0


def profile_stages(df_full: pd.DataFrame, warmup: int = 200) -> dict:
    """Mierzy czas rozbity na poszczególne etapy silnika wektorowego."""
    m = Manager()
    m.add_custom_strategy(STRATEGY_NAME, STRATEGY_CONFIG, th_buy=1.0, th_sell=1.0)
    m.df_data = df_full.copy()

    t0 = time.perf_counter()
    for ind_name in list(m.indicators.keys()):
        m.get_calculated_indicator(ind_name, force=True)
    t_indicators = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    m.df_signals = pd.DataFrame(index=m.df_data.index)
    strat = m.strategies[STRATEGY_NAME]
    for cfg in strat.signal_configs:
        i_name = f"{cfg['type']}{cfg['params']}"
        ind = m.indicators[i_name]
        ind.add_signal(cfg['logic'], cfg['logic_params'], m.df_data)
        m.df_signals[f"{i_name}_signal"] = ind.results[f"{i_name}_signal"]
    t_signals = (time.perf_counter() - t1) * 1000.0

    t2 = time.perf_counter()
    impulses = strat.run_voting(m.df_signals)
    t_voting = (time.perf_counter() - t2) * 1000.0

    t3 = time.perf_counter()
    pm = PortfolioManager(initial_cash=100.0)
    pm.fast_forward_vectorized(
        df_full.index[warmup:],
        df_full[CANDLESTICK['CLOSE']].iloc[warmup:],
        impulses.iloc[warmup:],
    )
    t_portfolio = (time.perf_counter() - t3) * 1000.0

    ram_bytes = (
        m.df_data.memory_usage(deep=True).sum()
        + m.df_signals.memory_usage(deep=True).sum()
        + impulses.memory_usage(deep=True)
    )

    return {
        "indicators_ms": t_indicators,
        "signals_ms": t_signals,
        "voting_ms": t_voting,
        "portfolio_ms": t_portfolio,
        "ram_kb": ram_bytes / 1024.0,
    }


def main():
    print("=== 1. ŚRODOWISKO TESTOWE ===")
    print(f"System: {platform.system()} {platform.release()}")
    print(f"CPU:    {platform.processor()}")
    print(f"Python: {platform.python_version()} | NumPy: {np.__version__} | Pandas: {pd.__version__}\n")

    # Warm-up
    _ = run_vectorized_optimized(generate_synthetic_ohlcv(300), warmup=200)

    print("=== 2. PORÓWNANIE ZŁOŻONOŚCI: ITERACYJNY O(T^2) vs WEKTOROWY O(T) ===")
    print("| Liczba świec (T) | Iteracyjny [ms] | Wektorowy [ms] | Przyspieszenie |")
    print("| :--- | :---: | :---: | :---: |")

    for n, reps in [(400, 3), (800, 3), (1000, 2), (1500, 1)]:
        df = generate_synthetic_ohlcv(n)
        iter_med = statistics.median([run_iterative_legacy(df, warmup=200) for _ in range(reps)])
        vec_med = statistics.median([run_vectorized_optimized(df, warmup=200) for _ in range(15)])
        print(f"| {n} | {iter_med:.2f} | {vec_med:.2f} | {iter_med / vec_med:.1f}x |")

    print("\n=== 3. SKALOWALNOŚĆ SILNIKA WEKTOROWEGO, PROFIL ETAPÓW I PAMIĘĆ RAM ===")
    print("| Świece (T) | Wskaźniki [ms] | Sygnały [ms] | Maszyna stanów [ms] | Portfel [ms] | Razem [ms] | RAM [KB] |")
    print("| :--- | :---: | :---: | :---: | :---: | :---: | :---: |")

    for n in [800, 2000, 5000, 10000]:
        df = generate_synthetic_ohlcv(n)
        runs = [profile_stages(df, warmup=200) for _ in range(15)]
        ind_m = statistics.median(r["indicators_ms"] for r in runs)
        sig_m = statistics.median(r["signals_ms"] for r in runs)
        vot_m = statistics.median(r["voting_ms"] for r in runs)
        prt_m = statistics.median(r["portfolio_ms"] for r in runs)
        tot_m = ind_m + sig_m + vot_m + prt_m
        ram_kb = runs[0]["ram_kb"]
        print(f"| {n} | {ind_m:.2f} | {sig_m:.2f} | {vot_m:.2f} | {prt_m:.2f} | {tot_m:.2f} | {ram_kb:.1f} |")

    print("\n=== 4. WYDAJNOŚĆ WALIDACJI IMPORTU CSV/EXCEL (5 475 ŚWIEC) ===")
    df_csv_sim = generate_synthetic_ohlcv(5475).reset_index().rename(columns={"index": "time_stamp"})
    t_val = statistics.median([
        (lambda t0=time.perf_counter(): (validate_ohlcv_dataframe(df_csv_sim), (time.perf_counter() - t0) * 1000.0)[1])()
        for _ in range(10)
    ])
    print(f"Lokalna walidacja 5 475 świec (odpowiednik ok. 21 lat notowań): {t_val:.2f} ms")


if __name__ == "__main__":
    main()