from app.services.report_service import generate_report
from app.services.progress_service import calculate_progress


def handle_status():

    report = generate_report()

    progress = calculate_progress()

    message = f"""
[START] PROJECT STATUS

{report}

----------------------

[METRICS] PROJECT ANALYTICS

Overall Progress : {progress['progress']}%

Completed : {progress['completed']}

In Progress : {progress['in_progress']}

Blocked : {progress['blocked']}
"""

    return message


def handle_help():

    return """
[AI] AI Project Tracker

Available Commands

/status
/report
/tasks
/blockers
/help
"""