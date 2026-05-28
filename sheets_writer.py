from google.oauth2 import service_account
from googleapiclient.discovery import build
from datetime import date
from typing import List, Dict
import config

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

VACANCY_HEADERS = [
    "№", "Название позиции", "Компания", "Грейд", "Индустрия",
    "Страна/город", "Ссылка", "Ключевая задача роли",
    "Зарплата", "Формат", "Дата добавления", "Источник",
]

ANALYTICS_HEADERS = [
    "№", "Название позиции", "Компания", "Совпадение %",
    "Приоритет отклика", "Почему подходит", "Акцент в письме",
    "Статус", "Ссылка",
]


def _get_service():
    creds = service_account.Credentials.from_service_account_file(
        config.GOOGLE_CREDENTIALS_FILE, scopes=SCOPES
    )
    return build("sheets", "v4", credentials=creds)


def _ensure_headers(service, sheet_name: str, headers: List[str]):
    """Write headers if sheet is empty."""
    result = (
        service.spreadsheets()
        .values()
        .get(
            spreadsheetId=config.SPREADSHEET_ID,
            range=f"{sheet_name}!A1:A1",
        )
        .execute()
    )
    if not result.get("values"):
        service.spreadsheets().values().update(
            spreadsheetId=config.SPREADSHEET_ID,
            range=f"{sheet_name}!A1",
            valueInputOption="RAW",
            body={"values": [headers]},
        ).execute()
        print(f"[Sheets] Headers written to '{sheet_name}'")


def _get_next_row(service, sheet_name: str) -> int:
    result = (
        service.spreadsheets()
        .values()
        .get(
            spreadsheetId=config.SPREADSHEET_ID,
            range=f"{sheet_name}!A:A",
        )
        .execute()
    )
    return len(result.get("values", [])) + 1


def write_vacancies(vacancies: List[Dict]):
    if not vacancies:
        print("[Sheets] No vacancies to write")
        return

    service = _get_service()
    _ensure_headers(service, config.SHEET_VACANCIES, VACANCY_HEADERS)
    _ensure_headers(service, config.SHEET_ANALYTICS, ANALYTICS_HEADERS)

    next_vac = _get_next_row(service, config.SHEET_VACANCIES)
    next_ana = _get_next_row(service, config.SHEET_ANALYTICS)

    vac_rows = []
    ana_rows = []
    today = date.today().strftime("%d.%m.%Y")

    for i, v in enumerate(vacancies):
        num = next_vac - 1 + i  # row number (excluding header)
        vac_rows.append([
            num,
            v.get("title", ""),
            v.get("company", ""),
            v.get("grade", ""),
            v.get("industry", ""),
            v.get("location", ""),
            v.get("url", ""),
            v.get("key_task", ""),
            v.get("salary", ""),
            v.get("schedule", ""),
            today,
            v.get("source", ""),
        ])
        ana_rows.append([
            num,
            v.get("title", ""),
            v.get("company", ""),
            v.get("match_score", 0),
            v.get("apply_priority", ""),
            v.get("match_reason", ""),
            v.get("cover_letter_hint", ""),
            "Не откликался",
            v.get("url", ""),
        ])

    service.spreadsheets().values().append(
        spreadsheetId=config.SPREADSHEET_ID,
        range=f"{config.SHEET_VACANCIES}!A{next_vac}",
        valueInputOption="RAW",
        body={"values": vac_rows},
    ).execute()

    service.spreadsheets().values().append(
        spreadsheetId=config.SPREADSHEET_ID,
        range=f"{config.SHEET_ANALYTICS}!A{next_ana}",
        valueInputOption="RAW",
        body={"values": ana_rows},
    ).execute()

    print(f"[Sheets] Written {len(vac_rows)} vacancies to Google Sheets")
