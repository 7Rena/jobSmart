import httpx
from datetime import datetime, timedelta
from typing import List, Dict
import config

HH_API = "https://api.hh.ru/vacancies"
HEADERS = {"User-Agent": "JobSearchAgent/1.0 (job-search-bot@example.com)"}


def fetch_hh_vacancies() -> List[Dict]:
    results = []
    date_from = (datetime.now() - timedelta(days=config.MAX_VACANCY_AGE_DAYS)).strftime(
        "%Y-%m-%dT00:00:00"
    )

    for query in config.HH_SEARCH_QUERIES:
        params = {
            "text": query,
            "area": config.HH_AREA,
            "date_from": date_from,
            "per_page": 20,
            "order_by": "publication_time",
            "only_with_salary": False,
        }
        try:
            resp = httpx.get(HH_API, params=params, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            items = resp.json().get("items", [])
            for item in items:
                results.append(_parse_item(item))
        except Exception as e:
            print(f"[hh.ru] Error for query '{query}': {e}")

    # Deduplicate by vacancy ID
    seen = set()
    unique = []
    for v in results:
        if v["source_id"] not in seen:
            seen.add(v["source_id"])
            unique.append(v)

    print(f"[hh.ru] Found {len(unique)} unique vacancies")
    return unique


def _parse_item(item: dict) -> dict:
    salary = item.get("salary")
    salary_str = ""
    if salary:
        lo = salary.get("from") or ""
        hi = salary.get("to") or ""
        curr = salary.get("currency", "RUB")
        if lo and hi:
            salary_str = f"{lo}–{hi} {curr}"
        elif lo:
            salary_str = f"от {lo} {curr}"
        elif hi:
            salary_str = f"до {hi} {curr}"

    schedule = item.get("schedule", {}).get("name", "")
    area = item.get("area", {}).get("name", "Россия")
    employer = item.get("employer", {}).get("name", "")
    published = item.get("published_at", "")[:10]

    return {
        "source_id": f"hh_{item['id']}",
        "title": item.get("name", ""),
        "company": employer,
        "url": item.get("alternate_url", ""),
        "salary": salary_str,
        "location": area,
        "schedule": schedule,
        "published": published,
        "source": "hh.ru",
        "raw_text": f"{item.get('name', '')} | {employer} | {item.get('snippet', {}).get('requirement', '')} {item.get('snippet', {}).get('responsibility', '')}",
    }
