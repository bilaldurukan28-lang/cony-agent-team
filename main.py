#!/usr/bin/env python3
"""
Cony Agent Team — Main Bot
"""

import sys
import time
import threading
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from telegram_comm import get_updates, send_raw, send_file, answer_callback, download_photo
from workspace import list_workspaces, list_files
from scheduler import add_task, list_tasks, remove_task, start_scheduler
from leader import Aria

ALLOWED_CHATS = set()
if TELEGRAM_CHAT_ID:
    ALLOWED_CHATS.add(str(TELEGRAM_CHAT_ID))

aria = Aria()
last_offset = 0
active_task = threading.Lock()


def handle_command(text: str, chat_id: str):
    parts = text.strip().split(None, 2)
    cmd = parts[0].lower()

    if cmd in ("/liste", "/list"):
        workspaces = list_workspaces()
        if not workspaces:
            send_raw("📂 Henüz tamamlanan görev yok.", chat_id)
            return
        lines = ["📂 *Son Görevler:*\n"]
        for w in workspaces[:10]:
            icon = "✅" if w["status"] == "completed" else "⏳"
            agents_str = ", ".join(w["agents"][:3]) if w["agents"] else "—"
            lines.append(f"{icon} *{w['task']}*\n   👥 {agents_str}\n   📅 {w['created_at'][:10]}\n")
        send_raw("\n".join(lines), chat_id)

    elif cmd in ("/son", "/last"):
        workspaces = list_workspaces()
        if not workspaces:
            send_raw("Henüz tamamlanan görev yok.", chat_id)
            return
        last = workspaces[0]
        files = list_files(last["path"])
        file_list = "\n".join(f"• `{f}`" for f in files if f != "task.json")
        send_raw(
            f"📋 *Son Görev:* {last['task']}\n"
            f"📊 Durum: {last['status']}\n"
            f"👥 Ajanlar: {', '.join(last['agents'])}\n\n"
            f"📂 *Dosyalar:*\n{file_list}",
            chat_id,
        )
        for fname in files:
            if fname == "task.json":
                continue
            try:
                send_file(f"{last['path']}/{fname}", caption=f"`{fname}`", chat_id=chat_id)
            except Exception:
                pass

    elif cmd in ("/durum", "/status"):
        if active_task.locked():
            send_raw("⚙️ Aktif görev çalışıyor...", chat_id)
        else:
            workspaces = list_workspaces()
            completed = sum(1 for w in workspaces if w["status"] == "completed")
            tasks = list_tasks()
            send_raw(
                f"✅ Sistem hazır\n"
                f"📊 Tamamlanan görev: {completed}\n"
                f"⏰ Zamanlanmış görev: {len(tasks)}\n"
                f"🤖 Aktif ajan: 17",
                chat_id,
            )

    elif cmd == "/zamanla":
        # /zamanla 09:00 daily Sabah rakip analizi yap
        if len(parts) < 4:
            send_raw(
                "Kullanım: `/zamanla SAAT TEKRAR GÖREV`\n"
                "Örnek: `/zamanla 09:00 daily Yapay zeka trendlerini araştır`\n"
                "Tekrar: `daily` / `weekly` / `once`",
                chat_id,
            )
            return
        sched_time = parts[1]
        repeat = parts[2].lower()
        prompt = parts[3] if len(parts) > 3 else ""
        if repeat not in ("daily", "weekly", "once"):
            repeat = "daily"
        task_id = add_task(prompt, sched_time, chat_id, repeat)
        send_raw(
            f"⏰ Zamanlanmış görev eklendi!\n"
            f"🕐 Saat: {sched_time} ({repeat})\n"
            f"📋 Görev: {prompt[:100]}\n"
            f"🆔 ID: `{task_id}`",
            chat_id,
        )

    elif cmd == "/zamanla_liste":
        tasks = list_tasks()
        if not tasks:
            send_raw("⏰ Zamanlanmış görev yok.", chat_id)
            return
        lines = ["⏰ *Zamanlanmış Görevler:*\n"]
        for t in tasks:
            lines.append(f"• `{t['id'][-8:]}` — {t['time']} ({t['repeat']})\n  {t['prompt'][:80]}\n")
        send_raw("\n".join(lines), chat_id)

    elif cmd == "/zamanla_sil":
        if len(parts) < 2:
            send_raw("Kullanım: `/zamanla_sil TASK_ID`", chat_id)
            return
        task_id = parts[1]
        # Kısa ID ile eşleştir
        tasks = list_tasks()
        full_id = next((t["id"] for t in tasks if t["id"].endswith(task_id)), task_id)
        if remove_task(full_id):
            send_raw(f"✅ Görev silindi: `{task_id}`", chat_id)
        else:
            send_raw(f"❌ Görev bulunamadı: `{task_id}`", chat_id)

    elif cmd in ("/yardim", "/help"):
        send_raw(
            "🤖 *Cony Agent Team*\n\n"
            "📋 `/liste` — Son görevler\n"
            "📁 `/son` — Son görevi ve dosyaları getir\n"
            "📊 `/durum` — Sistem durumu\n"
            "⏰ `/zamanla 09:00 daily GÖREV` — Görev zamanla\n"
            "📅 `/zamanla_liste` — Zamanlanmış görevler\n"
            "🗑️ `/zamanla_sil ID` — Zamanlanmış görevi sil\n"
            "❓ `/yardim` — Bu menü\n\n"
            "Komut dışı mesaj → ARIA görevi alır\n"
            "📸 Fotoğraf gönder → MIRA analiz eder",
            chat_id,
        )

    else:
        send_raw(f"❓ Bilinmeyen komut: `{cmd}`\n`/yardim` yaz.", chat_id)


def process_message(text: str, chat_id: str):
    if text.startswith("/"):
        handle_command(text, chat_id)
        return

    if not active_task.acquire(blocking=False):
        send_raw("⏳ Şu an bir görev çalışıyor, lütfen bekle...", chat_id)
        return

    try:
        aria.handle(text, chat_id=chat_id)
    finally:
        active_task.release()


def process_photo(file_id: str, caption: str, chat_id: str):
    """Telegram'dan gelen fotoğrafı işle."""
    image_path = download_photo(file_id)
    if image_path:
        aria.handle_image(image_path, caption, chat_id)
    else:
        send_raw("❌ Fotoğraf indirilemedi.", chat_id)


def run():
    global last_offset
    print("🤖 Cony Agent Team çalışıyor...")

    # Zamanlayıcıyı başlat
    start_scheduler(aria.handle)

    if TELEGRAM_BOT_TOKEN:
        send_raw(
            "🚀 *Cony Agent Team hazır!*\n\n"
            "Bana bir görev ver, ARIA takımı devreye girecek.\n\n"
            "📸 Fotoğraf gönder → MIRA analiz eder\n"
            "❓ `/yardim` → Komut listesi\n\n"
            "Örnek görevler:\n"
            "• Yapay zeka trendleri hakkında rapor yaz\n"
            "• Python ile REST API yaz ve güvenlik taraması yap\n"
            "• Bir SaaS için investor pitch deck hazırla"
        )

    while True:
        try:
            updates = get_updates(last_offset)
            for update in updates:
                last_offset = update["update_id"] + 1

                # Callback query (inline buton)
                if "callback_query" in update:
                    cq = update["callback_query"]
                    cq_id = cq["id"]
                    cq_data = cq.get("data", "")
                    cq_chat = str(cq["message"]["chat"]["id"])

                    if ALLOWED_CHATS and cq_chat not in ALLOWED_CHATS:
                        continue

                    threading.Thread(
                        target=aria.handle_callback,
                        args=(cq_data, cq_chat, cq_id),
                        daemon=True,
                    ).start()
                    continue

                # Normal mesaj
                msg = update.get("message", {})
                chat_id = str(msg.get("chat", {}).get("id", ""))

                if ALLOWED_CHATS and chat_id not in ALLOWED_CHATS:
                    continue

                # Fotoğraf
                if "photo" in msg:
                    photos = msg["photo"]
                    best = max(photos, key=lambda p: p.get("file_size", 0))
                    caption = msg.get("caption", "")
                    threading.Thread(
                        target=process_photo,
                        args=(best["file_id"], caption, chat_id),
                        daemon=True,
                    ).start()
                    continue

                text = msg.get("text", "").strip()
                if not text:
                    continue

                print(f"[{chat_id}] {text[:80]}")
                threading.Thread(
                    target=process_message,
                    args=(text, chat_id),
                    daemon=True,
                ).start()

        except KeyboardInterrupt:
            print("\nDurduruldu.")
            break
        except Exception as e:
            print(f"Hata: {e}")
            time.sleep(5)


if __name__ == "__main__":
    if "--test" in sys.argv:
        test_prompt = " ".join(sys.argv[2:]) or "Yapay zeka trendleri 2025 hakkında kısa bir rapor hazırla"
        print(f"Test görevi: {test_prompt}")
        aria.handle(test_prompt)
    else:
        run()
