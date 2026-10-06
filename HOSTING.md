# Free hosting

There are two free ways to host the bot. Pick **one**. Running both gives you double posts.

| Option | Cost | Credit card | Effort | Slash commands |
|---|---|---|---|---|
| **A. GitHub Actions** (recommended) | Free | No | ~10 min | ❌ |
| **B. Oracle Cloud "Always Free" VM** | Free | Yes (identity check only) | ~45 min | ✅ |
| C. A PC / Raspberry Pi at home | Electricity | No | ~15 min | ✅ |

> Free plans change. These details were right when this was written, so check
> the provider's current terms before you rely on them.

---

## Option A: GitHub Actions (recommended)

This needs no server. Once a day GitHub starts a short job (about 30 seconds)
that reads the channel, posts the results, and stops. The workflow is already
in `.github/workflows/wordle.yml`.

**Why it's free:** private repositories get 2,000 free Actions minutes a month,
and this bot uses about 15.

### Steps

1. Create a **private** repository on GitHub, for example `wordle-bot`.
   Use a private one because on public repos GitHub turns off scheduled
   workflows after 60 days with no commits.
2. Push this folder to it:
   ```powershell
   cd "D:\LUCAS\python Chulito\botWordleServer"
   git init
   git add .
   git commit -m "Wordle leaderboard bot"
   git branch -M main
   git remote add origin https://github.com/<your-user>/wordle-bot.git
   git push -u origin main
   ```
   `.env` is in `.gitignore`, so your token is **not** uploaded. Keep it that way.
3. In the repository, go to **Settings → Secrets and variables → Actions**:
   - **Secrets** tab → *New repository secret*:
     - `DISCORD_TOKEN` = your bot token
   - **Variables** tab → *New repository variable*:
     - `WORDLE_CHANNEL_IDS` = the Wordle channel ID
     - `TIMEZONE` = e.g. `America/Argentina/Buenos_Aires`
     - (optional) `RESULTS_CHANNEL_ID`, `POINTS`
4. Test it: go to **Actions → Wordle leaderboard → Run workflow** and tick
   **dry_run**. Open the run's log and you should see the post it *would* send.
   Run it again with dry_run off to really post.
5. That's it. It now runs every day by itself.

### Changing the post time

Edit the `cron` line in `.github/workflows/wordle.yml`. It is **always in UTC**:

| You want (Argentina, UTC-3) | cron |
|---|---|
| 09:00 | `0 12 * * *` |
| 12:00 | `0 15 * * *` (default) |
| 20:00 | `0 23 * * *` |

Scheduled runs can start 5–30 minutes late when GitHub is busy. That's normal.

---

## Option B: Oracle Cloud Always Free VM (24/7, with slash commands)

Oracle's "Always Free" tier includes small virtual machines that don't expire.
Sign-up asks for a credit card to verify your identity. Free-tier resources
aren't charged as long as you don't upgrade the account.

1. Sign up at <https://www.oracle.com/cloud/free/> and choose a home region near you.
2. **Create a VM instance**:
   - Image: **Ubuntu 22.04 or 24.04**
   - Shape: `VM.Standard.E2.1.Micro` (AMD) or `VM.Standard.A1.Flex` (ARM,
     1 OCPU / 6 GB is plenty). Both are marked *Always Free eligible*.
   - Download the SSH key it offers.
   - The bot only makes outgoing connections, so you **don't** need to open any ports.
3. Connect from Windows PowerShell:
   ```powershell
   ssh -i path\to\key.key ubuntu@<public-ip>
   ```
4. Install the bot on the VM:
   ```bash
   sudo apt update && sudo apt install -y python3-venv git
   git clone https://github.com/<your-user>/wordle-bot.git   # or copy the folder with scp
   cd wordle-bot
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   cp .env.example .env && nano .env      # fill it in, set POST_TIME and GUILD_ID
   .venv/bin/python -m wordlebot.run_once --dry-run --debug   # quick check
   ```
5. Make it run forever and restart by itself, using a systemd service:
   ```bash
   sudo tee /etc/systemd/system/wordlebot.service > /dev/null <<'EOF'
   [Unit]
   Description=Wordle leaderboard Discord bot
   After=network-online.target
   Wants=network-online.target

   [Service]
   User=ubuntu
   WorkingDirectory=/home/ubuntu/wordle-bot
   ExecStart=/home/ubuntu/wordle-bot/.venv/bin/python -m wordlebot.bot
   Restart=always
   RestartSec=10

   [Install]
   WantedBy=multi-user.target
   EOF

   sudo systemctl daemon-reload
   sudo systemctl enable --now wordlebot
   journalctl -u wordlebot -f        # view logs (Ctrl+C to exit)
   ```
6. To update the bot later: `git pull && sudo systemctl restart wordlebot`.

If you use this option, **delete or disable the GitHub workflow** so you don't get double posts.

> Google Cloud's free `e2-micro` VM (US regions only) works the same way, using
> the same steps from step 3 on.

---

## Option C: Your own PC or a Raspberry Pi

This only works while the machine is on.

- **Always-on mode:** `python -m wordlebot.bot` (on Linux, use the systemd service from Option B).
- **Cron mode on Windows:** create a task in *Task Scheduler* that runs every day at 12:00:
  - Program: `D:\LUCAS\python Chulito\botWordleServer\.venv\Scripts\python.exe`
  - Arguments: `-m wordlebot.run_once`
  - Start in: `D:\LUCAS\python Chulito\botWordleServer`

---

## What about Render / Railway / Fly.io / Replit?

These are often suggested, but at the time of writing none of them are a good
fit for a free, always-on Discord bot. Their free plans either put apps to
sleep when there's no web traffic, give you a trial credit that runs out, or
are no longer offered to new accounts. A Discord bot needs to stay connected
all the time, so GitHub Actions (A) or Oracle (B) are the reliable free choices.
