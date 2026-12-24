"""Exercise real command definitions with local fake Discord responses."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import bot
import messages


class DiscordTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = bot.DiceClient(123456789012345678)
        self.send = AsyncMock()
        self.interaction = SimpleNamespace(
            user=SimpleNamespace(mention="<@123456789012345678>"),
            response=SimpleNamespace(send_message=self.send),
        )

    async def asyncTearDown(self):
        await self.client.close()

    async def invoke(self, name, **options):
        self.send.reset_mock()
        command = self.client.tree.get_command(name, guild=self.client.server)
        await command.callback(self.interaction, **options)
        self.send.assert_awaited_once()
        return self.send.await_args.args[0], self.send.await_args.kwargs

    async def test_only_target_server_is_synced(self):
        tree = self.client.tree
        self.assertEqual(tree.get_commands(), [])
        self.assertFalse(self.client.intents.message_content)
        commands = tree.get_commands(guild=self.client.server)
        with patch.object(tree, "sync", new=AsyncMock(return_value=commands)) as sync:
            await self.client.setup_hook()
            sync.assert_awaited_once_with(guild=self.client.server)
        payloads = {c.name: c.to_dict(tree) for c in commands}
        self.assertEqual(
            set(payloads),
            {"roll", "stats", "check", "attack", "initiative", "coin", "help"},
        )
        self.assertTrue(payloads["roll"]["options"][0]["autocomplete"])
        stats_options = {option["name"] for option in payloads["stats"]["options"]}
        self.assertEqual(stats_options, {"private", "higher_than", "lower_than"})

    async def test_autocomplete_examples_also_parse(self):
        examples = await bot.suggest_dice(self.interaction, "")
        self.assertLessEqual(len(examples), 25)
        for example in examples:
            self.assertTrue(messages.roll_text(example.value))

    async def test_default_d20_is_visible(self):
        with patch("dice.randbelow", return_value=9) as draw:
            text, options = await self.invoke("roll")
        draw.assert_called_once_with(20)
        self.assertIn("**10** = [10]", text)
        self.assertFalse(options["ephemeral"])

    async def test_private_roll_and_label(self):
        text, options = await self.invoke(
            "roll", dice="2d1+1", label="`Shot`\n@everyone", private=True
        )
        self.assertIn("**3**", text)
        self.assertIn("'Shot' @everyone", text)
        self.assertTrue(options["ephemeral"])
        self.assertEqual(options["allowed_mentions"].to_dict()["parse"], [])

    async def test_invalid_roll_is_private(self):
        text, options = await self.invoke("roll", dice="d101")
        self.assertIn("d100", text)
        self.assertTrue(options["ephemeral"])

    async def test_filtered_stats_show_total_and_tries(self):
        with patch("dice.randbelow", side_effect=[2] * 24 + [3] * 24):
            text, options = await self.invoke("stats", higher_than=54, private=True)
        self.assertIn("Total 72", text)
        self.assertIn("Tries 2", text)
        self.assertTrue(options["ephemeral"])

    async def test_stats_reroll_errors_are_private(self):
        text, options = await self.invoke("stats", higher_than=75, lower_than=85)
        self.assertIn("Choose either", text)
        self.assertTrue(options["ephemeral"])

    async def test_large_output_fits_one_message(self):
        with patch("dice.randbelow", return_value=99):
            text, _ = await self.invoke(
                "roll", dice="10d100kh1" + "-9999" * 7, times=10, label="A" * 60
            )
        self.assertIn("10. **-69893**", text)
        self.assertLessEqual(len(text), 2000)

    async def test_all_roll_commands_respect_privacy(self):
        for name in ("roll", "stats", "check", "attack", "initiative", "coin"):
            with self.subTest(name=name):
                text, options = await self.invoke(name, private=True)
                self.assertTrue(options["ephemeral"])
                self.assertTrue(text.startswith(self.interaction.user.mention))

    async def test_help_is_private(self):
        text, options = await self.invoke("help")
        self.assertTrue(options["ephemeral"])
        self.assertIn("/stats", text)
        self.assertIn("higher_than", text)
        self.assertIn("lower_than", text)


class SettingsTests(unittest.TestCase):
    @patch("bot.load_dotenv")
    def test_missing_configuration_stops_before_login(self, _):
        with (
            patch.dict(os.environ, {}, clear=True),
            self.assertRaisesRegex(SystemExit, "DISCORD_TOKEN"),
        ):
            bot.main()

    @patch("bot.load_dotenv")
    def test_bad_id_stops_before_login(self, _):
        for server in ("", "0", "12.5", "abc", "-1", "9" * 21):
            with (
                self.subTest(server=server),
                patch.dict(os.environ, DISCORD_TOKEN="dummy", DISCORD_GUILD_ID=server),
                self.assertRaisesRegex(SystemExit, "DISCORD_GUILD_ID"),
            ):
                bot.main()
