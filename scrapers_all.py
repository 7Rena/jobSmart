"""Объединяет все скраперы — параллельный сбор и пре-фильтр."""
import asyncio
from scrapers.hh_scraper import fetch_hh_vacancies
from scrapers.tg_scraper import fetch_tg_vacancies
from scrapers.linkedin_scraper import fetch_linkedin_vacancies
from scrapers.extra_scrapers import fetch_careerspace, fetch_geekjob, fetch_youngjunior
from scrapers.more_sources import (
    fetch_habr_career, fetch_getmatch, fetch_superjob, fetch_zarplata,
    fetch_github_careers, fetch_gorodrabot, fetch_talent_move, fetch_gdtalents,
)

SCRAPERS = [
    fetch_hh_vacancies, fetch_tg_vacancies, fetch_linkedin_vacancies,
    fetch_careerspace, fetch_geekjob, fetch_youngjunior,
    fetch_habr_career, fetch_getmatch, fetch_superjob, fetch_zarplata,
    fetch_github_careers, fetch_gorodrabot, fetch_talent_move, fetch_gdtalents,
]

# Ключевые слова под AI Engineer (имя переменной оставлено для совместимости)
_PM_KEYWORDS = [
    "ai", "искусственн", "ml", "machine learning", "llm", "gpt", "chatgpt",
    "gemini", "claude", "нейросет", "нейронн", "engineer", "инженер",
    "разработчик", "developer", "программист", "python", "питон",
    "prompt", "промпт", "rag", "langchain", "agent", "агент",
    "чат-бот", "чатбот", "chatbot", "автоматизац", "automation",
    "data scientist", "data science", "генеративн", "genai",
    "вакансия", "стажёр", "intern", "junior", "джуниор",
]
_REJECT_KEYWORDS = [
    "водитель", "driver", "бухгалтер", "accountant", "врач", "nurse",
    "повар", "cook", "охранник", "security", "грузчик", "слесарь",
    "электрик", "сварщик", "токарь", "монтажник",
    "менеджер по продажам", "sales manager", "рекрутер", "recruiter",
]


def _prefilter(vacancies: list) -> list:
    result = []
    for v in vacancies:
        title = v.get("title", "").lower()
        raw = v.get("raw_text", "").lower()
        combined = title + " " + raw[:300]
        if any(kw in combined for kw in _REJECT_KEYWORDS):
            continue
        if any(kw in combined for kw in _PM_KEYWORDS):
            result.append(v)
    return result if result else vacancies


async def _scrape_all_parallel(loop) -> list:
    """Run all scrapers in parallel, dedupe."""
    results = await asyncio.gather(
        *[loop.run_in_executor(None, fn) for fn in SCRAPERS],
        return_exceptions=True,
    )
    combined = []
    for r in results:
        if isinstance(r, list):
            combined.extend(r)
    seen = set(); uniq = []
    for v in combined:
        sid = v.get("source_id")
        if sid and sid not in seen:
            seen.add(sid); uniq.append(v)
    print(f"[Scrape] {len(uniq)} уникальных")
    return uniq
