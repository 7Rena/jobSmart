"""Optional: send Telegram notification when new vacancies are found."""
import httpx
import config


def send_telegram(text: str):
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
        print(f"[Notify] Failed: {e}")


def notify_new_vacancies(vacancies: list):
    if not vacancies:
        return
    lines = [f"🔍 <b>Найдено {len(vacancies)} новых вакансий</b>\n"]
    for v in vacancies[:5]:
        score = v.get("match_score", "?")
        lines.append(
            f"• <a href='{v.get('url', '')}'>{v.get('title', '')} @ {v.get('company', '')}</a> "
            f"— {score}% совпадение [{v.get('apply_priority', '')}]"
        )
    if len(vacancies) > 5:
        lines.append(f"\n...и ещё {len(vacancies)-5} в таблице")
    send_telegram("\n".join(lines))
