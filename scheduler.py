"""
Görev Zamanlayıcı — Belirli saatlerde otomatik görev çalıştırır.
"""
import json
import os
import threading
import time
from datetime import datetime

SCHEDULE_FILE = os.path.join(os.path.dirname(__file__), "scheduled_tasks.json")


def _load() -> list:
    if os.path.exists(SCHEDULE_FILE):
        try:
            with open(SCHEDULE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def _save(tasks: list):
    with open(SCHEDULE_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)


def add_task(prompt: str, schedule_time: str, chat_id: str, repeat: str = "daily") -> str:
    """
    Zamanlanmış görev ekle.
    schedule_time: "09:00" formatında
    repeat: "daily" / "weekly" / "once"
    """
    tasks = _load()
    task_id = f"task_{int(time.time())}"
    tasks.append({
        "id": task_id,
        "prompt": prompt,
        "time": schedule_time,
        "chat_id": chat_id,
        "repeat": repeat,
        "active": True,
        "created_at": datetime.now().isoformat(),
        "last_run": None,
    })
    _save(tasks)
    return task_id


def remove_task(task_id: str) -> bool:
    tasks = _load()
    updated = [t for t in tasks if t["id"] != task_id]
    if len(updated) < len(tasks):
        _save(updated)
        return True
    return False


def list_tasks() -> list:
    return [t for t in _load() if t.get("active")]


def _should_run(task: dict) -> bool:
    now = datetime.now()
    current_time = now.strftime("%H:%M")
    if task["time"] != current_time:
        return False
    last_run = task.get("last_run")
    if not last_run:
        return True
    last_dt = datetime.fromisoformat(last_run)
    if task["repeat"] == "daily":
        return (now - last_dt).total_seconds() > 3600 * 23
    elif task["repeat"] == "weekly":
        return (now - last_dt).total_seconds() > 3600 * 167
    elif task["repeat"] == "once":
        return False
    return False


def start_scheduler(aria_handle_fn):
    """Arka planda zamanlayıcı döngüsü başlat."""
    def _loop():
        while True:
            try:
                tasks = _load()
                changed = False
                for task in tasks:
                    if task.get("active") and _should_run(task):
                        # Görevi çalıştır
                        threading.Thread(
                            target=aria_handle_fn,
                            args=(task["prompt"],),
                            kwargs={"chat_id": task["chat_id"]},
                            daemon=True,
                        ).start()
                        task["last_run"] = datetime.now().isoformat()
                        if task["repeat"] == "once":
                            task["active"] = False
                        changed = True
                if changed:
                    _save(tasks)
            except Exception:
                pass
            time.sleep(60)  # Her dakika kontrol et

    thread = threading.Thread(target=_loop, daemon=True)
    thread.start()
