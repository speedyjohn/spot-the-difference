"""Finds things in a photo that can be changed: separate, compact, with a clear outline."""

from collections.abc import Iterator
from dataclasses import dataclass

import cv2
import numpy as np
from scipy.ndimage import find_objects
from skimage.segmentation import felzenszwalb

from .picture import to_lab

SIDE = 640
# From fine to coarse: a window pane, a window, a shop front.
SCALES = (40, 150, 500)
MIN_AREA, MAX_AREA = 0.0006, 0.03
MIN_SOLIDITY = 0.6
MAX_ASPECT = 5
MIN_OUTLINE = 0.6
# A colour difference that is clear without looking for it.
CLEAR = 9
SAME_THING = 0.6
MARGIN = 8


@dataclass(frozen=True)
class Thing:
    """A mask and the place of its top left corner in the picture."""

    x: int
    y: int
    mask: np.ndarray
    # The share of the outline where the inside clearly differs from the outside.
    outline: float = 0


def find_things(pixels: np.ndarray) -> list[Thing]:
    """The clearest outlines come first. The same thing is never listed twice."""
    height, width = pixels.shape[:2]
    scale = min(1, SIDE / max(height, width))
    small = cv2.resize(pixels, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    lab = to_lab(small)

    found = [
        Thing(thing.x, thing.y, thing.mask, _outline(lab, thing))
        for thing in _proposals(small)
        if _is_compact(thing, small.shape)
    ]
    found.sort(key=lambda thing: -thing.outline)
    unique: list[Thing] = []
    for thing in found:
        if thing.outline >= MIN_OUTLINE and all(_overlap(thing, other) < SAME_THING for other in unique):
            unique.append(thing)
    return [_enlarge(thing, 1 / scale) for thing in unique]


def _proposals(small: np.ndarray) -> Iterator[Thing]:
    area = small.shape[0] * small.shape[1]
    sizes = range(round(area * MIN_AREA), round(area * MAX_AREA) + 1)
    for scale in SCALES:
        labels = felzenszwalb(small, scale=scale, sigma=0.8, min_size=sizes.start // 3)
        for label, place in enumerate(find_objects(labels + 1)):
            if labels[place].size < sizes.start:
                continue
            surface = (labels[place] == label).astype(np.uint8)
            top, left = place[0].start, place[1].start
            filled = _fill(surface)
            if filled.sum() in sizes:
                yield Thing(left, top, filled)
            # Whatever makes a hole in a wall, a table or the sky stands in front of it, however many
            # colours it has itself.
            count, holes, stats, _ = cv2.connectedComponentsWithStats(filled - surface, connectivity=4)
            for hole in range(1, count):
                x, y, w, h, size = stats[hole]
                if size in sizes:
                    mask = (holes[y : y + h, x : x + w] == hole).astype(np.uint8)
                    yield Thing(int(left + x), int(top + y), mask)


def _contours(mask: np.ndarray) -> tuple[np.ndarray, ...]:
    return cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]


def _fill(mask: np.ndarray) -> np.ndarray:
    return cv2.drawContours(np.zeros_like(mask), _contours(mask), -1, 1, -1)


def _is_compact(thing: Thing, shape: tuple[int, ...]) -> bool:
    h, w = thing.mask.shape
    to_border = min(thing.x, thing.y, shape[1] - thing.x - w, shape[0] - thing.y - h)
    if to_border < 3 or max(w / h, h / w) > MAX_ASPECT:
        return False
    hull = cv2.contourArea(cv2.convexHull(np.vstack(_contours(thing.mask))))
    return hull > 0 and thing.mask.sum() / hull >= MIN_SOLIDITY


def _outline(lab: np.ndarray, thing: Thing) -> float:
    mask = np.pad(thing.mask, MARGIN)
    ys = np.clip(np.arange(mask.shape[0]) + thing.y - MARGIN, 0, lab.shape[0] - 1)
    xs = np.clip(np.arange(mask.shape[1]) + thing.x - MARGIN, 0, lab.shape[1] - 1)
    around, inside = lab[np.ix_(ys, xs)], mask.astype(np.float32)
    edge = cv2.morphologyEx(mask, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0

    def average(weight: np.ndarray) -> np.ndarray:
        total = cv2.blur(around * weight[..., None], (7, 7))
        return total / np.maximum(cv2.blur(weight, (7, 7)), 1e-3)[..., None]

    contrast = np.linalg.norm(average(inside) - average(1 - inside), axis=2)
    return float((contrast[edge] > CLEAR).mean())


def _overlap(a: Thing, b: Thing) -> float:
    left, top = max(a.x, b.x), max(a.y, b.y)
    right = min(a.x + a.mask.shape[1], b.x + b.mask.shape[1])
    bottom = min(a.y + a.mask.shape[0], b.y + b.mask.shape[0])
    if right <= left or bottom <= top:
        return 0
    common = np.logical_and(
        a.mask[top - a.y : bottom - a.y, left - a.x : right - a.x],
        b.mask[top - b.y : bottom - b.y, left - b.x : right - b.x],
    ).sum()
    return common / (a.mask.sum() + b.mask.sum() - common)


def _enlarge(thing: Thing, scale: float) -> Thing:
    smooth = cv2.GaussianBlur(np.pad(thing.mask, 1).astype(np.float32), (0, 0), 0.8)
    smooth = cv2.resize(smooth, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return Thing(round((thing.x - 1) * scale), round((thing.y - 1) * scale), smooth > 0.5, thing.outline)
