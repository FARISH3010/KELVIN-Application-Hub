import logging
from datetime import date
from app.database import SessionLocal
from app.models import Task, TaskHistory

logger = logging.getLogger(__name__)

def save_snapshot():
    """
    Captures the current state of active tasks from `Task` table 
    and saves/updates them into `TaskHistory` under today's date.
    Must run BEFORE reset_daily_chats().
    """
    db = SessionLocal()
    today_str = str(date.today())

    try:
        tasks = db.query(Task).all()
        saved_count = 0

        for task in tasks:
            # Check if a snapshot entry already exists for today by task_name AND sender_name
            exists = db.query(TaskHistory).filter(
                TaskHistory.task_name == task.task_name,
                TaskHistory.sender_name == task.sender_name,
                TaskHistory.snapshot_date == today_str
            ).first()

            if exists:
                # Update existing snapshot in case task progress changed today
                exists.status = task.status
                exists.progress = task.progress
                exists.raw_text = task.raw_text
                exists.raw_message = task.raw_message or task.raw_text
            else:
                # Insert new snapshot entry for today
                history = TaskHistory(
                    task_name=task.task_name,
                    status=task.status,
                    progress=task.progress,
                    sender_name=task.sender_name,
                    raw_text=task.raw_text,
                    raw_message=task.raw_message or task.raw_text,
                    snapshot_date=today_str
                )
                db.add(history)
            
            saved_count += 1

        db.commit()
        logger.info(f"[OK] Saved/Updated {saved_count} task snapshot(s) for {today_str}.")
        
    except Exception as e:
        db.rollback()
        logger.error(f"[ERROR] Failed to save snapshot for {today_str}: {e}")
        raise e
        
    finally:
        db.close()
