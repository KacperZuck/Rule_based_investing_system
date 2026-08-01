
import pandas as pd
from Data.Database import *

class UserRepository():
    def __init__(self, db : Database):
        self.db = db

    def register_user(self, name: str, email: str, password: str, user_type=1, initial_wallet=1000.0000) -> bool:
        cont = self.db.connect()
        cursor = cont.cursor()

        # 1. Zapisujemy użytkownika (Używamy kolumny [name], a nie username! Nie ma tu też kolumny wallet!)
        query = """
                INSERT INTO [User] (id_usertype, [name], email, [password])
                VALUES (?, ?, ?, ?) \
                """
        try:
            cursor.execute(query, (user_type, name, email, password))

            # Pobieramy ID nowo utworzonego użytkownika
            user_id = cursor.execute("SELECT id_user FROM [User] WHERE email = ?", (email,)).fetchone()[0]

            # 2. Tworzymy dla niego portfel w OSOBNEJ tabeli (Wallet)
            walletq = "INSERT INTO Wallet (id_user, balance) VALUES (?, ?)"
            cursor.execute(walletq, (user_id, initial_wallet))

            cont.commit()
            return True
        except Exception as e:
            print(f"[ERROR] podczas rejestracji: {e}")
            cont.rollback()
            return False

    def login(self, email: str, password: str) -> dict | bool:
        cont = self.db.connect()

        query = "SELECT id_user FROM [User] WHERE email = ? AND [password] = ?"
        try:
            result = cont.cursor().execute(query, (email, password)).fetchone()
            return result[0] if result else None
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

    def update_wallet(self, id_user: int, val:float) -> bool:
        cont = self.db.connect()
        cursor = cont.cursor()

        query = """
        UPDATE [Wallet] SET balance = balance + ? WHERE id_user = ? """
        try:
            cursor.execute(query, (val, id_user))
            cont.commit()
            return True
        except Exception as e:
            print(f"{RED}[ERROR]{RESET} podczas aktualizowania wartosci portfela w bazie: {e}")
            cont.rollback()
        return False

    def authenticate_user(self, username, password):
        """Sprawdza loginy w bazie i zwraca id_user, jeśli są poprawne."""
        cont = self.db.connect()
        # W przyszłości pamiętaj, by hasła hashować (np. bcrypt), na razie sprawdzamy czysty tekst
        query = "SELECT id_user FROM [User] WHERE username = ? AND password = ?"
        try:
            result = cont.cursor().execute(query, (username, password)).fetchone()
            return result[0] if result else None
        except Exception as e:
            print(f"[ERROR] Autentykacja: {e}")
            return None

    def register_user(self, username, password, initial_wallet=1000.0):
        """Dodaje nowego użytkownika do bazy z początkowym saldem."""
        cont = self.db.connect()
        # Zakładamy, że tabela nazywa się [User] z polami username, password, wallet
        query = "INSERT INTO [User] (username, password, wallet) VALUES (?, ?, ?)"
        try:
            cont.cursor().execute(query, (username, password, initial_wallet))
            cont.commit()
            return True
        except Exception as e:
            print(f"[ERROR] Rejestracja: {e}")
            cont.rollback()
            return False