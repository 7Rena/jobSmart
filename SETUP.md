# Настройка за 15 минут

## 1. Python зависимости

```bash
cd ~/job-search-agent
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 2. Claude API ключ

1. Зайди на https://console.anthropic.com
2. API Keys → Create Key
3. Скопируй ключ

## 3. Google Sheets API

1. Зайди на https://console.cloud.google.com
2. Создай новый проект (или выбери существующий)
3. APIs & Services → Enable APIs → найди "Google Sheets API" → Enable
4. APIs & Services → Credentials → Create Credentials → **Service Account**
5. Введи имя (например `job-search-bot`) → Create and Continue → Done
6. Нажми на созданный Service Account → вкладка **Keys** → Add Key → JSON → скачай файл
7. Переименуй скачанный файл в `credentials.json` и положи в папку `~/job-search-agent/`
8. Открой скачанный JSON, найди поле `"client_email"` — скопируй этот email
9. Открой Google Таблицу https://docs.google.com/spreadsheets/d/1PtBVLEte3Q3wUWVlqfYpa4zueEF2z3gyVR_YvFaQoCU/
10. Поделись таблицей с этим email (кнопка "Поделиться") с правами **Редактора**

## 4. Создай .env файл

```bash
cp .env.example .env
```

Открой `.env` и заполни:
```
ANTHROPIC_API_KEY=sk-ant-api03-...ваш_ключ...
TG_BOT_TOKEN=ваш_токен_от_botfather  (опционально)
TG_NOTIFY_CHAT_ID=ваш_telegram_id    (опционально, узнать у @userinfobot)
```

## 5. Запуск

```bash
# Разовый запуск (для теста)
python main.py --once

# Автоматический запуск каждые 6 часов
python main.py
```

## Что происходит при запуске

1. Парсит hh.ru по 5 поисковым запросам (~100 вакансий)
2. Парсит 12 Telegram-каналов через публичный web-интерфейс
3. Фильтрует уже виденные (SQLite база)
4. Отправляет новые в Claude Haiku для анализа и оценки совпадения с резюме
5. Вакансии с совпадением ≥20% пишет в Google Таблицу (листы "Вакансии" и "Аналитика")
6. Опционально — шлёт уведомление в Telegram

## Настройка резюме

Открой `config.py`, найди `RESUME = """..."""` и замени на актуальный текст резюме.
Чем подробнее — тем точнее будет оценка совпадения.

## Настройка поисковых запросов

В `config.py` измени `HH_SEARCH_QUERIES` — список поисковых фраз для hh.ru.
