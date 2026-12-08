import warnings

import pandas as pd
from streamlit import cursor
import warnings

from Reposietories.Database import *

class MarketRepository():
    def __init__(self, db : Database):
        self.db = db


    def get_candles(self, ticker: str) -> pd.DataFrame:

        cont = self.db.connect()

        query = """
                SELECT CAST(c.time_stamp AS VARCHAR(50)) AS time_stamp, c.[open], c.[high], c.[low], c.[close], c.volume
                FROM Candle c JOIN Instrument i ON c.id_instrument = i.id_instrument
                WHERE i.ticker = ? ORDER BY c.time_stamp ASC """

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                df = pd.read_sql(query, cont, params=[ticker])

            if not df.empty:
                df["time_stamp"] = pd.to_datetime(df["time_stamp"], utc=True, format="mixed")
                df = df.set_index("time_stamp").sort_index()
            else:
                print(f"{YELLOW}[INFO]{RESET} brak tickera {ticker} w bazie")
            return df
        except Exception as e:
            print(f"{RED}[ERROR]{RESET} pobierania świec z bazy: {e}")
            return pd.DataFrame()


    def get_all_instruments(self) -> pd.DataFrame:

        cont = self.db.connect()
        query = ("SELECT id_instrument, ticker, [name] FROM Instrument ORDER BY id_instrument ASC")

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                data = pd.read_sql(query, cont)

            if not data.empty:
                return data

        except Exception as e:
            print(f"{RED}[ERROR]{RESET} blad podczas odpytywania o instrumenty: {e}")
        return pd.DataFrame()

    def get_instrument(self, ticker: str) -> pd.DataFrame:

        cont = self.db.connect()
        cursor = cont.cursor()

        try:
            cursor.execute("SELECT id_instrument, ticker, name FROM Instrument WHERE ticker = ?", (ticker,))
            data = cursor.fetchone()

            if not data:
                print(f"{RED}[ERROR]{RESET}: Nie znaleziono instrumentu o tickerze '{ticker}' w słowniku Instrument.")
                return pd.DataFrame()

            return {"id_instrument": data[0], "ticker": data[1], "name": data[2]}
        except Exception as e:
            print(f"{RED}[ERROR]{RESET} podczas sprawdzania ID instrumentu: {e}")
            return pd.DataFrame()

    def get_instruments_main_page(self) -> pd.DataFrame:
        cont = self.db.connect()
        # OUTER APPLY pozwala na wyciągnięcie tylko 1 najświeższego rekordu (TOP 1) dla każdego instrumentu
        query = """
                SELECT i.id_instrument, \
                       i.ticker, \
                       i.[name], \
                       c.[high], \
                       c.[low], \
                       c.[close]
                FROM Instrument i
                    OUTER APPLY (
                    SELECT TOP 1 [high], [low], [close]
                    FROM Candle
                    WHERE id_instrument = i.id_instrument
                    ORDER BY time_stamp DESC
                    ) c
                ORDER BY i.id_instrument ASC \
                """
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                df = pd.read_sql(query, cont)
            return df
        except Exception as e:
            print(f"[ERROR] podczas zapytania o instrumenty dla main page: {e}")
            return pd.DataFrame()

    def get_instrument_id(self, ticker: str) -> int:
        """Pobiera ID instrumentu na podstawie jego tickera."""
        cont = self.db.connect()
        query = "SELECT id_instrument FROM Instrument WHERE ticker = ?"
        try:
            result = cont.cursor().execute(query, (ticker,)).fetchone()
            return result[0] if result else None
        except Exception as e:
            print(f"[ERROR] Pobieranie ID instrumentu: {e}")
            return None

    def get_indicators_bounds(self) -> dict:
        cont = self.db.connect()
        query = "SELECT code, has_fixed_bounds FROM Code"
        try:
            results = cont.cursor().execute(query).fetchall()
            return {row[0]: bool(row[1]) for row in results}
        except Exception as e:
            print(f"[ERROR] Pobieranie bounds: {e}")
            return {}

    def save_or_replace_candles(
            self,
            ticker: str,
            instrument_name: str,
            df_candles: pd.DataFrame,
            mode: str = "OVERWRITE",
    ) -> tuple[bool, str]:
        """
        Atomowo rejestruje nowy instrument lub aktualizuje świece istniejącego instrumentu.
        mode:
          - 'OVERWRITE': usuwa stare świece dla tickera i wstawia pełny zaktualizowany plik
          - 'APPEND_NEW': dopisuje wyłącznie świece z datą późniejszą niż ostatnia w bazie
        """
        ticker_clean = ticker.strip().upper()
        name_clean = instrument_name.strip() or ticker_clean

        conn = self.db.connect()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT id_instrument FROM Instrument WHERE ticker = ?", (ticker_clean,))
            row = cursor.fetchone()

            if row:
                id_instrument = int(row[0])
            else:
                cursor.execute(
                    "INSERT INTO Instrument (ticker, name) OUTPUT INSERTED.id_instrument VALUES (?, ?)",
                    (ticker_clean, name_clean),
                )
                id_instrument = int(cursor.fetchone()[0])

            df_to_insert = df_candles.copy()

            if mode == "OVERWRITE":
                cursor.execute("DELETE FROM Candle WHERE id_instrument = ?", (id_instrument,))
            elif mode == "APPEND_NEW":
                cursor.execute(
                    "SELECT CONVERT(VARCHAR(10), MAX(time_stamp), 23) FROM Candle WHERE id_instrument = ?",
                    (id_instrument,),
                )
                max_row = cursor.fetchone()
                if max_row and max_row[0] is not None:
                    df_to_insert = pd.to_datetime(df_to_insert["time_stamp"]).dt.normalize() > pd.to_datetime(max_row[0])

            if df_to_insert.empty:
                conn.rollback()
                return False, "Brak nowych świec do zapisania w bazie danych."

            records = [
                (
                    id_instrument,
                    ts.to_pydatetime(),
                    float(o),
                    float(h),
                    float(l),
                    float(c),
                    int(v),
                )
                for ts, o, h, l, c, v in zip(
                    df_to_insert["time_stamp"],
                    df_to_insert["open"],
                    df_to_insert["high"],
                    df_to_insert["low"],
                    df_to_insert["close"],
                    df_to_insert["volume"],
                )
            ]

            cursor.fast_executemany = True
            cursor.executemany(
                "INSERT INTO Candle (id_instrument, time_stamp, [open], [high], [low], [close], volume) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                records,
            )
            conn.commit()
            return True, f"Zapisano pomyślnie {len(records)} świec dla instrumentu {ticker_clean}."

        except Exception as e:
            conn.rollback()
            return False, f"Błąd transakcji SQL (zmiany wycofano): {e}"

    def get_existing_candle_dates(self, ticker: str) -> pd.DataFrame:
        """Pobiera wyłącznie daty kalendarzowe (YYYY-MM-DD) istniejących świec dla tickera."""
        ticker_clean = ticker.strip().upper()
        conn = self.db.connect()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT CONVERT(VARCHAR (10), c.time_stamp, 23)
            FROM Candle c
                     INNER JOIN Instrument i ON c.id_instrument = i.id_instrument
            WHERE UPPER(LTRIM(RTRIM(i.ticker))) = ?
            ORDER BY c.time_stamp ASC
            """,
            (ticker_clean,),
        )
        rows = cursor.fetchall()
        if not rows:
            return pd.DataFrame()

        raw_dates = [r[0] for r in rows]
        dt_index = pd.to_datetime(raw_dates, format="%Y-%m-%d", errors="coerce").dropna()
        return pd.DataFrame({"exists": 1}, index=dt_index)