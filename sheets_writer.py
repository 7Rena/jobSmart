from google.oauth2 import service_account
from googleapiclient.discovery import build
from collections import Counter
from typing import List, Dict
import config

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

ANALYTICS_HEADERS = [
    "Навык/Требования/Задачи\n\nФормулировки из вакансий. Если есть повторы, то заносим в одну ячейку",
    "Частотность\n\nСортируем всю таблицу по убыванию этого показателя",
    "Оценка навыка",
    "Примеры по STAR",
]

SKILL_GRADES = [
    "3 — знаю отлично, много раз применял",
    "2 — знаю поверхностно, точечно применял",
    "1 — знаю теоретически, не применял",
    "0 — не знаю",
]


def _get_service():
    creds = service_account.Credentials.from_service_account_file(
        config.GOOGLE_CREDENTIALS_FILE, scopes=SCOPES
    )
    return build("sheets", "v4", credentials=creds)


def _get_next_vac_row(service) -> int:
    result = (
        service.spreadsheets()
        .values()
        .get(
            spreadsheetId=config.SPREADSHEET_ID,
            range=f"'{config.SHEET_VACANCIES}'!B{config.VACANCIES_DATA_START_ROW}:B",
        )
        .execute()
    )
    return config.VACANCIES_DATA_START_ROW + len(result.get("values", []))


def _get_sheet_id(service, sheet_name: str) -> int:
    meta = service.spreadsheets().get(spreadsheetId=config.SPREADSHEET_ID).execute()
    for s in meta["sheets"]:
        if s["properties"]["title"] == sheet_name:
            return s["properties"]["sheetId"]
    return 0


def _group_skills(vacancies: List[Dict]) -> List[List]:
    """Group similar skills using Claude, return sorted rows."""
    import anthropic, json

    # Collect all raw skills with counts
    counter = Counter()
    for v in vacancies:
        for skill in v.get("skills", []):
            if skill and len(skill) > 2:
                counter[skill.strip().lower()] += 1

    if not counter:
        return []

    # Build input for Claude
    skills_text = "\n".join(f"- {skill} ({count})" for skill, count in counter.most_common(80))

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=3000,
        messages=[{
            "role": "user",
            "content": f"""Сгруппируй похожие навыки из вакансий и оцени каждую группу для кандидата.

РЕЗЮМЕ КАНДИДАТА:
{config.RESUME}

ШКАЛА ОЦЕНКИ:
- "3 — знаю отлично, много раз применял" — есть в опыте/стеке
- "2 — знаю поверхностно, точечно применял" — смежное, частично знаком
- "1 — знаю в теории" — слышал, не применял
- "0 — не знаю" — нет в опыте

ЗАДАЧА:
1. Сгруппируй похожие навыки. Формат: "основное название (вариация1 / вариация2)"
2. Частотность = сумма частот всех вариаций в группе
3. Оцени каждую группу по шкале выше относительно резюме

Верни ТОЛЬКО JSON массив без markdown:
[{{"skill": "...", "freq": N, "grade": "3 — знаю отлично, много раз применял"}}, ...]
Сортируй по freq убыванию.

Навыки из вакансий:
{skills_text}"""
        }]
    )

    text = resp.content[0].text.strip()
    if text.startswith("```"):
        text = text.split("```")[1].lstrip("json").strip()

    try:
        groups = json.loads(text)
        return [[g["skill"], g["freq"], g.get("grade", ""), "нет"]
                for g in groups if g.get("skill")]
    except Exception as e:
        print(f"[Skills] Parse error: {e}")
        return [[skill, count, "", "нет"] for skill, count in counter.most_common()]


def _add_dropdown_validation(service, sheet_id: int, num_rows: int):
    """Add dropdown to Оценка навыка column (C) in Аналитика."""
    service.spreadsheets().batchUpdate(
        spreadsheetId=config.SPREADSHEET_ID,
        body={"requests": [{
            "setDataValidation": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": 1,
                    "endRowIndex": num_rows + 1,
                    "startColumnIndex": 2,
                    "endColumnIndex": 3,
                },
                "rule": {
                    "condition": {
                        "type": "ONE_OF_LIST",
                        "values": [{"userEnteredValue": v} for v in SKILL_GRADES],
                    },
                    "showCustomUi": True,
                    "strict": False,
                }
            }
        }]}
    ).execute()


def _generate_cover_letters(vacancies: List[Dict]) -> Dict[int, str]:
    """Сопроводительные письма под каждую вакансию (Sonnet 4.6), батчами по 6.
    Возвращает {индекс в списке: текст письма}."""
    import anthropic, json, re
    if not vacancies:
        return {}
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    letters: Dict[int, str] = {}
    B = 6
    for start in range(0, len(vacancies), B):
        batch = list(enumerate(vacancies))[start:start + B]
        vb = "\n".join(
            f'{idx}. Должность: {v.get("title","")} | Компания: {v.get("company","")} | Суть: {(v.get("key_task","") or "")[:200]}'
            for idx, v in batch
        )
        prompt = f"""Ты — сильный HR и копирайтер. Напиши персональное сопроводительное письмо под КАЖДУЮ вакансию от лица кандидата.

РЕЗЮМЕ:
{config.RESUME}

ТРЕБОВАНИЯ: 4-6 предложений, живой человеческий тон, без канцелярита и клише; обращение под компанию/роль; 1-2 релевантных факта именно под ЭТУ вакансию (AI-автоматизация, LLM/GPT-4 API, агенты, интеграции, e-commerce + цифры); мягкий призыв к диалогу в конце. На русском, от первого лица, без markdown.

ВАКАНСИИ:
{vb}

Верни СТРОГО JSON-массив: [{{"i": N, "letter": "..."}}]. Только JSON."""
        try:
            r = client.messages.create(model="claude-sonnet-4-6", max_tokens=4000,
                                       messages=[{"role": "user", "content": prompt}])
            t = r.content[0].text.strip()
            if t.startswith("```"):
                t = t.split("```")[1]
                if t.startswith("json"):
                    t = t[4:]
            for o in json.loads(re.search(r"\[.*\]", t, re.S).group(0)):
                letters[int(o["i"])] = o["letter"].strip()
        except Exception as e:
            print(f"[CoverLetter] батч {start // B + 1} ошибка: {e}")
    return letters


def write_vacancies(vacancies: List[Dict]):
    if not vacancies:
        print("[Sheets] No vacancies to write")
        return

    service = _get_service()

    # --- Дедупликация: пропускаем вакансии, уже записанные в таблицу ---
    existing_rows = service.spreadsheets().values().get(
        spreadsheetId=config.SPREADSHEET_ID,
        range=f"'{config.SHEET_VACANCIES}'!B{config.VACANCIES_DATA_START_ROW}:G",
    ).execute().get("values", [])
    seen_keys = set()
    for er in existing_rows:
        title = (er[0] if len(er) > 0 else "").strip().lower()
        comp = (er[1] if len(er) > 1 else "").strip().lower()
        url = (er[5] if len(er) > 5 else "").strip()
        if title:
            seen_keys.add(url or (title + "|" + comp))

    fresh = []
    for v in vacancies:
        title = (v.get("title", "") or "").strip().lower()
        comp = (v.get("company", "") or "").strip().lower()
        url = (v.get("url", "") or "").strip()
        key = url or (title + "|" + comp)
        if not title or key in seen_keys:
            continue
        seen_keys.add(key)
        fresh.append(v)

    skipped = len(vacancies) - len(fresh)
    if skipped:
        print(f"[Sheets] Пропущено дублей: {skipped}")
    vacancies = fresh
    if not vacancies:
        print("[Sheets] Все вакансии уже в таблице — новых нет")
        return

    # --- Сопроводительные письма (Sonnet 4.6) под каждую новую вакансию ---
    print("[Sheets] Пишу сопроводительные письма (Sonnet)...")
    letters = _generate_cover_letters(vacancies)

    # --- Вакансии tab ---
    next_vac_row = _get_next_vac_row(service)
    vac_rows = []

    for i, v in enumerate(vacancies):
        num = next_vac_row - config.VACANCIES_DATA_START_ROW + 1 + i
        vac_rows.append([
            num,
            v.get("title", ""),
            v.get("company", ""),
            v.get("grade", ""),
            v.get("industry", ""),
            v.get("location", ""),
            v.get("url", ""),
            v.get("key_task", ""),
            letters.get(i, ""),
        ])

    service.spreadsheets().values().update(
        spreadsheetId=config.SPREADSHEET_ID,
        range=f"'{config.SHEET_VACANCIES}'!A{next_vac_row}",
        valueInputOption="RAW",
        body={"values": vac_rows},
    ).execute()
    print(f"[Sheets] {len(vac_rows)} вакансий → '{config.SHEET_VACANCIES}' (с строки {next_vac_row})")

    # заголовок колонки I + оформление (идемпотентно)
    try:
        service.spreadsheets().values().update(
            spreadsheetId=config.SPREADSHEET_ID,
            range=f"'{config.SHEET_VACANCIES}'!I6",
            valueInputOption="RAW",
            body={"values": [["Сопроводительное письмо (HR)"]]},
        ).execute()
        gid = _get_sheet_id(service, config.SHEET_VACANCIES)
        service.spreadsheets().batchUpdate(spreadsheetId=config.SPREADSHEET_ID, body={"requests": [
            {"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "COLUMNS", "startIndex": 8, "endIndex": 9}, "properties": {"pixelSize": 480}, "fields": "pixelSize"}},
            {"repeatCell": {"range": {"sheetId": gid, "startRowIndex": config.VACANCIES_DATA_START_ROW - 1, "endRowIndex": next_vac_row - 1 + len(vac_rows), "startColumnIndex": 8, "endColumnIndex": 9}, "cell": {"userEnteredFormat": {"wrapStrategy": "WRAP", "verticalAlignment": "TOP"}}, "fields": "userEnteredFormat(wrapStrategy,verticalAlignment)"}},
            {"repeatCell": {"range": {"sheetId": gid, "startRowIndex": 5, "endRowIndex": 6, "startColumnIndex": 8, "endColumnIndex": 9}, "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}}, "fields": "userEnteredFormat.textFormat"}},
        ]}).execute()
    except Exception as e:
        print(f"[Sheets] Оформление колонки писем: {e}")

    # --- Аналитика tab: merge new skills with existing ---
    print("[Sheets] Группирую навыки через Claude...")
    new_skill_rows = _group_skills(vacancies)

    # Read existing analytics (skip header row, preserve user's grades/STAR)
    existing = service.spreadsheets().values().get(
        spreadsheetId=config.SPREADSHEET_ID,
        range=f"'{config.SHEET_ANALYTICS}'!A2:D",
    ).execute().get("values", [])

    # Merge: update frequency for existing skills, append new ones
    existing_map = {}
    for row in existing:
        if row and row[0]:
            skill = row[0]
            freq = int(row[1]) if len(row) > 1 and str(row[1]).isdigit() else 0
            grade = row[2] if len(row) > 2 else ""
            star = row[3] if len(row) > 3 else "нет"
            existing_map[skill] = [skill, freq, grade, star]

    for row in new_skill_rows:
        skill, freq = row[0], row[1]
        if skill in existing_map:
            existing_map[skill][1] += freq  # increment frequency
        else:
            existing_map[skill] = row

    # Sort by frequency descending
    merged = sorted(existing_map.values(), key=lambda r: r[1], reverse=True)

    service.spreadsheets().values().clear(
        spreadsheetId=config.SPREADSHEET_ID,
        range=f"'{config.SHEET_ANALYTICS}'!A:Z",
    ).execute()

    service.spreadsheets().values().update(
        spreadsheetId=config.SPREADSHEET_ID,
        range=f"'{config.SHEET_ANALYTICS}'!A1",
        valueInputOption="RAW",
        body={"values": [ANALYTICS_HEADERS] + merged},
    ).execute()

    if merged:
        sheet_id = _get_sheet_id(service, config.SHEET_ANALYTICS)
        _add_dropdown_validation(service, sheet_id, len(merged))

    print(f"[Sheets] {len(merged)} навыков → '{config.SHEET_ANALYTICS}' (накоплено)")
