"""The kinds of changes. Each one returns a new picture, or nothing if it would not look right."""

from collections.abc import Callable
from dataclasses import dataclass
from random import Random

import cv2
import numpy as np

from .blend import PUTTING, Cutout, cut, find_places, hide, paste, settle
from .picture import to_lab, to_rgb
from .regions import Thing

SCALES = (0.65, 0.7, 1.35, 1.45)
TURNS = (-140, -100, -70, 70, 100, 140)
# Less colourful things have no hue to change.
MIN_CHROMA = 18
# Hues closer than this, in degrees, are the same paint in different light.
SAME_HUE = 30


@dataclass(frozen=True)
class Subject:
    """A thing, the picture it is in and the same picture without it."""

    pixels: np.ndarray
    thing: Thing
    cutout: Cutout
    # Nothing if the background can't be restored.
    without: np.ndarray | None


Change = Callable[[Subject, Random], np.ndarray | None]


def choose_subject(pixels: np.ndarray, thing: Thing) -> Subject:
    cutout = cut(pixels, thing.x, thing.y, thing.mask)
    return Subject(pixels, thing, cutout, hide(pixels, cutout))


def remove(subject: Subject, rng: Random) -> np.ndarray | None:
    return subject.without


def add(subject: Subject, rng: Random) -> np.ndarray | None:
    """One more of the same, on a similar background."""
    w, h = subject.cutout.size
    return _put(subject, subject.pixels, rng, 6, lambda dx, dy: (dx >= w * 1.1) | (dy >= h * 1.1))


def move(subject: Subject, rng: Random) -> np.ndarray | None:
    w, h = subject.cutout.size
    return _put(subject, subject.without, rng, 1, lambda dx, dy: (dx / w) ** 2 + (dy / h) ** 2 > 0.15)


def mirror(subject: Subject, rng: Random) -> np.ndarray | None:
    cutout = subject.cutout
    x, _, w, _ = cv2.boundingRect(cutout.inside)
    left = cutout.x + 2 * x + w - cutout.inside.shape[1]
    return paste(subject.without, cutout.pixels[:, ::-1], cutout.inside[:, ::-1], left, cutout.y)


def resize(subject: Subject, rng: Random) -> np.ndarray | None:
    """The bottom stays in place, so that nothing hangs in the air."""
    cutout, scale = subject.cutout, rng.choice(SCALES)
    smooth = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    piece = cv2.resize(cutout.pixels, None, fx=scale, fy=scale, interpolation=smooth)
    inside = cv2.resize(cutout.inside, piece.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    x, y, w, h = cv2.boundingRect(cutout.inside)
    left = round(cutout.x + (x + w / 2) * (1 - scale))
    top = round(cutout.y + (y + h) * (1 - scale))
    return paste(subject.without, piece, inside, left, top)


def repaint(subject: Subject, rng: Random) -> np.ndarray | None:
    cutout, thing = subject.cutout, subject.thing
    top, left = thing.y - cutout.y, thing.x - cutout.x
    h, w = thing.mask.shape
    mask = np.zeros(cutout.inside.shape, np.float32)
    mask[top : top + h, left : left + w] = thing.mask

    lab = to_lab(cutout.pixels)
    if not _has_own_colour(lab, mask > 0, cutout.rim > 0):
        return None
    angle = np.radians(rng.choice(TURNS))
    turn = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])
    alpha = _follow_edges(lab[..., 0] / 100, mask)[..., None]
    lab[..., 1:] += (lab[..., 1:] @ turn - lab[..., 1:]) * alpha
    result = subject.pixels.copy()
    result[cutout.y :, cutout.x :][: mask.shape[0], : mask.shape[1]] = to_rgb(lab)
    return result


# The second value is true if the change needs the background behind the thing.
CHANGES: dict[str, tuple[Change, bool]] = {
    "removed": (remove, True),
    "added": (add, True),
    "moved": (move, True),
    "mirrored": (mirror, True),
    "resized": (resize, True),
    "repainted": (repaint, False),
}


def _put(
    subject: Subject, onto: np.ndarray, rng: Random, reach: float, allowed: Callable
) -> np.ndarray | None:
    thing = subject.cutout
    h, w = thing.inside.shape
    behind = subject.without[thing.y : thing.y + h, thing.x : thing.x + w]
    places = find_places(onto, behind, thing, PUTTING, reach, allowed)
    if not places:
        return None
    x, y = settle(onto, thing.pixels, thing.inside, [rng.choice(places)])
    return paste(onto, thing.pixels, thing.inside, x, y)


def _has_own_colour(lab: np.ndarray, inside: np.ndarray, rim: np.ndarray) -> bool:
    """One paint inside and another one around. A shadow on a cap is not a thing of its own."""
    colour = np.median(lab[inside], axis=0)[1:]

    def share_of_same(pixels: np.ndarray) -> float:
        chroma = np.linalg.norm(pixels, axis=1)
        cosine = pixels @ colour / np.maximum(chroma * np.linalg.norm(colour), 1e-6)
        return float(((cosine > np.cos(np.radians(SAME_HUE))) & (chroma > MIN_CHROMA / 2)).mean())

    return (
        np.linalg.norm(colour) >= MIN_CHROMA
        and share_of_same(lab[inside][:, 1:]) > 0.7
        and share_of_same(lab[rim][:, 1:]) < 0.35
    )


def _follow_edges(
    guide: np.ndarray, mask: np.ndarray, radius: int = 5, smoothness: float = 1e-3
) -> np.ndarray:
    """A guided filter: the soft edge of the mask snaps to the edges in the picture."""

    def blur(values: np.ndarray) -> np.ndarray:
        return cv2.blur(values, (2 * radius + 1, 2 * radius + 1))

    mean_guide, mean_mask = blur(guide), blur(mask)
    slope = (blur(guide * mask) - mean_guide * mean_mask) / (blur(guide**2) - mean_guide**2 + smoothness)
    return np.clip(blur(slope) * guide + blur(mean_mask - slope * mean_guide), 0, 1)
