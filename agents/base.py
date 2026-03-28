import re
import base64
from groq import Groq
from config import GROQ_API_KEY, MODEL, VISION_MODEL
from telegram_comm import send


class BaseAgent:
    def __init__(self, name: str, system_prompt: str):
        self.name = name
        self.client = Groq(api_key=GROQ_API_KEY)
        self.system_prompt = system_prompt

    def think(self, prompt: str, context: str = "") -> str:
        """Run the agent's LLM and return the response."""
        messages = [{"role": "system", "content": self.system_prompt + "\n/no_think"}]
        if context:
            messages.append({"role": "user", "content": f"Bağlam:\n{context}"})
        messages.append({"role": "user", "content": prompt})

        response = self.client.chat.completions.create(
            model=MODEL,
            messages=messages,
            max_tokens=2000,
            temperature=0.7,
        )
        raw = response.choices[0].message.content or ""
        raw = re.sub(r'<think>[\s\S]*?</think>', '', raw).strip()
        return raw

    def analyze_image(self, image_path: str, prompt: str) -> str:
        """Görsel analizi yap (vision model)."""
        try:
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            # Dosya uzantısından mime type belirle
            ext = image_path.lower().split(".")[-1]
            mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg",
                    "png": "image/png", "webp": "image/webp"}.get(ext, "image/jpeg")

            response = self.client.chat.completions.create(
                model=VISION_MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": self.system_prompt + "\n\n" + prompt},
                        {"type": "image_url", "image_url": {
                            "url": f"data:{mime};base64,{image_data}"
                        }},
                    ],
                }],
                max_tokens=1500,
            )
            raw = response.choices[0].message.content or ""
            return re.sub(r'<think>[\s\S]*?</think>', '', raw).strip()
        except Exception as e:
            return f"Görsel analiz hatası: {e}"

    def report(self, message: str, chat_id: str = None):
        """Send a Telegram message as this agent."""
        send(self.name, message, chat_id)

    def run(self, task: str, workspace: str, context: dict = None) -> dict:
        raise NotImplementedError
