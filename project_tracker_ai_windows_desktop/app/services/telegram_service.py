from app.telegram.client import client


async def send_report(chat_id, report):

    await client.send_message(
        entity=chat_id,
        message=report
    )