from random import Random

import numpy as np
import pytest
from scenes import BALLS, RADIUS, WALL, balls_on_a_wall, wall

from spotdiff.changes import CHANGES, add, choose_subject, move, remove, repaint, resize
from spotdiff.regions import find_things

PIXELS = balls_on_a_wall()


@pytest.fixture
def blue_ball():
    x, y = BALLS["blue"]
    thing = next(
        thing for thing in find_things(PIXELS) if abs(thing.x + RADIUS - x) + abs(thing.y + RADIUS - y) < 9
    )
    return choose_subject(PIXELS, thing)


def amount_of_blue(pixels: np.ndarray) -> float:
    """1 for the ball in the scene."""
    red, blue = pixels[..., 0].astype(int), pixels[..., 2].astype(int)
    return (blue - red > 60).sum() / (np.pi * RADIUS**2)


def test_every_ball_is_found_once():
    assert len(find_things(PIXELS)) == len(BALLS)


def test_an_empty_wall_has_no_things():
    assert find_things(wall()) == []


def test_removing_leaves_a_clean_wall(blue_ball):
    after = remove(blue_ball, Random(0))
    x, y = BALLS["blue"]
    place = after[y - 40 : y + 40, x - 40 : x + 40]
    assert amount_of_blue(after) == 0
    assert np.abs(place.mean(axis=(0, 1)) - WALL).max() < 2
    assert place.std() < 12


@pytest.mark.parametrize(("change", "amount"), [(add, 2), (move, 1)])
def test_adding_and_moving(blue_ball, change, amount):
    after = change(blue_ball, Random(0))
    assert amount_of_blue(after) == pytest.approx(amount, abs=0.1)
    assert (after != PIXELS).any()


def test_resizing_keeps_the_ball_on_its_spot(blue_ball):
    after = resize(blue_ball, Random(0))
    assert not 0.8 < amount_of_blue(after) < 1.2
    rows = np.nonzero((after[..., 2].astype(int) - after[..., 0] > 60).any(axis=1))[0]
    assert rows.max() == pytest.approx(BALLS["blue"][1] + RADIUS, abs=3)


def test_repainting_changes_nothing_but_the_ball(blue_ball):
    after = repaint(blue_ball, Random(0))
    x, y = BALLS["blue"]
    far = np.hypot(*np.meshgrid(np.arange(600) - x, np.arange(400) - y)) > RADIUS + 12
    assert amount_of_blue(after) < 0.2
    assert np.abs(after[far].astype(int) - PIXELS[far]).max() <= 1


def test_changes_leave_the_original_alone(blue_ball):
    before = PIXELS.copy()
    for change, _ in CHANGES.values():
        change(blue_ball, Random(3))
    assert (before == PIXELS).all()
