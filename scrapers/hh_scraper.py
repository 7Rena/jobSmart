import httpx
import re
from bs4 import BeautifulSoup
from typing import List, Dict
import config

HH_SEARCH = "https://hh.ru/search/vacancy"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def fetch_hh_vacancies(
    extra_queries: list = None,
    salary_from: int = None,
    salary_only: bool = False,
) -> List[Dict]:
    results = []
    # If custom keywords set — use ONLY them, not default PM queries
    if extra_queries:
        queries = extra_queries
    else:
        queries = list(config.HH_SEARCH_QUERIES)

    for query in queries:
        params = {
            "text": query,
            "area": config.HH_AREA,
            "order_by": "publication_time",
            "search_field": "name",
            "per_page": 20,
        }
        if salary_from:
            params["salary"] = salary_from
        if salary_only:
            params["only_with_salary"] = "true"
        try:
            resp = httpx.get(HH_SEARCH, params=params, headers=HEADERS, timeout=15, follow_redirects=True)
            resp.raise_for_status()
            items = _parse_page(resp.text)
            results.extend(items)
            print(f"[hh.ru] '{query}': {len(items)} вакансий")
        except Exception as e:
            print(f"[hh.ru] Ошибка для '{query}': {e}")

    # Дедупликация по ID
    seen = set()
    unique = []
    for v in results:
        if v["source_id"] not in seen:
            seen.add(v["source_id"])
            unique.append(v)

    print(f"[hh.ru] Итого уникальных: {len(unique)}")
    return unique


def _parse_page(html: str) -> List[Dict]:
    soup = BeautifulSoup(html, "html.parser")
    vacancies = []

    # hh.ru использует data-qa атрибуты
    cards = soup.select("[data-qa='vacancy-serp__vacancy']")
    if not cards:
        # Fallback: ищем по классу
        cards = soup.select(".vacancy-serp-item")

    for card in cards:
        try:
            # Название и ссылка
            title_el = card.select_one("[data-qa='serp-item__title']") or card.select_one("a.bloko-link")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            url = title_el.get("href", "")
            if url and not url.startswith("http"):
                url = "https://hh.ru" + url

            # ID вакансии из URL
            vac_id = re.search(r"/vacancy/(\d+)", url)
            vac_id = vac_id.group(1) if vac_id else url[-10:]

            # Компания
            company_el = card.select_one("[data-qa='vacancy-serp__vacancy-employer']") or card.select_one(".vacancy-serp-item__meta-info-company")
            company = company_el.get_text(strip=True) if company_el else ""

            # Зарплата
            salary_el = card.select_one("[data-qa='vacancy-serp__vacancy-compensation']")
            salary = salary_el.get_text(strip=True) if salary_el else ""

            # Локация
            location_el = card.select_one("[data-qa='vacancy-serp__vacancy-address']")
            location = location_el.get_text(strip=True) if location_el else "Россия"

            # Формат (удалёнка и т.д.)
            schedule_el = card.select_one("[data-qa='vacancy-label-remote-work-schedule']")
            schedule = schedule_el.get_text(strip=True) if schedule_el else ""

            # Сниппет для AI
            snippet_els = card.select("[data-qa='vacancy-serp__vacancy_snippet_responsibility'], [data-qa='vacancy-serp__vacancy_snippet_requirement']")
            snippet = " ".join(el.get_text(" ", strip=True) for el in snippet_els)

            vacancies.append({
                "source_id": f"hh_{vac_id}",
                "title": title,
                "company": company,
                "url": url.split("?")[0],  # убираем UTM
                "salary": salary,
                "location": location,
                "schedule": schedule,
                "published": "",
                "source": "hh.ru",
                "raw_text": f"{title} | {company} | {snippet}",
            })
        except Exception:
            continue

    return vacancies
