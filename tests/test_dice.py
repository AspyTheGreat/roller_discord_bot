import unittest
from unittest.mock import patch

import dice
import messages


def faces(*values):
    """Feed specified 1-based die faces to randbelow, rejecting bad test data."""
    sequence = iter(values)

    def draw(sides):
        value = next(sequence)
        if not 1 <= value <= sides:
            raise AssertionError(f"Cannot roll {value} on a d{sides}")
        return value - 1

    return patch("dice.randbelow", side_effect=draw)


class RollingTests(unittest.TestCase):
    def test_every_die_includes_both_endpoints(self):
        for sides in range(1, 101):
            with self.subTest(sides=sides), faces(1, sides):
                low, high = dice.roll(f"d{sides}", 2)
                self.assertEqual((low.total, high.total), (1, sides))

    def test_d1_always_one(self):
        self.assertEqual(dice.roll("100d1")[0].total, 100)

    def test_percentile(self):
        with faces(100):
            self.assertEqual(dice.roll("d%")[0].total, 100)

    def test_mixed_groups_and_negative_result(self):
        with faces(1, 2, 4, 8):
            self.assertEqual(dice.roll(" 2D6 + 1d4 - d8 - 2 ")[0].total, -3)

    def test_keep_drop(self):
        for suffix, expected in [("kh2", 11), ("kl2", 3), ("dh1", 8), ("dl1", 13)]:
            with self.subTest(suffix=suffix), faces(5, 1, 6, 2):
                self.assertEqual(dice.roll("4d6" + suffix)[0].total, expected)

    def test_stats_ties_drop_exactly_one_per_group(self):
        with faces(*([1, 1, 6, 3] * 6)) as draw:
            results = dice.character_stats()
        self.assertEqual(draw.call_count, 24)
        self.assertEqual([r.total for r in results], [10] * 6)
        for result in results:
            self.assertEqual(messages.breakdown(result).count("~~1~~"), 1)

    def test_stats_rolled_order_min_and_max(self):
        with faces(*(n for n in range(1, 7) for _ in range(4))):
            text = messages.stats_text()
        self.assertIn("18 / 15 / 12 / 9 / 6 / 3", text)
        self.assertIn("Total 63", text)
        self.assertIn("Tries 1", text)
        self.assertIn("1. **3** (-4)", text)
        self.assertIn("6. **18** (+4)", text)
        self.assertEqual(text.count("~~"), 12)

    def test_stats_reroll_whole_sets_until_total_strictly_meets_target(self):
        for option, first, last in [("higher_than", 2, 4), ("lower_than", 4, 2)]:
            rolls = [first] * 24 + [3] * 24 + [last] * 24
            with self.subTest(option=option), faces(*rolls) as draw:
                results, tries = dice.reroll_character_stats(**{option: 54})
                self.assertEqual(tries, 3)
                self.assertEqual(draw.call_count, 72)
                self.assertEqual([result.total for result in results], [3 * last] * 6)

    def test_stats_reroll_rejects_invalid_filters_before_rolling(self):
        invalid_filters = [
            {"higher_than": 108},
            {"lower_than": 18},
            {"higher_than": 70, "lower_than": 90},
        ]
        with patch("dice.randbelow") as draw:
            for filters in invalid_filters:
                with self.subTest(filters=filters), self.assertRaises(dice.DiceError):
                    dice.reroll_character_stats(**filters)
            draw.assert_not_called()

    def test_stats_reroll_reports_attempts_if_it_reaches_the_limit(self):
        with (
            patch("dice.MAX_STAT_TRIES", 2),
            faces(*([3] * 48)) as draw,
            self.assertRaisesRegex(dice.DiceError, "in 2 tries"),
        ):
            dice.reroll_character_stats(higher_than=54)
        self.assertEqual(draw.call_count, 48)

    def test_repeats_roll_fresh_dice(self):
        with faces(1, 2, 5, 6):
            self.assertEqual([r.total for r in dice.roll("2d6+3", 2)], [6, 14])

    def test_invalid_input_rejected_before_randomness(self):
        invalid = [
            "",
            " ",
            "d0",
            "d101",
            "0d6",
            "101d1",
            "99d6+2d8",
            "d20 + 0d4",
            "d6++1",
            "d6-",
            "d20d6",
            "1 2d6",
            "2d6kh3",
            "4d6dl4",
            "4d6dl0",
            "2d20kl0",
            "2d20dh3",
            "2d20kh",
            "d1+10000",
            "4+5",
            "d6*2",
            "d20" + "+1" * 8,
            "0" * 100 + "d6",
            "print(42)",
            "d20 + @everyone",
        ]
        with patch("dice.randbelow") as draw:
            for expression in invalid:
                with (
                    self.subTest(expression=expression),
                    self.assertRaises(dice.DiceError),
                ):
                    dice.roll(expression)
            draw.assert_not_called()

    def test_limits_include_repeats(self):
        for expr, times in [("11d6", 10), ("d20", 0), ("d20", 11), ("d20", -1)]:
            with self.subTest(times=times), self.assertRaises(dice.DiceError):
                dice.roll(expr, times)
        self.assertEqual(len(dice.roll("10d6", 10)), 10)


class CombatTests(unittest.TestCase):
    def test_advantage_uses_kept_die_and_modifier_once(self):
        with faces(1, 12):
            text = messages.d20_text("Check", 3, "advantage", 15)
        self.assertIn("**15** = [~~1~~, 12] + 3", text)
        self.assertIn("Pass", text)
        self.assertNotIn("Natural", text)

    def test_disadvantage_and_negative_modifier(self):
        with faces(20, 8):
            text = messages.d20_text("Attack", -2, "disadvantage", 7)
        self.assertIn("**6** = [~~20~~, 8] - 2", text)
        self.assertIn("Miss", text)
        self.assertNotIn("Critical", text)

    def test_attack_natural_one_and_twenty_override_armor_class(self):
        with faces(1, 20):
            self.assertIn(
                "Automatic miss", messages.d20_text("Attack", 15, "normal", 10)
            )
            self.assertIn("Critical hit", messages.d20_text("Attack", -5, "normal", 25))

    def test_check_uses_total_even_on_natural_one_or_twenty(self):
        with faces(1, 20):
            self.assertIn("Pass", messages.d20_text("Check", 15, "normal", 10))
            self.assertIn("Fail", messages.d20_text("Check", -5, "normal", 25))

    def test_attack_equal_to_ac_hits(self):
        with faces(11):
            self.assertIn("Hit", messages.d20_text("Attack", 4, "normal", 15))
