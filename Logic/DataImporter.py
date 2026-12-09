from dataclasses import dataclass, field
from typing import Optional
import io
import numpy as np
import pandas as pd


COLUMN_ALIASES = {
    "time_stamp": ["time_stamp", "timestamp", "date", "datetime", "data", "czas"],
    "open": ["open", "otwarcie", "o"],
    "high": ["high", "najwyzszy", "max", "h"],
    "low": ["low", "najnizszy", "min", "l"],
    "close": ["close", "zamkniecie", "adj close", "c"],
    "volume": ["volume", "wolumen", "vol", "v"],
}

REQUIRED_COLUMNS = ["time_stamp", "open", "high", "low", "close", "volume"]


@dataclass
class ValidationReport:
    is_valid: bool
    df_clean: Optional[pd.DataFrame] = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)


@dataclass
class ComparisonReport:
    status: str  # "NEW" | "UPDATE_OVERWRITE" | "PARTIAL_NEWER" | "REJECT_OUTDATED"
    can_overwrite: bool
    message: str
    db_count: int = 0
    file_count: int = 0
    new_candles_count: int = 0
    db_last_date: Optional[str] = None
    file_last_date: Optional[str] = None


def _normalize_dates_naive(idx) -> pd.DatetimeIndex:
    """Ujednolica indeksy do czystej daty kalendarzowej bez przesunięcia strefy czasowej."""
    s = pd.Series(idx)
    if pd.api.types.is_datetime64_any_dtype(s):
        dt = s.dt.tz_localize(None) if s.dt.tz is not None else s
        return pd.DatetimeIndex(dt.dt.normalize())
    date_part = s.astype(str).str.slice(0, 10)
    return pd.DatetimeIndex(pd.to_datetime(date_part, errors="coerce").dt.normalize())


def load_dataframe_from_upload(file_obj, filename: str) -> pd.DataFrame:
    """Wczytuje plik CSV (z autodetekcją separatora ',' lub ';') albo Excel (.xlsx/.xls)."""
    fname = filename.lower()
    if fname.endswith(".csv"):
        raw_bytes = file_obj.read()
        if isinstance(raw_bytes, str):
            raw_bytes = raw_bytes.encode("utf-8")
        text = raw_bytes.decode("utf-8-sig", errors="replace")
        # Autodetekcja separatora (, lub ;)
        first_line = text.splitlines()[0] if text.splitlines() else ""
        sep = ";" if first_line.count(";") > first_line.count(",") else ","
        return pd.read_csv(io.StringIO(text), sep=sep)
    elif fname.endswith((".xlsx", ".xls")):
        return pd.read_excel(file_obj)
    else:
        raise ValueError("Nieobsługiwany format pliku. Dozwolone rozszerzenia: .csv, .xlsx, .xls.")


def validate_ohlcv_dataframe(df_raw: pd.DataFrame) -> ValidationReport:
    """
    Lokalna weryfikacja szeregu czasowego OHLCV przed wysłaniem do SQL Server:
    1. Mapowanie nazw kolumn (obsługa formatów Stooq, Yahoo Finance, własny SQL).
    2. Parsowanie dat i eliminacja pustych znaczników czasu.
    3. Kontrola typów numerycznych, braków NaN/Inf oraz cen <= 0.
    4. Sprawdzenie niezmienników świecy (High >= Low, High >= Open/Close, Low <= Open/Close).
    5. Usunięcie duplikatów dat i sortowanie chronologiczne rosnące.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if df_raw is None or df_raw.empty:
        return ValidationReport(is_valid=False, errors=["Przesłany plik nie zawiera żadnych wierszy."])

    df = df_raw.copy()
    lower_to_orig = {str(c).strip().lower(): c for c in df.columns}
    rename_map = {}

    for target_col, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in lower_to_orig:
                rename_map[lower_to_orig[alias]] = target_col
                break

    df = df.rename(columns=rename_map)

    # Jeżeli wolumen jest opcjonalny w niektórych eksportach, zgłaszamy ostrzeżenie i uzupełniamy 0
    if "volume" not in df.columns:
        df["volume"] = 0
        warnings.append("Brak kolumny Volume w pliku – uzupełniono wartością 0.")

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        errors.append(f"Brak wymaganych kolumn OHLCV: {', '.join(missing)}.")
        return ValidationReport(is_valid=False, errors=errors, warnings=warnings)

    df = df[REQUIRED_COLUMNS].copy()

    df["time_stamp"] = pd.to_datetime(
        df["time_stamp"], utc=True, format="mixed", errors="coerce"
    )
    invalid_dates = int(df["time_stamp"].isna().sum())
    if invalid_dates > 0:
        errors.append(f"Wykryto {invalid_dates} wierszy z niepoprawnym formatem daty.")

    # Walidacja liczb (zamiana ewentualnych przecinków dziesiętnych na kropki w CSV)
    for col in ["open", "high", "low", "close", "volume"]:
        if not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = (
                df[col]
                .astype(str)
                .str.replace(" ", "", regex=False)
                .str.replace(",", ".", regex=False)
            )
        df[col] = pd.to_numeric(df[col], errors="coerce")

    nan_rows = int(df[["open", "high", "low", "close", "volume"]].isna().any(axis=1).sum())
    if nan_rows > 0:
        errors.append(f"Wykryto {nan_rows} wierszy z brakującymi lub nienumerycznymi wartościami OHLCV.")

    if errors:
        return ValidationReport(is_valid=False, errors=errors, warnings=warnings)

    # Walidacja wartości dodatnich i skończonych
    price_cols = ["open", "high", "low", "close"]
    if not np.isfinite(df[price_cols].to_numpy(dtype=float)).all():
        errors.append("Wykryto nieskończone wartości (Inf) w kolumnach cenowych.")

    non_positive = int((df[price_cols] <= 0).any(axis=1).sum())
    if non_positive > 0:
        errors.append(f"Wykryto {non_positive} wierszy z ceną mniejszą lub równą 0.")

    neg_vol = int((df["volume"] < 0).sum())
    if neg_vol > 0:
        errors.append(f"Wykryto {neg_vol} wierszy z ujemnym wolumenem.")

    # Niezmienniki matematyczne świecy (High >= max(Open, Close, Low) oraz Low <= min(Open, Close, High))
    bad_hl = int((df["high"] < df["low"]).sum())
    if bad_hl > 0:
        errors.append(f"Błąd spójności świecy: w {bad_hl} wierszach cena High jest niższa od Low.")

    bad_range = int(
        (
            (df["high"] < df["open"])
            | (df["high"] < df["close"])
            | (df["low"] > df["open"])
            | (df["low"] > df["close"])
        ).sum()
    )
    if bad_range > 0:
        errors.append(
            f"Błąd spójności świecy: w {bad_range} wierszach cena Open/Close wykracza poza przedział [Low, High]."
        )

    if errors:
        return ValidationReport(is_valid=False, errors=errors, warnings=warnings)

    # Deduplikacja dat i sortowanie chronologiczne
    dup_count = int(df.duplicated(subset=["time_stamp"]).sum())
    if dup_count > 0:
        df = df.drop_duplicates(subset=["time_stamp"], keep="last")
        warnings.append(f"Usunięto {dup_count} zduplikowanych dat (zachowano ostatni wpis).")

    df = df.sort_values("time_stamp", ascending=True).reset_index(drop=True)
    df["volume"] = df["volume"].round().astype("int64")
    for col in price_cols:
        df[col] = df[col].astype("float64").round(4)

    if len(df) < 50:
        warnings.append(
            f"Szereg zawiera tylko {len(df)} świec – dla długich wskaźników (np. EMA 200) zalecane jest min. 250 świec."
        )

    stats = {
        "rows": len(df),
        "start_date": df["time_stamp"].iloc[0].strftime("%Y-%m-%d"),
        "end_date": df["time_stamp"].iloc[-1].strftime("%Y-%m-%d"),
        "min_close": round(float(df["close"].min()), 2),
        "max_close": round(float(df["close"].max()), 2),
    }
    return ValidationReport(is_valid=True, df_clean=df, errors=[], warnings=warnings, stats=stats)

def compare_with_existing_series(df_new: pd.DataFrame, df_existing: Optional[pd.DataFrame]) -> ComparisonReport:
    """
    Porównuje zwalidowany plik lokalny z obecnym szeregiem czasowym w bazie SQL.
    Zezwala na pełne nadpisanie wyłącznie wtedy, gdy nowy plik wnosi nowe świece
    oraz zachowuje pełną dotychczasową historię (nie ucina najstarszych dat).
    """
    new_dates = _normalize_dates_naive(pd.DatetimeIndex(df_new["time_stamp"]))
    file_count = len(new_dates)
    file_first_ts = new_dates.min()
    file_last_ts = new_dates.max()
    file_first = file_first_ts.strftime("%Y-%m-%d")
    file_last = file_last_ts.strftime("%Y-%m-%d")

    if df_existing is None or df_existing.empty:
        return ComparisonReport(
            status="NEW",
            can_overwrite=True,
            message="Instrument nie posiada jeszcze notowań w bazie. Gotowy do pierwszego zapisu.",
            db_count=0,
            file_count=file_count,
            new_candles_count=file_count,
            db_last_date=None,
            file_last_date=file_last,
        )

    existing_dates = _normalize_dates_naive(df_existing.index)
    db_count = len(existing_dates)
    db_first_ts = existing_dates.min()
    db_last_ts = existing_dates.max()
    db_first = db_first_ts.strftime("%Y-%m-%d")
    db_last = db_last_ts.strftime("%Y-%m-%d")

    unseen_dates = new_dates.difference(existing_dates)
    strictly_newer_dates = new_dates[new_dates > db_last_ts]
    lost_existing_dates = existing_dates.difference(new_dates)
    new_candles_count = len(unseen_dates)

    preserves_history = (file_first_ts <= db_first_ts) and (len(lost_existing_dates) == 0)

    if len(strictly_newer_dates) > 0 or (new_candles_count > 0 and preserves_history):
        if preserves_history and file_count >= db_count:
            return ComparisonReport(
                status="UPDATE_OVERWRITE",
                can_overwrite=True,
                message=(
                    f"Wykryto zaktualizowaną wersję serii czasowej (+{new_candles_count} nowych świec, "
                    f"zakres {file_first}..{file_last} pokrywa historię bazy {db_first}..{db_last}). "
                    f"Można bezpiecznie nadpisać stare dane."
                ),
                db_count=db_count,
                file_count=file_count,
                new_candles_count=new_candles_count,
                db_last_date=db_last,
                file_last_date=file_last,
            )
        else:
            return ComparisonReport(
                status="PARTIAL_NEWER",
                can_overwrite=False,
                message=(
                    f"Plik zawiera {len(strictly_newer_dates)} nowszych świec (do {file_last}), "
                    f"ale pomija {len(lost_existing_dates)} starszych dat z bazy (plik od {file_first}, "
                    f"baza od {db_first}). Pełne nadpisanie zostało zablokowane – zalecane dopisanie tylko nowych świec."
                ),
                db_count=db_count,
                file_count=file_count,
                new_candles_count=len(strictly_newer_dates),
                db_last_date=db_last,
                file_last_date=file_last,
            )

    return ComparisonReport(
        status="REJECT_OUTDATED",
        can_overwrite=False,
        message=(
            f"Seria w bazie jest już aktualna lub pełniejsza (baza: {db_count} świec do {db_last}; "
            f"plik: {file_count} świec do {file_last}). Nadpisanie zostało zablokowane."
        ),
        db_count=db_count,
        file_count=file_count,
        new_candles_count=0,
        db_last_date=db_last,
        file_last_date=file_last,
    )