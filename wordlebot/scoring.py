"""Points and leaderboards."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, tzinfo
from typing import Iterable

from .parser import RawMessage, Result, parse_message


@dataclass
class Standing:
    player_key: str
    display: str
    points: int = 0
    played: int = 0
    solved: int = 0
    solved_tries: int = 0
    distribution: dict[int | None, int] = field(default_factory=dict)

    @property
    def average(self) -> float | None:
        """Average tries over solved puzzles."""
        return self.solved_tries / self.solved if self.solved else None

    def rank_key(self) -> tuple:
        # More points first, then more solved puzzles, then the lower average.
        return (-self.points, -self.solved, self.average or 99.0)


def collect(
    messages: Iterable[RawMessage], tz: tzinfo, aliases: dict[str, int] | None = None
) -> list[Result]:
    """Parses messages; keeps only the first result per player per day."""
    aliases = aliases or {}
    seen: set[tuple[str, date]] = set()
    results: list[Result] = []
    for msg in sorted(messages, key=lambda m: m.id):  # Discord ids are chronological
        for result in parse_message(msg, tz):
            if result.player_key.startswith("name:"):
                user_id = aliases.get(result.player_key.removeprefix("name:"))
                if user_id:
                    result = replace(result, player_key=f"id:{user_id}", display=f"<@{user_id}>")
            key = (result.player_key, result.day)
            if key not in seen:
                seen.add(key)
                results.append(result)
    return results


def leaderboard(
    results: Iterable[Result], points: dict[int | None, int], start: date, end: date
) -> list[Standing]:
    table: dict[str, Standing] = {}
    for r in results:
        if not start <= r.day <= end:
            continue
        s = table.setdefault(r.player_key, Standing(r.player_key, r.display))
        s.points += points[r.tries]
        s.played += 1
        s.distribution[r.tries] = s.distribution.get(r.tries, 0) + 1
        if r.tries is not None:
            s.solved += 1
            s.solved_tries += r.tries
    return sorted(table.values(), key=lambda s: (*s.rank_key(), s.display.lower()))


def ranked(standings: list[Standing]) -> list[tuple[int, Standing]]:
    """Assigns ranks; tied players share a rank (1, 1, 3, ...)."""
    out: list[tuple[int, Standing]] = []
    for i, s in enumerate(standings):
        if i and s.rank_key() == standings[i - 1].rank_key():
            out.append((out[-1][0], s))
        else:
            out.append((i + 1, s))
    return out
