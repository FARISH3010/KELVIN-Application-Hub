import sqlite3
from app.services.ai_service import analyze_message  # Import your Gemini AI analysis function
from app.runtime_paths import ensure_database

DB_PATH = ensure_database()


def get_db_connection():
    """Returns a connection to the SQLite database with row factory enabled."""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.row_factory = sqlite3.Row
    return conn


def process_update(message_id, sender_name, chat_name, raw_text):
    """
    Processes incoming messages:
    1. Sends text to Gemini AI to extract completed & in-progress tasks.
    2. Saves structured tasks to SQLite with actual Sender Name and Chat Name.
    3. Calculates progress percentages and generates summary reports.
    """
    # Safe fallback for sender and chat names
    sender_name = sender_name.strip() if sender_name else "Unknown Sender"
    chat_name = chat_name.strip() if chat_name else "General Chat"

    # 1. Run Gemini AI Analysis on the raw text
    analysis = analyze_message(raw_text)

    # Validate AI return schema
    if not isinstance(analysis, dict):
        analysis = {"completed": [], "in_progress": []}

    completed_tasks = analysis.get("completed", [])
    in_progress_tasks = analysis.get("in_progress", [])

    # 2. Insert tasks into SQLite with real sender and task descriptions
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO messages (telegram_message_id, message_id, sender_name, chat_name, sender, chat, message, raw_text, raw_message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (str(message_id), str(message_id), sender_name, chat_name, sender_name, chat_name, raw_text, raw_text, raw_text))

        # Save Completed Tasks
        for task_desc in completed_tasks:
            if str(task_desc).strip():
                cursor.execute("""
                    INSERT INTO tasks (task_name, status, sender_name, chat_name, raw_message, raw_text)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (str(task_desc).strip(), "Completed", sender_name, chat_name, raw_text, raw_text))

        # Save In Progress Tasks
        for task_desc in in_progress_tasks:
            if str(task_desc).strip():
                cursor.execute("""
                    INSERT INTO tasks (task_name, status, sender_name, chat_name, raw_message, raw_text)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (str(task_desc).strip(), "In Progress", sender_name, chat_name, raw_text, raw_text))

        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"[ERROR] Error saving parsed tasks to database: {e}")
    finally:
        conn.close()

    # 3. Calculate Overall Progress Stats
    total_count = len(completed_tasks) + len(in_progress_tasks)
    progress_pct = int((len(completed_tasks) / total_count) * 100) if total_count > 0 else 0

    progress = {
        "progress": progress_pct,
        "completed": len(completed_tasks),
        "in_progress": len(in_progress_tasks)
    }

    report = f"[OK] Completed: {len(completed_tasks)} | [IN PROGRESS] In Progress: {len(in_progress_tasks)}"
    
    # Truncate raw text preview for change logs
    preview_text = (raw_text[:60] + "...") if len(raw_text) > 60 else raw_text
    change_report = f"Update from [{sender_name}] in [{chat_name}]: {preview_text}"

    return analysis, report, change_report, progress


def get_current_project_summary():
    """
    Fetches all active tasks logged across the database 
    to compile high-level status metrics.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT status FROM tasks")
    rows = cursor.fetchall()
    conn.close()

    total = len(rows)
    completed = sum(1 for row in rows if str(row["status"]).lower() == "completed")
    in_progress = sum(1 for row in rows if str(row["status"]).lower() in ["in progress", "in_progress"])

    pct = int((completed / total) * 100) if total > 0 else 0

    return {
        "total_tasks": total,
        "completed": completed,
        "in_progress": in_progress,
        "overall_progress_pct": pct
    }
