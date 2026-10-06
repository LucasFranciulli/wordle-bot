"""Always-on bot: posts on a schedule and answers slash commands.

Run with:  python -m wordlebot.bot
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

import discord
from discord import app_commands
from discord.ext import tasks

from .config import Config
from .formatting import split_message
from .reports import build_daily, build_monthly, scheduled_posts, send

log = logging.getLogger("wordlebot")


class WordleBot(discord.Client):
    def __init__(self, cfg: Config):
        intents = discord.Intents.default()
        intents.message_content = True  # needed to read the Wordle results
        super().__init__(intents=intents, allowed_mentions=discord.AllowedMentions.none())
        self.cfg = cfg
        self.tree = app_commands.CommandTree(self)
        self.daily_job = tasks.loop(time=cfg.post_time)(self._daily_job)
        self.daily_job.before_loop(self.wait_until_ready)
        _register_commands(self)

    def today(self) -> date:
        return datetime.now(self.cfg.tz).date()

    async def setup_hook(self) -> None:
        if self.cfg.guild_id:
            guild = discord.Object(self.cfg.guild_id)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()
        self.daily_job.start()

    async def on_ready(self) -> None:
        log.info("Logged in as %s — daily post at %s (%s)", self.user, self.cfg.post_time, self.cfg.tz)

    async def _daily_job(self) -> None:
        try:
            channel_id = self.cfg.results_channel_id
            channel = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
            for text in await scheduled_posts(self, self.cfg, self.today()):
                await send(channel, text)
        except Exception:  # keep the loop alive for tomorrow
            log.exception("Daily post failed")


async def _reply(interaction: discord.Interaction, text: str) -> None:
    for chunk in split_message(text):
        await interaction.followup.send(chunk, allowed_mentions=discord.AllowedMentions.none())


def _register_commands(bot: WordleBot) -> None:
    @bot.tree.command(name="wordle-day", description="Results of one Wordle day (default: yesterday)")
    @app_commands.describe(day="Date as YYYY-MM-DD (default: yesterday)")
    async def wordle_day(interaction: discord.Interaction, day: str | None = None) -> None:
        try:
            target = date.fromisoformat(day) if day else bot.today() - timedelta(days=1)
        except ValueError:
            await interaction.response.send_message("Use the format YYYY-MM-DD, e.g. 2026-10-04", ephemeral=True)
            return
        await interaction.response.defer(thinking=True)
        await _reply(interaction, await build_daily(bot, bot.cfg, target))

    @bot.tree.command(name="wordle-month", description="Monthly leaderboard (default: current month)")
    @app_commands.describe(month="Month as YYYY-MM (default: current month)")
    async def wordle_month(interaction: discord.Interaction, month: str | None = None) -> None:
        try:
            target = date.fromisoformat(f"{month}-01") if month else bot.today()
        except ValueError:
            await interaction.response.send_message("Use the format YYYY-MM, e.g. 2026-09", ephemeral=True)
            return
        await interaction.response.defer(thinking=True)
        await _reply(interaction, await build_monthly(bot, bot.cfg, target, bot.today()))


def main() -> None:
    cfg = Config.from_env()
    WordleBot(cfg).run(cfg.token, root_logger=True)


if __name__ == "__main__":
    main()
