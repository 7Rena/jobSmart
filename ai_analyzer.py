import anthropic
import json
from typing import Dict, List
import config

client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

SYSTEM_PROMPT = f"""Ты помощник по поиску работы для продакт-менеджера. Вот его резюме:

<resume>
{config.RESUME}
</resume>

Твои задачи:
1. Структурировать сырой текст вакансии в JSON
2. Оценить совпадение с резюме от 0 до 100%
3. Дать краткую рекомендацию по отклику

Отвечай ТОЛЬКО JSON, без markdown блоков.
"""


def analyze_vacancy(vacancy: Dict) -> Dict:
    """Parse and score a single vacancy using Claude API with prompt caching."""
    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=800,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},  # Cache the resume
                }
            ],
            messages=[
                {
                    "role": "user",
                    "content": f"""Проанализируй эту вакансию:

Заголовок: {vacancy.get('title', '')}
Компания: {vacancy.get('company', '')}
Текст: {vacancy.get('raw_text', '')[:1500]}
Источник: {vacancy.get('source', '')}
Зарплата: {vacancy.get('salary', '')}
Локация: {vacancy.get('location', '')}
Формат: {vacancy.get('schedule', '')}

Верни JSON:
{{
  "title": "уточнённое название позиции",
  "company": "название компании",
  "grade": "Junior/Middle/Senior/не указан",
  "industry": "индустрия",
  "key_task": "в чём основная задача роли (1 предложение)",
  "match_score": 0-100,
  "match_reason": "краткое объяснение совпадения (1-2 предложения)",
  "apply_priority": "Высокий/Средний/Низкий",
  "cover_letter_hint": "главный акцент для сопроводительного письма (1 предложение)"
}}""",
                }
            ],
        )

        text = response.content[0].text.strip()
        # Strip markdown code blocks if present
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]

        parsed = json.loads(text)
        return {**vacancy, **parsed}

    except Exception as e:
        print(f"[AI] Error analyzing '{vacancy.get('title', '')}': {e}")
        return {
            **vacancy,
            "grade": "",
            "industry": "",
            "key_task": "",
            "match_score": 0,
            "match_reason": "",
            "apply_priority": "Низкий",
            "cover_letter_hint": "",
        }


def analyze_batch(vacancies: List[Dict]) -> List[Dict]:
    """Analyze a list of vacancies, skip those with match_score < 20."""
    results = []
    for i, v in enumerate(vacancies):
        print(f"[AI] Analyzing {i+1}/{len(vacancies)}: {v.get('title', '')[:50]}")
        analyzed = analyze_vacancy(v)
        # Skip clearly irrelevant vacancies
        if analyzed.get("match_score", 0) >= 20:
            results.append(analyzed)
        else:
            print(f"[AI] Skipped (score {analyzed.get('match_score', 0)}%): {v.get('title', '')[:50]}")
    print(f"[AI] {len(results)}/{len(vacancies)} vacancies passed filter")
    return results
