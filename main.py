#!/usr/bin/env python3
"""
Job Search Agent — запускает поиск вакансий и пишет результаты в Google Sheets.
Запуск: python main.py [--once]
  --once  : разовый запуск (не по расписанию)
"""
import sys
import asyncio
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

import database
from scrapers.hh_scraper import fetch_hh_vacancies
from scrapers.tg_scraper import fetch_tg_vacancies
import ai_analyzer
import sheets_writer
import config


def run_search():
    """Single search cycle: scrape → filter new → analyze → write."""
    print("\n" + "="*50)
    print("Starting job search cycle...")
    print("="*50)

    # 1. Scrape all sources
    hh_vacancies = fetch_hh_vacancies()
    tg_vacancies = fetch_tg_vacancies()
    all_vacancies = hh_vacancies + tg_vacancies
    print(f"\nTotal scraped: {len(all_vacancies)} vacancies")

    # 2. Filter already-seen vacancies
    new_vacancies = [
        v for v in all_vacancies
        if not database.is_seen(v["source_id"])
    ]
    print(f"New (not seen before): {len(new_vacancies)}")

    if not new_vacancies:
        print("Nothing new. Done.")
        return

    # 3. Analyze with Claude API (filter by relevance)
    if not config.ANTHROPIC_API_KEY:
        print("[!] ANTHROPIC_API_KEY not set — skipping AI analysis, writing raw data")
        analyzed = new_vacancies
    else:
        analyzed = ai_analyzer.analyze_batch(new_vacancies)

    # 4. Write to Google Sheets
    if not analyzed:
        print("No relevant vacancies after filtering. Done.")
    else:
        sheets_writer.write_vacancies(analyzed)

    # 5. Mark all new vacancies as seen (even filtered ones)
    for v in new_vacancies:
        database.mark_seen(v["source_id"])

    print(f"\nDone! {len(analyzed)} vacancies written to Google Sheets.")
    print("="*50)


def main():
    database.init_db()

    if "--once" in sys.argv:
        run_search()
        return

    # Schedule: run every 6 hours
    scheduler = BlockingScheduler()
    scheduler.add_job(
        run_search,
        trigger=IntervalTrigger(hours=config.SCRAPE_INTERVAL_HOURS),
        id="job_search",
        name="Job Search",
        replace_existing=True,
    )

    # Also run immediately on start
    run_search()

    print(f"\nScheduler running — next check in {config.SCRAPE_INTERVAL_HOURS} hours.")
    print("Press Ctrl+C to stop.")

    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
