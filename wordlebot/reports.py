"""Reads the Wordle channel(s) and builds the daily / monthly posts.

Nothing is stored: every report re-reads the channel history for the period,
so edited or late messages are always taken into account.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

import discord

from .config import Config
from .formatting import daily_message, monthly_message, split_message
from .parser import RawMessage, Result
from .scoring import collect, leaderboard


def month_bounds(day: date) -> tuple[date, date]:
    start = day.replace(day=1)
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return start, end


def _remember(aliases: dict[str, int], user: discord.abc.User) -> None:
    for name in {user.name, user.global_name, user.display_name}:
        if name:
            aliases.setdefault(name.lower(), user.id)


def _text_of(msg: discord.Message) -> str:
    parts = [msg.content]
    for embed in msg.embeds:
        parts += [embed.title or "", embed.description or ""]
        parts += [f"{f.name}\n{f.value}" for f in embed.fields]
    return "\n".join(p for p in parts if p)


async def fetch_messages(
    client: discord.Client, channel_ids: list[int], after: datetime, before: datetime
) -> tuple[list[RawMessage], dict[str, int]]:
    """Returns the messages in the period plus a lowercase-name -> user id map."""
    me = client.user.id if client.user else None
    messages: list[RawMessage] = []
    aliases: dict[str, int] = {}
    for channel_id in channel_ids:
        channel = client.get_channel(channel_id) or await client.fetch_channel(channel_id)
        async for msg in channel.history(limit=None, after=after, before=before, oldest_first=True):
            if msg.author.id == me:
                continue
            _remember(aliases, msg.author)
            for user in msg.mentions:
                _remember(aliases, user)
            messages.append(
                RawMessage(msg.id, msg.author.id, msg.author.display_name, _text_of(msg), msg.created_at)
            )
    return messages, aliases


async def gather_results(client: discord.Client, cfg: Config, start: date, end: date) -> list[Result]:
    """All results for puzzles between start and end (inclusive)."""
    def midnight(d: date) -> datetime:
        return datetime.combine(d, time(), tzinfo=cfg.tz)

    # Look a bit outside the period: shares can be posted late, and the
    # Wordle app posts each day's summary on the following day.
    after = midnight(start - timedelta(days=1))
    before = min(midnight(end + timedelta(days=3)), datetime.now(timezone.utc))
    messages, aliases = await fetch_messages(client, cfg.source_channel_ids, after, before)
    return [r for r in collect(messages, cfg.tz, aliases) if start <= r.day <= end]


async def build_daily(client: discord.Client, cfg: Config, day: date) -> str:
    start, end = month_bounds(day)
    results = await gather_results(client, cfg, start, day)
    todays = [r for r in results if r.day == day]
    # On the last day of the month the monthly post follows, so skip the "so far" table.
    standings = None if day == end else leaderboard(results, cfg.points, start, day)
    return daily_message(day, todays, standings)


async def build_monthly(client: discord.Client, cfg: Config, day: date, today: date) -> str:
    start, end = month_bounds(day)
    results = await gather_results(client, cfg, start, end)
    return monthly_message(start, leaderboard(results, cfg.points, start, end), cfg.points, final=end < today)


async def scheduled_posts(client: discord.Client, cfg: Config, today: date) -> list[str]:
    """What to post on `today`: yesterday's results, plus the monthly leaderboard on the 1st."""
    yesterday = today - timedelta(days=1)
    posts = [await build_daily(client, cfg, yesterday)]
    if today.day == 1:
        posts.append(await build_monthly(client, cfg, yesterday, today))
    return posts


async def send(channel: discord.abc.Messageable, text: str) -> None:
    for chunk in split_message(text):
        await channel.send(chunk, allowed_mentions=discord.AllowedMentions.none())
