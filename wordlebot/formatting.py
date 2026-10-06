"""Builds the text of the messages the bot posts."""
from __future__ import annotations

from datetime import date

from .parser import Result, puzzle_number
from .scoring import Standing, ranked

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}
TRIES_ORDER: list[int | None] = [1, 2, 3, 4, 5, 6, None]


def _label(tries: int | None) -> str:
    return "X/6" if tries is None else f"{tries}/6"


def _standing_line(rank: int, s: Standing) -> str:
    medal = MEDALS.get(rank, f"`{rank}.`")
    avg = f"{s.average:.2f}" if s.average is not None else "—"
    return f"{medal} {s.display} — **{s.points} pts** · {s.played} played · {s.solved} solved · avg {avg}"


def daily_message(day: date, results: list[Result], standings: list[Standing] | None = None) -> str:
    lines = [f"🟩 **Wordle #{puzzle_number(day):,} — {day:%A, %B} {day.day}**"]
    if not results:
        lines.append("Nobody posted a result for this puzzle 😴")
    else:
        solved = [r.tries for r in results if r.tries is not None]
        best = min(solved) if solved else None
        for tries in TRIES_ORDER:
            players = [r.display for r in results if r.tries == tries]
            if players:
                crown = "👑 " if tries is not None and tries == best else ""
                lines.append(f"{crown}**{_label(tries)}** — {', '.join(players)}")

    if standings:
        lines += ["", f"📊 **{day:%B} so far**"]
        lines += [_standing_line(rank, s) for rank, s in ranked(standings)]
    return "\n".join(lines)


def monthly_message(
    month_start: date, standings: list[Standing], points: dict[int | None, int], final: bool = True
) -> str:
    month = f"{month_start:%B %Y}"
    title = f"🏆 **Wordle leaderboard — {month}** 🏆" if final else f"📊 **Wordle leaderboard — {month} (so far)**"
    lines = [title, ""]
    if not standings:
        lines.append("No Wordle results this month 😴")
        return "\n".join(lines)

    for rank, s in ranked(standings):
        lines.append(_standing_line(rank, s))
        dist = "  ".join(f"{_label(t)}×{s.distribution[t]}" for t in TRIES_ORDER if s.distribution.get(t))
        lines.append(f" `{dist}`")

    if final:
        winners = ", ".join(s.display for rank, s in ranked(standings) if rank == 1)
        lines += ["", f"👑 Congratulations {winners}, Wordle champion of {month}!"]

    scale = " · ".join(f"{_label(t)} = {points[t]}" for t in TRIES_ORDER)
    lines += ["", f"-# Points: {scale}"]
    return "\n".join(lines)


def split_message(text: str, limit: int = 1900) -> list[str]:
    """Splits text on line breaks so each chunk fits Discord's 2000-char limit."""
    chunks: list[str] = []
    current = ""
    for line in text.split("\n"):
        if current and len(current) + len(line) + 1 > limit:
            chunks.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)
    return chunks
