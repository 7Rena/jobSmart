import httpx
import re
from datetime import datetime
from typing import List, Dict
from bs4 import BeautifulSoup
import config

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
}

VACANCY_KEYWORDS = [
    "product manager", "продакт", "pm ", " pm,", "вакансия", "ищем", "нужен",
    "junior pm", "jpm", "product owner", "po ", "менеджер продукта",
]


def fetch_tg_vacancies() -> List[Dict]:
    results = []
    for channel in config.TG_CHANNELS:
        try:
            posts = _scrape_channel(channel)
            results.extend(posts)
        except Exception as e:
            print(f"[TG] Error scraping @{channel}: {e}")
    print(f"[TG] Found {len(results)} posts across {len(config.TG_CHANNELS)} channels")
    return results


def _scrape_channel(channel: str) -> List[Dict]:
    url = f"https://t.me/s/{channel}"
    resp = httpx.get(url, headers=HEADERS, timeout=15, follow_redirects=True)
    if resp.status_code != 200:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    messages = soup.select(".tgme_widget_message")

    posts = []
    for msg in messages:
        text_el = msg.select_one(".tgme_widget_message_text")
        if not text_el:
            continue
        text = text_el.get_text("\n", strip=True)

        # Filter: only posts with vacancy-related keywords
        if not _is_vacancy(text):
            continue

        # Extract message ID
        msg_url_el = msg.select_one("a.tgme_widget_message_date")
        msg_url = msg_url_el["href"] if msg_url_el else f"https://t.me/{channel}"

        # Extract date
        time_el = msg.select_one("time")
        published = ""
        if time_el and time_el.get("datetime"):
            published = time_el["datetime"][:10]

        # Try to extract company/title from first lines
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        title = lines[0][:120] if lines else text[:120]

        posts.append({
            "source_id": f"tg_{channel}_{msg_url.split('/')[-1]}",
            "title": title,
            "company": "",
            "url": msg_url,
            "salary": _extract_salary(text),
            "location": _extract_location(text),
            "schedule": _extract_schedule(text),
            "published": published,
            "source": f"TG @{channel}",
            "raw_text": text[:2000],
        })

    return posts


def _is_vacancy(text: str) -> bool:
    lower = text.lower()
    return any(kw in lower for kw in VACANCY_KEYWORDS)


def _extract_salary(text: str) -> str:
    patterns = [
        r"(\d[\d\s]*[–\-]\s*\d[\d\s]*)\s*(₽|руб|RUB|\$|USD)",
        r"(от\s+\d[\d\s]*)\s*(₽|руб|RUB|\$|USD)",
        r"(\d[\d\s]*)\s*(₽|руб|RUB|\$|USD)\s*/мес",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(0).strip()
    return ""


def _extract_location(text: str) -> str:
    if any(w in text.lower() for w in ["удалённо", "remote", "удалено", "дистанционно"]):
        return "Удалённо"
    if "москва" in text.lower():
        return "Москва"
    if "питер" in text.lower() or "санкт" in text.lower():
        return "Санкт-Петербург"
    return "Россия"


def _extract_schedule(text: str) -> str:
    lower = text.lower()
    if "удалённо" in lower or "remote" in lower or "удаленно" in lower:
        return "Удалённо"
    if "гибрид" in lower or "hybrid" in lower:
        return "Гибрид"
    if "офис" in lower:
        return "Офис"
    return ""
