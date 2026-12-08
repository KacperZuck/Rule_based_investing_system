import streamlit as st
from Logic.DataImporter import (
    load_dataframe_from_upload,
    validate_ohlcv_dataframe,
    compare_with_existing_series,
)


def render_data_upload_panel():
    st.subheader("📥 Import i aktualizacja szeregów czasowych (CSV / Excel)")
    st.caption(
        "Plik jest weryfikowany lokalnie pod kątem poprawności OHLCV oraz porównywany "
        "z aktualnym stanem bazy SQL przed wysłaniem na serwer."
    )

    col1, col2 = st.columns(2)
    ticker = col1.text_input("Symbol giełdowy (Ticker)", placeholder="np. AAPL, MSFT, NDAQ").strip().upper()
    inst_name = col2.text_input("Pełna nazwa instrumentu", placeholder="np. Apple Inc.")

    uploaded_file = st.file_uploader(
        "Wybierz plik z danymi historycznymi (.csv, .xlsx, .xls)",
        type=["csv", "xlsx", "xls"],
        key="ohlcv_file_uploader",
    )

    if not uploaded_file:
        return

    if not ticker:
        st.warning("Podaj symbol giełdowy (Ticker), aby porównać plik z bazą danych.")
        return

    # 1. Wczytanie i lokalna walidacja pliku
    try:
        df_raw = load_dataframe_from_upload(uploaded_file, uploaded_file.name)
    except Exception as e:
        st.error(f"Nie udało się odczytać pliku: {e}")
        return

    val_report = validate_ohlcv_dataframe(df_raw)

    if not val_report.is_valid:
        st.error("❌ Plik nie przeszedł lokalnej walidacji – wysyłka do bazy zablokowana:")
        for err in val_report.errors:
            st.markdown(f"- {err}")
        return

    st.success(
        f"✅ Walidacja lokalna pozytywna: **{val_report.stats['rows']}** świec "
        f"({val_report.stats['start_date']} → {val_report.stats['end_date']})."
    )
    for warn in val_report.warnings:
        st.warning(warn)

    with st.expander("Podgląd zwalidowanych danych (pierwsze i ostatnie 5 świec)"):
        st.dataframe(val_report.df_clean.head(5), use_container_width=True, hide_index=True)
        st.dataframe(val_report.df_clean.tail(5), use_container_width=True, hide_index=True)

    # 2. Porównanie z istniejącymi danymi na serwerze SQL
    market_repo = st.session_state.market_repo
    try:
        df_existing = market_repo.get_existing_candle_dates(ticker=ticker)
    except Exception as e:
        st.error(f"❌ Błąd odczytu istniejących danych z bazy SQL dla '{ticker}': {e}")
        return
    comp = compare_with_existing_series(val_report.df_clean, df_existing)

    m1, m2, m3 = st.columns(3)
    m1.metric("Świece w bazie SQL", comp.db_count, help=f"Ostatnia data: {comp.db_last_date or 'brak'}")
    m2.metric("Świece w pliku", comp.file_count, help=f"Ostatnia data: {comp.file_last_date}")
    m3.metric("Nowe świece", f"+{comp.new_candles_count}")

    # 3. Decyzja o zapisie zależna od wyniku porównania
    if comp.status == "NEW":
        st.info(comp.message)
        if st.button("💾 Zarejestruj nowy instrument i wgraj dane", type="primary", use_container_width=True):
            ok, msg = market_repo.save_or_replace_candles(
                ticker=ticker,
                instrument_name=inst_name or ticker,
                df_candles=val_report.df_clean,
                mode="OVERWRITE",
            )
            if ok:
                st.success(msg)
                st.session_state.pop("df_ticker", None)
            else:
                st.error(msg)

    elif comp.status == "UPDATE_OVERWRITE":
        st.success(comp.message)
        if st.button("🔄 Nadpisz stary szereg zaktualizowaną wersją", type="primary", use_container_width=True):
            ok, msg = market_repo.save_or_replace_candles(
                ticker=ticker,
                instrument_name=inst_name or ticker,
                df_candles=val_report.df_clean,
                mode="OVERWRITE",
            )
            if ok:
                st.success(msg)
                st.session_state.pop("df_ticker", None)
            else:
                st.error(msg)

    elif comp.status == "PARTIAL_NEWER":
        st.warning(comp.message)
        if st.button("➕ Dopisz wyłącznie brakujące nowsze świece (bez utraty historii)", use_container_width=True):
            ok, msg = market_repo.save_or_replace_candles(
                ticker=ticker,
                instrument_name=inst_name or ticker,
                df_candles=val_report.df_clean,
                mode="APPEND_NEW",
            )
            if ok:
                st.success(msg)
                st.session_state.pop("df_ticker", None)
            else:
                st.error(msg)

    else:  # REJECT_OUTDATED
        st.error(f"⛔ {comp.message}")