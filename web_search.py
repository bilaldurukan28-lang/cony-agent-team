"""
Web arama modülü — DuckDuckGo HTML scraping ile gelişmiş arama
"""
import re
import requests
from typing import List, Dict


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
}


def search(query: str, max_results: int = 6) -> List[Dict]:
    """DuckDuckGo HTML ile arama yap."""
    results = []

    # 1. DuckDuckGo Instant Answer API
    try:
        resp = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": 1, "no_redirect": 1},
            headers=HEADERS,
            timeout=8,
        )
        data = resp.json()

        if data.get("Abstract"):
            results.append({
                "title": data.get("Heading", query),
                "snippet": data["Abstract"],
                "url": data.get("AbstractURL", ""),
                "source": "DDG Abstract",
            })

        for topic in data.get("RelatedTopics", []):
            if isinstance(topic, dict) and topic.get("Text"):
                results.append({
                    "title": topic.get("Text", "")[:100],
                    "snippet": topic.get("Text", ""),
                    "url": topic.get("FirstURL", ""),
                    "source": "DDG Topic",
                })
            if len(results) >= max_results:
                break

    except Exception:
        pass

    # 2. DuckDuckGo HTML arama (daha fazla sonuç için)
    if len(results) < max_results:
        try:
            resp = requests.post(
                "https://html.duckduckgo.com/html/",
                data={"q": query, "b": "", "kl": "tr-tr"},
                headers=HEADERS,
                timeout=10,
            )
            # Snippet'leri çek
            snippets = re.findall(
                r'class="result__snippet"[^>]*>(.*?)</a>',
                resp.text, re.DOTALL
            )
            titles = re.findall(
                r'class="result__a"[^>]*>(.*?)</a>',
                resp.text, re.DOTALL
            )
            urls = re.findall(
                r'uddg=(https?[^&"]+)',
                resp.text
            )

            for i, snippet in enumerate(snippets[:max_results - len(results)]):
                clean = re.sub(r'<[^>]+>', '', snippet).strip()
                title = re.sub(r'<[^>]+>', '', titles[i]).strip() if i < len(titles) else ""
                url = requests.utils.unquote(urls[i]) if i < len(urls) else ""
                if clean:
                    results.append({
                        "title": title[:120],
                        "snippet": clean[:300],
                        "url": url,
                        "source": "DDG HTML",
                    })
        except Exception:
            pass

    return results[:max_results]


def search_summary(query: str, max_results: int = 5) -> str:
    """Arama sonuçlarını okunabilir metin olarak döndür."""
    results = search(query, max_results=max_results)
    if not results:
        return ""

    lines = [f"🌐 Web araması: '{query[:80]}'\n"]
    for i, r in enumerate(results, 1):
        title = r.get("title", "").strip()
        snippet = r.get("snippet", "").strip()
        url = r.get("url", "").strip()

        if title:
            lines.append(f"{i}. **{title}**")
        if snippet and snippet != title:
            lines.append(f"   {snippet[:250]}")
        if url:
            lines.append(f"   {url[:80]}")

    return "\n".join(lines)


def fetch_page(url: str, max_chars: int = 3000) -> str:
    """Bir sayfanın metin içeriğini çek."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        text = re.sub(r'<style[^>]*>.*?</style>', '', resp.text, flags=re.DOTALL)
        text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text[:max_chars]
    except Exception:
        return ""
