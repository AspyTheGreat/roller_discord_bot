"""Maintain the bot's Discord presence. Slash commands stay on Vercel."""

import argparse
import logging
import os
import re
import sys
from getpass import getpass
from pathlib import Path

import discord
from dotenv import dotenv_values

DEFAULT_GAME = "The Dawn Cataclysm"
ROOT_ENV = Path(__file__).resolve().parent.parent / ".env"
PURPOSE_GIF = Path(__file__).resolve().with_name("assets") / "purpose.gif"
PURPOSE_REPLY = "To roll dice"
PURPOSE_WORD = re.compile(r"\bpurpose\b", re.IGNORECASE)
QUESTION_START = re.compile(
    r"^(?:(?:what|which|who|whose|when|where|why|how)\b"
    r"|(?:am|is|are|was|were|do|does|did|have|has|had|can|could|will|would|should)"
    r"\s+(?:i|you|he|she|it|we|they|this|that|the|your)\b)",
    re.IGNORECASE,
)
log = logging.getLogger("nat1.presence")


class PresenceClient(discord.Client):
    def __init__(self, game: str = DEFAULT_GAME):
        super().__init__(
            intents=discord.Intents(guilds=True, guild_messages=True),
            status=discord.Status.online,
            activity=discord.Game(name=game) if game else None,
            allowed_mentions=discord.AllowedMentions.none(),
            max_messages=None,
        )

    async def on_ready(self) -> None:
        log.info("Presence connected as %s (ID %s).", self.user, self.user.id)
        if self.application and self.application.interactions_endpoint_url:
            log.info("Discord has an HTTP endpoint for commands. Try /roll in Discord.")
        else:
            log.warning(
                "No HTTP endpoint reported. Check the selected bot and its Interactions Endpoint URL."
            )

    async def on_resumed(self) -> None:
        log.info("Presence connection resumed.")

    async def on_disconnect(self) -> None:
        log.info("Presence disconnected.")

    async def on_message(self, message: discord.Message) -> None:
        user = self.user
        if (
            user is None
            or message.guild is None
            or message.webhook_id is not None
            or message.author.bot
            or message.author.system
            or message.author.id == user.id
            or message.mention_everyone
        ):
            return
        if not any(mentioned.id == user.id for mentioned in message.mentions):
            return

        # A reply can mention the bot implicitly. Require an ID tag in the text.
        question, direct_mentions = re.subn(rf"<@!?{user.id}>", " ", message.content)
        question = question.strip(" \t\r\n,:")
        if not direct_mentions or not PURPOSE_WORD.search(question):
            return
        if "?" not in question and not QUESTION_START.match(question):
            return

        try:
            gif = discord.File(PURPOSE_GIF)
        except FileNotFoundError:
            log.warning("Purpose GIF missing at %s. Sending text only.", PURPOSE_GIF)
            await message.channel.send(PURPOSE_REPLY)
            return

        try:
            await message.channel.send(PURPOSE_REPLY, file=gif)
        finally:
            gif.close()


def settings(trial: bool) -> tuple[str, str]:
    # Only the explicit local trial reads the existing repo's .env.
    local = (
        dotenv_values(ROOT_ENV, interpolate=False)
        if trial and ROOT_ENV.is_file()
        else {}
    )
    token = (
        os.environ.get("DISCORD_TOKEN") or local.get("DISCORD_TOKEN") or ""
    ).strip()
    if not token and trial and sys.stdin.isatty():
        token = getpass("Discord bot token for this run only (hidden): ").strip()
    if not token:
        raise SystemExit(
            "Missing DISCORD_TOKEN. Set it in the service's runtime variables."
        )
    game = os.environ.get(
        "PRESENCE_ACTIVITY", local.get("PRESENCE_ACTIVITY", DEFAULT_GAME)
    )
    return token, (game or "").strip()[:128]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--trial", action="store_true", help="Use the local .env or a hidden prompt."
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    log.setLevel(logging.INFO)
    # The client warns about disabled voice and external HTTP delivery by default.
    logging.getLogger("discord.client").setLevel(logging.ERROR)
    token, game = settings(args.trial)
    try:
        PresenceClient(game).run(token, reconnect=True, log_handler=None)
    except discord.LoginFailure:
        raise SystemExit(
            "Discord rejected DISCORD_TOKEN. Use the raw bot token for your dice app."
        ) from None


if __name__ == "__main__":
    main()
