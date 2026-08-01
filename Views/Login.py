
import streamlit as st

def render_login():
    st.markdown("### 🔐 Zaloguj się do swojego konta")
    st.caption("Wprowadź swój adres e-mail i hasło, aby uzyskać dostęp do panelu inwestycyjnego RBIS.")

    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:  # Renderujemy formularz tylko w środkowej kolumnie!
        with st.form("login_form"):
            email = st.text_input("📧 Adres e-mail", placeholder="jan@kowalski.pl")
            password = st.text_input("🔑 Hasło", type="password", placeholder="••••••••")

            submit_button = st.form_submit_button("Zaloguj się", use_container_width=True)

            if submit_button:
                if not email or not password:
                    st.warning("⚠️ Proszę wypełnić wszystkie pola.")
                else:
                    user_id = st.session_state.user_repo.authenticate_user(email, password)
                    if user_id:
                        st.session_state.logged_user_id = user_id
                        st.success("✅ Zalogowano pomyślnie! Przekierowywanie...")
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error("❌ Błędny e-mail lub hasło.")