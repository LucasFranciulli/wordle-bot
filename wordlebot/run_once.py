"""Run-once mode: post the scheduled leaderboards and exit.

Made for cron-style hosting (GitHub Actions): no always-on process needed.

    python -m wordlebot.run_once              # yesterday's results (+ monthly on the 1st)
    python -m wordlebot.run_once --dry-run    # print instead of posting
    python -m wordlebot.run_once --mode monthly --date 2026-10-01
"""
from __future__ import annotations

import argparse
import asyncio
import os
from datetime import date, datetime, timedelta

import discord

from .config import Config
from .reports import build_daily, build_monthly, gather_results, month_bounds, send


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").lower() in ("1", "true", "yes")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--date", default=os.getenv("RUN_DATE") or None,
                   help="Pretend today is this date (YYYY-MM-DD). Results are for the day before.")
    p.add_argument("--mode", choices=["auto", "daily", "monthly"], default=os.getenv("RUN_MODE") or "auto",
                   help="auto = daily every day + monthly on the 1st (default)")
    p.add_argument("--dry-run", action="store_true", default=_env_flag("DRY_RUN"),
                   help="Print the posts instead of sending them")
    p.add_argument("--debug", action="store_true", default=_env_flag("DEBUG"),
                   help="Also print every result the bot found this month")
    return p.parse_args()


async def run(args: argparse.Namespace) -> None:
    cfg = Config.from_env()
    today = date.fromisoformat(args.date) if args.date else datetime.now(cfg.tz).date()
    yesterday = today - timedelta(days=1)

    client = discord.Client(intents=discord.Intents.none())
    async with client:
        await client.login(cfg.token)  # HTTP only, no gateway connection needed

        if args.debug:
            start, end = month_bounds(yesterday)
            for r in await gather_results(client, cfg, start, end):
                print(f"[debug] {r.day} {r.display:<25} {r.tries or 'X'}/6  (message {r.message_id})")

        posts = []
        if args.mode in ("auto", "daily"):
            posts.append(await build_daily(client, cfg, yesterday))
        if args.mode == "monthly" or (args.mode == "auto" and today.day == 1):
            posts.append(await build_monthly(client, cfg, yesterday, today))

        if args.dry_run:
            print("\n\n".join(posts))
            return
        channel = await client.fetch_channel(cfg.results_channel_id)
        for text in posts:
            await send(channel, text)
        print(f"Posted {len(posts)} message(s) to channel {cfg.results_channel_id}")


def main() -> None:
    asyncio.run(run(parse_args()))


if __name__ == "__main__":
    main()
