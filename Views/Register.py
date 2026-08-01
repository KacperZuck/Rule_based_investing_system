
import streamlit as st

def render_register():
    st.markdown("### 📝 Utwórz nowe konto")
    st.caption("Dołącz do nas i rozpocznij zautomatyzowane inwestowanie.")

    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:
        with st.form("register_form"):
            new_user = st.text_input("Nazwa użytkownika", placeholder="Wybierz unikalną nazwę")
            new_email = st.text_input("Adres e-mail", placeholder="Wprowadź swój adres e-mail")
            new_pass = st.text_input("🔑 Hasło", type="password", placeholder="Wprowadź silne hasło")
            new_pass_confirm = st.text_input("🔑 Potwierdź hasło", type="password", placeholder="Powtórz hasło")
            submit_button = st.form_submit_button("Zarejestruj konto", width='stretch')

        if submit_button:
            if not new_user or not new_email or not new_pass or not new_pass_confirm:
                st.warning("⚠️ Proszę wypełnić wszystkie pola.")
            elif new_pass != new_pass_confirm:
                st.error("❌ Hasła nie są identyczne!")
            else:
                # Zapisujemy do bazy razem z e-mailem
                success = st.session_state.user_repo.register_user(new_user, new_email, new_pass)
                if success:
                    st.success("Konto zostało pomyślnie utworzone! Możesz się teraz zalogować w zakładce obok.")
                    st.rerun()
                else:
                    st.error("❌ Błąd rejestracji. E-mail lub nazwa użytkownika mogą być już zajęte.")