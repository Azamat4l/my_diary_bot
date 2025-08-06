from dotenv import load_dotenv
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from cryptography.fernet import Fernet
import sqlite3
import os

# Загружаем .env
if os.path.exists(".env"):
    load_dotenv()

# Получаем токен и ключ
TOKEN = os.getenv("BOT_TOKEN")
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")

if not TOKEN:
    raise ValueError("❌ Токен не найден в .env!")
if not ENCRYPTION_KEY:
    raise ValueError("❌ ENCRYPTION_KEY не найден в .env!")

ENCRYPTION_KEY = ENCRYPTION_KEY.strip()
cipher = Fernet(ENCRYPTION_KEY.encode())

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)

# Создаём таблицы (diaries и reminders)
conn = sqlite3.connect("diary.db")
c = conn.cursor()
c.execute("""
CREATE TABLE IF NOT EXISTS diaries (
    user_id INTEGER PRIMARY KEY,
    content BLOB
)
""")
c.execute("""
CREATE TABLE IF NOT EXISTS reminders (
    user_id INTEGER PRIMARY KEY,
    times TEXT
)
""")
c.execute("""
CREATE TABLE IF NOT EXISTS examples (
    user_id INTEGER,
    section TEXT,
    examples BLOB,
    PRIMARY KEY(user_id, section)
)
""")
conn.commit()
conn.close()

# Состояния
is_waiting_for_entry = {}
pending_reminders = {}
user_timezones = {}