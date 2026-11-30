import asyncio
from app.telegram.client import client
from app.config import PHONE

async def main():
    await client.start(phone=PHONE)

    me = await client.get_me()

    print("=" * 50)
    print("Telegram Login Successful")
    print("=" * 50)
    print(f"Name     : {me.first_name}")
    print(f"Username : {me.username}")
    print(f"ID       : {me.id}")

    await client.disconnect()

asyncio.run(main())