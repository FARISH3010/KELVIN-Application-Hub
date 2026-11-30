import os
from datetime import datetime
from sqlalchemy.orm import Session

# ReportLab imports for PDF generation
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from app.config import TEAM_ROLES
from app.runtime_paths import reports_root
from app.database import SessionLocal, get_last_update, save_update
from app.models import Task
from app.ai.gemini import evaluate_role_progress

COMPANY_NAME = "kelvin6k"


# ==========================================
# 1. SIMPLE TASK STATUS REPORT (ORM BASED)
# ==========================================
def generate_report() -> str:
    """Fetches task status directly from database using SQLAlchemy ORM."""
    db: Session = SessionLocal()

    try:
        completed = db.query(Task).filter(Task.status == "Completed").all()
        progress = db.query(Task).filter(Task.status == "In Progress").all()
        blocked = db.query(Task).filter(Task.status == "Blocked").all()

        report = []
        report.append("[START] PROJECT STATUS\n")

        report.append("[OK] Completed")
        if completed:
            for t in completed:
                title = getattr(t, 'title', getattr(t, 'task_name', 'Unnamed Task'))
                report.append(f"- {title}")
        else:
            report.append("None")

        report.append("\n[IN PROGRESS] In Progress")
        if progress:
            for t in progress:
                title = getattr(t, 'title', getattr(t, 'task_name', 'Unnamed Task'))
                report.append(f"- {title}")
        else:
            report.append("None")

        report.append("\n[BLOCKED] Blocked")
        if blocked:
            for t in blocked:
                title = getattr(t, 'title', getattr(t, 'task_name', 'Unnamed Task'))
                report.append(f"- {title}")
        else:
            report.append("None")

        return "\n".join(report)

    finally:
        db.close()


# ==========================================
# 2. PDF REPORT GENERATOR (PER EMPLOYEE)
# ==========================================
def create_employee_pdf_report(evaluation: dict, company_name: str, output_path: str):
    """Generates a styled PDF report for a single employee's daily progress."""
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    # Title & Header
    title_style = ParagraphStyle(
        'HeaderTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=10
    )
    story.append(Paragraph(f"<b>{company_name}</b> - Daily Progress Report", title_style))
    story.append(Paragraph(
        f"<b>Employee:</b> {evaluation['user_name']} | "
        f"<b>Role:</b> {evaluation['role']} | "
        f"<b>Date:</b> {datetime.now().strftime('%Y-%m-%d')}",
        styles['Normal']
    ))
    story.append(Spacer(1, 15))

    # Task Details & Status
    story.append(Paragraph(f"<b>Status:</b> {evaluation.get('status', 'On Track')}", styles['Heading2']))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Yesterday's Progress:</b>", styles['Heading3']))
    yesterday = evaluation.get('yesterday_summary') or "No prior recorded tasks."
    story.append(Paragraph(yesterday, styles['Normal']))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Today's Tasks:</b>", styles['Heading3']))
    today = evaluation.get('today_summary') or evaluation.get('raw_text', 'N/A')
    story.append(Paragraph(today, styles['Normal']))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Role Alignment & AI Analysis:</b>", styles['Heading3']))
    analysis = evaluation.get('role_alignment_analysis', 'No analysis generated.')
    story.append(Paragraph(analysis, styles['Normal']))

    doc.build(story)
    print(f"[PDF] Created PDF locally: {output_path}")


# ==========================================
# 3. FULL PROCESS, EVALUATE & DRIVE PIPELINE
# ==========================================
async def process_daily_role_reports(today_updates_list: list):
    """
    Processes all daily updates, runs Gemini role evaluations,
    saves metrics to DB, generates individual PDF reports, and uploads them to Google Drive 
    under: [Company Name] -> [Employee Name] -> [PDF File]
    """
    today_str = datetime.now().strftime("%Y-%m-%d")
    reports_dir = reports_root()
    os.makedirs(reports_dir, exist_ok=True)

    for update in today_updates_list:
        name = update["name"]
        role = TEAM_ROLES.get(name, "General Contributor")
        today_text = update["text"]

        # 1. Fetch yesterday's update from SQLite DB
        last_rec = get_last_update(name, today_str)
        yesterday_text = last_rec[0] if last_rec else None

        # 2. Run Role-Based Gemini Evaluation
        evaluation = evaluate_role_progress(
            user_name=name,
            user_role=role,
            today_text=today_text,
            yesterday_text=yesterday_text
        )

        # 3. Save individual metrics into local SQLite DB
        save_update(
            user_name=name,
            update_date=today_str,
            raw_text=today_text,
            file_paths=update.get("files", []),
            status=evaluation.get("status", "On Track"),
            ai_summary=evaluation.get("role_alignment_analysis", "")
        )

        # 4. Generate PDF Report for the current employee
        pdf_filename = f"{name}_Daily_Progress_{today_str}.pdf"
        local_pdf_path = os.path.join(reports_dir, pdf_filename)
        
        create_employee_pdf_report(
            evaluation=evaluation, 
            company_name=COMPANY_NAME, 
            output_path=local_pdf_path
        )

        # 5. Upload PDF Report to Google Drive Folder: kelvin6k / [Employee Name] / [PDF]
        drive_mgr.upload_file(
            file_path=local_pdf_path, 
            company_name=COMPANY_NAME, 
            person_name=name
        )

    print(f"[OK] All Daily Employee PDF Reports processed & uploaded to Google Drive ({COMPANY_NAME})!")
