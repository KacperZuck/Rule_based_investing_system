# Regułowy system inwestycyjny do inwestowania na giełdzie papierów wartościowych

Projekt dyplomowy inżynierski zrealizowany na Wydziale Elektroniki, Telekomunikacji i Informatyki Politechniki Gdańskiej.

Aplikacja webowa w architekturze trójwarstwowej służąca do definiowania wielowskaźnikowych strategii inwestycyjnych, przeprowadzania symulacji historycznych (*backtesting* i *paper trading* w trybie krokowym oraz przyspieszonym wektorowym), analizy portfelowej względem benchmarku *Buy and Hold* oraz importu i lokalnej walidacji danych OHLCV (CSV/Excel).

## Zakres funkcjonalny

- **Wskaźniki techniczne (`Logic/Indicators/`):** `SMA`, `EMA`, `RSI`, `MACD`, `ADX`, `MFI`, `Bollinger Bands (BB)` zaimplementowane polimorficznie na bazie klasy abstrakcyjnej `Indicator` (obliczenia wektorowe w `NumPy`/`Pandas` oraz spójna ścieżka aktualizacji krokowej `update()`).
- **Konfluencja sygnałów i maszyna stanów (`Logic/Managers/Strategy.py`):** głosowanie większościowe z progami `thresholdBuy` / `thresholdSell`, propagacja stanu (`ffill`), blokowanie remisów oraz detekcja zbocza zmiany decyzji (`shift(1)`).
- **Silnik symulacji i sprawozdawczość (`Logic/Managers/Manager.py`, `PortfolioManager.py`, `Views/Dashboard/PortfolioView.py`):** jednorazowa wektorowa pre-kalkulacja z wycinkami pamięci ($O(1)$ w animacji krokowej), tryb przyspieszony *Pomiń do końca* (`fast_forward_vectorized`) oraz panel zbiorczych metryk okresu (ROI, MDD całego okresu, ekspozycja rynkowa / udział gotówki, wartość końcowa vs *Buy and Hold*).
- **Kreator strategii w pamięci RAM (`Views/Dashboard/SideBar.py`):** dynamiczne formularze sterowane metadanymi z bazy SQL, podgląd i symulacja strategii roboczych bez zapisu do bazy oraz przełączanie aktywności pojedynczych wskaźników.
- **Import i walidacja danych (`Logic/DataImporter.py`, `Views/DataUploadView.py`):** obsługa plików `.csv`, `.xlsx`, `.xls`, weryfikacja niezmienników OHLCV, czterostanowe porównanie wersji względem bazy SQL oraz atomowy zapis wsadowy (`fast_executemany`).
- **Uwierzytelnianie i trwała warstwa danych (`Reposietories/`):** rejestracja i logowanie użytkowników oraz znormalizowana (3NF) relacyjna baza Microsoft SQL Server (13 tabel, typy stałoprzecinkowe `numeric(14,4)` / `numeric(18,4)`, klucze obce z `ON DELETE CASCADE`) z bezpieczną auto-inicjalizacją przy pierwszym uruchomieniu.

## Struktura repozytorium

```text
.
├── App.py                            # Punkt wejścia aplikacji Streamlit (uwierzytelnianie + auto-inicjalizacja DB)
├── pytest.ini                        # Konfiguracja środowiska testowego pytest
├── requirements.txt                  # Zależności Python
├── .env.example                      # Szablon konfiguracji połączenia z MS SQL Server
├── sql/
│   ├── CreateTables.sql              # Skrypt DDL tworzący schemat 13 tabel i ograniczenia integralności
│   ├── InsertStatic.sql              # Dane słownikowe (Code, Source, Logic, UserType, Instrument)
│   ├── User_Strategys.sql            # Konto testowe oraz 3 predefiniowane strategie z rozdziału 5
│   └── DropAllTables.sql             # Skrypt pomocniczy do ręcznego resetu schematu (init_data)
├── Data/                             # Historyczne pliki CSV (OHLCV) ładowane automatycznie przy inicjalizacji bazy
├── Logic/
│   ├── Indicators/                   # Klasa bazowa Indicator oraz SMA, EMA, RSI, MACD, ADX, MFI, BB
│   ├── Managers/                     # Manager, UserManager, Strategy, PortfolioManager
│   ├── Static/                       # Mapy kolumn, wskaźników i logik sygnałowych
│   └── DataImporter.py               # Lokalna walidacja OHLCV i porównywanie wersji
├── Reposietories/                    # Database, Market, Strategies, Assets, User
├── Views/                            # UserView (Login, Register, MainPage), DataUploadView, Dashboard/
└── Tests/
    ├── test_system.py                # Testy jednostkowe wskaźników (w tym przypadki brzegowe ADX/RSI), FSM i portfela
    ├── test_data_import.py           # Testy walidacji CSV/Excel oraz wersjonowania
    ├── test_database_integration.py  # Testy integracyjne repozytoriów z MS SQL Server
    └── benchmark_vectorization.py    # Benchmark wydajności (iteracyjny vs wektorowy, profil etapów, RAM)
```

## Wymagania i instalacja

Wymagany jest interpreter **Python 3.11+** (środowisko testowe: Python 3.14.3, Windows 11). Do uruchomienia aplikacji webowej oraz testów integracyjnych SQL wymagany jest **Microsoft SQL Server** wraz ze sterownikiem *ODBC Driver 17/18 for SQL Server*.

```bash
git clone [https://github.com/KacperZuck/Rule_based_investing_system.git](https://github.com/KacperZuck/Rule_based_investing_system.git)
cd Rule_based_investing_system

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Konfiguracja połączenia z bazą danych (automatyczna inicjalizacja)

1. Skopiuj plik `.env.example` do `.env` i dostosuj parametry serwera (domyślnie `localhost\SQLEXPRESS`, baza `Regulowy_System_Inwestycyjny`, Windows Authentication).
2. Nie ma potrzeby ręcznego tworzenia bazy ani uruchamiania skryptów w SSMS. Przy pierwszym uruchomieniu aplikacji metoda `Database.ensure_database_initialized()`:
   - tworzy bazę danych (jeśli jeszcze nie istnieje),
   - sprawdza obecność schematu (jeśli tabela `Instrument` już istnieje, istniejące dane nie są nadpisywane),
   - dla świeżej bazy automatycznie wykonuje skrypty z `sql/` oraz importuje historyczne notowania OHLCV z folderu `Data/` za pomocą wsadowego zapisu `pyodbc` (`fast_executemany`).

## Uruchamianie testów i benchmarku

Testy jednostkowe i walidacji danych (18 testów, w tym przypadki brzegowe `ADX` i `RSI` – nie wymagają połączenia z MS SQL Server):

```bash
pytest Tests/test_system.py Tests/test_data_import.py -v
```

Pełny zestaw 21 testów wraz z integracją MS SQL Server (wymaga zainicjalizowanej bazy; dane testowe są automatycznie czyszczone po zakończeniu):

```bash
pytest -v
```

Benchmark wydajności oraz profilowanie etapów i zużycia pamięci RAM (deterministyczne dane syntetyczne `seed=42`, bez wymaganej bazy SQL):

```bash
python -m Tests.benchmark_vectorization
```

## Uruchamianie aplikacji webowej i logowanie

```bash
streamlit run App.py
```

W celu uruchomienia w poprzedniej zakładce przeglądarki należy użyć polecenia:

```bash
streamlit run App.py --server.headless true
```

Aplikacja uruchamia się domyślnie pod adresem `http://localhost:8501` i wyświetla ekran **Logowanie / Rejestracja**. Można utworzyć własne konto w zakładce *Rejestracja* albo zalogować się na predefiniowane konto testowe z wgranymi strategiami z rozdziału 5 (zdefiniowane w `sql/User_Strategys.sql`):

- **Login / e-mail:** `[wpisz login/email z User_Strategys.sql]`
- **Hasło:** `[wpisz hasło z User_Strategys.sql]`

## Konfiguracje strategii badanych w rozdziale 5

Wszystkie symulacje przeprowadzono przy kapitale początkowym `100.00 USD`, pełnej alokacji w pozycję długą (bez dźwigni i kosztów transakcyjnych), oknie rozgrzewki `200` obserwacji oraz realizacji transakcji po cenie zamknięcia świecy `t` (uproszczenie *Market-on-Close*):

- **Strategia I (MACD):** `MACD(12, 26, 9)` – logika `THRESHOLD (0.0, 0.0)`, progi głosowania `0.80 / 0.80`.
- **Strategia II (Trend and Momentum Confluence):** `EMA(50)` vs `EMA(200)` (`CROSSOVER`) + `MACD(12, 26, 9)` (`THRESHOLD 0.0, 0.0`), progi głosowania `1.00 / 1.00`.
- **Strategia III (Bollinger Breakout – kontrariański *mean reversion*):** `BB(20, 2)` (`CROSSOVER`) + `ADX(14)` (`THRESHOLD 20, 30`) + `RSI(14)` (`THRESHOLD 30, 60`), progi głosowania `1.00 / 1.00`.