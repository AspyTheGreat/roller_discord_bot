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
                expected_intents = discord.Intents(guilds=True, guild_messages=True)
                self.assertEqual(client.intents.value, expected_intents.value)
                self.assertFalse(client.intents.message_content)
                self.assertFalse(client.intents.members)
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


class PurposeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = worker.PresenceClient()
        self.addAsyncCleanup(self.client.close)
        self.bot_user = SimpleNamespace(id=123456789012345678)
        self.client._connection.user = self.bot_user
        self.mention = f"<@{self.bot_user.id}>"

    def make_message(self, content, **overrides):
        message = SimpleNamespace(
            author=SimpleNamespace(id=234567890123456789, bot=False, system=False),
            guild=object(),
            webhook_id=None,
            mention_everyone=False,
            mentions=[self.bot_user],
            content=content,
            channel=SimpleNamespace(send=AsyncMock()),
        )
        vars(message).update(overrides)
        return message

    async def test_purpose_questions_send_one_message_with_gif(self):
        asset = Path(worker.__file__).resolve().parent / "assets" / "purpose.gif"
        questions = [
            f"{self.mention} What is your purpose?",
            f"{self.mention} WHAT IS YOUR PURPOSE?",
            f"What exactly is your purpose {self.mention}?",
            f"{self.mention} what's your purpose",
            f"{self.mention} Purpose?",
            f"<@!{self.bot_user.id}>, Can you explain your purpose",
        ]
        for question in questions:
            with self.subTest(question=question), patch("worker.discord.File") as file:
                message = self.make_message(question)
                await self.client.on_message(message)
                file.assert_called_once_with(asset)
                message.channel.send.assert_awaited_once_with(
                    "To roll dice", file=file.return_value
                )
                file.return_value.close.assert_called_once_with()

    async def test_messages_without_a_direct_purpose_question_are_ignored(self):
        messages = [
            self.make_message("What is your purpose?", mentions=[]),
            self.make_message("What is your purpose?"),  # An implicit reply mention.
            self.make_message(f"{self.mention} Hello"),
            self.make_message(f"{self.mention} Was that done purposely?"),
            self.make_message(f"{self.mention} Were you being purposeful?"),
            self.make_message(f"{self.mention} What have you repurposed?"),
            self.make_message(f"{self.mention} You serve a purpose."),
            self.make_message(
                "@everyone What is your purpose?", mentions=[], mention_everyone=True
            ),
            self.make_message(
                "@here What is your purpose?", mentions=[], mention_everyone=True
            ),
            self.make_message(f"@everyone {self.mention} Purpose?", mention_everyone=True),
            self.make_message(f"`{self.mention}` What is your purpose?", mentions=[]),
        ]
        with patch("worker.discord.File") as file:
            for message in messages:
                with self.subTest(content=message.content):
                    await self.client.on_message(message)
                    message.channel.send.assert_not_awaited()
            file.assert_not_called()

    async def test_bot_webhook_system_and_dm_messages_are_ignored(self):
        cases = [
            {"author": SimpleNamespace(id=8, bot=True, system=False)},
            {"author": SimpleNamespace(id=self.bot_user.id, bot=False, system=False)},
            {"author": SimpleNamespace(id=8, bot=False, system=True)},
            {"webhook_id": 8},
            {"guild": None},
        ]
        for change in cases:
            with self.subTest(change=change), patch("worker.discord.File") as file:
                message = self.make_message(f"{self.mention} Purpose?", **change)
                await self.client.on_message(message)
                file.assert_not_called()
                message.channel.send.assert_not_awaited()

    async def test_missing_gif_sends_text_and_logs_warning(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(worker, "PURPOSE_GIF", Path(directory) / "purpose.gif"),
            self.assertLogs("nat1.presence", level="WARNING") as logs,
        ):
            message = self.make_message(f"{self.mention} Purpose?")
            await self.client.on_message(message)
        message.channel.send.assert_awaited_once_with("To roll dice")
        self.assertIn("Purpose GIF missing", logs.output[0])

    def test_bundled_asset_has_gif_header(self):
        with worker.PURPOSE_GIF.open("rb") as gif:
            self.assertIn(gif.read(6), (b"GIF87a", b"GIF89a"))
