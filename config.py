from dotenv import load_dotenv
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from cryptography.fernet import Fernet
import os

# Загружаем .env только если он есть (например, локально)
if os.path.exists(".env"):
    load_dotenv()

# Получаем токен и ключ
TOKEN = os.getenv("BOT_TOKEN")
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
print("TOKEN",TOKEN) 
print("ENCRYPTION_KEY ", ENCRYPTION_KEY)
if not TOKEN:
    raise ValueError("❌ Токен не найден в .env!")
if not ENCRYPTION_KEY:
    raise ValueError("❌ ENCRYPTION_KEY не найден в .env!")
ENCRYPTION_KEY = ENCRYPTION_KEY.strip()
# Создаём шифровальщик
cipher = Fernet(ENCRYPTION_KEY.encode())

# Настройки Telegram бота
bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)

# Состояния
is_waiting_for_entry = {}
pending_reminders = {}
user_timezones = {}