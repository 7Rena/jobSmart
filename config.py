import os
from dotenv import load_dotenv

load_dotenv()

# Telegram
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "")
TG_NOTIFY_CHAT_ID = os.getenv("TG_NOTIFY_CHAT_ID", "")

# Claude API
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Google Sheets
GOOGLE_CREDENTIALS_FILE = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID", "1PtBVLEte3Q3wUWVlqfYpa4zueEF2z3gyVR_YvFaQoCU")
SHEET_VACANCIES = "Вакансии"
SHEET_ANALYTICS = "Аналитика"

# hh.ru search
HH_AREA = 113  # Russia
HH_SEARCH_QUERIES = [
    "AI Product Manager",
    "Junior Product Manager ML",
    "Product Manager e-commerce удалённо",
    "Junior PM AI удалённо",
    "Product Owner AI",
]

# Telegram channels to scrape (public, via t.me/s/)
TG_CHANNELS = [
    "product_jobs",
    "wntd_product",
    "junior_product",
    "hire_proproduct",
    "pm_jobs_ru",
    "agile_jobs",
    "careerstation_jobs",
    "worknet_cpo",
    "productforum_jobs",
    "product_vacancies",
    "pmjobs",
    "job_for_pm",
]

# How fresh to consider a vacancy (days)
MAX_VACANCY_AGE_DAYS = 30

# Your resume — used by Claude to score match %
RESUME = """
Ренат Тазиев — AI Product Manager

Опыт:
- Разработал торгового бота на Python с LLM fine-tuning для автоматизации торговли на Wildberries/Ozon
- Аналитика данных маркетплейсов, работа с e-commerce метриками (конверсия, GMV, unit-экономика)
- Обучение LLM моделей, работа с промптами и AI-пайплайнами

Навыки:
- Product: Roadmap, CustDev, A/B тесты, метрики продукта, приоритизация (RICE, ICE)
- Tech: Python, LLM fine-tuning, SQL, API интеграции
- Tools: Jira, Confluence, Miro, Figma (базово)
- Домены: E-commerce (Wildberries/Ozon), AI/ML продукты, автоматизация

Образование:
- Курс Product Manager, Skillbox

Цель:
- Позиция Junior/Middle AI Product Manager или PM в e-commerce/tech
- Формат: удалённо или гибрид
- Локация: Россия
"""
