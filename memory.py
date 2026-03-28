"""
ARIA Hafıza Sistemi — Geçmiş görevleri hatırlar ve bağlam sağlar.
"""
import json
import os
from datetime import datetime
from config import WORKSPACE_BASE

MEMORY_FILE = os.path.join(os.path.dirname(WORKSPACE_BASE), "aria_memory.json")
MAX_MEMORIES = 50


def _load() -> list:
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def _save(memories: list):
    os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memories[-MAX_MEMORIES:], f, indent=2, ensure_ascii=False)


def save_task(task_name: str, prompt: str, agents: list, summary: str):
    """Tamamlanan görevi hafızaya kaydet."""
    memories = _load()
    memories.append({
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "task_name": task_name,
        "prompt": prompt[:300],
        "agents": agents,
        "summary": summary[:500],
    })
    _save(memories)


def get_context(current_prompt: str, max_items: int = 5) -> str:
    """Mevcut görevle ilgili geçmiş görevleri bağlam olarak döndür."""
    memories = _load()
    if not memories:
        return ""

    # Son N görevi bağlam olarak sun
    recent = memories[-max_items:]
    lines = ["📚 Geçmiş görevler (bağlam için):"]
    for m in recent:
        lines.append(
            f"• [{m['date']}] {m['task_name']}: {m['summary'][:150]}"
        )
    return "\n".join(lines)


def get_all() -> list:
    return _load()
