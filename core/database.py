import sqlite3
import os
import tempfile
from datetime import datetime
import calendar

def find_writable_db_path() -> str:
    """Détermine dynamiquement un emplacement d'écriture garanti pour SQLite (Android & Desktop)."""
    candidates = []
    
    # 1. Variable d'environnement Flet
    if os.getenv("FLET_APP_DATA"):
        candidates.append(os.getenv("FLET_APP_DATA"))
        
    # 2. Répertoire temporaire/cache de l'application (toujours autorisé sur Android)
    try:
        candidates.append(tempfile.gettempdir())
    except Exception:
        pass

    # 3. Répertoire utilisateur principal
    candidates.append(os.path.expanduser("~"))
    
    # 4. Dossier de travail courant
    candidates.append(os.getcwd())

    for folder in candidates:
        if not folder:
            continue
        try:
            os.makedirs(folder, exist_ok=True)
            db_file = os.path.join(folder, "budget.db")
            conn = sqlite3.connect(db_file)
            conn.close()
            return db_file
        except Exception:
            continue
            
    return "budget.db"

DB_PATH = find_writable_db_path()

def get_connection():
    return sqlite3.connect(DB_PATH)

def initialize_database():
    with get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                type TEXT NOT NULL,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                description TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recurring (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                type TEXT NOT NULL,
                category TEXT NOT NULL,
                day_of_month INTEGER NOT NULL,
                last_processed TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                target_amount REAL NOT NULL,
                current_amount REAL NOT NULL DEFAULT 0
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

def get_setting(key: str, default: str = "") -> str:
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row[0] if row else default
    except Exception as e:
        print(f"Erreur get_setting: {e}")
        return default

def set_setting(key: str, value: str):
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """, (key, value))
    except Exception as e:
        print(f"Erreur set_setting: {e}")

def check_recurring_transactions():
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            today = datetime.now()
            current_month_str = today.strftime("%Y-%m")
            
            # Nombre de jours dans le mois en cours
            _, max_days = calendar.monthrange(today.year, today.month)

            cursor.execute("SELECT id, title, amount, type, category, day_of_month, last_processed FROM recurring")
            recurring_list = cursor.fetchall()
            
            for item in recurring_list:
                rec_id, title, amount, trans_type, category, day_of_month, last_processed = item
                
                # Déjà exécuté ce mois-ci ?
                if last_processed and last_processed.startswith(current_month_str):
                    continue
                
                # Jour cible ajusté si le mois a moins de jours (ex: 31 février -> 28/29)
                target_day = min(day_of_month, max_days)
                
                if today.day >= target_day:
                    date_str = today.strftime("%Y-%m-%d")
                    cursor.execute("""
                        INSERT INTO transactions (date, type, category, amount, description)
                        VALUES (?, ?, ?, ?, ?)
                    """, (date_str, trans_type, category, amount, f"[Récurrent] {title}"))
                    
                    cursor.execute("""
                        UPDATE recurring SET last_processed = ? WHERE id = ?
                    """, (date_str, rec_id))
    except Exception as e:
        print(f"Erreur check_recurring_transactions: {e}")