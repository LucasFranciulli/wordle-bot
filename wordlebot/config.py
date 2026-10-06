"""Configuration loaded from environment variables (or a local .env file)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import time
from zoneinfo import ZoneInfo

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional (not needed on GitHub Actions)
    pass

DEFAULT_POINTS = "6,5,4,3,2,1,0"  # 1/6, 2/6, 3/6, 4/6, 5/6, 6/6, X/6


def _int_list(raw: str) -> list[int]:
    return [int(x) for x in raw.replace(" ", "").split(",") if x]


@dataclass(frozen=True)
class Config:
    token: str
    source_channel_ids: list[int]  # channels where Wordle results are posted
    results_channel_id: int  # channel where the bot posts the leaderboards
    tz: ZoneInfo
    post_time: time  # local time of the daily post (always-on bot only)
    points: dict[int | None, int]  # tries (None = X) -> points
    guild_id: int | None  # optional: makes slash commands show up instantly

    @classmethod
    def from_env(cls) -> "Config":
        token = os.getenv("DISCORD_TOKEN", "").strip()
        if not token:
            raise SystemExit("DISCORD_TOKEN is not set")

        sources = _int_list(os.getenv("WORDLE_CHANNEL_IDS", ""))
        if not sources:
            raise SystemExit("WORDLE_CHANNEL_IDS is not set")
        results = int(os.getenv("RESULTS_CHANNEL_ID") or sources[0])

        tz = ZoneInfo(os.getenv("TIMEZONE") or "UTC")
        hour, minute = (os.getenv("POST_TIME") or "12:00").split(":")
        post_time = time(int(hour), int(minute), tzinfo=tz)

        values = _int_list(os.getenv("POINTS") or DEFAULT_POINTS)
        if len(values) != 7:
            raise SystemExit("POINTS needs 7 comma-separated numbers: 1/6,2/6,3/6,4/6,5/6,6/6,X")
        points: dict[int | None, int] = {tries: values[tries - 1] for tries in range(1, 7)}
        points[None] = values[6]

        guild = os.getenv("GUILD_ID")
        return cls(
            token=token,
            source_channel_ids=sources,
            results_channel_id=results,
            tz=tz,
            post_time=post_time,
            points=points,
            guild_id=int(guild) if guild else None,
        )
