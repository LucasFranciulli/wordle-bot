from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from wordlebot.config import Config
from wordlebot.formatting import daily_message, monthly_message, split_message
from wordlebot.parser import RawMessage, parse_message, puzzle_date, puzzle_number
from wordlebot.scoring import collect, leaderboard, ranked

TZ = ZoneInfo("America/Argentina/Buenos_Aires")
POINTS = {1: 6, 2: 5, 3: 4, 4: 3, 5: 2, 6: 1, None: 0}

_next_id = iter(range(1000, 10**6))


def msg(content, author_id=1, when=datetime(2026, 10, 5, 15, 0, tzinfo=timezone.utc)):
    return RawMessage(next(_next_id), author_id, f"user{author_id}", content, when)


def test_puzzle_numbers():
    assert puzzle_number(date(2024, 3, 15)) == 1000
    assert puzzle_date(1000) == date(2024, 3, 15)


def test_parse_share_button():
    [r] = parse_message(msg("Wordle 1,569 3/6*\n\n⬛🟨⬛⬛⬛\n🟩🟩🟩🟩🟩", author_id=42), TZ)
    assert (r.player_key, r.day, r.tries) == ("id:42", puzzle_date(1569), 3)


def test_parse_share_variants():
    assert parse_message(msg("Wordle 1.569 X/6"), TZ)[0].tries is None
    assert parse_message(msg("wordle #1569 4/6"), TZ)[0].day == puzzle_date(1569)
    assert parse_message(msg("Wordle 1 569 2/6"), TZ)[0].tries == 2


def test_parse_wordle_app_summary():
    text = (
        "**Your group is on a 12 day streak!** 🔥 Here are yesterday's results:\n"
        "👑 3/6: <@1> <@2>\n"
        "4/6: <@!3>\n"
        "X/6: @Pedro Gomez @ana"
    )
    results = parse_message(msg(text, author_id=999), TZ)
    got = {(r.player_key, r.tries) for r in results}
    assert got == {("id:1", 3), ("id:2", 3), ("id:3", 4), ("name:pedro gomez", None), ("name:ana", None)}
    assert all(r.day == date(2026, 10, 4) for r in results)  # "yesterday"


def test_summary_day_uses_local_timezone():
    # 01:00 UTC on Oct 5 is still Oct 4 in Buenos Aires -> results are for Oct 3
    late = datetime(2026, 10, 5, 1, 0, tzinfo=timezone.utc)
    [r] = parse_message(msg("Here are yesterday's results:\n3/6: <@1>", when=late), TZ)
    assert r.day == date(2026, 10, 3)


def test_ignores_regular_chat():
    assert parse_message(msg("I got 3/6: so close lol"), TZ) == []
    assert parse_message(msg("hello"), TZ) == []


def test_collect_dedupes_and_resolves_aliases():
    day = date(2026, 10, 4)
    share = msg(f"Wordle {puzzle_number(day):,} 3/6", author_id=7)
    summary = msg("Here are yesterday's results:\n3/6: @Lucas\n5/6: <@8>",
                  when=datetime(2026, 10, 5, 15, tzinfo=timezone.utc))
    results = collect([summary, share], TZ, aliases={"lucas": 7})
    assert sorted((r.player_key, r.day, r.tries) for r in results) == [
        ("id:7", day, 3),  # share + summary for the same person/day count once
        ("id:8", day, 5),
    ]


def test_leaderboard_ranking_and_ties():
    msgs = [
        msg("Wordle 1,560 3/6", author_id=1), msg("Wordle 1,561 4/6", author_id=1),  # 4+3 = 7
        msg("Wordle 1,560 2/6", author_id=2), msg("Wordle 1,561 X/6", author_id=2),  # 5+0 = 5
        msg("Wordle 1,560 1/6", author_id=3),                                        # 6
        msg("Wordle 1,560 5/6", author_id=4), msg("Wordle 1,561 6/6", author_id=4),  # 2+1 = 3
        msg("Wordle 1,560 4/6", author_id=5),                                        # 3
        msg("Wordle 1,560 4/6", author_id=6),                                        # 3
    ]
    board = leaderboard(collect(msgs, TZ), POINTS, date(2025, 1, 1), date(2027, 1, 1))
    assert [(rank, s.player_key, s.points) for rank, s in ranked(board)] == [
        (1, "id:1", 7), (2, "id:3", 6), (3, "id:2", 5),
        (4, "id:4", 3),  # 2 solved beats 1 solved
        (5, "id:5", 3), (5, "id:6", 3),  # exact tie
    ]


def test_leaderboard_respects_period():
    msgs = [msg("Wordle 1,569 3/6"), msg("Wordle 1,540 3/6")]
    board = leaderboard(collect(msgs, TZ), POINTS, puzzle_date(1569), puzzle_date(1569))
    assert board[0].played == 1


def test_messages_render():
    results = collect([msg("Wordle 1,569 2/6", 1), msg("Wordle 1,569 X/6", 2), msg("Wordle 1,569 2/6", 3)], TZ)
    day = puzzle_date(1569)
    board = leaderboard(results, POINTS, day, day)
    daily = daily_message(day, results, board)
    assert "👑 **2/6** — <@1>, <@3>" in daily
    assert "**X/6** — <@2>" in daily
    monthly = monthly_message(day.replace(day=1), board, POINTS)
    assert "Congratulations <@1>, <@3>" in monthly
    assert "so far" in monthly_message(day.replace(day=1), board, POINTS, final=False)
    assert "Nobody posted" in daily_message(day, [])
    # The bot's own posts must never be parsed as results.
    assert parse_message(msg(daily), TZ) == [] and parse_message(msg(monthly), TZ) == []


def test_split_message():
    text = "\n".join(f"line {i:04d} " + "x" * 50 for i in range(200))
    chunks = split_message(text)
    assert all(len(c) <= 1900 for c in chunks)
    assert "\n".join(chunks) == text


def test_config(monkeypatch):
    monkeypatch.setenv("DISCORD_TOKEN", "t")
    monkeypatch.setenv("WORDLE_CHANNEL_IDS", "1, 2")
    monkeypatch.setenv("RESULTS_CHANNEL_ID", "")
    monkeypatch.setenv("POINTS", "10,8,6,4,2,1,0")
    cfg = Config.from_env()
    assert cfg.source_channel_ids == [1, 2] and cfg.results_channel_id == 1
    assert cfg.points[1] == 10 and cfg.points[None] == 0
