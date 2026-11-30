import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors


def generate_pdf_report(filename: str, sender_name: str, chat_name: str, text: str, progress: dict, completed_tasks: list, in_progress_tasks: list):
    """Generates a clean PDF dashboard report."""
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36
    )
    story = []
    styles = getSampleStyleSheet()

    # Custom Paragraph Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        textColor=colors.HexColor('#1E293B'),
        spaceAfter=10
    )
    
    meta_style = ParagraphStyle(
        'MetaText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        textColor=colors.HexColor('#64748B'),
        spaceAfter=4
    )

    section_heading = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=13,
        textColor=colors.HexColor('#0F172A'),
        spaceBefore=12,
        spaceAfter=6
    )

    # 1. Header Section
    story.append(Paragraph("[START] PROJECT STATUS DASHBOARD", title_style))
    story.append(Paragraph(f"<b>Chat Group:</b> {chat_name} | <b>Last Sender:</b> {sender_name}", meta_style))
    story.append(Paragraph(f"<b>Latest Update:</b> \"{text}\"", meta_style))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CBD5E1'), spaceAfter=15))

    # 2. Analytics Dashboard Table
    story.append(Paragraph("[METRICS] Project Metrics", section_heading))
    
    metrics_data = [
        [
            Paragraph("<b>Overall Progress</b>", meta_style), 
            Paragraph("<b>Completed Tasks</b>", meta_style), 
            Paragraph("<b>In Progress</b>", meta_style)
        ],
        [
            Paragraph(f"<font size=16 color='#2563EB'><b>{progress.get('progress', 0)}%</b></font>", meta_style),
            Paragraph(f"<font size=16 color='#16A34A'><b>{progress.get('completed', 0)}</b></font>", meta_style),
            Paragraph(f"<font size=16 color='#CA8A04'><b>{progress.get('in_progress', 0)}</b></font>", meta_style)
        ]
    ]

    metrics_table = Table(metrics_data, colWidths=[180, 180, 180])
    metrics_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 1, colors.HexColor('#E2E8F0')),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(metrics_table)
    story.append(Spacer(1, 15))

    # 3. Tasks Breakdown Table
    story.append(Paragraph("[TASKS] Task Ownership & Status Breakdown", section_heading))
    
    task_rows = [["Status", "Task Description", "Assigned / Reported By"]]
    
    for task in completed_tasks:
        task_rows.append(["[OK] Completed", task, sender_name])
        
    for task in in_progress_tasks:
        task_rows.append(["[IN PROGRESS] In Progress", task, sender_name])

    if len(task_rows) == 1:
        task_rows.append(["Info", "No active tasks recorded in this update.", sender_name])

    task_table = Table(task_rows, colWidths=[110, 280, 150])
    task_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0F172A')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('TOPPADDING', (0,0), (-1,0), 6),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F8FAFC')]),
    ]))
    story.append(task_table)

    # Build Document
    doc.build(story)
    return filename


def send_gmail_pdf_report(to_email: str, subject: str, body_text: str, pdf_path: str):
    """Sends the generated PDF as an email attachment via Gmail SMTP."""
    sender_email = os.getenv("GMAIL_USER")
    sender_password = os.getenv("GMAIL_APP_PASSWORD")

    if not sender_email or not sender_password or not to_email:
        print("[WARN] Email skipped: Gmail sender, app password, or recipient email is missing.")
        return

    try:
        msg = MIMEMultipart()
        msg["From"] = sender_email
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body_text, "plain"))

        # Attach PDF
        with open(pdf_path, "rb") as f:
            pdf_attachment = MIMEApplication(f.read(), _subtype="pdf")
            pdf_attachment.add_header('Content-Disposition', 'attachment', filename=os.path.basename(pdf_path))
            msg.attach(pdf_attachment)

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender_email, sender_password)
            server.send_message(msg)

        print(f"[EMAIL] PDF Report successfully emailed to {to_email}")
    except Exception as e:
        print(f"[ERROR] Failed to send PDF email: {e}")
