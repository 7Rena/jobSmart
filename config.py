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
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID", "")  # задаётся в .env
SHEET_VACANCIES = "Вакансии "   # trailing space — existing tab
SHEET_ANALYTICS = "Аналитика"
VACANCIES_DATA_START_ROW = 7    # rows 1-6 are filters + header in Вакансии tab

# hh.ru search
HH_AREA = 113  # Russia
# Без Python-разработки: интеграция / внедрение ИИ / AI-автоматизация / no-code / prompt / нейросети
HH_SEARCH_QUERIES = [
    "AI интегратор",
    "внедрение AI",
    "внедрение искусственного интеллекта",
    "AI автоматизация",
    "AI automation",
    "AI ассистент",
    "AI специалист",
    "ИИ специалист",
    "специалист по ИИ",
    "специалист по нейросетям",
    "нейросети",
    "работа с нейросетями",
    "генеративный ИИ",
    "prompt engineer",
    "промпт инженер",
    "no-code AI",
    "AI менеджер",
]

LINKEDIN_QUERIES = [
    "AI integration",
    "AI automation",
    "prompt engineer",
    "AI specialist",
    "no-code AI",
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
    "Kondrrrashov_Career",
]

# How fresh to consider a vacancy (days)
MAX_VACANCY_AGE_DAYS = 30

# Резюме кандидата — используется Claude для оценки соответствия вакансий.
# Реальное резюме хранится локально в resume.txt (в .gitignore), в публичный код не попадает.
def _load_resume() -> str:
    path = os.path.join(os.path.dirname(__file__), "resume.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    return os.getenv("RESUME", "") or _EXAMPLE_RESUME


_EXAMPLE_RESUME = """
Имя Фамилия — AI Engineer
Город · удалённо

О СЕБЕ
Разработчик AI-приложений: интеграция LLM (GPT/Claude) через API, AI-агенты,
автоматизация бизнес-процессов на Python.
(Это пример. Замените на своё резюме: положите текст в файл resume.txt рядом с config.py.)

НАВЫКИ
Python, GPT/LLM API, промпт-инжиниринг, REST API, интеграции, RAG (базово), деплой.
"""

RESUME = _load_resume()
