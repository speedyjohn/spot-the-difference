from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from itertools import batched
from random import Random

import cv2
import numpy as np

from .changes import CHANGES, Subject, choose_subject
from .faces import face_mask
from .picture import to_lab
from .regions import Thing, find_things

# More than a player asks for, the rest are spares.
POOL = 16
MAX_ATTEMPTS = 160
# Some kinds nearly always work and would take over.
MAX_SAME_KIND = 5
# How much luck counts next to a clear outline when things are chosen.
LUCK = 0.25
BATCH = 8
# A change has to be at least this clear, see _clarity.
MIN_CLARITY = 0.02
VISIBLE = 12
STRONG = 50


@dataclass(frozen=True)
class Difference:
    """A patch that turns the original into the changed picture in one place."""

    kind: str
    x: int
    y: int
    pixels: np.ndarray
    clarity: float


def make_puzzle(pixels: np.ndarray, seed: int) -> list[Difference]:
    """Differences that never touch each other, in random order."""
    rng = Random(seed)
    taken = face_mask(pixels)
    things = sorted(find_things(pixels), key=lambda thing: thing.outline + LUCK * rng.random(), reverse=True)

    found: list[Difference] = []
    for subject in _subjects(pixels, things[:MAX_ATTEMPTS], taken):
        used = Counter(difference.kind for difference in found)
        for kind in rng.sample(list(CHANGES), len(CHANGES)):
            change, needs_background = CHANGES[kind]
            if used[kind] == MAX_SAME_KIND or (needs_background and subject.without is None):
                continue
            changed = change(subject, rng)
            difference = changed is not None and _compare(pixels, changed, kind)
            if not difference:
                continue
            place = _around(difference)
            if not taken[place].any():
                taken[place] = True
                found.append(difference)
                break
        if len(found) == POOL:
            break
    return found


def _subjects(pixels: np.ndarray, things: list[Thing], taken: np.ndarray) -> Iterator[Subject]:
    """Restoring the background is the slow part, so it is done for several things at once."""

    def is_free(thing: Thing) -> bool:
        h, w = thing.mask.shape
        return not taken[thing.y : thing.y + h, thing.x : thing.x + w].any()

    with ThreadPoolExecutor() as pool:
        for batch in batched(things, BATCH):
            for subject in pool.map(partial(choose_subject, pixels), filter(is_free, batch)):
                if is_free(subject.thing):
                    yield subject


def apply(pixels: np.ndarray, differences: list[Difference]) -> np.ndarray:
    result = pixels.copy()
    for difference in differences:
        h, w = difference.pixels.shape[:2]
        result[difference.y : difference.y + h, difference.x : difference.x + w] = difference.pixels
    return result


def _compare(before: np.ndarray, after: np.ndarray, kind: str) -> Difference | None:
    x, y, w, h = cv2.boundingRect((before != after).any(axis=2).astype(np.uint8))
    if not w:
        return None
    place = np.s_[y : y + h, x : x + w]
    clarity = _clarity(before[place], after[place], before.shape[0] * before.shape[1])
    return Difference(kind, x, y, after[place], clarity) if clarity >= MIN_CLARITY else None


def _clarity(before: np.ndarray, after: np.ndarray, area: int) -> float:
    """The side of a square that would be as noticeable, as a share of the picture's side.

    The blur leaves out texture: other leaves on the same tree are not a difference anyone can find.
    """
    blurred = [cv2.GaussianBlur(to_lab(pixels), (0, 0), np.sqrt(area) / 250) for pixels in (before, after)]
    contrast = np.linalg.norm(blurred[0] - blurred[1], axis=2)
    return float(np.sqrt(np.minimum(contrast[contrast > VISIBLE], STRONG).sum() / STRONG / area))


def _around(difference: Difference) -> tuple[slice, slice]:
    h, w = difference.pixels.shape[:2]
    margin = 6
    return np.s_[
        max(0, difference.y - margin) : difference.y + h + margin,
        max(0, difference.x - margin) : difference.x + w + margin,
    ]
