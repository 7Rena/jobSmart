#!/usr/bin/env python3
"""
Полный анализ:
1. Сбор со всех 14 источников параллельно
2. AI-фильтр по профилю
3. Запись топ-25 в таблицу (Вакансии + Аналитика)
4. Генерация Выводов
"""
import asyncio
import json
import re
from collections import Counter
import anthropic
import httpx
import config
import database
import sheets_writer
import ai_analyzer
from scrapers_all import _scrape_all_parallel, _prefilter


def _notify_tg(text: str):
    """Send notification to Telegram chat."""
    if not config.TG_BOT_TOKEN or not config.TG_NOTIFY_CHAT_ID:
        return
    try:
        httpx.post(
            f"https://api.telegram.org/bot{config.TG_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": config.TG_NOTIFY_CHAT_ID,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=10,
        )
    except Exception as e:
        print(f"[Notify] {e}")


LIMIT = 25


async def main():
    print("=" * 60)
    print("ПОЛНЫЙ АНАЛИЗ — все источники + AI + Аналитика + Выводы")
    print("=" * 60)
    database.init_db()

    loop = asyncio.get_event_loop()

    # 1. Сбор
    print("\n[1/4] Сбор вакансий со всех источников...")
    all_v = await _scrape_all_parallel(loop)
    print(f"Собрано: {len(all_v)}")

    # 2. Пре-фильтр + AI
    print(f"\n[2/4] Пре-фильтр и AI-анализ...")
    candidates = _prefilter(all_v)
    print(f"После пре-фильтра: {len(candidates)}")

    PARALLEL = 4
    accepted = []
    for i in range(0, len(candidates), PARALLEL):
        batch = candidates[i:i + PARALLEL]
        results = await asyncio.gather(*[
            loop.run_in_executor(None, ai_analyzer.analyze_vacancy, v)
            for v in batch
        ])
        for r in results:
            if r.get("relevant") and r.get("match_score", 0) >= 20:
                score = r.get("match_score", 0)
                r["apply_priority"] = (
                    "Высокий" if score >= 70 else "Средний" if score >= 40 else "Низкий"
                )
                accepted.append(r)
        print(f"  Обработано {min(i + PARALLEL, len(candidates))}/{len(candidates)} | принято: {len(accepted)}")
        if len(accepted) >= LIMIT * 2:
            break

    accepted.sort(key=lambda x: x.get("match_score", 0), reverse=True)
    top = accepted[:LIMIT]
    print(f"\nИтого подходящих: {len(accepted)}, в таблицу: {len(top)}")

    # 3. Запись в таблицу
    print(f"\n[3/4] Запись в Google Sheets (Вакансии + Аналитика)...")
    sheets_writer.write_vacancies(top)
    for v in all_v:
        database.mark_seen(v["source_id"])

    # 4. Выводы
    print(f"\n[4/4] Генерирую Выводы через Claude...")
    write_summary(top)

    print("\n" + "=" * 60)
    print(f"✅ Готово! Топ-3 вакансии:")
    for v in top[:3]:
        print(f"   {v.get('match_score', 0)}% — {v.get('title', '')[:60]}")
    print("=" * 60)

    # Notify Telegram
    top3 = "\n".join(f"  • {v.get('match_score', 0)}% — {v.get('title', '')[:50]}" for v in top[:3])
    _notify_tg(
        f"📊 <b>Таблица обновлена</b>\n\n"
        f"Добавлено вакансий: <b>{len(top)}</b>\n"
        f"Проанализировано: {len(all_v)}\n\n"
        f"Топ-3:\n{top3}\n\n"
        f"📈 <a href='https://docs.google.com/spreadsheets/d/{config.SPREADSHEET_ID}'>Открыть таблицу</a>"
    )


def write_summary(*_args):
    """Выводы по ВСЕМ вакансиям в таблице (а не только по новым). Обновляет вкладку 'Выводы' красивой таблицей."""
    service = sheets_writer._get_service()
    sid = config.SPREADSHEET_ID

    # --- ВСЕ вакансии из таблицы ---
    vac = service.spreadsheets().values().get(
        spreadsheetId=sid,
        range=f"'{config.SHEET_VACANCIES}'!A{config.VACANCIES_DATA_START_ROW}:H",
    ).execute().get("values", [])
    n = len(vac)
    grades, inds, comps = Counter(), Counter(), Counter()
    vac_lines = []
    for r in vac:
        title = r[1] if len(r) > 1 else ""
        comp = r[2] if len(r) > 2 else ""
        grade = r[3] if len(r) > 3 else ""
        ind = r[4] if len(r) > 4 else ""
        if grade:
            grades[grade.strip()] += 1
        if ind and ind != "не указана":
            for part in ind.split("/"):
                if part.strip():
                    inds[part.strip()] += 1
        if comp and comp != "не указана":
            comps[comp.strip()] += 1
        vac_lines.append(f"- {title} | {comp} | грейд: {grade} | {ind}")

    # --- навыки из Аналитики ---
    rows = service.spreadsheets().values().get(
        spreadsheetId=sid, range=f"'{config.SHEET_ANALYTICS}'!A4:C",
    ).execute().get("values", [])
    skills = []
    for r in rows:
        if not r or not r[0]:
            continue
        freq = int(r[1]) if len(r) > 1 and str(r[1]).strip().isdigit() else 0
        grade = r[2].strip() if len(r) > 2 else ""
        skills.append((r[0].strip(), freq, grade))
    skills.sort(key=lambda x: -x[1])
    skills_text = "\n".join(
        f"- {nm} | частота: {f} | самооценка: {g or 'нет'}" for nm, f, g in skills[:40]
    )

    grade_dist = ", ".join(f"{k}: {v}" for k, v in grades.most_common())
    top_inds = ", ".join(f"{k} ({v})" for k, v in inds.most_common(8))
    top_comps = ", ".join(f"{k} ({v})" for k, v in comps.most_common(6))

    prompt = f"""Ты — карьерный аналитик. На основе анализа {n} вакансий сделай выводы для кандидата.
Верни СТРОГО JSON, без markdown и без текста вне JSON.

РЕЗЮМЕ:
{config.RESUME}

ВСЕ {n} ВАКАНСИЙ:
{chr(10).join(vac_lines)}

РАСПРЕДЕЛЕНИЕ ПО ГРЕЙДАМ: {grade_dist}
ТОП-ИНДУСТРИИ: {top_inds}
ТОП-КОМПАНИИ: {top_comps}

НАВЫКИ (частота на рынке + самооценка кандидата 0-3):
{skills_text}

Формат JSON:
{{
  "overview": "2-3 предложения: сколько вакансий, какие грейды преобладают, индустрии, активные компании",
  "strengths": ["навык — почему сильная сторона (частота + оценка)", "...5 пунктов"],
  "growth": ["навык — что подтянуть (частый на рынке, но самооценка 0-1)", "...2-3 пункта"],
  "match_percent": "общий % соответствия, напр. 75-80%",
  "match_note": "1 короткая фраза-обоснование",
  "key_skills": ["навык — X% вакансий", "...топ по частоте"],
  "recommendations": ["1. ...", "2. ...", "3. ..."],
  "plan": [
    {{"topic": "что подучить (тема/навык)", "action": "что конкретно сделать и на что сделать акцент", "priority": "Высокий|Средний|Низкий"}},
    "...ровно 6 пунктов, отсортированы по убыванию приоритета; приоритет тем выше, чем чаще навык на рынке и ниже самооценка"
  ]
}}
Пиши по-русски, кратко, по делу, без символов markdown (* # и т.п.)."""

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(
        model="claude-sonnet-4-6", max_tokens=3000,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = resp.content[0].text.strip()
    m = re.search(r"\{.*\}", raw, re.S)
    data = json.loads(m.group(0))

    def block(x):
        return "\n".join(str(i) for i in x) if isinstance(x, list) else str(x)

    rows_out = [
        [f"ИТОГИ АНАЛИЗА РЫНКА — {n} вакансий", ""],
        [grade_dist or "—", ""],
        ["Раздел", "Вывод"],
        ["📊 Обзор рынка", block(data.get("overview", ""))],
        ["💪 Сильные стороны", block(data.get("strengths", ""))],
        ["📈 Зоны роста", block(data.get("growth", ""))],
        ["🎯 Совпадение с рынком",
         f"{data.get('match_percent', '')}\n{data.get('match_note', '')}".strip()],
        ["🔑 Ключевые навыки (must-have)", block(data.get("key_skills", ""))],
        ["✅ Рекомендации", block(data.get("recommendations", ""))],
    ]
    # план развития (вторая таблица справа): [тема, что сделать, приоритет]
    plan_rows = []
    for item in data.get("plan", []):
        if isinstance(item, dict):
            plan_rows.append([
                item.get("topic", ""), item.get("action", ""), item.get("priority", ""),
            ])

    _render_summary_table(service, sid, rows_out, plan_rows)
    print(f"   Выводы записаны (по {n} вакансиям, план развития: {len(plan_rows)} пунктов)")


def _render_summary_table(service, sid, rows_out, plan_rows=None):
    """Очистить вкладку 'Выводы', записать строки и навести оформление таблицы."""
    meta = service.spreadsheets().get(spreadsheetId=sid).execute()
    sheet = next(sh for sh in meta["sheets"] if sh["properties"]["title"] == "Выводы ")
    gid = sheet["properties"]["sheetId"]
    n = len(rows_out)

    # размерджить старые merge (иначе текст прячется в склейках) + очистить значения
    merges = sheet.get("merges", [])
    if merges:
        service.spreadsheets().batchUpdate(
            spreadsheetId=sid,
            body={"requests": [{"unmergeCells": {"range": m}} for m in merges]},
        ).execute()
    service.spreadsheets().values().clear(spreadsheetId=sid, range="'Выводы '!A:Z").execute()
    service.spreadsheets().values().update(
        spreadsheetId=sid, range="'Выводы '!A1",
        valueInputOption="RAW", body={"values": rows_out},
    ).execute()

    def c(r, g, b):
        return {"red": r / 255, "green": g / 255, "blue": b / 255}

    DARK, MED = c(31, 59, 109), c(66, 103, 178)
    LABEL, ALT, WHITE, GRID = c(217, 226, 243), c(243, 247, 252), c(255, 255, 255), c(180, 195, 225)
    PRIO = {"Высокий": c(244, 199, 195), "Средний": c(252, 232, 178), "Низкий": c(201, 233, 197)}

    def rng(r0, r1, c0, c1):
        return {"sheetId": gid, "startRowIndex": r0, "endRowIndex": r1,
                "startColumnIndex": c0, "endColumnIndex": c1}

    reqs = [
        {"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "COLUMNS", "startIndex": 0, "endIndex": 1}, "properties": {"pixelSize": 250}, "fields": "pixelSize"}},
        {"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "COLUMNS", "startIndex": 1, "endIndex": 2}, "properties": {"pixelSize": 560}, "fields": "pixelSize"}},
        {"mergeCells": {"range": rng(0, 1, 0, 2), "mergeType": "MERGE_ALL"}},
        {"mergeCells": {"range": rng(1, 2, 0, 2), "mergeType": "MERGE_ALL"}},
        {"repeatCell": {"range": rng(0, 1, 0, 2), "cell": {"userEnteredFormat": {"backgroundColor": DARK, "horizontalAlignment": "CENTER", "verticalAlignment": "MIDDLE", "textFormat": {"foregroundColor": WHITE, "bold": True, "fontSize": 15}}}, "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,verticalAlignment,textFormat)"}},
        {"repeatCell": {"range": rng(1, 2, 0, 2), "cell": {"userEnteredFormat": {"backgroundColor": MED, "horizontalAlignment": "CENTER", "verticalAlignment": "MIDDLE", "textFormat": {"foregroundColor": WHITE, "bold": True, "fontSize": 11}}}, "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,verticalAlignment,textFormat)"}},
        {"repeatCell": {"range": rng(2, 3, 0, 2), "cell": {"userEnteredFormat": {"backgroundColor": MED, "verticalAlignment": "MIDDLE", "textFormat": {"foregroundColor": WHITE, "bold": True, "fontSize": 11}}}, "fields": "userEnteredFormat(backgroundColor,verticalAlignment,textFormat)"}},
        {"repeatCell": {"range": rng(3, n, 0, 1), "cell": {"userEnteredFormat": {"backgroundColor": LABEL, "verticalAlignment": "TOP", "wrapStrategy": "WRAP", "textFormat": {"bold": True, "fontSize": 11}}}, "fields": "userEnteredFormat(backgroundColor,verticalAlignment,wrapStrategy,textFormat)"}},
        {"repeatCell": {"range": rng(3, n, 1, 2), "cell": {"userEnteredFormat": {"backgroundColor": ALT, "verticalAlignment": "TOP", "wrapStrategy": "WRAP", "textFormat": {"fontSize": 11}}}, "fields": "userEnteredFormat(backgroundColor,verticalAlignment,wrapStrategy,textFormat)"}},
        {"updateBorders": {"range": rng(0, n, 0, 2), "top": {"style": "SOLID", "color": DARK}, "bottom": {"style": "SOLID", "color": DARK}, "left": {"style": "SOLID", "color": DARK}, "right": {"style": "SOLID", "color": DARK}, "innerHorizontal": {"style": "SOLID", "color": GRID}, "innerVertical": {"style": "SOLID", "color": GRID}}},
        {"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "ROWS", "startIndex": 0, "endIndex": 1}, "properties": {"pixelSize": 40}, "fields": "pixelSize"}},
        # узкий столбец-разделитель C
        {"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "COLUMNS", "startIndex": 2, "endIndex": 3}, "properties": {"pixelSize": 24}, "fields": "pixelSize"}},
        {"repeatCell": {"range": rng(0, max(n, 9), 2, 3), "cell": {"userEnteredFormat": {"backgroundColor": WHITE}}, "fields": "userEnteredFormat.backgroundColor"}},
    ]

    # --- вторая таблица справа: ПЛАН РАЗВИТИЯ (колонки D,E,F = индексы 3,4,5) ---
    if plan_rows:
        header = [
            ["ПЛАН РАЗВИТИЯ — что подучить и на что сделать акцент", "", ""],
            ["Приоритеты по итогам анализа рынка", "", ""],
            ["Тема / навык", "Что сделать и на что акцент", "Приоритет"],
        ]
        grid = header + plan_rows
        m = len(grid)
        service.spreadsheets().values().update(
            spreadsheetId=sid, range="'Выводы '!D1",
            valueInputOption="RAW", body={"values": grid},
        ).execute()

        reqs += [
            {"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "COLUMNS", "startIndex": 3, "endIndex": 4}, "properties": {"pixelSize": 200}, "fields": "pixelSize"}},
            {"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "COLUMNS", "startIndex": 4, "endIndex": 5}, "properties": {"pixelSize": 430}, "fields": "pixelSize"}},
            {"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "COLUMNS", "startIndex": 5, "endIndex": 6}, "properties": {"pixelSize": 110}, "fields": "pixelSize"}},
            {"mergeCells": {"range": rng(0, 1, 3, 6), "mergeType": "MERGE_ALL"}},
            {"mergeCells": {"range": rng(1, 2, 3, 6), "mergeType": "MERGE_ALL"}},
            {"repeatCell": {"range": rng(0, 1, 3, 6), "cell": {"userEnteredFormat": {"backgroundColor": DARK, "horizontalAlignment": "CENTER", "verticalAlignment": "MIDDLE", "textFormat": {"foregroundColor": WHITE, "bold": True, "fontSize": 14}}}, "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,verticalAlignment,textFormat)"}},
            {"repeatCell": {"range": rng(1, 2, 3, 6), "cell": {"userEnteredFormat": {"backgroundColor": MED, "horizontalAlignment": "CENTER", "verticalAlignment": "MIDDLE", "textFormat": {"foregroundColor": WHITE, "bold": True, "fontSize": 11}}}, "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,verticalAlignment,textFormat)"}},
            {"repeatCell": {"range": rng(2, 3, 3, 6), "cell": {"userEnteredFormat": {"backgroundColor": MED, "verticalAlignment": "MIDDLE", "textFormat": {"foregroundColor": WHITE, "bold": True, "fontSize": 11}}}, "fields": "userEnteredFormat(backgroundColor,verticalAlignment,textFormat)"}},
            {"repeatCell": {"range": rng(3, m, 3, 4), "cell": {"userEnteredFormat": {"backgroundColor": LABEL, "verticalAlignment": "TOP", "wrapStrategy": "WRAP", "textFormat": {"bold": True, "fontSize": 11}}}, "fields": "userEnteredFormat(backgroundColor,verticalAlignment,wrapStrategy,textFormat)"}},
            {"repeatCell": {"range": rng(3, m, 4, 5), "cell": {"userEnteredFormat": {"backgroundColor": ALT, "verticalAlignment": "TOP", "wrapStrategy": "WRAP", "textFormat": {"fontSize": 11}}}, "fields": "userEnteredFormat(backgroundColor,verticalAlignment,wrapStrategy,textFormat)"}},
            {"repeatCell": {"range": rng(3, m, 5, 6), "cell": {"userEnteredFormat": {"horizontalAlignment": "CENTER", "verticalAlignment": "MIDDLE", "wrapStrategy": "WRAP", "textFormat": {"bold": True, "fontSize": 11}}}, "fields": "userEnteredFormat(horizontalAlignment,verticalAlignment,wrapStrategy,textFormat)"}},
            {"updateBorders": {"range": rng(0, m, 3, 6), "top": {"style": "SOLID", "color": DARK}, "bottom": {"style": "SOLID", "color": DARK}, "left": {"style": "SOLID", "color": DARK}, "right": {"style": "SOLID", "color": DARK}, "innerHorizontal": {"style": "SOLID", "color": GRID}, "innerVertical": {"style": "SOLID", "color": GRID}}},
        ]
        # цвет ячейки приоритета по значению
        for i, row in enumerate(plan_rows):
            prio = (row[2] if len(row) > 2 else "").strip()
            bg = PRIO.get(prio)
            if bg:
                reqs.append({"repeatCell": {"range": rng(3 + i, 4 + i, 5, 6), "cell": {"userEnteredFormat": {"backgroundColor": bg}}, "fields": "userEnteredFormat.backgroundColor"}})

    service.spreadsheets().batchUpdate(spreadsheetId=sid, body={"requests": reqs}).execute()


if __name__ == "__main__":
    asyncio.run(main())
