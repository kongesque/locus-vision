import numpy as np

from services.changes import Changes

NONE = np.empty((0, 4))
GRAY = np.full((288, 480, 3), 100, dtype=np.uint8)


def changed(*spots, known=NONE, uncertain=NONE, picture=GRAY) -> list:
    """Areas for a gray picture with some light spots."""
    changes = Changes()
    assert changes.find(GRAY, NONE, NONE) == [(0, 0, 480, 288)]
    changes.looked([(0, 0, 480, 288)])
    picture = picture.copy()
    for x1, y1, x2, y2 in spots:
        picture[y1:y2, x1:x2] += 20
    return changes.find(picture, np.reshape(known, (-1, 4)), np.reshape(uncertain, (-1, 4)))


def test_noise_is_not_a_change():
    noise = np.random.default_rng(1).normal(100, 1.5, GRAY.shape).astype(np.uint8)
    assert changed() == changed(picture=noise) == []


def test_areas_are_around_the_changes():
    ((x1, y1, x2, y2),) = changed((200, 100, 210, 120))
    assert x1 <= 168 and y1 <= 68 and x2 >= 242 and y2 >= 152
    assert (x2 - x1) * (y2 - y1) < 480 * 288 / 4
    assert not [n for n in (x1, y1, x2, y2) if n % 32]
    assert len(changed((10, 10, 20, 20), (450, 250, 460, 260))) == 2
    assert changed((0, 0, 300, 200)) == [(0, 0, 480, 288)]


def test_objects_at_a_change_are_inside_with_their_box():
    chain = [[100, 10, 150, 60], [20, 10, 105, 60], [300, 10, 330, 60]]
    ((x1, _, x2, _),) = changed((130, 40, 140, 50), known=chain)
    assert x1 == 0 and 150 <= x2 < 300


def test_uncertain_objects_are_looked_at_again():
    ((x1, y1, x2, y2),) = changed(uncertain=[[100, 100, 120, 140]])
    assert x1 <= 100 and y1 <= 100 and x2 >= 120 and y2 >= 140


def test_slow_changes_add_up():
    changes = Changes()
    changes.find(GRAY, NONE, NONE)
    changes.looked([])
    found = []
    for level in range(1, 8):
        picture = GRAY.copy()
        picture[100:140, 100:120] += level
        found.append(bool(changes.find(picture, NONE, NONE)))
    assert found == [False] * 4 + [True] * 3


def test_a_picture_with_another_size_is_new():
    changes = Changes()
    for picture in (GRAY, GRAY.transpose(1, 0, 2)):
        h, w = picture.shape[:2]
        assert changes.find(picture, NONE, NONE) == [(0, 0, w, h)]
        changes.looked([(0, 0, w, h)])
        assert changes.find(picture, NONE, NONE) == []
