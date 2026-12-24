"""Render compact Discord messages with visible dice and dropped results."""

from dice import STAT_FORMULA, Roll, Throw, character_stats, roll

D20 = {"normal": "d20", "advantage": "2d20kh1", "disadvantage": "2d20kl1"}

HELP = """**Dice at the table**
`/roll` defaults to a d20. In the dice field, try any of these
• `d37` or `d100` for a single die with 1 to 100 sides
• `2d6+1d4-2` for mixed dice and modifiers
• `4d6dl1` to drop one lowest die
• `2d20kh1` for advantage or `2d20kl1` for disadvantage
Use `kh` / `kl` to keep the highest / lowest and `dh` / `dl` to drop them.
`times` repeats a roll. Up to 10 repeats and 100 dice in total.

**Character and combat**
`/stats` rolls six unassigned scores. Crossed-out dice are discarded.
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


def stats_text() -> str:
    results = character_stats()
    scores = sorted((r.total for r in results), reverse=True)
    lines = [
        f"**Character stats** · `{STAT_FORMULA}` × 6",
        "**Highest first**  "
        + " / ".join(map(str, scores))
        + f"  ·  **Total {sum(scores)}**",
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
