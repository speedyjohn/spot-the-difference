from pathlib import Path

import numpy as np
import pytest
from scenes import wall

from spotdiff import puzzle
from spotdiff.picture import load_picture
from spotdiff.puzzle import apply, make_puzzle

HOUSE = load_picture((Path(__file__).parents[2] / "frontend/public/examples/house.jpg").read_bytes())


@pytest.fixture(scope="module")
def differences():
    return make_puzzle(HOUSE, seed=1)


def test_an_example_gives_enough_differences(differences):
    assert len(differences) >= 10
    assert len({difference.kind for difference in differences}) >= 3


def test_differences_do_not_touch(differences):
    used = np.zeros(HOUSE.shape[:2], int)
    for difference in differences:
        h, w = difference.pixels.shape[:2]
        used[difference.y : difference.y + h, difference.x : difference.x + w] += 1
    assert used.max() == 1


def test_only_the_listed_places_change(differences):
    after = apply(HOUSE, differences)
    listed = np.zeros(HOUSE.shape[:2], bool)
    for difference in differences:
        h, w = difference.pixels.shape[:2]
        place = np.s_[difference.y : difference.y + h, difference.x : difference.x + w]
        listed[place] = True
        assert (after[place] != HOUSE[place]).any()
    assert (after[~listed] == HOUSE[~listed]).all()


def test_the_seed_decides(differences):
    def places(found):
        return [(difference.kind, difference.x, difference.y) for difference in found]

    assert places(make_puzzle(HOUSE, seed=1)) == places(differences)
    assert places(make_puzzle(HOUSE, seed=2)) != places(differences)


def test_faces_are_left_alone(monkeypatch):
    left_half = np.zeros(HOUSE.shape[:2], bool)
    left_half[:, : HOUSE.shape[1] // 2] = True
    monkeypatch.setattr(puzzle, "face_mask", lambda pixels: left_half.copy())
    assert all(difference.x >= HOUSE.shape[1] // 2 for difference in make_puzzle(HOUSE, seed=1))


def test_nothing_to_change():
    assert make_puzzle(wall(), seed=0) == []
