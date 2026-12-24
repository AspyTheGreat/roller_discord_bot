"""Small, bounded dice grammar. No Discord imports or expression evaluation."""

import re
from dataclasses import dataclass
from secrets import randbelow

MAX_LENGTH = 100
MAX_TERMS = 8
MAX_DICE = 100
MAX_TIMES = 10
STAT_FORMULA = "4d6dl1"
STAT_COUNT = 6
MIN_STAT_TOTAL = STAT_COUNT * 3
MAX_STAT_TOTAL = STAT_COUNT * 18
MAX_STAT_TRIES = 1_000

# Signs are parsed separately, so spaces never join adjacent numbers.
_DICE = re.compile(
    r"([0-9]*)d([0-9]+|%)(?:(kh|kl|dh|dl)([0-9]+))?", re.IGNORECASE | re.ASCII
)


class DiceError(ValueError):
    """A validation message that is safe to show to a player."""


@dataclass(frozen=True)
class Pool:
    count: int
    sides: int
    keep: int
    highest: bool


@dataclass(frozen=True)
class Throw:
    values: tuple[int, ...]
    kept: frozenset[int]  # Indices distinguish dice tied on the same face.

    @property
    def total(self) -> int:
        return sum(self.values[i] for i in self.kept)


@dataclass(frozen=True)
class Roll:
    terms: tuple[tuple[int, int | Throw], ...]

    @property
    def total(self) -> int:
        return sum(
            sign * (term.total if isinstance(term, Throw) else term)
            for sign, term in self.terms
        )


def _parse_term(text: str) -> Pool | int:
    if re.fullmatch(r"[0-9]{1,4}", text):
        return int(text)
    match = _DICE.fullmatch(text)
    if not match:
        raise DiceError("Try d20+5, 2d6+1d4-2 or 4d6dl1. Use + and - between terms.")
    count_text, sides_text, rule, amount_text = match.groups()
    count = int(count_text or "1")
    sides = 100 if sides_text == "%" else int(sides_text)
    if not 1 <= count <= MAX_DICE:
        raise DiceError(f"Use between 1 and {MAX_DICE} dice per group.")
    if not 1 <= sides <= 100:
        raise DiceError("Choose a die from d1 through d100.")
    if rule is None:
        return Pool(count, sides, count, True)

    rule = rule.lower()
    amount = int(amount_text)
    keep = amount if rule.startswith("k") else count - amount
    if amount < 1 or not 1 <= keep <= count:
        raise DiceError(
            "Keep or drop a positive number of dice and leave at least one."
        )
    return Pool(count, sides, keep, rule in ("kh", "dl"))


def _parse(expression: str, times: int) -> list[tuple[int, Pool | int]]:
    if not 1 <= times <= MAX_TIMES:
        raise DiceError(f"Roll between 1 and {MAX_TIMES} times.")
    if len(expression) > MAX_LENGTH or not expression.strip():
        raise DiceError(f"Use a dice expression of 1 to {MAX_LENGTH} characters.")
    parts = re.split(r"([+-])", expression.strip())
    if len(parts) > 2 * MAX_TERMS - 1:
        raise DiceError(f"Use at most {MAX_TERMS} terms per expression.")
    terms = [(1, _parse_term(parts[0].strip()))]
    for i in range(1, len(parts), 2):
        sign = 1 if parts[i] == "+" else -1
        terms.append((sign, _parse_term(parts[i + 1].strip())))
    count = sum(term.count for _, term in terms if isinstance(term, Pool))
    if not count:
        raise DiceError("Include at least one die, such as d20.")
    if count * times > MAX_DICE:
        raise DiceError(f"Roll up to {MAX_DICE} dice in total, including repeats.")
    return terms


def _throw(pool: Pool) -> Throw:
    values = tuple(randbelow(pool.sides) + 1 for _ in range(pool.count))
    ranked = sorted(range(pool.count), key=values.__getitem__, reverse=pool.highest)
    return Throw(values, frozenset(ranked[: pool.keep]))


def roll(expression: str, times: int = 1) -> list[Roll]:
    """Validate the entire request before rolling any dice."""
    terms = _parse(expression, times)
    return [
        Roll(
            tuple(
                (sign, _throw(term) if isinstance(term, Pool) else term)
                for sign, term in terms
            )
        )
        for _ in range(times)
    ]


def character_stats() -> list[Roll]:
    """Return six unassigned scores in rolled order."""
    return roll(STAT_FORMULA, times=STAT_COUNT)


def reroll_character_stats(
    *, higher_than: int | None = None, lower_than: int | None = None
) -> tuple[list[Roll], int]:
    """Return the first qualifying set of scores and the number of sets rolled."""
    if higher_than is not None and lower_than is not None:
        raise DiceError("Choose either `higher_than` or `lower_than`.")
    if higher_than is not None and higher_than >= MAX_STAT_TOTAL:
        raise DiceError(f"The highest possible stat total is {MAX_STAT_TOTAL}.")
    if lower_than is not None and lower_than <= MIN_STAT_TOTAL:
        raise DiceError(f"The lowest possible stat total is {MIN_STAT_TOTAL}.")

    for tries in range(1, MAX_STAT_TRIES + 1):
        results = character_stats()
        total = sum(result.total for result in results)
        if higher_than is not None and total <= higher_than:
            continue
        if lower_than is not None and total >= lower_than:
            continue
        return results, tries

    raise DiceError(
        f"No stat total met your target in {MAX_STAT_TRIES:,} tries. "
        "Try a less restrictive target."
    )
