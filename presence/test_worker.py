"""These checks use synthetic credentials and never contact Discord."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord
from discord import app_commands
from discord.http import HTTPClient

import worker


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env_file = root / ".env"
        self.enterContext(patch.object(worker, "ROOT_ENV", self.env_file))

    def test_hosted_never_uses_local_file_or_prompt(self):
        self.env_file.write_text("DISCORD_TOKEN=dummy-file", encoding="utf-8")
        with (
            patch.object(worker, "getpass") as prompt,
            self.assertRaisesRegex(SystemExit, "DISCORD_TOKEN"),
        ):
            worker.settings(False)
        prompt.assert_not_called()

    def test_local_prefers_runtime_over_dotenv(self):
        self.env_file.write_text("DISCORD_TOKEN=dummy-file", encoding="utf-8")
        self.assertEqual(worker.settings(True)[0], "dummy-file")
        os.environ["DISCORD_TOKEN"] = "dummy-env"
        self.assertEqual(worker.settings(True)[0], "dummy-env")

    def test_local_prompt_writes_nothing(self):
        with (
            patch("sys.stdin.isatty", return_value=True),
            patch.object(worker, "getpass", return_value="dummy-input"),
        ):
            self.assertEqual(worker.settings(True)[0], "dummy-input")
        self.assertFalse(self.env_file.exists())

    def test_game_can_be_customized_or_hidden(self):
        os.environ.update(DISCORD_TOKEN="dummy", PRESENCE_ACTIVITY="Dice night")
        self.assertEqual(worker.settings(False)[1], "Dice night")
        os.environ["PRESENCE_ACTIVITY"] = ""
        self.assertEqual(worker.settings(False)[1], "")


class GatewayTests(unittest.IsolatedAsyncioTestCase):
    async def test_ready_with_http_commands_and_no_sync(self):
        user = {
            "id": "7",
            "username": "Dice",
            "discriminator": "0",
            "avatar": None,
            "bot": True,
        }
        app = SimpleNamespace(
            id=7, interactions_endpoint_url="https://example.com/api/discord", flags=0
        )
        with (
            patch.object(HTTPClient, "static_login", return_value=user),
            patch.object(worker.PresenceClient, "application_info", return_value=app),
            patch.object(app_commands.CommandTree, "sync", new=AsyncMock()) as sync,
            patch.object(
                HTTPClient,
                "request",
                side_effect=AssertionError("Unexpected API request"),
            ),
            self.assertLogs("nat1.presence", level="INFO") as logs,
        ):
            async with worker.PresenceClient() as client:
                await client.login("fake-only")
                self.assertEqual(client.intents.value, 0)
                self.assertEqual(client.status, discord.Status.online)
                self.assertEqual(client.activity.name, "The Dawn Cataclysm")
                self.assertIsNone(client._connection._command_tree)
                await client.on_ready()
                await client.on_resumed()
                await client.on_disconnect()
        sync.assert_not_awaited()
        self.assertIn("Presence connected", logs.output[0])
        self.assertIn("HTTP endpoint", logs.output[1])
        self.assertNotIn("fake-only", str(logs.output))

    async def test_online_without_activity(self):
        async with worker.PresenceClient("") as client:
            self.assertIsNone(client.activity)
            self.assertEqual(client.status, discord.Status.online)
