import os
import re
from pathlib import Path
import pandas as pd
import pyodbc
from dotenv import load_dotenv

load_dotenv()

GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
RESET = '\033[0m'

BASE_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = BASE_DIR / "sql"
DATA_DIR = BASE_DIR / "Data"

SEED_SQL_FILES = [
    "CreateTables.sql",
    "InsertStatic.sql",
    "User_Strategys.sql",
]

INITIAL_CSV_IMPORTS = [
    ("MSFT", "msft_us_d.csv"),
    ("NDAQ", "ndaq_us_d.csv"),
    ("NOV", "nov_us_d.csv"),
]


def _read_sql_file(file_path: Path) -> str:
    for enc in ("utf-8-sig", "utf-8", "utf-16", "cp1250"):
        try:
            return file_path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("unknown", b"", 0, 1, f"Nie udało się odkodować pliku: {file_path}")


def _load_ohlcv_csv(csv_path: Path) -> pd.DataFrame:
    """Wczytuje CSV z automatycznym wykrywaniem separatora i polskich/angielskich nagłówków."""
    df = pd.read_csv(csv_path, sep=None, engine="python")
    col_map = {}
    for c in df.columns:
        cl = str(c).strip().lower()
        if cl in ("data", "date", "datetime", "time_stamp", "timestamp", "reposietories"):
            col_map[c] = "time_stamp"
        elif cl in ("otwarcie", "open"):
            col_map[c] = "open"
        elif cl in ("najwyzszy", "najwyższy", "high"):
            col_map[c] = "high"
        elif cl in ("najnizszy", "najniższy", "low"):
            col_map[c] = "low"
        elif cl in ("zamkniecie", "zamknięcie", "close"):
            col_map[c] = "close"
        elif cl in ("wolumen", "volume"):
            col_map[c] = "volume"

    df = df.rename(columns=col_map)
    required = ["time_stamp", "open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Brak kolumn {missing} w pliku {csv_path.name}")

    df = df[required].copy()
    df["time_stamp"] = pd.to_datetime(df["time_stamp"], utc=True, format="mixed", errors="coerce")
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = (
            df[col].astype(str).str.strip().str.replace(" ", "", regex=False).str.replace(",", ".", regex=False)
        )
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=required).sort_values("time_stamp")
    return df


class Database:
    def __init__(self):
        self.driver = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
        self.server = os.getenv("DB_SERVER", r"localhost\SQLEXPRESS")
        self.database = os.getenv("DB_NAME", "Regulowy_System_Inwestycyjny")
        self.trusted = os.getenv("DB_TRUSTED_CONNECTION", "yes").lower() in ("yes", "true", "1")
        self.user = os.getenv("DB_USER", "")
        self.password = os.getenv("DB_PASSWORD", "")

        self.conection_str = self._build_connection_string(self.database)
        self.conection = None

    def _build_connection_string(self, database: str) -> str:
        base = (
            f"Driver={{{self.driver}}};"
            f"Server={self.server};"
            f"Database={database};"
            f"TrustServerCertificate=yes;"
        )
        if self.trusted:
            return base + "Trusted_Connection=yes;"
        return base + f"UID={self.user};PWD={self.password};"

    def connect(self):
        if not self.conection or self.conection.closed:
            try:
                self.conection = pyodbc.connect(self.conection_str)
            except Exception as e:
                print(f"{RED}[ERROR]{RESET} podczas łączenia z bazą SQL: {e}")
                raise
        return self.conection

    def close(self):
        """Zamyka bezpiecznie połączenie."""
        if self.conection and not self.conection.closed:
            self.conection.close()

    def _execute_sql_files(self, file_names: list[str], cursor) -> None:
        for name in file_names:
            file_path = SQL_DIR / name
            if not file_path.exists():
                print(f"{YELLOW}[WARN]{RESET} Pominięto brakujący plik SQL: {file_path}")
                continue

            sql = _read_sql_file(file_path)
            batches = [b.strip() for b in re.split(r"(?im)^\s*GO\s*$", sql) if b.strip()]
            for batch in batches:
                if re.match(r"(?i)^USE\s+\[?", batch):
                    continue
                try:
                    cursor.execute(batch)
                except Exception as batch_err:
                    print(
                        f"{RED}[ERROR]{RESET} błąd w pliku {file_path.name}:\n"
                        f"{batch[:120]}...\nTreść błędu: {batch_err}"
                    )
                    raise
            print(f"{GREEN}[SUCCESS]{RESET} Wykonano skrypt: {file_path.name}")

    def _seed_candles_from_csv(self, cursor) -> None:
        """Przenośny import świec OHLCV z folderu Data/ (zamiast BULK INSERT ze ścieżki lokalnej)."""
        insert_sql = (
            "INSERT INTO Candle (id_instrument, time_stamp, [open], [high], [low], [close], [volume]) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)"
        )
        for ticker, filename in INITIAL_CSV_IMPORTS:
            csv_path = DATA_DIR / filename
            if not csv_path.exists():
                print(f"{YELLOW}[WARN]{RESET} Brak pliku CSV do zasiewu: {csv_path}")
                continue

            cursor.execute("SELECT id_instrument FROM Instrument WHERE ticker = ?", (ticker,))
            row = cursor.fetchone()
            if row is None:
                print(f"{YELLOW}[WARN]{RESET} Nie znaleziono instrumentu '{ticker}' w tabeli Instrument.")
                continue
            instrument_id = int(row[0])

            # Nie dubluj danych, jeśli instrument ma już świece w bazie
            cursor.execute("SELECT TOP 1 1 FROM Candle WHERE id_instrument = ?", (instrument_id,))
            if cursor.fetchone() is not None:
                continue

            df = _load_ohlcv_csv(csv_path)
            rows = [
                (
                    instrument_id,
                    ts.strftime("%Y-%m-%d %H:%M:%S+00:00"),
                    round(float(o), 4),
                    round(float(h), 4),
                    round(float(l), 4),
                    round(float(c), 4),
                    int(round(float(v))),
                )
                for ts, o, h, l, c, v in df.itertuples(index=False, name=None)
            ]

            cursor.fast_executemany = True
            cursor.executemany(insert_sql, rows)
            cursor.fast_executemany = False
            print(f"{GREEN}[SUCCESS]{RESET} Zaimportowano {len(rows)} świec dla {ticker} ({filename})")

    def ensure_database_initialized(self) -> None:
        """
        Bezpieczna inicjalizacja przy starcie aplikacji:
        1. Tworzy bazę danych, jeśli jeszcze nie istnieje.
        2. Jeśli brakuje tabel schematu, uruchamia skrypty SQL oraz importuje dane z Data/.
        """
        master_str = self._build_connection_string("master")
        with pyodbc.connect(master_str, autocommit=True) as master_conn:
            cur = master_conn.cursor()
            cur.execute("SELECT 1 FROM sys.databases WHERE name = ?", (self.database,))
            if cur.fetchone() is None:
                cur.execute(f"CREATE DATABASE [{self.database}]")
                print(f"{GREEN}[SUCCESS]{RESET} Utworzono nową bazę danych: {self.database}")

        with pyodbc.connect(self.conection_str) as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'Instrument'")
            if cur.fetchone() is not None:
                return  # Baza i schemat już istnieją — nic nie nadpisujemy

            print(f"{YELLOW}[INFO]{RESET} Inicjalizacja schematu i danych bazowych...")
            self._execute_sql_files(SEED_SQL_FILES, cur)
            self._seed_candles_from_csv(cur)
            conn.commit()
            print(f"{GREEN}[SUCCESS]{RESET} Zakończono automatyczną inicjalizację bazy.")

    def init_data(self):
        """Ręczny pełny reset bazy (kasuje wszystkie tabele i wgrywa od nowa)."""
        files = ["DropAllTables.sql"] + SEED_SQL_FILES
        cont = self.connect()
        cursor = cont.cursor()
        try:
            self._execute_sql_files(files, cursor)
            self._seed_candles_from_csv(cursor)
            cont.commit()
            print(f"{GREEN}[SUCCESS]{RESET} Pomyślnie zresetowano i zainicjowano wszystkie dane.")
        except Exception as e:
            cont.rollback()
            print(f"{RED}[ERROR]{RESET} Błąd ładowania danych: {e}")
            raise
        finally:
            cursor.close()
            self.close()