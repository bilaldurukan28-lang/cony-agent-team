import requests
import time
import os
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, AGENTS


def send(agent_name: str, message: str, chat_id: str = None) -> bool:
    """Send a message as a named agent."""
    if not TELEGRAM_BOT_TOKEN:
        print(f"[{agent_name}] {message}")
        return True

    cid = chat_id or TELEGRAM_CHAT_ID
    info = AGENTS.get(agent_name, {"emoji": "🤖", "role": agent_name})
    emoji = info["emoji"]

    text = f"{emoji} *{agent_name}*\n{message}"

    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": cid, "text": text, "parse_mode": "Markdown"},
            timeout=10,
        )
        return r.ok
    except Exception as e:
        print(f"Telegram send error: {e}")
        return False


def send_raw(text: str, chat_id: str = None, reply_markup: dict = None) -> dict:
    """Send plain message without agent header. Returns message info."""
    if not TELEGRAM_BOT_TOKEN:
        print(text)
        return {}

    cid = chat_id or TELEGRAM_CHAT_ID
    payload = {"chat_id": cid, "text": text, "parse_mode": "Markdown"}
    if reply_markup:
        payload["reply_markup"] = reply_markup

    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json=payload,
            timeout=10,
        )
        if r.ok:
            return r.json().get("result", {})
    except Exception as e:
        print(f"Telegram send error: {e}")
    return {}


def send_file(file_path: str, caption: str = "", chat_id: str = None) -> bool:
    """Send a file (document) to Telegram."""
    if not TELEGRAM_BOT_TOKEN:
        print(f"[FILE] {file_path}")
        return True

    cid = chat_id or TELEGRAM_CHAT_ID
    try:
        with open(file_path, "rb") as f:
            r = requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument",
                data={"chat_id": cid, "caption": caption, "parse_mode": "Markdown"},
                files={"document": f},
                timeout=30,
            )
        return r.ok
    except Exception as e:
        print(f"Telegram send_file error: {e}")
        return False


def send_with_buttons(text: str, buttons: list, chat_id: str = None) -> dict:
    """
    Inline butonlarla mesaj gönder.
    buttons: [{"text": "✅ Beğendim", "data": "approve"}, ...]
    """
    keyboard = {"inline_keyboard": [buttons]}
    return send_raw(text, chat_id=chat_id, reply_markup=keyboard)


def answer_callback(callback_query_id: str, text: str = "") -> bool:
    """Callback query'e cevap ver (butona basılınca)."""
    if not TELEGRAM_BOT_TOKEN:
        return True
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/answerCallbackQuery",
            json={"callback_query_id": callback_query_id, "text": text},
            timeout=5,
        )
        return r.ok
    except Exception:
        return False


def download_photo(file_id: str, save_dir: str = "/tmp") -> str:
    """Telegram'dan fotoğraf indir, yerel yolu döndür."""
    if not TELEGRAM_BOT_TOKEN:
        return ""
    try:
        # Dosya yolunu al
        r = requests.get(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getFile",
            params={"file_id": file_id},
            timeout=10,
        )
        if not r.ok:
            return ""
        file_path = r.json()["result"]["file_path"]

        # Dosyayı indir
        dl = requests.get(
            f"https://api.telegram.org/file/bot{TELEGRAM_BOT_TOKEN}/{file_path}",
            timeout=30,
        )
        local_path = os.path.join(save_dir, f"tg_{file_id[-8:]}.jpg")
        with open(local_path, "wb") as f:
            f.write(dl.content)
        return local_path
    except Exception as e:
        print(f"download_photo error: {e}")
        return ""


def get_updates(offset: int = 0):
    """Poll Telegram for new messages and callback queries."""
    try:
        r = requests.get(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates",
            params={
                "offset": offset,
                "timeout": 30,
                "allowed_updates": ["message", "callback_query"],
            },
            timeout=35,
        )
        if r.ok:
            return r.json().get("result", [])
    except Exception:
        pass
    return []
