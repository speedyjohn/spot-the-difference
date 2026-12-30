"""Hiding a thing and pasting one so that no seam is left."""

from collections.abc import Callable
from dataclasses import dataclass

import cv2
import numpy as np

from .picture import to_lab

# Nothing hides a misfit larger than this, in Lab units.
MAX_MISFIT = 16
# How uneven the light on both sides of a seam may be, in RGB levels.
MAX_SEAM = 34
# How much of that light has to be corrected smoothly. More than this looks like a smudge.
MAX_SMUDGE = 12
# How many of the best places are compared by their seam.
CANDIDATES = 15
COARSE_SIDE = 36


@dataclass(frozen=True)
class Fit:
    """What counts when two places are compared, next to the texture of the rim."""

    # The part behind the thing. A new thing should not cover another one.
    middle: float
    # An even difference in brightness or tint. Pasting removes most of it.
    tint: float


HIDING = Fit(middle=0.1, tint=0.2)
PUTTING = Fit(middle=0.7, tint=0.8)


@dataclass(frozen=True)
class Cutout:
    """A piece of the picture with a rim of background around the thing itself."""

    x: int
    y: int
    pixels: np.ndarray
    inside: np.ndarray
    rim: np.ndarray

    @property
    def size(self) -> tuple[int, int]:
        """Width and height of the part that is replaced."""
        return cv2.boundingRect(self.inside)[2:]

    def tolerance(self) -> float:
        """How large a misfit stays unnoticed. Leaves and gravel forgive a lot, a plain wall nothing."""
        lab = to_lab(self.pixels)
        texture = np.linalg.norm(lab - cv2.blur(lab, (5, 5)), axis=2)
        return min(MAX_MISFIT, 5.5 + 2 * float(np.median(texture[self.rim > 0])))


def cut(pixels: np.ndarray, x: int, y: int, mask: np.ndarray) -> Cutout:
    """The mask grows a little, because the edge of a thing always bleeds into the background."""
    grow = max(3, round(max(pixels.shape) / 220))
    band = max(5, round(np.sqrt(mask.sum()) / 5))
    margin = grow + band + 1
    inside = _dilate(np.pad(mask, margin).astype(np.uint8), grow)
    rim = _dilate(inside, band) - inside

    left, top = max(0, x - margin), max(0, y - margin)
    right = min(pixels.shape[1], x - margin + inside.shape[1])
    bottom = min(pixels.shape[0], y - margin + inside.shape[0])
    visible = np.s_[top - y + margin : bottom - y + margin, left - x + margin : right - x + margin]
    return Cutout(left, top, pixels[top:bottom, left:right], inside[visible], rim[visible])


def hide(pixels: np.ndarray, thing: Cutout) -> np.ndarray | None:
    """Covers the thing with a piece of background that has the same surroundings, if there is one."""
    w, h = thing.size
    expected = _interpolate(thing.pixels, thing.rim)
    places = find_places(pixels, expected, thing, HIDING, 4, lambda dx, dy: (dx >= w) | (dy >= h))
    if not places:
        return None
    x, y = settle(pixels, thing.pixels, thing.inside, places[:CANDIDATES])
    donor = pixels[y : y + thing.pixels.shape[0], x : x + thing.pixels.shape[1]]
    return paste(pixels, donor, thing.inside, thing.x, thing.y)


def find_places(
    pixels: np.ndarray,
    expected: np.ndarray,
    thing: Cutout,
    fit: Fit,
    reach: float,
    allowed: Callable[[np.ndarray, np.ndarray], np.ndarray],
) -> list[tuple[int, int]]:
    """Where the picture looks as expected around the thing and behind it. The best places come first.

    Looks as far as `reach` sizes of the thing. `allowed` gets the horizontal and vertical distance.
    """
    h, w = expected.shape[:2]
    left, top = max(0, round(thing.x - reach * w)), max(0, round(thing.y - reach * h))
    area = pixels[top : round(thing.y + (reach + 1) * h), left : round(thing.x + (reach + 1) * w)]
    weight = np.float32(thing.rim + thing.inside * fit.middle)

    # Large things are searched for in a smaller picture, `settle` finds the exact pixel later.
    step = 2 if min(h, w) >= COARSE_SIDE else 1
    if step > 1:
        area, expected, weight = (
            cv2.resize(image, (image.shape[1] // step, image.shape[0] // step), interpolation=cv2.INTER_AREA)
            for image in (area, np.float32(expected), weight)
        )
    misfit = _misfit(to_lab(area), to_lab(expected), weight / weight.sum(), fit.tint)
    rows, columns = np.ogrid[: misfit.shape[0], : misfit.shape[1]]
    distance = np.abs(columns * step + left - thing.x), np.abs(rows * step + top - thing.y)
    misfit[~allowed(*distance)] = np.inf
    good = np.argwhere(misfit <= min(thing.tolerance(), misfit.min() * 1.3 + 0.5))
    order = np.argsort(misfit[good[:, 0], good[:, 1]])
    return [(int(x) * step + left, int(y) * step + top) for y, x in good[order]]


def _misfit(area: np.ndarray, expected: np.ndarray, weight: np.ndarray, tint_weight: float) -> np.ndarray:
    """The weighted distance in Lab units for every position of the expected piece in the area."""
    squared, tint = 0, 0
    for seen, wanted in zip(cv2.split(area), cv2.split(expected), strict=True):
        # OpenCV squares the mask together with the difference.
        squared += cv2.matchTemplate(seen, wanted, cv2.TM_SQDIFF, mask=np.sqrt(weight))
        tint += (cv2.matchTemplate(seen, weight, cv2.TM_CCORR) - (wanted * weight).sum()) ** 2
    return np.sqrt(np.maximum(squared - tint * (1 - tint_weight), 0))


def settle(
    pixels: np.ndarray, piece: np.ndarray, inside: np.ndarray, places: list[tuple[int, int]]
) -> tuple[int, int]:
    """The place with the least visible seam, among the given ones and the pixels next to them."""
    height, width = inside.shape
    nearby = {(x + dx, y + dy) for x, y in places for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    fitting = [
        (x, y)
        for x, y in sorted(nearby)
        if 0 <= x <= pixels.shape[1] - width and 0 <= y <= pixels.shape[0] - height
    ]
    edge = np.nonzero(_edge(inside))

    def seam(place: tuple[int, int]) -> float:
        x, y = place
        return _seam(pixels[y : y + height, x : x + width], piece, edge)

    return min(fitting, key=seam)


def paste(pixels: np.ndarray, piece: np.ndarray, inside: np.ndarray, x: int, y: int) -> np.ndarray | None:
    """The piece takes on the light of its new surroundings: the difference along the edge is spread
    smoothly over the whole piece. An edge that is too uneven would leave a smear, so it gives nothing."""
    h, w = inside.shape
    if x < 0 or y < 0 or x + w > pixels.shape[1] or y + h > pixels.shape[0]:
        return None
    target = pixels[y : y + h, x : x + w].astype(np.float32)
    if _seam(target, piece, np.nonzero(_edge(inside))) > MAX_SEAM:
        return None
    shift = _interpolate(target - piece, _edge(inside))
    if shift[inside > 0].std(axis=0).mean() > MAX_SMUDGE:
        return None
    alpha = cv2.GaussianBlur(inside.astype(np.float32), (0, 0), 1)[..., None]
    result = pixels.copy()
    result[y : y + h, x : x + w] = np.clip(np.rint(target + (piece + shift - target) * alpha), 0, 255)
    return result


def _seam(target: np.ndarray, piece: np.ndarray, edge: tuple[np.ndarray, ...]) -> float:
    return float((np.float32(target[edge]) - piece[edge]).std(axis=0).mean())


def _edge(inside: np.ndarray) -> np.ndarray:
    return _dilate(inside, 3) - inside


def _interpolate(values: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Fills everything outside of the known pixels smoothly, by going to a coarse grid and back."""
    weight = known.astype(np.float32)
    levels = [(values.astype(np.float32) * weight[..., None], weight)]
    while max(weight.shape) > 1:
        half = tuple((side + 1) // 2 for side in weight.shape[::-1])
        total, weight = (cv2.resize(level, half, interpolation=cv2.INTER_AREA) for level in levels[-1])
        levels.append((total.reshape(*weight.shape, 3), weight))

    filled = np.zeros((1, 1, 3), np.float32)
    for total, weight in reversed(levels):
        h, w = weight.shape
        coarse = cv2.resize(filled, (w, h), interpolation=cv2.INTER_LINEAR).reshape(h, w, 3)
        weight = weight[..., None]
        trust = np.minimum(weight * 4, 1)
        filled = total / np.maximum(weight, 1e-6) * trust + coarse * (1 - trust)
    return filled


def _dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    side = 2 * radius + 1
    return cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (side, side)))
