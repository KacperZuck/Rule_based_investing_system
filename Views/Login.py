
import streamlit as st

def render_login():
    st.subheader("Logowanie")
    username = st.text_input("Nazwa użytkownika")
    password = st.text_input("Hasło", type="password")

    if st.button("Zaloguj się", use_container_width=True):
        user_id = st.session_state.user_repo.authenticate_user(username, password)
        if user_id:
            st.session_state.logged_user_id = user_id
            st.success("Zalogowano pomyślnie!")
            st.rerun()
        else:
            st.error("Błędny login lub hasło.")
