from app.database import SessionLocal
from app.models import Task


def calculate_progress():

    db = SessionLocal()

    try:

        completed = db.query(Task).filter(
            Task.status == "Completed"
        ).count()

        in_progress = db.query(Task).filter(
            Task.status == "In Progress"
        ).count()

        blocked = db.query(Task).filter(
            Task.status == "Blocked"
        ).count()

        total = completed + in_progress + blocked

        if total == 0:
            progress = 0
        else:
            progress = round((completed / total) * 100)

        return {
            "completed": completed,
            "in_progress": in_progress,
            "blocked": blocked,
            "total": total,
            "progress": progress,
        }

    finally:
        db.close()