"""
Дополнительные источники вакансий:
career.habr.com, getmatch.ru, superjob.ru, zarplata.ru,
github.careers, gorodrabot.ru, talent-move.ru, gdtalents.com
"""
import httpx
import re
from bs4 import BeautifulSoup
from typing import List, Dict

H = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9",
}

PM_QUERIES = ["AI интегратор", "внедрение AI", "AI автоматизация", "prompt engineer", "AI ассистент"]


def _generic_extract(html: str, base: str, prefix: str, source: str, link_pat: str = "vacancy|job") -> List[Dict]:
    """Universal: find vacancy links by pattern, use anchor text as title."""
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for a in soup.select("a"):
        href = a.get("href", "")
        if not href or not re.search(link_pat, href, re.I):
            continue
        url = href if href.startswith("http") else f"{base}{href}"
        title = a.get_text(" ", strip=True)[:160]
        if len(title) < 8:
            continue
        # Extract last numeric/slug segment as id
        m = re.search(r"/([\w\-]{4,})/?$", url.split("?")[0])
        vac_id = m.group(1) if m else url[-12:]
        out.append({
            "source_id": f"{prefix}_{vac_id}",
            "title": title,
            "company": "",
            "url": url.split("?")[0],
            "salary": "",
            "location": "Россия",
            "schedule": "",
            "published": "",
            "source": source,
            "raw_text": title,
        })
    # Dedupe
    seen = set(); uniq = []
    for v in out:
        if v["source_id"] not in seen:
            seen.add(v["source_id"]); uniq.append(v)
    return uniq


def _fetch(name: str, url: str, prefix: str, source: str, link_pat: str, base: str = "") -> List[Dict]:
    try:
        r = httpx.get(url, headers=H, timeout=15, follow_redirects=True, verify=False)
        if r.status_code != 200:
            print(f"[{name}] {r.status_code}")
            return []
        items = _generic_extract(r.text, base, prefix, source, link_pat)
        print(f"[{name}] {len(items)}")
        return items
    except Exception as e:
        print(f"[{name}] {str(e)[:60]}")
        return []


def fetch_habr_career() -> List[Dict]:
    results = []
    for q in PM_QUERIES:
        results += _fetch(
            "habr_career", f"https://career.habr.com/vacancies?q={q}&remote=true",
            "habr", "habr.career", r"/vacancies/\d+", "https://career.habr.com",
        )
    seen = set(); uniq = []
    for v in results:
        if v["source_id"] not in seen:
            seen.add(v["source_id"]); uniq.append(v)
    return uniq


def fetch_getmatch() -> List[Dict]:
    return _fetch(
        "getmatch", "https://getmatch.ru/vacancies?q=product",
        "gm", "getmatch", r"/vacancies/[\w\-]+", "https://getmatch.ru",
    )


def fetch_superjob() -> List[Dict]:
    results = []
    for q in PM_QUERIES:
        results += _fetch(
            "superjob", f"https://www.superjob.ru/vacancy/search/?keywords={q}&place_of_work=12",
            "sj", "superjob", r"/vakansii/[\w\-]+-\d+\.html", "https://www.superjob.ru",
        )
    seen = set(); uniq = []
    for v in results:
        if v["source_id"] not in seen:
            seen.add(v["source_id"]); uniq.append(v)
    return uniq


def fetch_zarplata() -> List[Dict]:
    return _fetch(
        "zarplata", "https://www.zarplata.ru/vacancy?q=product+manager",
        "zp", "zarplata", r"/vacancy/\d+", "https://www.zarplata.ru",
    )


def fetch_github_careers() -> List[Dict]:
    return _fetch(
        "github.careers", "https://github.careers/jobs",
        "gh", "github.careers", r"/jobs/\d+", "https://github.careers",
    )


def fetch_gorodrabot() -> List[Dict]:
    return _fetch(
        "gorodrabot", "https://gorodrabot.ru/?q=product+manager",
        "gr", "gorodrabot", r"/vacancy/\d+", "https://gorodrabot.ru",
    )


def fetch_talent_move() -> List[Dict]:
    return _fetch(
        "talent-move", "https://talent-move.ru/jobs",
        "tm", "talent-move", r"/job/[\w\-]+", "https://talent-move.ru",
    )


def fetch_gdtalents() -> List[Dict]:
    return _fetch(
        "gdtalents", "https://www.gdtalents.com/jobs",
        "gd", "gdtalents", r"/jobs?/[\w\-]+", "https://www.gdtalents.com",
    )


def fetch_more_sources() -> List[Dict]:
    return (
        fetch_habr_career()
        + fetch_getmatch()
        + fetch_superjob()
        + fetch_zarplata()
        + fetch_github_careers()
        + fetch_gorodrabot()
        + fetch_talent_move()
        + fetch_gdtalents()
    )
