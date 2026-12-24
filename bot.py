"""Discord slash commands for a single server. Run with python bot.py."""

import logging
import os
from pathlib import Path
from secrets import choice
from typing import Literal

import discord
from discord import app_commands
from dotenv import load_dotenv

from dice import MAX_LENGTH, MAX_TIMES, DiceError
from messages import HELP, d20_text, roll_text, stats_text

logger = logging.getLogger(__name__)

Mode = Literal["normal", "advantage", "disadvantage"]
Modifier = app_commands.Range[int, -999, 999]
Target = app_commands.Range[int, 0, 999]
Label = app_commands.Range[str, 1, 60]

EXAMPLES = (
    "d20",
    "d4",
    "d6",
    "d8",
    "d10",
    "d12",
    "d100",
    "d1",
    "d20+5",
    "2d6+3",
    "2d20kh1",
    "2d20kl1",
    "4d6dl1",
    "8d6",
)


async def respond(
    interaction: discord.Interaction, text: str, private: bool, label: str | None = None
) -> None:
    # A one-line code span keeps player labels separate from the result.
    prefix = f"{interaction.user.mention} · "
    if label:
        clean = " ".join(label.split()).replace("`", "'")[:60]
        if clean:
            prefix += f"`{clean}` · "
    await interaction.response.send_message(
        prefix + text,
        ephemeral=private,
        allowed_mentions=discord.AllowedMentions.none(),
    )


@app_commands.command(
    name="roll",
    description="Roll any die from d1 to d100 or a formula. Defaults to d20.",
)
@app_commands.describe(
    dice="Try d20+5, 2d6+1d4-2, 4d6dl1 or 2d20kh1",
    times="Number of independent rolls, up to 10",
    label="Optional roll name, such as Fireball",
    private="Show the result only to you",
)
async def roll_command(
    interaction: discord.Interaction,
    dice: app_commands.Range[str, 1, MAX_LENGTH] = "d20",
    times: app_commands.Range[int, 1, MAX_TIMES] = 1,
    label: Label | None = None,
    private: bool = False,
) -> None:
    try:
        text = roll_text(dice, times)
    except DiceError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return
    await respond(interaction, text, private, label)


@roll_command.autocomplete("dice")
async def suggest_dice(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    prefix = current.strip().lower()
    return [
        app_commands.Choice(name=s, value=s) for s in EXAMPLES if s.startswith(prefix)
    ]


@app_commands.command(
    name="stats",
    description="Roll six ability scores using 4d6 and drop one lowest die per score.",
)
@app_commands.describe(private="Show the result only to you")
async def stats_command(
    interaction: discord.Interaction, private: bool = False
) -> None:
    await respond(interaction, stats_text(), private)


@app_commands.command(
    name="check", description="Roll a d20 ability check or save against an optional DC."
)
@app_commands.describe(
    modifier="Total bonus or penalty",
    mode="Normal, advantage or disadvantage",
    dc="Optional difficulty class",
    label="Skill or save, such as Perception",
    private="Show the result only to you",
)
async def check_command(
    interaction: discord.Interaction,
    modifier: Modifier = 0,
    mode: Mode = "normal",
    dc: Target | None = None,
    label: Label | None = None,
    private: bool = False,
) -> None:
    await respond(interaction, d20_text("Check", modifier, mode, dc), private, label)


@app_commands.command(
    name="attack",
    description="Roll to hit with an optional AC. Natural 20 crits and natural 1 misses.",
)
@app_commands.describe(
    modifier="Total attack bonus or penalty",
    mode="Normal, advantage or disadvantage",
    ac="Optional armor class",
    label="Attack name, such as Longbow",
    private="Show the result only to you",
)
async def attack_command(
    interaction: discord.Interaction,
    modifier: Modifier = 0,
    mode: Mode = "normal",
    ac: Target | None = None,
    label: Label | None = None,
    private: bool = False,
) -> None:
    await respond(interaction, d20_text("Attack", modifier, mode, ac), private, label)


@app_commands.command(
    name="initiative",
    description="Roll individual initiative with an optional modifier.",
)
@app_commands.describe(
    modifier="Initiative bonus or penalty",
    mode="Normal, advantage or disadvantage",
    label="Creature or character name",
    private="Show the result only to you",
)
async def initiative_command(
    interaction: discord.Interaction,
    modifier: Modifier = 0,
    mode: Mode = "normal",
    label: Label | None = None,
    private: bool = False,
) -> None:
    await respond(interaction, d20_text("Initiative", modifier, mode), private, label)


@app_commands.command(name="coin", description="Flip a coin.")
@app_commands.describe(private="Show the result only to you")
async def coin_command(interaction: discord.Interaction, private: bool = False) -> None:
    await respond(interaction, f"**{choice(('Heads', 'Tails'))}**", private)


@app_commands.command(
    name="help", description="See dice examples and command options. Only you see this."
)
async def help_command(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(HELP, ephemeral=True)


class DiceClient(discord.Client):
    def __init__(self, guild_id: int):
        super().__init__(
            intents=discord.Intents(guilds=True),
            allowed_mentions=discord.AllowedMentions.none(),
        )
        self.server = discord.Object(id=guild_id)
        self.tree = app_commands.CommandTree(self, fallback_to_global=False)
        for command in (
            roll_command,
            stats_command,
            check_command,
            attack_command,
            initiative_command,
            coin_command,
            help_command,
        ):
            self.tree.add_command(command, guild=self.server)

    async def setup_hook(self) -> None:
        synced = await self.tree.sync(guild=self.server)
        logger.info("Synced %d commands to server %s", len(synced), self.server.id)

    async def on_ready(self) -> None:
        logger.info("Ready as %s. Try /help in your server.", self.user)


def settings() -> tuple[str, int]:
    load_dotenv(Path(__file__).with_name(".env"), interpolate=False)
    token = os.getenv("DISCORD_TOKEN", "").strip()
    server = os.getenv("DISCORD_GUILD_ID", "").strip()
    if not token:
        raise SystemExit("Set DISCORD_TOKEN in .env using the token from the Bot page.")
    if not (
        server.isascii()
        and server.isdecimal()
        and len(server) <= 20
        and 0 < int(server) < 2**64
    ):
        raise SystemExit(
            "Set DISCORD_GUILD_ID in .env using Copy Server ID in Discord."
        )
    return token, int(server)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    token, guild_id = settings()
    try:
        DiceClient(guild_id).run(token, log_handler=None)
    except discord.LoginFailure:
        raise SystemExit(
            "Login failed. Check DISCORD_TOKEN and restart the bot."
        ) from None
    except discord.Forbidden:
        raise SystemExit(
            "Check the server ID and install the app with bot and applications.commands."
        ) from None


if __name__ == "__main__":
    main()
