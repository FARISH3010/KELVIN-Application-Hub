import asyncio
import os
from telethon import events
from telethon.tl.types import User, Channel, Chat

from app.telegram.client import client
from app.services.project_tracker_service import process_update
from app.services.telegram_service import send_report
from app.services.pdf_report_service import generate_pdf_report, send_gmail_pdf_report
from app.services.history_service import save_snapshot
from app.services.daily_pdf_service import build_and_send_24h_pdf_report

@client.on(events.NewMessage)
async def handler(event):
    sender = await event.get_sender()
    chat = await event.get_chat()

    # Sender Name Detection
    if isinstance(sender, User):
        sender_name = sender.first_name or "Unknown User"
        if sender.last_name:
            sender_name += f" {sender.last_name}"
    elif isinstance(sender, (Channel, Chat)):
        sender_name = sender.title
    else:
        sender_name = "Unknown"

    # Chat Name
    chat_name = getattr(chat, "title", "Private Chat")

    # Complete Processing Pipeline (Async Offloaded)
    analysis, report, change_report, progress = await asyncio.to_thread(
        process_update,
        event.id,
        sender_name,
        chat_name,
        event.raw_text,
    )

    try:
        await asyncio.to_thread(save_snapshot)
        await asyncio.to_thread(build_and_send_24h_pdf_report, sender_name)
    except Exception as err:
        print(f"[WARN] Immediate report generation failed for [{sender_name}]: {err}")

    # Output dashboard text to Telegram
    dashboard = f"""
[START] PROJECT STATUS DASHBOARD

Chat: {chat_name}
Last Sender: {sender_name}

{report}

----------------------

[METRICS] ANALYTICS
[OK] Progress : {progress['progress']}%
[OK] Completed : {progress['completed']}
[IN PROGRESS] In Progress : {progress['in_progress']}
"""
    await send_report(event.chat_id, dashboard)

    # --- PDF GENERATION & GMAIL DISPATCH ---
    pdf_filename = f"Project_Report_{event.id}.pdf"
    
    # Extract tasks lists safely from analysis/response
    completed_tasks = analysis.get('completed', []) if isinstance(analysis, dict) else []
    in_progress_tasks = analysis.get('in_progress', []) if isinstance(analysis, dict) else []

    target_email = os.getenv("REPORT_RECIPIENT_EMAIL", os.getenv("GMAIL_USER"))
    
    if target_email:
        # Generate PDF
        await asyncio.to_thread(
            generate_pdf_report,
            pdf_filename,
            sender_name,
            chat_name,
            event.raw_text,
            progress,
            completed_tasks,
            in_progress_tasks
        )

        # Email PDF Attachment
        subject = f"[PDF] Project Dashboard PDF - {chat_name} (Sender: {sender_name})"
        email_body = f"Hello,\n\nPlease find attached the latest project status PDF report generated for {chat_name}.\n\nMessage sent by: {sender_name}"
        
        await asyncio.to_thread(
            send_gmail_pdf_report,
            target_email,
            subject,
            email_body,
            pdf_filename
        )

        # Clean up local PDF file after sending
        if os.path.exists(pdf_filename):
            os.remove(pdf_filename)
