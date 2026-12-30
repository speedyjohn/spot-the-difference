"""Drawn scenes, so the tests know what is where."""

from io import BytesIO

import cv2
import numpy as np
from PIL import Image

WALL = (205, 200, 185)
BALLS = {"red": (100, 120), "green": (300, 90), "blue": (480, 260), "red again": (180, 310)}
COLOURS = {"red": (190, 40, 40), "green": (40, 140, 60), "blue": (40, 70, 180), "red again": (190, 40, 40)}
RADIUS = 28


def wall() -> np.ndarray:
    noise = np.random.default_rng(1).normal(0, 3, (400, 600, 1))
    return np.clip(np.full((400, 600, 3), WALL) + noise, 0, 255).astype(np.uint8)


def balls_on_a_wall() -> np.ndarray:
    pixels = wall()
    for name, centre in BALLS.items():
        cv2.circle(pixels, centre, RADIUS, COLOURS[name], -1, cv2.LINE_AA)
    return pixels


def png(pixels: np.ndarray) -> bytes:
    buffer = BytesIO()
    Image.fromarray(pixels).save(buffer, "PNG")
    return buffer.getvalue()
