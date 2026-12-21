from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class ReadBlock:
    dwell_ms: float
    micro_moves: int   # tiny mouse jiggles during this block
    will_hover: bool   # hover over a nearby interactive element at end


def partition_dwell(total_seconds: float, rng: random.Random,
                    *, min_block: float = 1.4,
                    max_block: float = 9.0) -> list[ReadBlock]:
    """Split a dwell into gaussian-ish read blocks with periodic micro-moves."""
    out: list[ReadBlock] = []
    remaining_ms = total_seconds * 1000.0
    while remaining_ms > 400:
        block = rng.uniform(min_block, max_block) * 1000.0
        block = min(block, remaining_ms)
        out.append(ReadBlock(
            dwell_ms=block,
            micro_moves=rng.choices((0, 1, 2), weights=(55, 35, 10))[0],
            will_hover=rng.random() < 0.22,
        ))
        remaining_ms -= block
    return out


def typo_plan(word: str, rng: random.Random,
              *, typo_rate: float = 0.03) -> list[tuple[str, bool]]:
    """Return a list of (char, is_typo) events. A typo is a wrong char followed
    by a backspace in the caller, so planners get one entry per wrong char."""
    plan: list[tuple[str, bool]] = []
    for ch in word:
        if ch.isalpha() and rng.random() < typo_rate:
            neighbor = _keyboard_neighbor(ch, rng)
            plan.append((neighbor, True))
        plan.append((ch, False))
    return plan


_KEY_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")


def _keyboard_neighbor(ch: str, rng: random.Random) -> str:
    low = ch.lower()
    for row in _KEY_ROWS:
        if low in row:
            i = row.index(low)
            candidates = []
            if i > 0:
                candidates.append(row[i - 1])
            if i < len(row) - 1:
                candidates.append(row[i + 1])
            if not candidates:
                return ch
            pick = rng.choice(candidates)
            return pick.upper() if ch.isupper() else pick
    return ch
