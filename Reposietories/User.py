import base64
import hashlib
import hmac
import secrets
from Reposietories.Database import Database, RED, RESET

PBKDF2_ITERATIONS = 260_000


def hash_password(password: str) -> str:
    """Tworzy solony skrót hasła (PBKDF2-HMAC-SHA256) w formacie pbkdf2_sha256$<iter>$<salt>$<hash> (90 znaków)."""
    if not isinstance(password, str) or not password:
        raise ValueError("Hasło nie może być puste.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii")
    dk_b64 = base64.urlsafe_b64encode(dk).decode("ascii")
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt_b64}${dk_b64}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Weryfikuje hasło względem zapisanego solonego skrótu w czasie stałym (odrzuca tekst jawny)."""
    if not password or not stored_hash or not isinstance(stored_hash, str):
        return False
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = base64.urlsafe_b64decode(parts[2].encode("ascii"))
        expected_dk = base64.urlsafe_b64decode(parts[3].encode("ascii"))
    except Exception:
        return False
    computed_dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(computed_dk, expected_dk)


class UserRepository:
    def __init__(self, db: Database):
        self.db = db

    def register_user(self, name: str, email: str, password: str, user_type=1, initial_wallet=1000.0000) -> bool:
        cont = self.db.connect()
        cursor = cont.cursor()
        query = """
            INSERT INTO [User] (id_usertype, [name], email, [password])
            VALUES (?, ?, ?, ?)
        """
        try:
            password_hash = hash_password(password)
            cursor.execute(query, (user_type, name, email, password_hash))

            user_id = cursor.execute("SELECT id_user FROM [User] WHERE email = ?", (email,)).fetchone()[0]

            walletq = "INSERT INTO Wallet (id_user, balance) VALUES (?, ?)"
            cursor.execute(walletq, (user_id, initial_wallet))

            cont.commit()
            return True
        except Exception as e:
            print(f"{RED}[ERROR]{RESET} podczas rejestracji: {e}")
            cont.rollback()
            return False

    def login(self, email: str, password: str):
        cont = self.db.connect()
        query = "SELECT id_user, [password] FROM [User] WHERE email = ?"
        try:
            result = cont.cursor().execute(query, (email,)).fetchone()
            if result and verify_password(password, result[1]):
                return result[0]
            return None
        except Exception as e:
            print(f"{RED}[ERROR]{RESET} Autentykacja: {e}")
            return None

    def authenticate_user(self, email_or_name: str, password: str):
        """Sprawdza dane logowania (email lub nazwa użytkownika) i zwraca id_user po weryfikacji skrótu."""
        cont = self.db.connect()
        query = "SELECT id_user, [password] FROM [User] WHERE email = ? OR [name] = ?"
        try:
            rows = cont.cursor().execute(query, (email_or_name, email_or_name)).fetchall()
            for user_id, stored_hash in rows:
                if verify_password(password, stored_hash):
                    return user_id
            return None
        except Exception as e:
            print(f"{RED}[ERROR]{RESET} Autentykacja: {e}")
            return None

    def get_wallet(self, id_user: int) -> float:
        cont = self.db.connect()
        cursor = cont.cursor()
        try:
            cursor.execute("SELECT balance FROM [Wallet] WHERE id_user = ?", (id_user,))
            data = cursor.fetchone()
            return float(data[0]) if data else 0.0
        except Exception as e:
            print(f"{RED}[ERROR]{RESET} podczas sprawdzania portfela: {e}")
            cont.rollback()
        return 0.0

    def update_wallet(self, id_user: int, val: float) -> bool:
        cont = self.db.connect()
        cursor = cont.cursor()
        query = "UPDATE [Wallet] SET balance = balance + ? WHERE id_user = ?"
        try:
            cursor.execute(query, (val, id_user))
            cont.commit()
            return True
        except Exception as e:
            print(f"{RED}[ERROR]{RESET} podczas aktualizowania wartosci portfela w bazie: {e}")
            cont.rollback()
        return False