import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telethon import events
from telethon.tl.types import User, Channel, Chat

from app.telegram.client import client
from app.services.daily_pdf_service import build_and_send_24h_pdf_report
from app.services.history_service import save_snapshot

# =====================================================================
# AI Processing Logic with Full Exception Catching & Debug Output
# =====================================================================
def process_update(msg_id, sender_name, chat_name, text):
    from app.services.database_service import save_message, save_task
    from app.services.ai_service import analyze_message
    
    print(f"\n[PROCESS] Analyzing message from '{sender_name}': \"{text}\"")
    save_message(msg_id, sender_name, chat_name, text)
    
    try:
        # 1. Analyze message via AI
        res = analyze_message(text)
        print(f"[AI] Output: {res}")
        
        extracted_tasks = []
        if isinstance(res, dict):
            extracted_tasks = res.get("tasks", [])
            
        # 2. Fallback if AI fails or returns empty array
        if not extracted_tasks:
            print(f"[WARN] No structured tasks extracted by AI. Creating fallback task.")
            clean_text = text.strip().strip('"').strip("'")
            extracted_tasks = [{
                "task_title": clean_text[:80] if clean_text else "Daily Status Update",
                "status": "In Progress",
                "progress_percentage": 50
            }]
            
        # 3. Save each task directly to SQLite
        for task in extracted_tasks:
            task_title = task.get("task_title") or task.get("task_name") or "Daily Task Update"
            task_status = task.get("status", "In Progress")
            task_progress = task.get("progress_percentage", 50)
            
            save_task(sender_name, task_title, task_status, chat_name, task_progress, raw_text=text, raw_message=text)
            print(f"[OK] Saved task for '{sender_name}': {task_title} ({task_progress}%)")

    except Exception as e:
        print(f"[ERROR] Critical error in process_update: {e}")
        # Emergency save so data is never lost
        save_task(sender_name, text.strip()[:80], "In Progress", chat_name, 50, raw_text=text, raw_message=text)


try:
    from app.services.database_service import reset_daily_chats
except ImportError:
    try:
        from app.database import reset_daily_chats
    except ImportError:
        def reset_daily_chats():
            pass

TARGET_GROUP_NAME = "KELVIN6K WORK FLOW & UPDATES"


async def resolve_sender_name(event):
    """
    Resolves a human-readable sender name from a Telegram event.
    Shared by both the message handler and the /report_now command
    so the exact same employee is identified in both places.
    """
    sender = await event.get_sender()
    if not sender and event.sender_id:
        try:
            sender = await event.client.get_entity(event.sender_id)
        except Exception as err:
            print(f"[WARN] Could not fetch entity for sender_id {event.sender_id}: {err}")
            sender = None

    sender_name = "Unknown Employee"
    if sender:
        if isinstance(sender, User):
            first = sender.first_name or ""
            last = sender.last_name or ""
            full_name = f"{first} {last}".strip()
            if full_name:
                sender_name = full_name
        elif isinstance(sender, (Channel, Chat)):
            sender_name = getattr(sender, "title", "Unknown Group")

    return sender_name


@client.on(events.NewMessage)
async def message_handler(event):
    # Manual report command - regenerate/send a report for whoever most
    # recently posted a real work update. If Arfu reports and Ammar types
    # /report_now, Arfu's report is generated in Arfu's folder.
    if event.raw_text.strip().lower() == "/report_now":
        from app.services.database_service import get_last_reporter

        requester_name = await resolve_sender_name(event)
        print(f"\n[MANUAL] Manual trigger requested via Telegram command by [{requester_name}]!")

        await asyncio.to_thread(save_snapshot)

        target_name = await asyncio.to_thread(get_last_reporter)
        if not target_name:
            await event.reply("[WARN] No reported updates found yet - nothing to generate a report for.")
            return

        results = await asyncio.to_thread(build_and_send_24h_pdf_report, target_name)
        result = results[0] if results else {}
        if result.get("drive_ok"):
            drive_status = "Drive upload: OK"
        else:
            drive_status = "Drive upload: FAILED - " + (result.get("drive_error") or "unknown error")
        await event.reply(
            f"[OK] Snapshot saved, and the report for [{target_name}] was generated in that employee's folder.\n"
            f"Email: {'OK' if result.get('email_ok') else 'FAILED'}\n"
            f"{drive_status}"
        )
        return

    # Check chat/group title
    chat = await event.get_chat()
    chat_name = getattr(chat, "title", "Private Chat")

    if TARGET_GROUP_NAME.lower() not in chat_name.lower():
        return

    # Advanced Sender Resolution (Prevents 'Unknown Employee')
    sender_name = await resolve_sender_name(event)

    print(f"\n[RECEIVED] Received message from [{sender_name}] in [{chat_name}]")

    # Store update
    await asyncio.to_thread(
        process_update,
        event.id,
        sender_name,
        chat_name,
        event.raw_text
    )

    try:
        await asyncio.to_thread(save_snapshot)
        await asyncio.to_thread(build_and_send_24h_pdf_report, sender_name)
        print(f"[OK] Immediate report generated and dispatched for [{sender_name}].")
    except Exception as err:
        print(f"[WARN] Immediate report generation failed for [{sender_name}]: {err}")


async def run_daily_nightly_job():
    print("[NIGHT] 9:00 PM Reached! Executing nightly pipeline...")
    await asyncio.to_thread(save_snapshot)
    # No target_employee passed here -> full team report, as intended for the nightly job
    await asyncio.to_thread(build_and_send_24h_pdf_report)
    await asyncio.to_thread(reset_daily_chats)
    print("[OK] Nightly job completed successfully.")


async def main():
    await client.start()

    scheduler = AsyncIOScheduler()
    scheduler.add_job(run_daily_nightly_job, 'cron', hour=21, minute=0)
    scheduler.start()

    print("[START] Listener running...")
    print(f"[TARGET] Target Group: '{TARGET_GROUP_NAME}'")
    await client.run_until_disconnected()


async def run_forever():
    while True:
        try:
            await main()
        except Exception as e:
            print(f"[WARN] Listener crashed with: {e!r}. Restarting in 15s...")
            try:
                await client.disconnect()
            except Exception:
                pass
            await asyncio.sleep(15)


if __name__ == "__main__":
    asyncio.run(run_forever())
