import numpy as np
from skimage.data import astronaut

from spotdiff.faces import face_mask


def test_finds_the_face_of_an_astronaut():
    mask = face_mask(astronaut())
    # Eyes, mouth and the badge on the suit.
    assert mask[110, 210] and mask[110, 245] and mask[165, 225]
    assert not mask[380, 160]


def test_no_face():
    assert not face_mask(np.full((300, 400, 3), 128, np.uint8)).any()
