import sqlite3
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.runtime_paths import ensure_database

# ==========================================
# 1. DATABASE CONFIGURATION & ORM SETUP
# ==========================================
DB_PATH = ensure_database()

DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL, 
    connect_args={"check_same_thread": False, "timeout": 5}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ==========================================
# 2. RAW SQLITE SCHEMA INIT & MIGRATIONS
# ==========================================
def init_db():
    """
    Initializes the database schema and automatically performs 
    migrations for missing columns across existing tables.
    """
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout = 5000;")

    # Ensure tasks table exists with required columns
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_name TEXT,
            status TEXT,
            sender_name TEXT,
            chat_name TEXT,
            raw_text TEXT,
            raw_message TEXT,
            progress INTEGER DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # Ensure messages table exists
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_message_id TEXT,
            sender TEXT,
            chat TEXT,
            sender_name TEXT,
            chat_name TEXT,
            message TEXT,
            raw_text TEXT,
            raw_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # Ensure daily_updates table exists for role-based tracking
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

    # --- Migration Checks for Tasks Table ---
    cursor.execute("PRAGMA table_info(tasks);")
    task_columns = [col[1] for col in cursor.fetchall()]

    if "task_name" not in task_columns:
        if "task" in task_columns:
            cursor.execute("ALTER TABLE tasks RENAME COLUMN task TO task_name;")
        else:
            cursor.execute("ALTER TABLE tasks ADD COLUMN task_name TEXT;")

    if "sender_name" not in task_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN sender_name TEXT;")

    if "chat_name" not in task_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN chat_name TEXT;")

    if "status" not in task_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN status TEXT;")
        
    if "progress" not in task_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN progress INTEGER DEFAULT 0;")

    if "raw_text" not in task_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN raw_text TEXT;")

    if "raw_message" not in task_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN raw_message TEXT;")

    cursor.execute("PRAGMA table_info(task_history);")
    history_columns = [col[1] for col in cursor.fetchall()]
    if "raw_text" not in history_columns:
        cursor.execute("ALTER TABLE task_history ADD COLUMN raw_text TEXT;")

    if history_columns and "raw_message" not in history_columns:
        cursor.execute("ALTER TABLE task_history ADD COLUMN raw_message TEXT;")

    # --- Migration Checks for Messages Table ---
    cursor.execute("PRAGMA table_info(messages);")
    msg_columns = [col[1] for col in cursor.fetchall()]

    if "telegram_message_id" not in msg_columns:
        cursor.execute("ALTER TABLE messages ADD COLUMN telegram_message_id TEXT;")

    if "message_id" not in msg_columns:
        cursor.execute("ALTER TABLE messages ADD COLUMN message_id TEXT;")

    if "sender" not in msg_columns:
        cursor.execute("ALTER TABLE messages ADD COLUMN sender TEXT;")

    if "chat" not in msg_columns:
        cursor.execute("ALTER TABLE messages ADD COLUMN chat TEXT;")

    if "message" not in msg_columns:
        cursor.execute("ALTER TABLE messages ADD COLUMN message TEXT;")

    if "sender_name" not in msg_columns:
        cursor.execute("ALTER TABLE messages ADD COLUMN sender_name TEXT;")

    if "chat_name" not in msg_columns:
        cursor.execute("ALTER TABLE messages ADD COLUMN chat_name TEXT;")

    if "raw_text" not in msg_columns:
        cursor.execute("ALTER TABLE messages ADD COLUMN raw_text TEXT;")

    if "raw_message" not in msg_columns:
        cursor.execute("ALTER TABLE messages ADD COLUMN raw_message TEXT;")

    conn.commit()
    conn.close()
    print("[OK] Database initialized and synchronized at:", DB_PATH)


# ==========================================
# 3. DAILY CLEANUP & MAINTENANCE
# ==========================================
def reset_daily_chats():
    """Cleans out old raw messages and completed tasks to start a fresh tracking cycle."""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM messages;") 
    cursor.execute("DELETE FROM tasks WHERE LOWER(status) = 'completed';")
    
    conn.commit()
    conn.close()
    print("[CLEAN] Database cleaned: Old logs wiped for the new daily tracking cycle.")


# ==========================================
# 4. DATA RETRIEVAL & SAVING SERVICES
# ==========================================
def fetch_all_user_activity_24h():
    """Fetches all tasks logged from ALL users across all chats, including progress metrics."""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT 
            COALESCE(sender_name, 'Unknown Employee') as sender_name,
            COALESCE(chat_name, 'General Chat') as chat_name,
            COALESCE(task_name, 'Untitled Task') as task_name,
            COALESCE(status, 'In Progress') as status,
            COALESCE(progress, 0) as progress,
            COALESCE(raw_text, '') as raw_text,
            COALESCE(raw_message, raw_text, '') as raw_message,
            updated_at 
        FROM tasks 
        ORDER BY updated_at DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows


def save_update(user_name, update_date, raw_text, file_paths, status, ai_summary):
    """Saves evaluated daily update metrics into the daily_updates table."""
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


def get_last_reporter():
    """
    Returns the sender_name of whoever most recently had a task saved
    (i.e. the last person who actually reported an update), or None if
    the tasks table is empty. Used by /report_now so the on-demand
    report targets the right person's folder, not whoever typed the command.
    """
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()
    cursor.execute("SELECT sender_name FROM tasks ORDER BY id DESC LIMIT 1;")
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


def save_task(sender_name, task_name, status, chat_name, progress=0, raw_text="", raw_message=None):
    """Saves an AI-extracted task to the database, ensuring progress metrics are captured."""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    cursor = conn.cursor()
    
    # 1. Migration: Ensure the progress column exists
    cursor.execute("PRAGMA table_info(tasks);")
    task_columns = [col[1] for col in cursor.fetchall()]
    if "progress" not in task_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN progress INTEGER DEFAULT 0;")
        print("[OK] Added 'progress' column to tasks table.")

    if "raw_text" not in task_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN raw_text TEXT;")
        print("[OK] Added 'raw_text' column to tasks table.")

    if "raw_message" not in task_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN raw_message TEXT;")
        print("[OK] Added 'raw_message' column to tasks table.")

    if raw_message is None:
        raw_message = raw_text
    
    # 2. Insert the task data
    cursor.execute("""
        INSERT INTO tasks (sender_name, task_name, status, chat_name, progress, raw_text, raw_message)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (sender_name, task_name, status, chat_name, progress, raw_text, raw_message))
    
    conn.commit()
    conn.close()
    print(f"[DB] Saved task: {task_name} ({progress}%) for {sender_name}")


# ==========================================
# 5. ORM MESSAGE SAVER
# ==========================================
def save_message(telegram_message_id, sender, chat, message):
    """Saves incoming Telegram messages via SQLAlchemy ORM Session."""
    from app.models import Message  # Deferred import to prevent circular dependency

    db = SessionLocal()
    try:
        new_message = Message(
            telegram_message_id=str(telegram_message_id),
            sender=sender,
            chat=chat,
            sender_name=sender,
            chat_name=chat,
            message=message,
            raw_text=message,
            raw_message=message,
        )
        db.add(new_message)
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[ERROR] Failed to save message: {e}")
        raise
    finally:
        db.close()


# Auto-run DB initialization upon module load
init_db()
