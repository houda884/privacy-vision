import numpy as np
import pytest

from privacyvision.blur import Anonymizer, SafeFrame, blur_recall, blur_region, head_box
from privacyvision.config import PrivacyCfg


class FakeFaces:
    def __init__(self, boxes):
        self.boxes = boxes

    def detect(self, frame):
        return self.boxes


class Boom:
    def detect(self, frame):
        raise RuntimeError("panne détecteur")


def noisy(h=240, w=320, seed=0):
    return np.random.default_rng(seed).integers(0, 255, (h, w, 3), dtype=np.uint8)


def test_safeframe_cannot_be_forged():
    with pytest.raises(PermissionError):
        SafeFrame(noisy(), [])


def test_face_region_is_blurred_rest_untouched():
    img = noisy()
    anon = Anonymizer(PrivacyCfg(always_blur_head=False, margin=0.0), FakeFaces([(100, 80, 160, 140)]))
    safe = anon.anonymize(img)
    out = safe.image
    assert out[80:140, 100:160].std() < img[80:140, 100:160].std() * 0.5
    assert np.array_equal(out[:60], img[:60])  # hors zone inchangé
    assert not safe.image.flags.writeable and np.array_equal(img, noisy())  # original intact


@pytest.mark.parametrize("method", ["gaussian", "pixelate"])
def test_methods_reduce_detail(method):
    img = noisy()
    roi = img.copy()
    blur_region(roi, (50, 50, 150, 150), method, 51)
    assert roi[50:150, 50:150].std() < img[50:150, 50:150].std() * 0.6


def test_head_fallback_blurs_even_if_face_detector_misses():
    img = noisy()
    anon = Anonymizer(PrivacyCfg(always_blur_head=True), FakeFaces([]))
    person = (100, 40, 160, 220)
    safe = anon.anonymize(img, [person])
    hb = head_box(person, 0.30)
    assert blur_recall([hb], safe.regions, 0.8) == 1.0
    assert safe.image[45:70, 110:150].std() < img[45:70, 110:150].std() * 0.6


def test_fail_closed_on_detector_error():
    img = noisy()
    anon = Anonymizer(PrivacyCfg(), Boom())
    safe = anon.anonymize(img)
    assert anon.failures == 1
    assert safe.image.std() < img.std() * 0.6  # image entière pixellisée


def test_blur_recall_metric():
    gt = [(10, 10, 50, 50), (100, 100, 140, 140)]
    assert blur_recall(gt, [(5, 5, 55, 55)]) == 0.5
    assert blur_recall(gt, [(5, 5, 55, 55), (95, 95, 145, 145)]) == 1.0
    assert blur_recall([], []) == 1.0


def test_refuses_to_run_without_any_face_protection():
    class Dead(FakeFaces):
        available = False

    with pytest.raises(RuntimeError):
        Anonymizer(PrivacyCfg(always_blur_head=False), Dead([]))
    Anonymizer(PrivacyCfg(always_blur_head=True), Dead([]))  # filet de sécurité actif : accepté
