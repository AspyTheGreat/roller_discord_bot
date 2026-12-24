"""One local command sync. No Gateway connection or web server is started."""

import asyncio
import logging

import discord

from bot import DiceClient, settings


async def sync_commands() -> None:
    token, server_id = settings()
    async with DiceClient(server_id) as client:
        # Client.login() runs DiceClient.setup_hook() exactly once.
        await client.login(token)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        asyncio.run(sync_commands())
    except discord.LoginFailure:
        raise SystemExit("Check DISCORD_TOKEN in your local .env file.") from None
    except discord.Forbidden:
        raise SystemExit(
            "Check the server ID and install the app on that server."
        ) from None
