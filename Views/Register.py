
import streamlit as st

def render_register():
    st.subheader("Rejestracja")
    new_user = st.text_input("Nowa nazwa użytkownika")
    new_pass = st.text_input("Nowe hasło", type="password")

    if st.button("Zarejestruj konto", use_container_width=True):
        if not new_user or not new_pass:
            st.error("Uzupełnij wszystkie pola.")
            return

        success = st.session_state.user_repo.register_user(new_user, new_pass)
        if success:
            st.success("Konto utworzone! Przejdź do zakładki Logowanie.")
        else:
            st.error("Błąd rejestracji (być może nazwa użytkownika jest już zajęta).")