import httpx
import re
from bs4 import BeautifulSoup
from typing import List, Dict
import config

LINKEDIN_GUEST = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}

# LinkedIn geoId codes
GEO_RUSSIA = "101728296"
GEO_REMOTE = "92000000"   # Worldwide for filter f_WT=2


def fetch_linkedin_vacancies() -> List[Dict]:
    results = []
    for query in config.LINKEDIN_QUERIES:
        params = {
            "keywords": query,
            "geoId": GEO_RUSSIA,
            "f_WT": "2",       # 2 = Remote only
            "f_TPR": "r2592000",  # 30 days
            "start": 0,
        }
        try:
            resp = httpx.get(LINKEDIN_GUEST, params=params, headers=HEADERS, timeout=20, follow_redirects=True)
            if resp.status_code != 200:
                print(f"[LinkedIn] '{query}': status {resp.status_code}")
                continue
            items = _parse(resp.text)
            results.extend(items)
            print(f"[LinkedIn] '{query}': {len(items)}")
        except Exception as e:
            print(f"[LinkedIn] Error for '{query}': {e}")

    # Deduplicate
    seen = set()
    unique = []
    for v in results:
        if v["source_id"] not in seen:
            seen.add(v["source_id"])
            unique.append(v)

    print(f"[LinkedIn] Итого уникальных: {len(unique)}")
    return unique


def _parse(html: str) -> List[Dict]:
    soup = BeautifulSoup(html, "html.parser")
    vacancies = []

    for li in soup.select("li"):
        try:
            title_el = li.select_one("h3.base-search-card__title")
            company_el = li.select_one("h4.base-search-card__subtitle a") or li.select_one("h4.base-search-card__subtitle")
            location_el = li.select_one(".job-search-card__location")
            link_el = li.select_one("a.base-card__full-link")

            if not title_el or not link_el:
                continue

            title = title_el.get_text(strip=True)
            company = company_el.get_text(strip=True) if company_el else ""
            location = location_el.get_text(strip=True) if location_el else "Россия"
            url = link_el.get("href", "").split("?")[0]

            # Extract ID
            m = re.search(r"-(\d+)/?$", url)
            vac_id = m.group(1) if m else url[-12:]

            vacancies.append({
                "source_id": f"li_{vac_id}",
                "title": title,
                "company": company,
                "url": url,
                "salary": "",
                "location": location,
                "schedule": "Удалённо",
                "published": "",
                "source": "LinkedIn",
                "raw_text": f"{title} | {company} | {location}",
            })
        except Exception:
            continue

    return vacancies
