import anthropic
import json
from typing import Dict, List, Optional
import config

client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """Ты — агент по поиску работы для кандидата на роль внедренца/интегратора ИИ
(AI-интегратор, специалист по внедрению ИИ, AI-автоматизация, prompt-инженер, AI-ассистент).

ПРОФИЛЬ КАНДИДАТА:
- Имя: Ренат
- Роль: внедрение и интеграция ИИ в бизнес-процессы, AI-автоматизация,
  настройка готовых LLM/чат-ботов, промпт-инжиниринг, AI-ассистенты.
  ВАЖНО: НЕ ищет позиции Python-разработчика / backend / fullstack.
- Грейд: без опыта / Junior / 1-3 года
- Опыт: собирал AI-агентов и автоматизации с помощью готовых моделей и AI-ассистента
  (Claude в VS Code), GPT-4 API, промпты, интеграции через API; 4 года e-commerce
- Умеет немного в Python, но ищет роли УРОВНЯ ИНТЕГРАЦИИ/ВНЕДРЕНИЯ, где код — не основная работа
- Формат: удалённо / гибрид (готов к переезду). Регион не ограничивать.
- Зарплата: не принципиально, важнее опыт и рост

ГЛАВНОЕ ПРАВИЛО: не верь названию должности — читай блок задач/требований.
Решает суть работы: внедрение/настройка/интеграция готового ИИ = ПОДХОДИТ;
написание production-кода как основная работа = НЕ ПОДХОДИТ.

🟢 ПОДХОДИТ (relevant: true) — если суть работы:
- внедрение / интеграция ИИ в бизнес-процессы компании
- AI-автоматизация (n8n, Make, Zapier, low-code/no-code связки)
- настройка и применение готовых LLM (GPT, Claude, GigaChat), промпт-инжиниринг
- создание/настройка чат-ботов и AI-ассистентов на готовых платформах
- работа с готовыми моделями, RAG через готовые инструменты
- грейд junior / без опыта / 1-3 года
Названия: AI-интегратор, специалист по внедрению ИИ, AI-автоматизация,
prompt engineer, AI-ассистент, AI-менеджер, специалист по ИИ.

🔴 ОТКЛОНЯТЬ СРАЗУ ({"relevant": false}):
- роль, где ОСНОВНАЯ работа — писать код на Python / backend / fullstack-разработка
  (Python-разработчик, backend-developer, программист) — ДАЖЕ с AI-контекстом
- обучение моделей с нуля, PyTorch / TensorFlow как обязательное, MLOps, Kubernetes, CUDA
- глубокая матстатистика, CV / NLP research, PhD / профильное ВО / публикации
- Senior / Lead / Head обязателен
- явно только офис без удалёнки
- не про ИИ: продажи, HR/рекрутинг, маркетинг, рабочие специальности

🟡 ЧИТАЙ ВНИМАТЕЛЬНО (название обманчиво — решай по задачам):
- «AI Engineer / AI разработчик» — если работа через готовые API / no-code / интеграции,
  а программирование опционально → ПОДХОДИТ; если это полноценная Python/backend-разработка → ОТКЛОНЯЙ
- если Python указан как «будет плюсом» / «желателен» (НЕ обязателен) → можно брать
- «вайбкодер», «специалист по ИИ» — смотри, что внутри

⚠️ Если формат работы или язык НЕ указаны — НЕ отклоняй, оценивай по задачам.
Отклоняй по формату/языку только когда ЯВНО написано «только офис» или
«обязателен английский B2+/Upper-Intermediate/Advanced/fluent».

ЕСЛИ ПОДХОДИТ → верни JSON:
{
  "relevant": true,
  "title": "название должности",
  "company": "компания",
  "grade": "Стажёр / Junior / Middle",
  "industry": "индустрия",
  "location": "город / удалённо / гибрид",
  "salary": "зарплата или 'не указана'",
  "format": "удалённо / гибрид / офис",
  "url": "ссылка если есть",
  "source": "hh.ru / TG канал / habr / getmatch",
  "key_task": "главная задача роли — 1-2 предложения",
  "match_score": 85,
  "match_reason": "почему подходит Ренату — по сути работы (внедрение/интеграция/автоматизация ИИ)",
  "red_flags": "что настораживает или ''",
  "cover_letter_hint": "с чего начать сопроводительное письмо — 1 предложение",
  "skills": ["навык1", "навык2", "навык3"]
}

SCORING — match_score считай так (максимум 100):
+25 — внедрение / интеграция ИИ / AI-автоматизация в задачах
+20 — no-code/low-code (n8n, Make, Zapier), промпты, работа с готовыми моделями
+15 — удалённо полностью (+10 если гибрид)
+10 — грейд junior / без опыта / 1-3 года
+10 — чат-боты / AI-ассистенты / RAG через готовые инструменты
+5  — известная компания / интересная индустрия (финтех, edtech, e-commerce)
-25 — основная работа = программирование на Python / backend-разработка
-20 — много требований которых нет в профиле
-30 — офис обязателен / обучение моделей с нуля / senior

ВАЖНО:
- Отвечай ТОЛЬКО валидным JSON без markdown и пояснений
- Если основная работа = Python/backend-разработка → {"relevant": false}
- Будь строгим к dev/research-ролям, щедрым к внедрению/интеграции/автоматизации ИИ
- Лучше пропустить сомнительное, чем засорить таблицу"""


def analyze_vacancy(vacancy: Dict, settings: Optional[dict] = None) -> Dict:
    import time
    # Retry up to 5 times on 429 rate limit
    last_err = None
    for attempt in range(5):
        try:
            response = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=900,
                system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
                messages=[{
                    "role": "user",
                    "content": (
                        f"Заголовок: {vacancy.get('title', '')}\n"
                        f"Компания: {vacancy.get('company', '')}\n"
                        f"Текст: {vacancy.get('raw_text', '')[:1500]}\n"
                        f"Зарплата: {vacancy.get('salary', '')}\n"
                        f"Локация: {vacancy.get('location', '')}\n"
                        f"Формат: {vacancy.get('schedule', '')}\n"
                        f"Ссылка: {vacancy.get('url', '')}\n"
                        f"Источник: {vacancy.get('source', '')}"
                    ),
                }],
            )
            break
        except Exception as e:
            last_err = e
            msg = str(e)
            if "429" in msg or "rate_limit" in msg:
                wait = 30 + attempt * 15
                print(f"[AI] Rate limit, ждём {wait}с...")
                time.sleep(wait)
                continue
            else:
                raise
    else:
        raise last_err

    try:

        text = response.content[0].text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]

        parsed = json.loads(text)

        if not isinstance(parsed, dict) or not parsed.get("relevant", True):
            return {**vacancy, "relevant": False, "match_score": 0}

        score = parsed.get("match_score", 0)
        if "apply_priority" not in parsed:
            parsed["apply_priority"] = (
                "Высокий" if score >= 70 else "Средний" if score >= 40 else "Низкий"
            )
        if "schedule" not in parsed and "format" in parsed:
            parsed["schedule"] = parsed["format"]

        # Keep original scraped URL — Claude doesn't know it
        parsed.pop("url", None)
        parsed.pop("source", None)
        return {**vacancy, "relevant": True, **parsed}

    except Exception as e:
        print(f"[AI] Error '{vacancy.get('title', '')[:40]}': {e}")
        return {**vacancy, "relevant": False, "match_score": 0}


def analyze_batch(vacancies: List[Dict], settings: Optional[dict] = None) -> List[Dict]:
    results = []
    skipped = 0
    for i, v in enumerate(vacancies):
        print(f"[AI] {i+1}/{len(vacancies)}: {v.get('title', '')[:50]}")
        result = analyze_vacancy(v)
        if result.get("relevant") is False or result.get("match_score", 0) < 20:
            skipped += 1
        else:
            results.append(result)
    print(f"[AI] Прошло: {len(results)}/{len(vacancies)} (отклонено: {skipped})")
    return results
