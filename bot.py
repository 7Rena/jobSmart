#!/usr/bin/env python3
"""Telegram Job Search Bot — простой: поиск + статус таблицы."""
import asyncio
import logging
import subprocess
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonDefault
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.request import HTTPXRequest
import config
from sheets_writer import _get_service

logging.basicConfig(level=logging.WARNING)


def kb_main():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔍 Поиск вакансий", callback_data="search")],
        [InlineKeyboardButton("📊 Сколько вакансий в таблице", callback_data="count")],
    ])


def _count_vacancies() -> int:
    """Count rows in 'Вакансии ' tab starting from data row."""
    try:
        service = _get_service()
        r = service.spreadsheets().values().get(
            spreadsheetId=config.SPREADSHEET_ID,
            range=f"'{config.SHEET_VACANCIES}'!B{config.VACANCIES_DATA_START_ROW}:B",
        ).execute()
        return len(r.get("values", []))
    except Exception as e:
        print(f"[Count] {e}")
        return 0


async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    count = _count_vacancies()
    await update.message.reply_text(
        f"👋 <b>JobSearch Bot</b>\n\n"
        f"📊 В таблице сейчас: <b>{count}</b> вакансий\n\n"
        f"📈 <a href='https://docs.google.com/spreadsheets/d/{config.SPREADSHEET_ID}'>Открыть таблицу</a>",
        parse_mode="HTML",
        disable_web_page_preview=True,
        reply_markup=kb_main(),
    )


async def handle_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "count":
        count = _count_vacancies()
        await q.edit_message_text(
            f"📊 В таблице сейчас: <b>{count}</b> вакансий\n\n"
            f"📈 <a href='https://docs.google.com/spreadsheets/d/{config.SPREADSHEET_ID}'>Открыть таблицу</a>",
            parse_mode="HTML",
            disable_web_page_preview=True,
            reply_markup=kb_main(),
        )

    elif data == "search":
        await q.edit_message_text("🔍 Запускаю полный анализ... это займёт 2-3 минуты")
        # Run full_analysis.py
        loop = asyncio.get_event_loop()
        before = _count_vacancies()
        try:
            await loop.run_in_executor(None, _run_analysis)
        except Exception as e:
            await ctx.bot.send_message(q.message.chat_id, f"❌ Ошибка: {e}", reply_markup=kb_main())
            return
        after = _count_vacancies()
        added = after - before
        await ctx.bot.send_message(
            q.message.chat_id,
            f"✅ <b>Анализ завершён!</b>\n\n"
            f"📊 Добавлено в таблицу: <b>{added}</b> новых вакансий\n"
            f"📊 Всего в таблице: <b>{after}</b>\n\n"
            f"📈 <a href='https://docs.google.com/spreadsheets/d/{config.SPREADSHEET_ID}'>Открыть таблицу</a>",
            parse_mode="HTML",
            disable_web_page_preview=True,
            reply_markup=kb_main(),
        )


def _run_analysis():
    """Run full_analysis.py synchronously."""
    subprocess.run(
        ["/Users/madrt/job-search-agent/venv/bin/python",
         "/Users/madrt/job-search-agent/full_analysis.py"],
        cwd="/Users/madrt/job-search-agent",
        timeout=600,
    )


async def set_commands(app):
    # Убираем кнопку-меню в чате — навигация через инлайн-кнопки
    await app.bot.delete_my_commands()
    await app.bot.set_chat_menu_button(menu_button=MenuButtonDefault())


def main():
    import time
    for attempt in range(5):
        try:
            request = HTTPXRequest(connect_timeout=30, read_timeout=30, write_timeout=30)
            app = Application.builder().token(config.TG_BOT_TOKEN).request(request).build()
            app.add_handler(CommandHandler("start", cmd_start))
            app.add_handler(CallbackQueryHandler(handle_callback))
            app.post_init = set_commands
            print("Bot started")
            app.run_polling(drop_pending_updates=True, allowed_updates=["message", "callback_query"])
            break
        except Exception as e:
            if "Conflict" in str(e) and attempt < 4:
                print(f"Conflict, retry in 15s...")
                time.sleep(15)
            else:
                raise


if __name__ == "__main__":
    main()
