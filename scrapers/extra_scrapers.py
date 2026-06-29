"""careerspace.app + geekjob.ru + youngjunior.ru — HTML scrapers."""
import httpx
import re
from bs4 import BeautifulSoup
from typing import List, Dict

H = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9",
}

# ── careerspace.app ──────────────────────────────────────────

def fetch_careerspace() -> List[Dict]:
    try:
        r = httpx.get("https://careerspace.app/jobs", headers=H, timeout=15, verify=False)
        if r.status_code != 200:
            return []
        soup = BeautifulSoup(r.text, "html.parser")
        results = []
        # Cards usually link to /job/<id>
        for a in soup.select("a[href*='/job/']"):
            href = a.get("href", "")
            url = href if href.startswith("http") else f"https://careerspace.app{href}"
            vac_id = re.search(r"/job/(\d+)", url)
            vac_id = vac_id.group(1) if vac_id else url[-10:]
            title = a.get_text(" ", strip=True)[:150]
            if not title or len(title) < 5:
                continue
            results.append({
                "source_id": f"cs_{vac_id}",
                "title": title,
                "company": "",
                "url": url,
                "salary": "",
                "location": "Россия",
                "schedule": "",
                "published": "",
                "source": "careerspace",
                "raw_text": title,
            })
        # Dedupe by id
        seen = set(); uniq = []
        for v in results:
            if v["source_id"] not in seen:
                seen.add(v["source_id"]); uniq.append(v)
        print(f"[careerspace] {len(uniq)}")
        return uniq
    except Exception as e:
        print(f"[careerspace] {e}")
        return []


# ── geekjob.ru ───────────────────────────────────────────────

def fetch_geekjob() -> List[Dict]:
    queries = ["product manager", "product owner", "продакт", "junior pm"]
    results = []
    for q in queries:
        try:
            r = httpx.get(
                "https://geekjob.ru/vacancies",
                params={"qs": q, "remote": "1"},
                headers=H, timeout=15, verify=False,
            )
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "html.parser")
            for card in soup.select(".vacancy"):
                title_el = card.select_one(".title a") or card.select_one("a")
                if not title_el:
                    continue
                title = title_el.get_text(strip=True)
                href = title_el.get("href", "")
                url = href if href.startswith("http") else f"https://geekjob.ru{href}"
                vac_id = re.search(r"/vacancy/([\w\-]+)", url)
                vac_id = vac_id.group(1) if vac_id else url[-12:]
                company_el = card.select_one(".company") or card.select_one(".employer")
                company = company_el.get_text(strip=True) if company_el else ""
                salary_el = card.select_one(".salary")
                salary = salary_el.get_text(strip=True) if salary_el else ""
                results.append({
                    "source_id": f"gj_{vac_id}",
                    "title": title,
                    "company": company,
                    "url": url,
                    "salary": salary,
                    "location": "Россия",
                    "schedule": "Удалённо",
                    "published": "",
                    "source": "geekjob",
                    "raw_text": f"{title} | {company}",
                })
        except Exception as e:
            print(f"[geekjob] '{q}': {e}")
    seen = set(); uniq = []
    for v in results:
        if v["source_id"] not in seen:
            seen.add(v["source_id"]); uniq.append(v)
    print(f"[geekjob] {len(uniq)}")
    return uniq


# ── youngjunior.ru ───────────────────────────────────────────

def fetch_youngjunior() -> List[Dict]:
    paths = [
        "/product/jobs?internship=true",
        "/product/jobs",
        "/analytics/jobs?internship=true",
    ]
    results = []
    for path in paths:
        try:
            r = httpx.get(f"https://youngjunior.ru{path}", headers=H, timeout=15, verify=False)
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.select("a[href*='/vacancy/'], a[href*='/job/']"):
                href = a.get("href", "")
                url = href if href.startswith("http") else f"https://youngjunior.ru{href}"
                vac_id = re.search(r"/(?:vacancy|job)/([\w\-]+)", url)
                vac_id = vac_id.group(1) if vac_id else url[-12:]
                title = a.get_text(" ", strip=True)[:150]
                if not title or len(title) < 5:
                    continue
                results.append({
                    "source_id": f"yj_{vac_id}",
                    "title": title,
                    "company": "",
                    "url": url,
                    "salary": "",
                    "location": "Россия",
                    "schedule": "",
                    "published": "",
                    "source": "youngjunior",
                    "raw_text": title,
                })
        except Exception as e:
            print(f"[youngjunior] '{path}': {e}")
    seen = set(); uniq = []
    for v in results:
        if v["source_id"] not in seen:
            seen.add(v["source_id"]); uniq.append(v)
    print(f"[youngjunior] {len(uniq)}")
    return uniq


def fetch_extra_vacancies() -> List[Dict]:
    return fetch_careerspace() + fetch_geekjob() + fetch_youngjunior()
