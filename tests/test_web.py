"""Use temporary test keys and real signed HTTP bodies. No Discord credentials."""

import json
import os
import time
import unittest
from unittest.mock import patch

from nacl.signing import SigningKey

from app import app

URL = "/api/discord"
GUILD = "123456789012345678"


class WebTests(unittest.TestCase):
    def setUp(self):
        self.key = SigningKey.generate()
        env = patch.dict(
            os.environ,
            {
                "DISCORD_PUBLIC_KEY": bytes(self.key.verify_key).hex(),
                "DISCORD_GUILD_ID": GUILD,
            },
            clear=True,
        )
        env.start()
        self.addCleanup(env.stop)
        self.client = app.test_client()

    def post(self, payload, *, age=0, override=None):
        raw = json.dumps(payload, ensure_ascii=False).encode()
        stamp = str(int(time.time()) - age)
        sig = self.key.sign(stamp.encode() + raw).signature.hex()
        return self.client.post(
            URL,
            data=override if override is not None else raw,
            content_type="application/json",
            headers={"X-Signature-Timestamp": stamp, "X-Signature-Ed25519": sig},
        )

    def command(self, name, **args):
        return self.post(
            {
                "type": 2,
                "guild_id": GUILD,
                "member": {"user": {"id": "42"}},
                "data": {
                    "name": name,
                    "type": 1,
                    "options": [
                        {
                            "name": k,
                            "type": {str: 3, bool: 5, int: 4}[type(v)],
                            "value": v,
                        }
                        for k, v in args.items()
                    ],
                },
            }
        )

    def test_health_does_not_include_settings(self):
        self.assertEqual(
            self.client.get("/").json, {"status": "ready", "endpoint": URL}
        )

    def test_invalid_config_fails_closed(self):
        for field in ("DISCORD_PUBLIC_KEY", "DISCORD_GUILD_ID"):
            with self.subTest(field=field), patch.dict(os.environ, {field: "invalid"}):
                self.assertEqual(self.client.get("/").status_code, 503)
                self.assertEqual(self.post({"type": 1}).status_code, 503)

    def test_discord_validation_ping_needs_no_guild(self):
        response = self.post({"type": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"type": 1})

    def test_missing_or_invalid_signature(self):
        self.assertEqual(self.client.post(URL, json={"type": 1}).status_code, 401)
        self.assertEqual(self.post({"type": 1}, override=b"{}").status_code, 401)
        self.assertEqual(
            self.client.post(
                URL,
                data=b"{}",
                headers={
                    "X-Signature-Timestamp": str(int(time.time())),
                    "X-Signature-Ed25519": "00",
                },
            ).status_code,
            401,
        )

    def test_stale_requests(self):
        self.assertEqual(self.post({"type": 1}, age=400).status_code, 401)

    def test_reject_other_servers_and_dms(self):
        for guild in ("9876", None):
            for kind in (2, 4):
                self.assertEqual(
                    self.post({"type": kind, "guild_id": guild}).status_code, 403
                )

    def test_all_seven_commands(self):
        expectations = {
            "roll": "d20",
            "stats": "4d6dl1",
            "check": "Check",
            "attack": "Attack",
            "initiative": "Initiative",
            "coin": "**",
            "help": "/stats",
        }
        for command, fragment in expectations.items():
            with self.subTest(command=command):
                response = self.command(command)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json["type"], 4)
                data = response.json["data"]
                self.assertIn(fragment, data["content"])
                self.assertEqual(data["allowed_mentions"]["parse"], [])
                self.assertEqual(data.get("flags", 0), 64 if command == "help" else 0)

    def test_private_labels_and_repeats(self):
        data = self.command(
            "roll", dice="3d1+4", times=3, private=True, label="Éclair @everyone"
        ).json["data"]
        self.assertEqual(data["content"].count("**7**"), 3)
        self.assertIn("Éclair", data["content"])
        self.assertEqual(data["flags"], 64)
        self.assertEqual(data["allowed_mentions"], {"parse": []})

    def test_discarded_dice_are_visible(self):
        with patch("dice.randbelow", return_value=5):
            text = self.command("stats").json["data"]["content"]
        self.assertEqual(text.count("~~6~~"), 6)
        self.assertIn("Total 108", text)

    def test_stats_filters_reroll_and_count_tries(self):
        for option, final_draw, total in [("higher_than", 3, 72), ("lower_than", 1, 36)]:
            with (
                self.subTest(option=option),
                patch("dice.randbelow", side_effect=[2] * 24 + [final_draw] * 24),
            ):
                response = self.command("stats", private=True, **{option: 54})
                self.assertEqual(response.status_code, 200)
                data = response.json["data"]
                self.assertIn(f"Total {total}", data["content"])
                self.assertIn("Tries 2", data["content"])
                self.assertEqual(data["flags"], 64)

    def test_invalid_stats_filter_preserves_private_errors(self):
        response = self.command("stats", higher_than=108)
        self.assertEqual(response.status_code, 200)
        data = response.json["data"]
        self.assertIn("highest possible stat total is 108", data["content"])
        self.assertEqual(data["flags"], 64)
        self.assertEqual(self.command("stats", higher_than=True).status_code, 400)

    def test_autocomplete(self):
        result = self.post(
            {
                "type": 4,
                "guild_id": GUILD,
                "data": {
                    "name": "roll",
                    "options": [{"name": "dice", "focused": True, "value": "2d20"}],
                },
            }
        ).json
        self.assertEqual(result["type"], 8)
        self.assertEqual(
            [c["value"] for c in result["data"]["choices"]], ["2d20kh1", "2d20kl1"]
        )

    def test_dice_errors_are_ephemeral(self):
        result = self.command("roll", dice="d101").json["data"]
        self.assertIn("d100", result["content"])
        self.assertEqual(result["flags"], 64)

    def test_bad_private_flag_cannot_create_public_reply(self):
        self.assertEqual(self.command("roll", private="true").status_code, 400)
