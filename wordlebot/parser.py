"""Turns Discord messages into Wordle results.

Two formats are understood:

1. A result pasted from Wordle's "Share" button (the author is the player):

       Wordle 1,569 3/6*

       ⬛🟨⬛⬛⬛
       🟩🟩🟩🟩🟩

2. The daily summary posted by the official Wordle app for Discord
   (refers to the previous day):

       Your group is on a 12 day streak! 🔥 Here are yesterday's results:
       👑 3/6: @Lucas @Juan
       4/6: @Ana
       X/6: @Pedro
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from typing import Iterator

WORDLE_EPOCH = date(2021, 6, 19)  # date of Wordle #0


def puzzle_number(day: date) -> int:
    return (day - WORDLE_EPOCH).days


def puzzle_date(number: int) -> date:
    return WORDLE_EPOCH + timedelta(days=number)


@dataclass(frozen=True)
class RawMessage:
    id: int
    author_id: int
    author_name: str
    content: str
    created_at: datetime  # timezone-aware


@dataclass(frozen=True)
class Result:
    player_key: str  # "id:<discord user id>" or "name:<lowercase name>"
    display: str  # how the player is shown in the bot's posts
    day: date
    tries: int | None  # None = failed (X/6)
    message_id: int


SHARE_RE = re.compile(r"\bWordle\s+#?(\d[\d,.   ]*?)\s+([1-6X])/6", re.IGNORECASE)
SUMMARY_LINE_RE = re.compile(r"^[^\w\n]*([1-6X])/6[*_\s]*:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
MENTION_RE = re.compile(r"<@!?(\d+)>")


def _tries(score: str) -> int | None:
    return None if score.upper() == "X" else int(score)


def _players(text: str) -> Iterator[tuple[str, str]]:
    """Yields (player_key, display) for every player listed on a summary line."""
    for user_id in MENTION_RE.findall(text):
        yield f"id:{user_id}", f"<@{user_id}>"
    # Players that are not real mentions show up as plain "@Name" text.
    for chunk in MENTION_RE.sub("", text).split("@")[1:]:
        name = chunk.strip(" \t*_,")
        if name:
            yield f"name:{name.lower()}", name


def parse_message(msg: RawMessage, tz: tzinfo) -> list[Result]:
    share = SHARE_RE.search(msg.content)
    if share:
        number = int(re.sub(r"\D", "", share.group(1)))
        return [
            Result(
                player_key=f"id:{msg.author_id}",
                display=f"<@{msg.author_id}>",
                day=puzzle_date(number),
                tries=_tries(share.group(2)),
                message_id=msg.id,
            )
        ]

    lines = SUMMARY_LINE_RE.findall(msg.content)
    if not lines:
        return []

    posted_on = msg.created_at.astimezone(tz).date()
    text = msg.content.lower()
    about_today = "today" in text and "yesterday" not in text
    day = posted_on if about_today else posted_on - timedelta(days=1)

    return [
        Result(player_key=key, display=display, day=day, tries=_tries(score), message_id=msg.id)
        for score, players in lines
        for key, display in _players(players)
    ]
