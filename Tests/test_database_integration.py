import pandas as pd
import pytest

from Reposietories.Database import Database
from Reposietories.Market import MarketRepository
from Reposietories.User import UserRepository
from Reposietories.Strategies import StrategiesRepository
from Reposietories.Assets import AssetsRepository
from Logic.Static.maps import CANDLESTICK

TEST_EMAIL = "pytest_integration@test.pl"
TEST_NAME = "pytest_tester"
TEST_PASS = "test_pass_123"
TEST_STRATEGY = "pytest_testowa_strategia"


def cleanup_test_data(db: Database, email: str, strategy_name: str):
    """Bezpiecznie usuwa wszystkie dane testowe (odporne na brak danych lub tabel opcjonalnych)."""
    conn = db.connect()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM [Transaction] WHERE id_assets IN "
            "(SELECT id_assets FROM Assets WHERE id_user IN "
            "(SELECT id_user FROM [User] WHERE email = ?))",
            (email,),
        )
        cursor.execute(
            "DELETE FROM Assets WHERE id_user IN (SELECT id_user FROM [User] WHERE email = ?)",
            (email,),
        )
        cursor.execute(
            "DELETE FROM Wallet WHERE id_user IN (SELECT id_user FROM [User] WHERE email = ?)",
            (email,),
        )
        cursor.execute("DELETE FROM [User] WHERE email = ?", (email,))

        cursor.execute(
            "DELETE FROM SignalConfig WHERE id_strategy IN "
            "(SELECT id_strategy FROM Strategy WHERE name = ?)",
            (strategy_name,),
        )
        # Bezpieczne czyszczenie tabeli StrategySignal, jeśli istnieje w schemacie
        cursor.execute(
            "IF OBJECT_ID('StrategySignal', 'U') IS NOT NULL "
            "DELETE FROM StrategySignal WHERE id_strategy IN "
            "(SELECT id_strategy FROM Strategy WHERE name = ?)",
            (strategy_name,),
        )
        cursor.execute("DELETE FROM Strategy WHERE name = ?", (strategy_name,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise


@pytest.fixture(scope="module")
def db_connection():
    """Inicjuje połączenie z SQL Server i gwarantuje czystą bazę przed i po testach."""
    db = Database()
    conn = db.connect()
    assert conn is not None, "Nie udało się nawiązać połączenia z SQL Server."
    db.init_data()

    # Czyszczenie wstępne (gdyby poprzednie uruchomienie zostało przerwane)
    cleanup_test_data(db, TEST_EMAIL, TEST_STRATEGY)
    yield db
    # Gwarantowane czyszczenie końcowe (wykona się nawet przy błędzie testu)
    cleanup_test_data(db, TEST_EMAIL, TEST_STRATEGY)


@pytest.fixture(scope="module")
def repos(db_connection):
    return {
        "market": MarketRepository(db_connection),
        "user": UserRepository(db_connection),
        "strategies": StrategiesRepository(db_connection),
        "assets": AssetsRepository(db_connection),
    }


@pytest.mark.integration
class TestDatabaseIntegration:

    def test_market_repository_candles_and_types(self, repos):
        """Weryfikacja pobierania świec, rzutowania typów (Algorytm 4.1) i monotoniczności czasu."""
        market_repo = repos["market"]

        all_inst = market_repo.get_all_instruments()
        assert not all_inst.empty, "Brak instrumentów w bazie danych."

        ticker = "NDAQ" if "NDAQ" in all_inst.values else str(all_inst.iloc[0]["ticker"])
        instrument = market_repo.get_instrument(ticker=ticker)
        assert instrument is not None, f"Nie znaleziono metadanych instrumentu {ticker}."

        df = market_repo.get_candles(ticker=ticker)
        assert not df.empty, f"Zwrócono pusty DataFrame dla {ticker}."
        assert isinstance(df.index, pd.DatetimeIndex), "Indeks świec musi być typu DatetimeIndex."
        assert df.index.is_monotonic_increasing, "Szereg czasowy nie jest posortowany rosnąco."

        for col_key in ("OPEN", "HIGH", "LOW", "CLOSE"):
            col = CANDLESTICK[col_key]
            if col in df.columns:
                assert pd.api.types.is_float_dtype(df[col]), f"Kolumna {col} nie została rzutowana na float64."

        df_main = market_repo.get_instruments_main_page()
        assert not df_main.empty

    def test_user_registration_login_and_wallet_operations(self, repos):
        """Weryfikacja rejestracji, logowania oraz transakcyjnych operacji na saldzie portfela."""
        user_repo = repos["user"]

        reg_success = user_repo.register_user(
            user_type=1, name=TEST_NAME, email=TEST_EMAIL, password=TEST_PASS
        )
        assert reg_success is True

        id_user = user_repo.login(email=TEST_EMAIL, password=TEST_PASS)
        assert id_user is not None and int(id_user) > 0
        id_user = int(id_user)

        # Rzutowanie na float chroni przed błędem arytmetyki Decimal + float
        balance = float(user_repo.get_wallet(id_user))
        assert user_repo.update_wallet(id_user, 500.0) != 0.0
        new_balance = float(user_repo.get_wallet(id_user))
        assert new_balance == pytest.approx(balance + 500.0)

        assert user_repo.update_wallet(id_user, -200.0)
        final_balance = float(user_repo.get_wallet(id_user))
        assert final_balance == pytest.approx(new_balance - 200.0)

    def test_strategy_creation_signal_config_and_assets_flow(self, repos):
        """Weryfikacja pełnego przepływu: strategia -> konfiguracja sygnałów -> alokacja -> transakcja."""
        user_repo = repos["user"]
        strat_repo = repos["strategies"]
        asset_repo = repos["assets"]
        market_repo = repos["market"]

        id_user = user_repo.login(email=TEST_EMAIL, password=TEST_PASS)
        assert id_user is not None and int(id_user) > 0
        id_user = int(id_user)

        all_inst = market_repo.get_all_instruments()
        id_instrument = int(all_inst.iloc[0]["id_instrument"]) if "id_instrument" in all_inst.columns else 1

        # 1. Zapis strategii i reguł sygnałowych
        id_strategy = strat_repo.add_strategy(
            name=TEST_STRATEGY, public=False, thresholdBuy=0.7, thresholdSell=0.3
        )
        assert id_strategy is not None and id_strategy > 0

        assert not strat_repo.get_all_strategy().empty
        assert strat_repo.save_signal_config(
            id_strategy=id_strategy,
            id_indicator=3,
            id_logic=1,
            threshold_low=30.0,
            threshold_high=70.0,
        )
        assert not strat_repo.get_signals_config(id_strategy).empty
        assert strat_repo.get_indicator_parameters(id_indicator=3)
        assert strat_repo.save_strategy_signal(id_strategy, id_instrument, val=1)
        assert not strat_repo.get_all_indicators().empty
        assert not strat_repo.get_indicators_main_page().empty

        # 2. Alokacja środków i rejestracja transakcji
        user_repo.update_wallet(id_user, 1000.0)
        assert asset_repo.allocate_funds_to_Asset(
            id_user=id_user,
            id_instrument=id_instrument,
            id_strategy=id_strategy,
            amount=500.0,
            quantity=2.5,
            avaragePrice=200.0,
        )
        assert asset_repo.register_transaction(
            id_user, id_instrument, id_strategy, trade_type="BUY", quantity=5.0, price=100.0
        )

        pos = asset_repo.get_user_position(id_user, id_instrument, id_strategy)
        assert pos is not None
        assert float(pos["quantity"]) > 0
        assert not asset_repo.get_portfolio_dashboard(id_user).empty