import sqlite3
import os
from datetime import datetime
from pytz import timezone
from config import cipher
import config
import json

DB_PATH = "diary.db"
HIDDEN_MARKER = "\u2063"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS diaries (
        user_id INTEGER,
        content BLOB,
        PRIMARY KEY(user_id)
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS missed (
        user_id INTEGER,
        text BLOB,
        timestamp TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS reminders (
        user_id INTEGER PRIMARY KEY,
        times TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS points (
        user_id INTEGER PRIMARY KEY,
        content BLOB
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS timezones (
        user_id INTEGER PRIMARY KEY,
        tz TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS examples (
        user_id INTEGER,
        section TEXT,
        examples BLOB,
        PRIMARY KEY (user_id, section)
    )""")
    conn.commit()
    conn.close()

init_db()

def register_user(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()

def get_total_users() -> int:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    result = c.fetchone()[0]
    conn.close()
    return result

def get_user_data(user_id: int) -> dict:
    tz = get_user_timezone(user_id)
    selected_flag_path = f"timezone_flag_{user_id}.json"
    timezone_selected = False
    if os.path.exists(selected_flag_path):
        with open(selected_flag_path, "r") as f:
            flag_data = json.load(f)
            timezone_selected = flag_data.get("timezone_selected", False)
    # Загружаем примеры из БД
    examples = load_user_examples(user_id)
    if not examples:
        # Если нет в базе, кладём дефолтные и сохраняем туда
        examples = {
            "0": ["🌞 Сегодня я гулял и наслаждался погодой.", "📚 Прочитал интересную статью."],
            "1": ["😞 Опоздал на встречу.", "💤 Чувствовал себя уставшим весь день."],
            "2": ["📌 Закончить отчёт.", "🧹 Убраться в комнате."]
        }
        save_user_examples(user_id, examples)
    return {
        "timezone": tz,
        "timezone_selected": timezone_selected,
        "examples": examples
    }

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
    new_entry = f"{time_str} — {now.strftime('%Y-%m-%d %H:%M')}\n⛔ {HIDDEN_MARKER}Пропуск записи. Причина - {reason}\n"
    # 1. Сохраняем в отдельную таблицу missed (для статистики)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    encrypted = config.cipher.encrypt(new_entry.encode("utf-8"))
    c.execute("INSERT INTO missed (user_id, text, timestamp) VALUES (?, ?, ?)",
              (user_id, encrypted, now.isoformat()))
    # 2. Также добавим эту запись в дневник (diaries)
    c.execute("SELECT content FROM diaries WHERE user_id=?", (user_id,))
    row = c.fetchone()
    if row:
        try:
            diary_decrypted = config.cipher.decrypt(row[0]).decode("utf-8")
        except:
            diary_decrypted = f"{HIDDEN_MARKER}📓 Мой Дневник 📓\n"
    else:
        diary_decrypted = f"{HIDDEN_MARKER}📓 Мой Дневник 📓\n"
    new_diary_content = diary_decrypted.strip() + "\n\n" + new_entry.strip()
    encrypted_diary = config.cipher.encrypt(new_diary_content.encode("utf-8"))
    c.execute("INSERT OR REPLACE INTO diaries (user_id, content) VALUES (?, ?)", (user_id, encrypted_diary))
    conn.commit()
    conn.close()

def load_reminder_settings():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM reminders")
    rows = c.fetchall()
    conn.close()
    return {str(row[0]): eval(row[1]) for row in rows}

def save_reminder_settings(user_id: int, times: list[str]):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO reminders (user_id, times) VALUES (?, ?)",
              (user_id, str(times)))
    conn.commit()
    conn.close()

def get_user_reminders(user_id: int) -> list[str]:
    settings = load_reminder_settings()
    return settings.get(str(user_id), [])

def get_all_reminders():
    return load_reminder_settings()

def get_or_create_user_points(user_id: int) -> list:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT content FROM points WHERE user_id=?", (user_id,))
    row = c.fetchone()
    if row:
        decrypted = config.cipher.decrypt(row[0]).decode("utf-8")
        points = eval(decrypted)
    else:
        with open("points.json", "r", encoding="utf-8") as f:
            points = json.load(f)
        encrypted = config.cipher.encrypt(json.dumps(points, ensure_ascii=False).encode("utf-8"))
        c.execute("INSERT INTO points (user_id, content) VALUES (?, ?)", (user_id, encrypted))
        conn.commit()
    conn.close()
    return points

def save_points(user_id: int, points: list):
    encrypted = config.cipher.encrypt(json.dumps(points, ensure_ascii=False).encode("utf-8"))
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO points (user_id, content) VALUES (?, ?)", (user_id, encrypted))
    conn.commit()
    conn.close()

def save_entry(user_id, entry_text, point_text):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    user_tz = get_user_timezone(user_id)
    now = datetime.now(timezone(user_tz))
    hour = now.hour
    if hour < 12:
        time_period = "🕗 Утро"
    elif hour < 18:
        time_period = "🕛 День"
    else:
        time_period = "🌙 Вечер"
    header = f"\n\n{time_period} — {now.strftime('%Y-%m-%d %H:%M')}\n"
    point_line = f"📍 Пункт: {point_text.strip()}" if point_text.strip() else ""
    full_entry = header + (point_line + "\n" if point_line else "") + entry_text.strip() + "\n"

    c.execute("SELECT content FROM diaries WHERE user_id=?", (user_id,))
    row = c.fetchone()
    if row:
        try:
            decrypted = config.cipher.decrypt(row[0]).decode("utf-8")
        except:
            decrypted = f"{HIDDEN_MARKER}📓 Мой Дневник 📓\n"
    else:
        decrypted = f"{HIDDEN_MARKER}📓 Мой Дневник 📓\n"

    new_content = decrypted.strip() + "\n\n" + full_entry.strip()
    encrypted = config.cipher.encrypt(new_content.encode("utf-8"))
    c.execute("INSERT OR REPLACE INTO diaries (user_id, content) VALUES (?, ?)", (user_id, encrypted))
    conn.commit()
    conn.close()

def delete_last_entry(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT content FROM diaries WHERE user_id=?", (user_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        return
    try:
        decrypted = config.cipher.decrypt(row[0]).decode("utf-8")
    except:
        conn.close()
        return
    lines = decrypted.strip().split("\n")
    while lines and lines[-1].strip() == "":
        lines.pop()
    while lines and lines[-1].strip() != "":
        lines.pop()
    new_content = "\n".join(lines).strip()
    encrypted = config.cipher.encrypt(new_content.encode("utf-8"))
    c.execute("UPDATE diaries SET content=? WHERE user_id=?", (encrypted, user_id))
    conn.commit()
    conn.close()

def clear_user_diary_with_backup(user_id):
    # Можно реализовать сохранение в отдельную таблицу backup_diaries, если нужно
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    empty_diary = config.cipher.encrypt(f"{HIDDEN_MARKER}📓 Мой Дневник 📓\n".encode("utf-8"))
    c.execute("INSERT OR REPLACE INTO diaries (user_id, content) VALUES (?, ?)", (user_id, empty_diary))
    conn.commit()
    conn.close()

def get_user_timezone(user_id: int) -> str:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT tz FROM timezones WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    if row and row[0]:
        return row[0]
    return "Asia/Yekaterinburg"

def set_user_timezone(user_id: int, tz: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO timezones (user_id, tz) VALUES (?, ?)", (user_id, tz))
    conn.commit()
    conn.close()

def load_diary_content(user_id: int) -> str:
    conn = sqlite3.connect("diary.db")
    c = conn.cursor()
    c.execute("SELECT content FROM diaries WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    if row and row[0]:
        try:
            return config.cipher.decrypt(row[0]).decode("utf-8")
        except Exception:
            return ""
    return ""

def save_diary_content(user_id: int, text: str):
    encrypted = config.cipher.encrypt(text.encode("utf-8"))
    conn = sqlite3.connect("diary.db")
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO diaries (user_id, content) VALUES (?, ?)", (user_id, encrypted))
    conn.commit()
    conn.close()

def load_diary(user_id: int) -> list[str]:
    conn = sqlite3.connect("diary.db")
    c = conn.cursor()
    c.execute("SELECT content FROM diaries WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    if not row or not row[0]:
        return []
    try:
        decrypted_data = config.cipher.decrypt(row[0]).decode("utf-8")
        entries = [e.strip() for e in decrypted_data.strip().split("\n\n") if e.strip()]
        if entries and entries[0].startswith("Мой дневник"):
            entries.pop(0)
        return entries
    except Exception:
        return []

def save_diary(user_id: int, records: list[str]):
    content = "\n\n".join(records)
    encrypted = cipher.encrypt(content.encode("utf-8"))
    conn = sqlite3.connect("diary.db")
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO diaries (user_id, content) VALUES (?, ?)", (user_id, encrypted))
    conn.commit()
    conn.close()

def save_user_examples(user_id: int, examples_dict: dict):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Удаляем все старые примеры для пользователя
    c.execute("DELETE FROM examples WHERE user_id=?", (user_id,))
    for section, examples in examples_dict.items():
        encrypted = config.cipher.encrypt(json.dumps(examples, ensure_ascii=False).encode("utf-8"))
        c.execute("INSERT INTO examples (user_id, section, examples) VALUES (?, ?, ?)",
                  (user_id, section, encrypted))
    conn.commit()
    conn.close()

def load_user_examples(user_id: int) -> dict:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT section, examples FROM examples WHERE user_id=?", (user_id,))
    rows = c.fetchall()
    conn.close()
    result = {}
    for section, encrypted in rows:
        try:
            decrypted = config.cipher.decrypt(encrypted).decode("utf-8")
            result[section] = json.loads(decrypted)
        except:
            result[section] = []
    return result

def save_user_data(user_id: int, data: dict):
    # Сохраняем часовой пояс
    tz = data.get("timezone")
    if tz:
        set_user_timezone(user_id, tz)
    # ✅ Сохраняем флаг выбора часового пояса в отдельный JSON
    if "timezone_selected" in data:
        flag_path = f"timezone_flag_{user_id}.json"
        with open(flag_path, "w") as f:
            json.dump({"timezone_selected": data["timezone_selected"]}, f)
    # ✅ Сохраняем примеры в SQLite (вместо JSON)
    examples = data.get("examples")
    if examples:
        save_user_examples(user_id, examples)