from app.services.normalize_service import normalize_task_name
from app.database import SessionLocal
from app.models import Task


def upsert_task(
    db,
    title,
    status,
    progress=0,
    blocker=None,
):
    """
    Update existing task or create a new one.
    Uses the SAME database session passed from save_analysis().
    """

    task = db.query(Task).filter(
        Task.title == title
    ).first()
    title = normalize_task_name(title)

    if task:
        task.status = status
        task.progress = progress
        task.blocker = blocker

    else:
        task = Task(
            title=title,
            status=status,
            progress=progress,
            blocker=blocker,
        )

        db.add(task)


def save_analysis(analysis):
    """
    Save Gemini analysis into Tasks table.

    Workflow:
    1. Remove old blockers
    2. Update completed tasks
    3. Update in-progress tasks
    4. Insert current blockers
    5. Commit once
    """

    db = SessionLocal()

    try:

        # Remove previous blockers
        db.query(Task).filter(
            Task.status == "Blocked"
        ).delete()

        # Completed Tasks
        for task in analysis.get("completed", []):
            upsert_task(
                db=db,
                title=task,
                status="Completed",
                progress=100,
            )

        # In Progress Tasks
        for task in analysis.get("in_progress", []):
            upsert_task(
                db=db,
                title=task,
                status="In Progress",
                progress=50,
            )

        # Current Blockers
        for blocker in analysis.get("blockers", []):
            upsert_task(
                db=db,
                title=blocker,
                status="Blocked",
                progress=0,
                blocker=blocker,
            )

        # Commit only ONCE
        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()