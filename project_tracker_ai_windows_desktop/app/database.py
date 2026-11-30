import sqlite3
from datetime import datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.runtime_paths import ensure_database

DB_PATH = ensure_database()

DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 5}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ---------------------------------------------------------
# DATABASE INITIALIZATION & MIGRATION
# ---------------------------------------------------------
def init_db():
    """Ensures tables exist and migrates missing columns automatically."""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout = 5000;")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_name TEXT,
            status TEXT,
            progress INTEGER DEFAULT 0,
            sender_name TEXT,
            chat_name TEXT,
            raw_text TEXT,
            raw_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER,
            telegram_message_id TEXT,
            sender TEXT,
            chat TEXT,
            message TEXT,
            sender_name TEXT,
            chat_name TEXT,
            raw_text TEXT,
            raw_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_updates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_name TEXT NOT NULL,
            update_date TEXT NOT NULL,
            raw_text TEXT,
            file_paths TEXT,
            status TEXT,
            ai_summary TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS task_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_name TEXT,
            status TEXT,
            progress INTEGER,
            sender_name TEXT,
            raw_text TEXT,
            raw_message TEXT,
            snapshot_date TEXT
        );
    """)

    # Schema migration checks for tasks table
    cursor.execute("PRAGMA table_info(tasks);")
    columns = [col[1] for col in cursor.fetchall()]

    if "task_name" not in columns:
        if "task" in columns:
            cursor.execute("ALTER TABLE tasks RENAME COLUMN task TO task_name;")
        elif "task_description" in columns:
            cursor.execute("ALTER TABLE tasks RENAME COLUMN task_description TO task_name;")
        else:
            cursor.execute("ALTER TABLE tasks ADD COLUMN task_name TEXT;")

    if "sender_name" not in columns:
        if "sender" in columns:
            cursor.execute("ALTER TABLE tasks RENAME COLUMN sender TO sender_name;")
        else:
            cursor.execute("ALTER TABLE tasks ADD COLUMN sender_name TEXT;")

    if "chat_name" not in columns:
        if "chat" in columns:
            cursor.execute("ALTER TABLE tasks RENAME COLUMN chat TO chat_name;")
        else:
            cursor.execute("ALTER TABLE tasks ADD COLUMN chat_name TEXT;")

    if "status" not in columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN status TEXT;")

    # THIS WAS THE MISSING CHECK CAUSING THE CRASH:
    if "progress" not in columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN progress INTEGER DEFAULT 0;")

    if "raw_text" not in columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN raw_text TEXT;")

    if "raw_message" not in columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN raw_message TEXT;")

    if "created_at" not in columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;")

    if "updated_at" not in columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;")

    cursor.execute("PRAGMA table_info(task_history);")
    history_columns = [col[1] for col in cursor.fetchall()]
    if "raw_text" not in history_columns:
        cursor.execute("ALTER TABLE task_history ADD COLUMN raw_text TEXT;")

    if history_columns and "raw_message" not in history_columns:
        cursor.execute("ALTER TABLE task_history ADD COLUMN raw_message TEXT;")

    conn.commit()
    conn.close()


# ---------------------------------------------------------
# QUERY SERVICE FOR 24H DAILY PDF REPORT
# ---------------------------------------------------------
def fetch_all_user_activity_24h():
    """Fetches all tasks logged/updated within the last 24 hours or today."""
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COALESCE(sender_name, 'Unknown Sender') as sender_name,
            COALESCE(chat_name, 'General') as chat_name,
            COALESCE(task_name, 'Task update') as task_name,
            COALESCE(status, 'In Progress') as status,
            COALESCE(updated_at, created_at) as updated_at
        FROM tasks
        WHERE
            DATE(created_at, 'localtime') = DATE('now', 'localtime')
            OR created_at >= datetime('now', '-1 day')
            OR DATE(updated_at, 'localtime') = DATE('now', 'localtime')
        ORDER BY sender_name ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows


# ---------------------------------------------------------
# DAILY UPDATES HELPERS (For report_service.py)
# ---------------------------------------------------------
def save_update(user_name, update_date, raw_text, file_paths, status, ai_summary):
    """Saves evaluated daily update metrics into the daily_updates table."""
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()
    file_str = ",".join(file_paths) if isinstance(file_paths, list) else str(file_paths)
    cursor.execute("""
        INSERT INTO daily_updates (user_name, update_date, raw_text, file_paths, status, ai_summary)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_name, update_date, raw_text, file_str, status, ai_summary))
    conn.commit()
    conn.close()


def get_last_update(user_name, current_date):
    """Retrieves the previous recorded text and summary for a given user prior to current_date."""
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT raw_text, ai_summary FROM daily_updates
        WHERE user_name = ? AND update_date < ?
        ORDER BY update_date DESC LIMIT 1
    """, (user_name, current_date))
    row = cursor.fetchone()
    conn.close()
    return row


# ---------------------------------------------------------
# RESET DAILY CHATS
# ---------------------------------------------------------
def reset_daily_chats():
    """Wipes old records after the daily report is dispatched."""
    init_db()
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM messages;")
    cursor.execute("DELETE FROM tasks;")
    conn.commit()
    conn.close()
    print("[CLEAN] Database wiped: Ready for the next 24-hour cycle.")


# ---------------------------------------------------------
# AUTO-INITIALIZE DB ON IMPORT
# ---------------------------------------------------------
init_db()
