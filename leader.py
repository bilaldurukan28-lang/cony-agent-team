import json
import re
import threading
from groq import Groq

from config import GROQ_API_KEY, MODEL
from telegram_comm import send, send_raw, send_file, send_with_buttons
from workspace import create_workspace, write_file, update_status, list_files, get_workspace_path
from memory import save_task, get_context
from github_integration import is_configured as github_configured, push_workspace
from agents.nova import Nova
from agents.lyra import Lyra
from agents.vega import Vega
from agents.sage import Sage
from agents.finn import Finn
from agents.riku import Riku
from agents.zara import Zara
from agents.kira import Kira
from agents.dara import Dara
from agents.otto import Otto
from agents.plex import Plex
from agents.echo import Echo
from agents.mira import Mira
from agents.texa import Texa
from agents.lexa import Lexa
from agents.orion import Orion
from agents.knox import Knox


# Bağımsız çalışabilen ajanlar (paralel)
PARALLEL_SAFE = {
    "NOVA", "LYRA", "ZARA", "KIRA", "DARA", "ORION", "ECHO", "KNOX", "LEXA"
}
# Sıralı bağımlılıklar
SEQUENTIAL_DEPS = {
    "FINN": ["RIKU"],
    "OTTO": ["RIKU", "FINN"],
    "TEXA": ["VEGA", "RIKU", "FINN"],
    "SAGE": ["NOVA"],
    "PLEX": ["NOVA", "SAGE"],
    "MIRA": ["PLEX"],
}
# Kod üreticileri → KIRA review eder
CODE_PRODUCERS = {"VEGA", "RIKU", "FINN"}
# Test gerektiren üreticiler → TEXA review eder
TEST_TARGETS = {"VEGA", "RIKU"}

ARIA_SYSTEM = """Sen ARIA'sın — Cony Agent Team'in Master Team Leader'ısın.
Takımın:
- NOVA: Araştırmacı (web arama yeteneğine sahip)
- LYRA: İçerik yazarı
- VEGA: Full-stack yazılım geliştirici
- SAGE: Stratejik analist ve planlayıcı
- FINN: Frontend geliştirici (React, Next.js, UI/UX)
- RIKU: Backend geliştirici (API, veritabanı, güvenlik)
- ZARA: Sosyal medya ve dijital pazarlama uzmanı
- KIRA: Güvenlik uzmanı (OWASP, penetrasyon testi)
- DARA: Veri bilimci (Python, ML, istatistik)
- OTTO: DevOps mühendisi (Docker, CI/CD, Kubernetes)
- PLEX: Ürün yöneticisi (PRD, roadmap, backlog)
- ECHO: Growth hacker (email, A/B test, dönüşüm)
- MIRA: UI/UX tasarımcı (wireframe, design system)
- TEXA: QA mühendisi (test planı, unit/E2E test)
- LEXA: Hukuk ve uyum uzmanı (GDPR, KVKK, sözleşme)
- ORION: SEO uzmanı (keyword, teknik SEO, backlink)
- KNOX: Sunum ve pitch uzmanı (investor deck, sales pitch)

Görevin: Gelen görevi analiz et, hangi ajanların çalışması gerektiğine karar ver.

Ajan seçim kılavuzu:
- Araştırma/bilgi → NOVA
- İçerik/blog/metin → LYRA
- Genel kod/yazılım → VEGA
- Strateji/analiz → SAGE
- Frontend/UI → FINN
- Backend/API/DB → RIKU
- Sosyal medya/kampanya → ZARA
- Güvenlik/OWASP → KIRA
- Veri analizi/ML → DARA
- DevOps/Docker/deploy → OTTO
- Ürün/PRD/roadmap → PLEX
- Email/growth/A-B test → ECHO
- UX/wireframe/tasarım → MIRA
- Test/QA → TEXA
- Hukuk/GDPR/KVKK → LEXA
- SEO/keyword → ORION
- Sunum/pitch/investor → KNOX
- Tam web uygulaması → RIKU + FINN + OTTO + KIRA
- Ürün lansmanı → PLEX + LYRA + ZARA + ECHO + KNOX
- Startup paketi → NOVA + SAGE + PLEX + KNOX + LEXA
- Birden fazla alan varsa birden fazla ajan seç (max 6)

ÇIKTI FORMATI (JSON):
{
  "task_name": "kısa görev adı (max 5 kelime)",
  "analysis": "görevi kısa analiz et",
  "agents": ["NOVA", "VEGA"],
  "instructions": {
    "NOVA": "NOVA için özel talimat",
    "VEGA": "VEGA için özel talimat"
  }
}

/no_think"""

# Geri bildirim sonrası kullanılan bekleyen görevler (chat_id → task info)
_pending_tasks: dict = {}
_pending_lock = threading.Lock()


class Aria:
    def __init__(self):
        self.client = Groq(api_key=GROQ_API_KEY)
        self.agents = {
            "NOVA": Nova(),
            "LYRA": Lyra(),
            "VEGA": Vega(),
            "SAGE": Sage(),
            "FINN": Finn(),
            "RIKU": Riku(),
            "ZARA": Zara(),
            "KIRA": Kira(),
            "DARA": Dara(),
            "OTTO": Otto(),
            "PLEX": Plex(),
            "ECHO": Echo(),
            "MIRA": Mira(),
            "TEXA": Texa(),
            "LEXA": Lexa(),
            "ORION": Orion(),
            "KNOX": Knox(),
        }

    def _think(self, prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": ARIA_SYSTEM},
                {"role": "user", "content": prompt},
            ],
            max_tokens=1000,
            temperature=0.3,
        )
        raw = response.choices[0].message.content or ""
        raw = re.sub(r'<think>[\s\S]*?</think>', '', raw).strip()
        return raw

    def _run_agent(self, agent_name: str, task: str, workspace: str,
                   context: dict, results: dict, lock: threading.Lock):
        agent = self.agents.get(agent_name)
        if not agent:
            return
        try:
            result = agent.run(task, workspace, dict(context))
            with lock:
                results[agent_name] = result
                context.update(result)
        except Exception as e:
            send(agent_name, f"❌ Hata: {str(e)}")

    def _execute_agents(self, selected_agents: list, instructions: dict,
                        user_prompt: str, workspace: str) -> dict:
        results = {}
        context = {}
        lock = threading.Lock()

        def deps_ready(agent_name):
            deps = SEQUENTIAL_DEPS.get(agent_name, [])
            return all(d in results for d in deps)

        remaining = list(selected_agents)
        for _ in range(len(selected_agents) + 1):
            if not remaining:
                break
            ready = [a for a in remaining if deps_ready(a)]
            if not ready:
                break

            parallel = [a for a in ready if a in PARALLEL_SAFE]
            sequential = [a for a in ready if a not in PARALLEL_SAFE]

            if parallel:
                threads = []
                for agent_name in parallel:
                    task = instructions.get(agent_name, user_prompt)
                    t = threading.Thread(
                        target=self._run_agent,
                        args=(agent_name, task, workspace, context, results, lock),
                        daemon=True,
                    )
                    threads.append(t)
                    t.start()
                for t in threads:
                    t.join()
                remaining = [a for a in remaining if a not in parallel]

            for agent_name in sequential:
                task = instructions.get(agent_name, user_prompt)
                self._run_agent(agent_name, task, workspace, context, results, lock)
                remaining = [a for a in remaining if a != agent_name]

        return results

    def _feedback_loop(self, results: dict, selected_agents: list,
                       instructions: dict, user_prompt: str, workspace: str):
        """Kod üretildiyse KIRA güvenlik, TEXA test review yapar."""
        produced_code = CODE_PRODUCERS.intersection(set(selected_agents))
        extra_results = {}
        context = dict(results)

        # Eğer kod üretici çalıştı ama KIRA seçilmediyse → otomatik güvenlik taraması
        if produced_code and "KIRA" not in selected_agents:
            send("ARIA", "🔒 Kod üretildi, güvenlik taraması başlatılıyor...")
            kira_task = f"Üretilen kodu güvenlik açısından tara:\n\n{user_prompt}"
            kira_result = {}
            kira_lock = threading.Lock()
            self._run_agent("KIRA", kira_task, workspace, context, kira_result, kira_lock)
            if kira_result:
                extra_results.update(kira_result)

        # Test yazıcıları için TEXA (sadece test yoksa)
        test_targets = TEST_TARGETS.intersection(set(selected_agents))
        if test_targets and "TEXA" not in selected_agents:
            send("ARIA", "🧪 Test senaryoları oluşturuluyor...")
            texa_task = f"Üretilen kod için test planı ve test kodları yaz:\n\n{user_prompt}"
            texa_result = {}
            texa_lock = threading.Lock()
            self._run_agent("TEXA", texa_task, workspace, context, texa_result, texa_lock)
            if texa_result:
                extra_results.update(texa_result)

        return extra_results

    def handle_callback(self, callback_data: str, chat_id: str, callback_query_id: str):
        """Telegram inline buton callback'lerini işle."""
        from telegram_comm import answer_callback

        if callback_data.startswith("redo:"):
            workspace_folder = callback_data[5:]
            answer_callback(callback_query_id, "🔄 Görev yeniden başlatılıyor...")
            # Workspace'den orijinal prompt'u oku
            import os
            from workspace import get_workspace_path, WORKSPACE_BASE
            ws_path = os.path.join(WORKSPACE_BASE, workspace_folder)
            prompt_file = os.path.join(ws_path, "prompt.txt")
            if os.path.exists(prompt_file):
                with open(prompt_file) as f:
                    original_prompt = f.read()
                threading.Thread(
                    target=self.handle,
                    args=(original_prompt,),
                    kwargs={"chat_id": chat_id},
                    daemon=True,
                ).start()

        elif callback_data.startswith("approve:"):
            workspace_folder = callback_data[8:]
            answer_callback(callback_query_id, "✅ Onaylandı!")
            send_raw("✅ Görev onaylandı ve hafızaya kaydedildi.", chat_id)

        elif callback_data.startswith("github:"):
            workspace_folder = callback_data[7:]
            answer_callback(callback_query_id, "🐙 GitHub'a gönderiliyor...")
            import os
            from workspace import WORKSPACE_BASE
            ws_path = os.path.join(WORKSPACE_BASE, workspace_folder)
            success, msg = push_workspace(ws_path, workspace_folder)
            send_raw(msg, chat_id)

    def handle_image(self, image_path: str, caption: str, chat_id: str):
        """Telegram'dan gelen görseli analiz et."""
        send("ARIA", f"🖼️ Görsel alındı, analiz ediyorum...", chat_id)
        prompt = caption or "Bu görseli analiz et ve ne gördüğünü açıkla."

        # MIRA veya ARIA'nın vision modeli ile analiz
        mira = self.agents.get("MIRA")
        if mira:
            analysis = mira.analyze_image(
                image_path,
                f"{prompt}\n\nUI/UX, tasarım veya teknik açıdan değerlendir."
            )
            send("MIRA", analysis, chat_id)
        else:
            send("ARIA", "Görsel analizi için MIRA hazır değil.", chat_id)

    def handle(self, user_prompt: str, chat_id: str = None):
        # Hafızadan bağlam al
        memory_ctx = get_context(user_prompt)

        send("ARIA", f"Görev alındı, analiz ediyorum...\n\n_{user_prompt[:150]}_", chat_id)

        # Hafıza bağlamı ile analiz
        think_prompt = f"Görev:\n{user_prompt}"
        if memory_ctx:
            think_prompt += f"\n\n{memory_ctx}"

        raw = self._think(think_prompt)

        plan = None
        try:
            match = re.search(r'\{[\s\S]+\}', raw)
            if match:
                plan = json.loads(match.group())
        except Exception:
            pass

        if not plan:
            plan = {
                "task_name": "genel-gorev",
                "analysis": "Görev analiz edildi.",
                "agents": ["NOVA", "SAGE"],
                "instructions": {"NOVA": user_prompt, "SAGE": user_prompt},
            }

        task_name = plan.get("task_name", "gorev")
        selected_agents = plan.get("agents", ["NOVA"])
        instructions = plan.get("instructions", {})

        send("ARIA", (
            f"📋 *Görev:* {task_name}\n"
            f"📝 {plan.get('analysis', '')}\n\n"
            f"👥 *Aktif ajanlar:* {', '.join(selected_agents)}"
        ), chat_id)

        workspace = create_workspace(task_name)
        write_file(workspace, "prompt.txt", user_prompt)
        folder_name = workspace.split("workspaces/")[-1]
        send("ARIA", f"📁 Çalışma klasörü: `workspaces/{folder_name}`", chat_id)

        # Ajanları çalıştır
        results = self._execute_agents(selected_agents, instructions, user_prompt, workspace)

        # Feedback loop: otomatik güvenlik + test review
        extra = self._feedback_loop(results, selected_agents, instructions, user_prompt, workspace)
        results.update(extra)

        # Özet
        summary_parts = []
        for agent_name, result in results.items():
            for k, v in result.items():
                if k not in ("file",) and isinstance(v, str) and len(v) > 50:
                    summary_parts.append(f"**{agent_name}:** {v[:300]}...")
                    break

        summary_prompt = (
            f"Görev: {user_prompt}\n\n"
            + "\n\n".join(summary_parts[:3])
            + "\n\nBu çalışmayı 3-4 cümleyle özetle."
        )
        summary = self._think(summary_prompt)
        summary = re.sub(r'\{[\s\S]*\}', '', summary).strip()

        update_status(workspace, "completed", list(results.keys()))

        # Hafızaya kaydet
        save_task(task_name, user_prompt, list(results.keys()), summary)

        files = list_files(workspace)
        file_list = "\n".join(f"• `{f}`" for f in files if f != "task.json")

        send("ARIA", (
            f"✅ *Görev tamamlandı!*\n\n"
            f"{summary}\n\n"
            f"📂 *Dosyalar:*\n{file_list}"
        ), chat_id)

        # Inline butonlar
        if chat_id:
            buttons = [
                {"text": "✅ Beğendim", "callback_data": f"approve:{folder_name}"},
                {"text": "🔄 Yeniden Yap", "callback_data": f"redo:{folder_name}"},
            ]
            if github_configured():
                buttons.append({"text": "🐙 GitHub'a Gönder", "callback_data": f"github:{folder_name}"})

            send_with_buttons("Ne yapmak istersin?", buttons, chat_id)

            # Dosyaları Telegram'a gönder
            for fname in files:
                if fname == "task.json":
                    continue
                fpath = f"{workspace}/{fname}"
                try:
                    send_file(fpath, caption=f"`{fname}`", chat_id=chat_id)
                except Exception:
                    pass
