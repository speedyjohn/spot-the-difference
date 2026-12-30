from base64 import b64decode

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from scenes import balls_on_a_wall, png

from spotdiff.app import MAX_BYTES, app
from spotdiff.picture import load_picture

client = TestClient(app)
SCENE = png(balls_on_a_wall())


def post(picture: bytes = SCENE, **options):
    return client.post("/api/puzzle", files={"picture": ("a.png", picture)}, data=options)


def decode(url: str) -> np.ndarray:
    return load_picture(b64decode(url.split(",")[1]))


def test_returns_the_photo_and_patches():
    puzzle = post().json()
    assert decode(puzzle["original"]).shape == (puzzle["height"], puzzle["width"], 3) == (400, 600, 3)
    assert puzzle["differences"]
    for difference in puzzle["differences"]:
        assert difference["image"].startswith("data:image/png;base64,")
        assert 0 <= difference["x"] <= 600 - difference["width"]
        assert 0 <= difference["y"] <= 400 - difference["height"]


def test_black_and_white():
    puzzle = post(mono=True).json()
    original = decode(puzzle["original"]).astype(int)
    assert np.ptp(original, axis=2).max() <= 2
    assert "repainted" not in {difference["kind"] for difference in puzzle["differences"]}


@pytest.mark.parametrize("picture", [b"", b"not a picture", SCENE[:200]])
def test_broken_photo(picture):
    assert post(picture).status_code == 422


def test_tiny_photo_explains_itself():
    response = post(png(np.zeros((50, 50, 3), np.uint8)))
    assert response.status_code == 422
    assert "too small" in response.json()["detail"]


def test_photo_too_large():
    assert post(b"0" * (MAX_BYTES + 1)).status_code == 413


def test_bad_seed():
    assert post(seed=-1).status_code == 422


def test_transparent_and_grey_photos():
    scene = Image.fromarray(balls_on_a_wall())
    assert post(png(np.asarray(scene.convert("L")))).status_code == 200
    assert post(png(np.asarray(scene.convert("RGBA")))).status_code == 200
