import io
import pandas as pd
import pytest

from Logic.DataImporter import (
    load_dataframe_from_upload,
    validate_ohlcv_dataframe,
    compare_with_existing_series,
)


def _sample_valid_df(periods=60, start="2024-01-01"):
    dates = pd.bdate_range(start=start, periods=periods)
    return pd.DataFrame({
        "Date": dates,
        "Open": [100.0] * periods,
        "High": [105.0] * periods,
        "Low": [95.0] * periods,
        "Close": [102.0] * periods,
        "Volume": [10000] * periods,
    })


class TestDataImportValidation:

    def test_csv_semicolon_parsing_and_validation_success(self):
        csv_content = (
            "Data;Otwarcie;Najwyzszy;Najnizszy;Zamkniecie;Wolumen\n"
            "2024-01-02;100,5;105,0;99,0;104,0;15000\n"
            "2024-01-03;104,0;108,0;103,0;107,5;20000\n"
        )
        df_raw = load_dataframe_from_upload(io.BytesIO(csv_content.encode("utf-8")), "test.csv")
        report = validate_ohlcv_dataframe(df_raw)

        assert report.is_valid is True
        assert len(report.df_clean) == 2
        assert list(report.df_clean["close"]) == [104.0, 107.5]

    def test_rejects_missing_columns(self):
        df_bad = pd.DataFrame({"Date": ["2024-01-01"], "Close": [100.0]})
        report = validate_ohlcv_dataframe(df_bad)
        assert report.is_valid is False
        assert any("Brak wymaganych kolumn" in e for e in report.errors)

    def test_rejects_inverted_high_low_and_non_positive_prices(self):
        df_bad = pd.DataFrame({
            "Date": ["2024-01-01", "2024-01-02"],
            "Open": [100.0, -5.0],
            "High": [90.0, 105.0],   # High < Low w 1. wierszu
            "Low": [95.0, 95.0],
            "Close": [98.0, 100.0],
            "Volume": [1000, 1000],
        })
        report = validate_ohlcv_dataframe(df_bad)
        assert report.is_valid is False
        assert len(report.errors) >= 2

    def test_version_comparison_new_update_and_outdated(self):
        df_base_val = validate_ohlcv_dataframe(_sample_valid_df(periods=60, start="2024-01-01")).df_clean
        df_existing_db = df_base_val.set_index("time_stamp")

        # 1. Brak danych w bazie -> NEW
        c_new = compare_with_existing_series(df_base_val, pd.DataFrame())
        assert c_new.status == "NEW" and c_new.can_overwrite is True

        # 2. Zaktualizowany plik (70 świec, 10 nowszych) -> UPDATE_OVERWRITE
        df_updated = validate_ohlcv_dataframe(_sample_valid_df(periods=70, start="2024-01-01")).df_clean
        c_upd = compare_with_existing_series(df_updated, df_existing_db)
        assert c_upd.status == "UPDATE_OVERWRITE"
        assert c_upd.can_overwrite is True
        assert c_upd.new_candles_count == 10

        # 3. Taki sam lub starszy plik (50 świec) -> REJECT_OUTDATED
        df_older = validate_ohlcv_dataframe(_sample_valid_df(periods=50, start="2024-01-01")).df_clean
        c_old = compare_with_existing_series(df_older, df_existing_db)
        assert c_old.status == "REJECT_OUTDATED"
        assert c_old.can_overwrite is False

        # 4. Nowsze daty, ale ucięta stara historia -> PARTIAL_NEWER (ochrona historii)
        df_partial = validate_ohlcv_dataframe(_sample_valid_df(periods=30, start="2024-03-01")).df_clean
        c_part = compare_with_existing_series(df_partial, df_existing_db)
        assert c_part.status == "PARTIAL_NEWER"
        assert c_part.can_overwrite is False

    def test_same_length_shifted_window_blocks_overwrite_to_protect_history(self):
        """Plik o tej samej liczbie rekordów, ale z późniejszą datą początkową, nie może nadpisać historii."""
        df_db_clean = validate_ohlcv_dataframe(_sample_valid_df(periods=60, start="2024-01-01")).df_clean
        df_existing = df_db_clean.set_index("time_stamp")

        df_shifted = validate_ohlcv_dataframe(_sample_valid_df(periods=60, start="2024-01-22")).df_clean
        cmp_res = compare_with_existing_series(df_shifted, df_existing)

        assert cmp_res.status == "PARTIAL_NEWER"
        assert cmp_res.can_overwrite is False
        assert cmp_res.new_candles_count > 0