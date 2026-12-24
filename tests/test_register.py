"""Exercise discord.py login and server-only command registration offline."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from discord import app_commands
from discord.http import HTTPClient

import register


class RegisterTests(unittest.IsolatedAsyncioTestCase):
    async def test_sync_once_without_gateway(self):
        user = {
            "id": "7",
            "username": "Dice",
            "discriminator": "0",
            "avatar": None,
            "bot": True,
        }
        app = SimpleNamespace(
            id=123, interactions_endpoint_url="https://example.com/api/discord", flags=0
        )
        with (
            patch.object(register, "settings", return_value=("dummy", 42)),
            patch.object(HTTPClient, "static_login", return_value=user),
            patch.object(register.DiceClient, "application_info", return_value=app),
            patch.object(
                app_commands.CommandTree, "sync", new=AsyncMock(return_value=[None] * 7)
            ) as sync,
            patch.object(register.DiceClient, "connect", new=AsyncMock()) as connect,
            self.assertLogs("discord.client", level="WARNING"),
            self.assertLogs("bot", level="INFO") as log,
        ):
            await register.sync_commands()
        self.assertIn("Synced 7 commands", log.output[-1])
        sync.assert_awaited_once()
        self.assertEqual(sync.await_args.kwargs["guild"].id, 42)
        connect.assert_not_awaited()
