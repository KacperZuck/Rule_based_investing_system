import streamlit as st

from Reposietories.Database import Database
from Reposietories.Market import MarketRepository
from Reposietories.User import UserRepository
from Reposietories.Assets import AssetsRepository
from Reposietories.Strategies import StrategiesRepository

from Views.UserView.MainPage import render_dashboard
from Views.Dashboard.Dashbord import render_dashbord

st.set_page_config(page_title="RBIS", layout="wide")


@st.cache_resource
def init_app_database():
    """Uruchamiane raz na start serwera. Tworzy bazę i tabele tylko jeśli jeszcze nie istnieją."""
    Database().ensure_database_initialized()


def init_session_state():
    if 'current_page' not in st.session_state:
        st.session_state.current_page = "MainPage"
        st.session_state.selected_ticker = None
        st.session_state.selected_strategy = None

    if 'user_repo' not in st.session_state:
        st.session_state.db = Database()
        st.session_state.market_repo = MarketRepository(st.session_state.db)
        st.session_state.user_repo = UserRepository(st.session_state.db)
        st.session_state.asset_repo = AssetsRepository(st.session_state.db)
        st.session_state.strategy_repo = StrategiesRepository(st.session_state.db)

    if 'logged_user_id' not in st.session_state:
        st.session_state.logged_user_id = 1


def main():
    try:
        init_app_database()
    except Exception as exc:
        st.error(f"Błąd połączenia lub inicjalizacji bazy danych SQL Server: {exc}")
        st.stop()

    init_session_state()

    # if 'logged_user_id' not in st.session_state or st.session_state.logged_user_id is None:
    #     st.title("Witaj w RBIS System")
    #     tab_login, tab_register = st.tabs(["Logowanie", "Rejestracja"])
    #     with tab_login:
    #         render_login()
    #     with tab_register:
    #         render_register()
    #     st.stop()

    if st.session_state.current_page == "MainPage":
        render_dashboard()
    elif st.session_state.current_page == "Dashbord":
        render_dashbord()


if __name__ == "__main__":
    main()