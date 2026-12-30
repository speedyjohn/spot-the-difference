from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PIXELS = 25_000_000
MIN_SIDE = 200
# More detail than this can't be seen when two pictures stand side by side.
MAX_SIDE = 1200


class BadPicture(ValueError):
    """The file is not a picture we can make a puzzle from."""


def load_picture(data: bytes, mono: bool = False) -> np.ndarray:
    """RGB pixels, turned the right way up and no larger than MAX_SIDE."""
    try:
        image = Image.open(BytesIO(data))
        if image.width * image.height > MAX_PIXELS:
            raise BadPicture("The photo is larger than 25 megapixels.")
        image = ImageOps.exif_transpose(image).convert("RGBA")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as error:
        raise BadPicture("This file is not a photo, or it is damaged.") from error
    if min(image.size) < MIN_SIDE:
        raise BadPicture(f"The photo is too small. It needs at least {MIN_SIDE} pixels on each side.")
    image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image)
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    return np.asarray(image.convert("L" if mono else "RGB").convert("RGB"))


def to_jpeg(pixels: np.ndarray) -> bytes:
    buffer = BytesIO()
    Image.fromarray(pixels).save(buffer, "JPEG", quality=93, subsampling=0)
    return buffer.getvalue()


def to_png(pixels: np.ndarray) -> bytes:
    buffer = BytesIO()
    Image.fromarray(pixels).save(buffer, "PNG")
    return buffer.getvalue()


def to_lab(pixels: np.ndarray) -> np.ndarray:
    """CIE Lab, where the distance between two colours is close to how different they look."""
    return cv2.cvtColor(np.float32(pixels) / 255, cv2.COLOR_RGB2LAB)


def to_rgb(lab: np.ndarray) -> np.ndarray:
    rgb = cv2.cvtColor(lab.astype(np.float32), cv2.COLOR_LAB2RGB)
    return np.clip(np.rint(rgb * 255), 0, 255).astype(np.uint8)
