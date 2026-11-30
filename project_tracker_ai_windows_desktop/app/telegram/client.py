from telethon import TelegramClient
from app.config import API_ID, API_HASH
from app.runtime_paths import telegram_session_path

client = TelegramClient(
    telegram_session_path(),
    int(API_ID) if API_ID else None,
    API_HASH
)
