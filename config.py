import os

# API Keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "bilaldurukan28-lang/cony-agent-team")

# Models
MODEL = "qwen/qwen3-32b"
VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"  # Groq vision model

# Desktop path
DESKTOP = os.path.expanduser("~/Desktop")
WORKSPACE_BASE = os.path.join(DESKTOP, "cony-agent-team", "workspaces")

# Agent names & emojis
AGENTS = {
    "ARIA":  {"emoji": "🧠", "role": "Master Team Leader"},
    "NOVA":  {"emoji": "🔍", "role": "Araştırmacı"},
    "LYRA":  {"emoji": "✍️",  "role": "İçerik Yazarı"},
    "VEGA":  {"emoji": "💻", "role": "Yazılım Geliştirici"},
    "SAGE":  {"emoji": "📊", "role": "Analist/Planlayıcı"},
    "FINN":  {"emoji": "🎨", "role": "Frontend Geliştirici"},
    "RIKU":  {"emoji": "⚙️",  "role": "Backend Geliştirici"},
    "ZARA":  {"emoji": "📱", "role": "Sosyal Medya Uzmanı"},
    "KIRA":  {"emoji": "🔒", "role": "Güvenlik Uzmanı"},
    "DARA":  {"emoji": "📈", "role": "Veri Bilimci"},
    "OTTO":  {"emoji": "🚀", "role": "DevOps Mühendisi"},
    "PLEX":  {"emoji": "🎯", "role": "Ürün Yöneticisi"},
    "ECHO":  {"emoji": "📧", "role": "Growth Hacker"},
    "MIRA":  {"emoji": "🖼️", "role": "UI/UX Tasarımcı"},
    "TEXA":  {"emoji": "🧪", "role": "QA Mühendisi"},
    "LEXA":  {"emoji": "⚖️",  "role": "Hukuk & Uyum Uzmanı"},
    "ORION": {"emoji": "🔍", "role": "SEO Uzmanı"},
    "KNOX":  {"emoji": "🎙️", "role": "Sunum & Pitch Uzmanı"},
}
