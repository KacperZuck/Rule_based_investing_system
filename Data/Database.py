import os
from idlelib import query
import re
import pyodbc
import pandas as pd
from datetime import datetime

from numpy.f2py.auxfuncs import throw_error

# KOLORY dla info
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
RESET = '\033[0m'


class Database:
    def __init__(self):
        # Parametry połączenia - dostosuj do swojego serwera
        self.server = 'localhost\\SQLEXPRESS'  # Twoja nazwa serwera MS SQL
        self.database = 'Regulowy_System_Inwestycyjny'

        # Connection String dla Windows Authentication (zaufane połączenie)
        self.conection_str = (
            f"Driver={{ODBC Driver 17 for SQL Server}};"
            f"Server={self.server};"
            f"Database={self.database};"
            f"Trusted_Connection=yes;"
        )
        self.conection = None

    def connect(self):
        if not self.conection or self.conection.closed:
            try:
                self.conection = pyodbc.connect(self.conection_str)
            except Exception as e:
                print(f"{RED}[ERROR]{RESET} podczas łączenia z bazą SQL: {e}")
                raise e
        return self.conection

    def close(self):
        """Zamyka bezpiecznie połączenie."""
        if self.conection and not self.conection.closed:
            self.conection.close()

    def init_data(self):

        files = [
            r"C:\Users\zucek\Documents\SQL Server Management Studio 22\Regułowy_System_Inwestycyjny\DropAllTables.sql",
            r"C:\Users\zucek\Documents\SQL Server Management Studio 22\Regułowy_System_Inwestycyjny\CreateTables.sql",
            r"C:\Users\zucek\Documents\SQL Server Management Studio 22\Regułowy_System_Inwestycyjny\InsertStatic.sql",
            r"C:\Users\zucek\Documents\SQL Server Management Studio 22\Regułowy_System_Inwestycyjny\User_Strategys.sql",
            r"C:\Users\zucek\Documents\SQL Server Management Studio 22\Regułowy_System_Inwestycyjny\ImportNDAQ.sql",
            r"C:\Users\zucek\Documents\SQL Server Management Studio 22\Regułowy_System_Inwestycyjny\ImportNVDA.sql",
            r"C:\Users\zucek\Documents\SQL Server Management Studio 22\Regułowy_System_Inwestycyjny\ImportMSFT.sql"
        ]

        cont = self.connect()
        cursor = cont.cursor()

        try:

            for file_path in files:
                if not os.path.exists(file_path):
                    print(f"{RED}[ERROR]{RESET} błąd przy ładowaniu pliku: {file_path}")
                    continue

                try:
                    for enc in ['cp1250']:
                        try:
                            with open(file_path, 'r', encoding=enc) as file:
                                sql = file.read()
                                print(enc)
                            break  # Jeśli się udało, przerywamy pętlę!
                        except UnicodeDecodeError:
                            continue

                    if sql is None:
                        print(f"{RED}[ERROR]{RESET} Nie udało się odkodować pliku: {file_path}")
                        continue
                    batches = [b.strip() for b in re.split(r'(?i)^\s*GO\s*$', sql, flags=re.MULTILINE) if b.strip()]

                    # Wykonanie każdego wsadu (batch)
                    for batch in batches:
                        try:
                            cursor.execute(batch)
                        except Exception as batch_err:
                            print(f"{RED}[ERROR]{RESET} błąd w pliku {file_path}:\n{batch[:100]}...\nTreść błędu: {batch_err}")

                    print(f"{GREEN}[SUCCES]{RESET} Zakończono wstrzykiwanie: {file_path}")

                except Exception as file_err:
                    print(f"{RED}[ERROR]{RESET} błąd odczytu pliku {file_path}: {file_err}")

            cursor.close()
            cont.close()
            print(f"{GREEN}[SUCCES]{RESET} pomyślnie zainicjowano wszystkie dane")

        except Exception as e:
            print(f"{RED}[ERROR]{RESET} błąd ładowania danych {e}")

