import argparse
from pathlib import Path

import cv2
import numpy as np

from .picture import BadPicture, load_picture, to_jpeg
from .puzzle import Difference, apply, make_puzzle

RED = (190, 30, 20)


def main() -> None:
    parser = argparse.ArgumentParser(description="Turn a photo into a find the differences puzzle.")
    parser.add_argument("photo", type=Path)
    parser.add_argument("--count", type=int, default=7, help="how many differences, 7 by default")
    parser.add_argument("--seed", type=int, default=0, help="another number gives another puzzle")
    parser.add_argument("--mono", action="store_true", help="black and white")
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count has to be at least 1")

    try:
        pixels = load_picture(args.photo.read_bytes(), args.mono)
    except (BadPicture, OSError) as error:
        parser.error(str(error))
    differences = make_puzzle(pixels, args.seed)[: args.count]
    if not differences:
        parser.error("Nothing in this photo can be changed without a trace. Try one with more things in it.")

    changed = apply(pixels, differences)
    puzzle = args.photo.with_suffix(".puzzle.jpg")
    answers = args.photo.with_suffix(".answers.jpg")
    puzzle.write_bytes(to_jpeg(_side_by_side(pixels, changed)))
    answers.write_bytes(to_jpeg(_circle(changed, differences)))
    print(f"{len(differences)} differences")
    print(f"Saved {puzzle} and {answers}")


def _side_by_side(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    """One above the other if the photo is wide."""
    axis = 0 if left.shape[1] > left.shape[0] else 1
    gap_shape = list(left.shape)
    gap_shape[axis] = 16
    return np.concatenate([left, np.full(gap_shape, 255, np.uint8), right], axis=axis)


def _circle(pixels: np.ndarray, differences: list[Difference]) -> np.ndarray:
    result = pixels.copy()
    for difference in differences:
        h, w = difference.pixels.shape[:2]
        centre = (difference.x + w // 2, difference.y + h // 2)
        cv2.ellipse(result, centre, (round(w * 0.7), round(h * 0.7)), 0, 0, 360, RED, 3, cv2.LINE_AA)
    return result
