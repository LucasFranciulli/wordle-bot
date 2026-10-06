# Wordle Leaderboard Bot 🟩

A Discord bot that does your friend's end-of-month job for them. It reads the
Wordle results posted in your server and:

- **every day** posts yesterday's results and the month's standings so far
- **on the 1st of every month** posts the final leaderboard for the month
  before and names the champion

You can host it for free. See **[HOSTING.md](HOSTING.md)**.

---

## Example posts

**Daily:**

> 🟩 **Wordle #1,934 — Monday, October 5**
> 👑 **2/6** — @Lucas
> **4/6** — @Ana
> **X/6** — @Juan
>
> 📊 **October so far**
> 🥇 @Lucas — **9 pts** · 2 played · 2 solved · avg 2.50
> 🥈 @Juan — **3 pts** · 2 played · 1 solved · avg 4.00
> 🥈 @Ana — **3 pts** · 1 played · 1 solved · avg 4.00

**Monthly (on the 1st):**

> 🏆 **Wordle leaderboard — September 2026** 🏆
>
> 🥇 @Lucas — **88 pts** · 24 played · 24 solved · avg 3.33
>  `2/6×3  3/6×12  4/6×8  5/6×1`
> 🥈 @Ana — **80 pts** · 23 played · 22 solved · avg 3.55
>  …
>
> 👑 Congratulations @Lucas, Wordle champion of September 2026!

The bot shows names as mentions, but they **don't ping** anyone.

---

## How scoring works

"Whoever solved the most puzzles in the fewest tries wins" works out to points
per puzzle:

| Result | 1/6 | 2/6 | 3/6 | 4/6 | 5/6 | 6/6 | X (failed) |
|--------|-----|-----|-----|-----|-----|-----|------------|
| Points | 6   | 5   | 4   | 3   | 2   | 1   | 0          |

Each player's points for the month are added up, so you score by **playing
often** and by **solving in few tries**. Skipping a day gives 0 points for that
day.

When two players have the same points, the tie is broken like this:
1. more puzzles solved
2. lower average number of tries
3. if it's still equal, they share the place (two 🥈, for example)

To change the points, set `POINTS` (for example `POINTS=10,8,6,4,2,1,0`).

---

## Which results the bot reads

The bot reads every message in the Wordle channel(s) and picks up two formats.

**1. A result pasted from Wordle's Share button.** The person who posted it is
the player, and the date comes from the puzzle number:
```
Wordle 1,934 3/6*

⬛🟨⬛⬛⬛
🟩🟩🟩🟩🟩
```

**2. The daily summary from the official Wordle app in Discord.** Every player
listed gets a result. The summary describes *yesterday*, counted from when it
was posted, in your `TIMEZONE`:
```
Your group is on a 12 day streak! 🔥 Here are yesterday's results:
👑 3/6: @Lucas @Juan
4/6: @Ana
X/6: @Pedro
```

Other rules:
- Each player gets **one result per day**. If someone pastes their result and
  also appears in the app summary, it counts once (the earliest message wins).
- Ordinary chat is ignored. A line like "I got 3/6: lol" isn't counted because
  it doesn't name a player.
- The bot **doesn't store anything**. Every report re-reads the channel history
  for that period, so nothing gets lost if the bot restarts, and a corrected
  (edited) result is picked up. The catch is that **deleted messages no longer
  count**.
- Past months work too. On the first run you can get the leaderboard for any
  earlier month, as long as the messages are still in the channel.

> ⚠️ I couldn't check the Wordle app's exact message format against a real
> server. The parser accepts a few variations, but **do a dry run first** (see
> below). If some results are missing, copy one of the app's messages and
> adjust `SUMMARY_LINE_RE` in `wordlebot/parser.py`.

---

## Project layout

```
wordlebot/
  config.py      settings, read from environment variables / .env
  parser.py      turns a Discord message into Wordle results
  scoring.py     points, de-duplication, leaderboard ranking
  formatting.py  the text of the daily/monthly posts
  reports.py     reads the channel history and builds the posts
  run_once.py    posts once and exits (for GitHub Actions / cron)
  bot.py         always-on bot: daily schedule + slash commands
tests/           unit tests (pytest)
.github/workflows/wordle.yml   free daily schedule on GitHub Actions
```

There are **two ways to run it**. Use only one, or you'll get double posts.

| | `run_once.py` (cron mode) | `bot.py` (always-on) |
|---|---|---|
| Daily + monthly posts | ✅ | ✅ |
| Slash commands `/wordle-day`, `/wordle-month` | ❌ | ✅ |
| Needs a server running 24/7 | ❌ | ✅ |
| Free host | GitHub Actions (easiest) | Oracle Cloud free VM, old PC, Raspberry Pi |

---

## Step 1: Create the Discord bot

1. Go to <https://discord.com/developers/applications> and click **New Application**. Name it something like "Wordle Bot".
2. Open the **Bot** tab:
   - Click **Reset Token** and copy the token. This is your `DISCORD_TOKEN`.
     **Keep it secret.** Anyone who has it controls your bot.
   - Under *Privileged Gateway Intents*, turn on **MESSAGE CONTENT INTENT**.
     Without it the bot sees empty messages.
3. Open **OAuth2 → URL Generator**:
   - Scopes: `bot` and `applications.commands`
   - Bot permissions: **View Channels**, **Send Messages**, **Read Message History**
   - Open the generated URL and add the bot to your server.
4. Get the channel IDs. In Discord go to *User Settings → Advanced* and turn on
   **Developer Mode**, then right-click the Wordle channel and choose
   **Copy Channel ID**.
   - The bot must be able to see that channel. Check the channel permissions if it's private.

## Step 2: Try it on your PC

```powershell
cd "D:\LUCAS\python Chulito\botWordleServer"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt

copy .env.example .env      # then open .env and fill it in

python -m wordlebot.run_once --dry-run --debug
```

`--dry-run` prints the posts and sends nothing. `--debug` also lists every
result found this month, which helps you check that the parser reads your
channel correctly.

Other useful commands:

```powershell
python -m wordlebot.run_once --dry-run --mode monthly --date 2026-10-01   # September leaderboard
python -m wordlebot.run_once                                              # really post it
python -m wordlebot.bot                                                   # start the always-on bot
pytest                                                                    # run the tests
```

## Settings (`.env` or environment variables)

| Variable | Required | Meaning |
|---|---|---|
| `DISCORD_TOKEN` | ✅ | Bot token |
| `WORDLE_CHANNEL_IDS` | ✅ | Channel(s) where results are posted, comma-separated |
| `RESULTS_CHANNEL_ID` | | Where the bot posts (default: first Wordle channel) |
| `TIMEZONE` | | e.g. `America/Argentina/Buenos_Aires` (default `UTC`). Decides what "yesterday" and "end of month" mean |
| `POST_TIME` | | `HH:MM` local time for the daily post. **Always-on bot only.** With GitHub Actions, edit the cron line instead |
| `POINTS` | | 7 numbers for 1/6…6/6,X (default `6,5,4,3,2,1,0`) |
| `GUILD_ID` | | Server ID. Makes slash commands appear right away (always-on bot only) |

## Slash commands (always-on bot only)

- `/wordle-day [day:YYYY-MM-DD]`: results for one day (default: yesterday) plus the month so far
- `/wordle-month [month:YYYY-MM]`: leaderboard for a month (default: the current month, so far)

## Good to know

- **Post time:** the Wordle app posts its "yesterday's results" summary when the
  first person plays the new day. Post around midday so most people's results
  are already in. Anything that comes in later is still counted in the monthly
  leaderboard, because that one re-reads everything.
- **Players without a mention:** if the app lists someone as plain text
  (`@Name` rather than a real mention), the bot matches the name to a user who
  has posted or been mentioned in the channel. If no match is found, that name
  still counts as its own player.
