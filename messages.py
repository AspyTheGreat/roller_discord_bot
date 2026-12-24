"""Render compact Discord messages with visible dice and dropped results."""

from dataclasses import dataclass
from secrets import choice

from dice import (
    MAX_STAT_TRIES,
    STAT_COUNT,
    STAT_FORMULA,
    DiceError,
    Roll,
    Throw,
    reroll_character_stats,
    roll,
)

D20 = {"normal": "d20", "advantage": "2d20kh1", "disadvantage": "2d20kl1"}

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


HELP = f"""**Dice at the table**
`/roll` defaults to a d20. In the dice field, try any of these
• `d37` or `d100` for a single die with 1 to 100 sides
• `2d6+1d4-2` for mixed dice and modifiers
• `4d6dl1` to drop one lowest die
• `2d20kh1` for advantage or `2d20kl1` for disadvantage
Use `kh` / `kl` to keep the highest / lowest and `dh` / `dl` to drop them.
`times` repeats a roll. Up to 10 repeats and 100 dice in total.

**Character and combat**
`/stats` rolls six unassigned scores. Crossed-out dice are discarded.
Use `higher_than` or `lower_than` to reroll all six scores until their total is strictly above or below your target.
Results show the number of tries. The bot stops after {MAX_STAT_TRIES:,} tries.
`/check` rolls a d20 with an optional modifier, mode and DC.
`/attack` compares against optional AC and handles natural 1 and 20.
`/initiative` rolls individual initiative. `/coin` flips a coin.
Rolls are visible in the channel unless you set `private` to True."""


def breakdown(result: Roll) -> str:
    parts = []
    for index, (sign, term) in enumerate(result.terms):
        if index:
            parts.append("+" if sign == 1 else "-")
        if isinstance(term, Throw):
            faces = [
                str(value) if i in term.kept else f"~~{value}~~"
                for i, value in enumerate(term.values)
            ]
            parts.append("[" + ", ".join(faces) + "]")
        else:
            parts.append(str(term))
    return " ".join(parts)


def roll_text(expression: str, times: int = 1) -> str:
    results = roll(expression, times)
    formula = " ".join(expression.split())
    repeat = f" × {times}" if times > 1 else ""
    lines = [f"`{formula}`{repeat}"]
    for i, result in enumerate(results, 1):
        prefix = f"{i}. " if times > 1 else ""
        lines.append(f"{prefix}**{result.total}** = {breakdown(result)}")
    return "\n".join(lines)


def stats_text(*, higher_than: int | None = None, lower_than: int | None = None) -> str:
    results, tries = reroll_character_stats(
        higher_than=higher_than, lower_than=lower_than
    )
    scores = sorted((r.total for r in results), reverse=True)
    lines = [
        f"**Character stats** · `{STAT_FORMULA}` × {STAT_COUNT}",
        "**Highest first**  "
        + " / ".join(map(str, scores))
        + f"  ·  **Total {sum(scores)}**  ·  **Tries {tries:,}**",
        "",
    ]
    for i, result in enumerate(results, 1):
        modifier = (result.total - 10) // 2
        lines.append(f"{i}. **{result.total}** ({modifier:+d}) = {breakdown(result)}")
    return "\n".join(lines)


def d20_text(kind: str, modifier: int, mode: str, target: int | None = None) -> str:
    formula = D20[mode] + (f"{modifier:+d}" if modifier else "")
    result = roll(formula)[0]
    natural = result.total - modifier
    title = f"**{kind}**"
    if mode != "normal":
        title += f" · {mode}"
    if target is not None:
        title += f" · {'AC' if kind == 'Attack' else 'DC'} {target}"

    notes = []
    if natural in (1, 20):
        notes.append(f"Natural {natural}")
    if kind == "Attack":
        if natural == 20:
            notes.append("Critical hit")
        elif natural == 1:
            notes.append("Automatic miss")
        elif target is not None:
            notes.append("Hit" if result.total >= target else "Miss")
    elif kind == "Check" and target is not None:
        notes.append("Pass" if result.total >= target else "Fail")

    line = f"**{result.total}** = {breakdown(result)}"
    return f"{title} · `{formula}`\n" + " · ".join([line, *notes])


@dataclass(frozen=True)
class Reply:
    content: str
    private: bool


def suggestions(current: str) -> list[str]:
    prefix = current.strip().lower()
    return [s for s in EXAMPLES if s.startswith(prefix)]


def command_reply(
    mention: str,
    command: str,
    *,
    dice: str = "d20",
    times: int = 1,
    modifier: int = 0,
    mode: str = "normal",
    dc: int | None = None,
    ac: int | None = None,
    label: str | None = None,
    private: bool = False,
    higher_than: int | None = None,
    lower_than: int | None = None,
) -> Reply:
    """Both delivery methods share all game rules, messages and visibility."""
    if command == "help":
        return Reply(HELP, True)
    if command == "roll":
        try:
            text = roll_text(dice, times)
        except DiceError as error:
            return Reply(str(error), True)
    elif command == "stats":
        try:
            text = stats_text(higher_than=higher_than, lower_than=lower_than)
        except DiceError as error:
            return Reply(str(error), True)
    elif command == "check":
        text = d20_text("Check", modifier, mode, dc)
    elif command == "attack":
        text = d20_text("Attack", modifier, mode, ac)
    elif command == "initiative":
        text = d20_text("Initiative", modifier, mode)
    elif command == "coin":
        text = f"**{choice(('Heads', 'Tails'))}**"
    else:
        return Reply("Unknown command. Try /help.", True)

    prefix = f"{mention} · "
    if label:
        clean = " ".join(label.split()).replace("`", "'")[:60]
        if clean:
            prefix += f"`{clean}` · "
    return Reply(prefix + text, private)
