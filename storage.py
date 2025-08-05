from pytz import timezone
from datetime import datetime
import config
import os
import shutil
import json

POINTS_FILE = "points.json"
DATA_FOLDER = "user_data"
REMINDERS_FILE = "reminders.json"
TIMEZONE_FILE = "user_timezones.json"
HIDDEN_MARKER = "\u2063" # невидимый символ
os.makedirs(DATA_FOLDER, exist_ok=True)
USERS_FILE = "users.json"

def register_user(user_id: int):
    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, "w") as f:
            json.dump([], f)
    with open(USERS_FILE, "r") as f:
        users = json.load(f)
    if user_id not in users:
        users.append(user_id)
        with open(USERS_FILE, "w") as f:
            json.dump(users, f)

def get_total_users() -> int:
    if not os.path.exists(USERS_FILE):
        return 0
    with open(USERS_FILE, "r") as f:
        users = json.load(f)
    return len(users)

def get_user_data(user_id: int) -> dict:
    filepath = os.path.join(DATA_FOLDER, f"{user_id}.json")
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "rb") as f:
        decrypted = config.cipher.decrypt(f.read()).decode("utf-8")
        return json.loads(decrypted)

def save_missed_entry(user_id, reason):
    user_tz = get_user_timezone(user_id)
    now = datetime.now(timezone(user_tz))
    hour = now.hour
    if hour < 12:
        time_str = "🕗 Утро"
    elif hour < 18:
        time_str = "🕛 День"
    else:
        time_str = "🌙 Вечер"

    path = get_user_file(user_id)
    if os.path.exists(path):
        with open(path, "rb") as f:
            decrypted = config.cipher.decrypt(f.read()).decode("utf-8")
    else:
        decrypted = ""
    # Добавляем новую запись
    new_entry = f"\n\n{time_str} — {now.strftime('%Y-%m-%d %H:%M')}\n⛔ {HIDDEN_MARKER}Пропуск записи. Причина - {reason}\n"
    updated_text = decrypted + new_entry
    # Записываем обратно, зашифровывая
    with open(path, "wb") as f:
        encrypted = config.cipher.encrypt(updated_text.encode("utf-8"))
        f.write(encrypted)
    
def load_reminder_settings():
    if os.path.exists("reminders.json"):
        with open("reminders.json", "rb") as f:
            decrypted = config.cipher.decrypt(f.read()).decode("utf-8")
            return json.loads(decrypted)
    return {}

def save_reminder_settings(user_id: int, times: list[str]):
    settings = load_reminder_settings()
    settings[str(user_id)] = times 
    with open("reminders.json", "wb") as f:
        encrypted = config.cipher.encrypt(json.dumps(settings, ensure_ascii=False, indent=2).encode("utf-8"))
        f.write(encrypted)

def get_or_create_user_points(user_id: int) -> list:
    filepath = get_user_points_path(user_id)
    if os.path.exists(filepath):
        with open(filepath, "rb") as f:
            decrypted = config.cipher.decrypt(f.read()).decode("utf-8")
            return json.loads(decrypted)
    else:
        # Если индивидуального файла нет — читаем общие пункты из points.json
        with open("points.json", "rb") as f:
            default_points = json.load(f)
        with open(filepath, "wb") as f:
            encrypted = config.cipher.encrypt(json.dumps(default_points, ensure_ascii=False, indent=2).encode("utf-8"))
            f.write(encrypted)
        return default_points

def get_user_points_path(user_id: int) -> str:
    return os.path.join(DATA_FOLDER, f"{user_id}_points.json")

def save_points(user_id: int, points: list):
    path = get_user_points_path(user_id)
    with open(path, "wb") as f:
        encrypted = config.cipher.encrypt(json.dumps(points, ensure_ascii=False, indent=2).encode("utf-8"))
        f.write(encrypted)

def get_user_file(user_id: int) -> str:
    directory = "diaries"
    os.makedirs(directory, exist_ok=True)
    return os.path.join(directory, f"{user_id}.txt")

def save_entry(user_id, entry_text, point_text):
    filepath = get_user_file(user_id)
    user_tz = get_user_timezone(user_id)
    now = datetime.now(timezone(user_tz))
    hour = now.hour
    if hour < 12:
        time_period = "🕗 Утро"
    elif hour < 18:
        time_period = "🕛 День"
    else:
        time_period = "🌙 Вечер"
    existing = ""
    if os.path.exists(filepath):
        with open(filepath, "rb") as f:
            encrypted = f.read()
            if encrypted:
                try:
                    decrypted = config.cipher.decrypt(encrypted).decode("utf-8")
                    existing = decrypted
                except Exception as e:
                    # print(f"Ошибка расшифровки старого дневника: {e}")
                    existing = f"{HIDDEN_MARKER}📓 Мой Дневник 📓\n"
    else:
        existing = f"{HIDDEN_MARKER}📓 Мой Дневник 📓\n"
    header = f"\n\n{time_period} — {now.strftime('%Y-%m-%d %H:%M')}\n"
    point_line = f"📍 Пункт: {point_text.strip()}" if point_text.strip() else ""
    full_entry = header
    if point_line:
        full_entry += point_line + "\n"
    full_entry += entry_text.strip() + "\n"
    new_content = existing + "\n\n" + full_entry.strip()
    with open(filepath, "wb") as f:
        encrypted = config.cipher.encrypt(new_content.encode("utf-8"))
        f.write(encrypted)

def clear_user_diary_with_backup(user_id):
    filepath = get_user_file(user_id)
    if os.path.exists(filepath):
        backup_path = f"{filepath}.backup"
        shutil.move(filepath, backup_path)  # создаём бэкап
    # Создаем новый пустой файл (или с заглушкой)
    with open(filepath, "wb") as f:
        f.write(f"{HIDDEN_MARKER}📓 Мой Дневник 📓\n".encode("utf-8"))


def delete_last_entry(user_id):
    path = get_user_file(user_id)
    if os.path.exists(path):
        with open(path, "rb") as f:
            encrypted = f.read()
            if not encrypted:
                return  # пустой файл
            try:
                decrypted = config.cipher.decrypt(encrypted).decode("utf-8")
            except Exception as e:
                # print(f"Ошибка расшифровки при удалении: {e}")
                return
        # Удаляем последнюю запись (до предыдущего \n\n)
        lines = decrypted.strip().split("\n")
        while lines and lines[-1].strip() == "":
            lines.pop()
        while lines and lines[-1].strip() != "":
            lines.pop()
        new_content = "\n".join(lines).strip()
        with open(path, "wb") as f:
            encrypted = config.cipher.encrypt(new_content.encode("utf-8"))
            f.write(encrypted)

def get_user_reminders(user_id: int) -> list[str]:
    """
    Возвращает список напоминаний пользователя в формате HH:MM.
    Если напоминаний нет — возвращает пустой список.
    """
    settings = load_reminder_settings()
    return settings.get(str(user_id), [])

def get_all_reminders():
    if not os.path.exists(REMINDERS_FILE):
        return {}
    with open(REMINDERS_FILE, "rb") as f:
        decrypted = config.cipher.decrypt(f.read()).decode("utf-8")
        return json.loads(decrypted)

def save_user_data(user_id: int, data: dict):
    filepath = os.path.join(DATA_FOLDER, f"{user_id}.json")
    with open(filepath, "wb") as f:
        encrypted = config.cipher.encrypt(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
        f.write(encrypted)

def get_user_timezone(user_id: int) -> str:
    user_data = get_user_data(user_id)
    tz = user_data.get("timezone")
    if not isinstance(tz, str) or not tz.strip():
        return "Asia/Yekaterinburg"
    return tz

def set_user_timezone(user_id: int, tz: str):
    """
    Сохраняет временную зону пользователя.
    """
    if os.path.exists(TIMEZONE_FILE):
        with open(TIMEZONE_FILE, "rb") as f:
            data = json.load(f)
    else:
        data = {}
    data[str(user_id)] = tz
    with open(TIMEZONE_FILE, "wb") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)