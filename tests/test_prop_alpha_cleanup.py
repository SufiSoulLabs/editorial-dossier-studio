"""Offline unit tests for Slice 3A CPU stray-island cleanup & coverage guard."""
from __future__ import annotations

import sys
import types

import numpy as np
import pytest

from scripts.prop_gen import _clean_alpha_and_check_coverage, _decontaminate_and_crop


def _install_pil_stub(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    crop_sizes: list[tuple[int, int]] = []

    class _FakeImg:
        class Resampling:
            LANCZOS = 1

        def __init__(self, arr: np.ndarray, size: tuple[int, int] | None = None) -> None:
            self.arr = arr
            self.size = size if size is not None else (arr.shape[1], arr.shape[0])

        @classmethod
        def fromarray(cls, arr: np.ndarray, mode: str = "RGBA") -> "_FakeImg":
            assert mode == "RGBA"
            img = cls(np.asarray(arr, dtype=np.uint8))
            crop_sizes.append(img.size)
            return img

        def resize(self, size: tuple[int, int], resample: int) -> "_FakeImg":
            assert resample == self.Resampling.LANCZOS
            return _FakeImg(self.arr, size=size)

    pil_mod = types.ModuleType("PIL")
    pil_mod.Image = _FakeImg  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "PIL", pil_mod)
    return crop_sizes


def test_stray_island_wipe_and_tight_bbox() -> None:
    rgba = np.zeros((100, 100, 4), dtype=np.uint8)
    rgba[35:65, 35:65] = [180, 120, 60, 255]  # 30x30 = 900 px main block
    rgba[2:4, 2:4] = [200, 200, 200, 255]  # 2x2 = 4 px (< 1% of 900)
    rgba[95:97, 94:96] = [190, 190, 190, 220]  # 2x2 = 4 px (< 1% of 900)
    snapshot = rgba.copy()

    out = _clean_alpha_and_check_coverage(rgba, prop_key="vintage_scale")

    assert np.array_equal(rgba, snapshot), "Caller input must not be mutated"
    assert np.all(out[2:4, 2:4] == 0) and np.all(out[95:97, 94:96] == 0)
    assert np.all(out[35:65, 35:65, 3] == 255)
    ys, xs = np.where(out[:, :, 3] > 14)
    assert (ys.min(), ys.max(), xs.min(), xs.max()) == (35, 64, 35, 64)


def test_companion_piece_and_8_connectivity_preserved() -> None:
    rgba = np.zeros((100, 100, 4), dtype=np.uint8)
    rgba[30:60, 30:60] = [120, 90, 60, 255]  # 30x30 = 900 px main block
    rgba[10:14, 70:75] = [140, 100, 70, 255]  # 4x5 = 20 px (~2.2% >= 1% of main)
    for k in range(1, 6):  # thin 1px diagonal stroke (8-connected to (59, 59))
        rgba[59 + k, 59 + k] = [40, 40, 40, 255]

    out = _clean_alpha_and_check_coverage(rgba, prop_key="quill_and_ink")

    assert np.all(out[10:14, 70:75, 3] == 255), "Companion piece (>=1%) was dropped"
    for k in range(1, 6):
        assert out[59 + k, 59 + k, 3] == 255, "8-connected diagonal ink was dropped"


@pytest.mark.parametrize(
    ("fill_slice", "prop_key"),
    [
        (None, "empty_prop"),  # 0% opaque
        ((slice(10, 15), slice(10, 18)), "tiny_speck"),  # 40 / 10000 = 0.4% (< 1%)
        ((slice(0, 95), slice(0, 100)), "unmasked_slab"),  # 9500 / 10000 = 95% (> 92%)
    ],
)
def test_degenerate_coverage_raises_value_error(fill_slice: tuple[slice, slice] | None, prop_key: str) -> None:
    rgba = np.zeros((100, 100, 4), dtype=np.uint8)
    if fill_slice is not None:
        rgba[fill_slice] = [150, 130, 110, 255]
    with pytest.raises(ValueError, match=prop_key):
        _clean_alpha_and_check_coverage(rgba, prop_key=prop_key)


@pytest.mark.parametrize("fill_slice", [(slice(10, 30), slice(10, 35)), (slice(0, 85), slice(0, 100))])
def test_boundary_valid_cutouts_pass_and_do_not_mutate(fill_slice: tuple[slice, slice]) -> None:
    rgba = np.zeros((100, 100, 4), dtype=np.uint8)
    rgba[fill_slice] = [160, 140, 110, 255]  # 5% and 85% coverage
    before = rgba.copy()
    out = _clean_alpha_and_check_coverage(rgba, prop_key="valid_prop")
    assert out is not rgba and np.array_equal(rgba, before) and np.array_equal(out, before)


def test_decontaminate_and_crop_wipes_speckle_and_guards_coverage(monkeypatch: pytest.MonkeyPatch) -> None:
    crop_sizes = _install_pil_stub(monkeypatch)
    rgb = np.full((100, 100, 3), 210, dtype=np.uint8)
    rgb[40:60, 30:70] = [170, 95, 55]

    alpha = np.zeros((100, 100), dtype=np.float32)
    alpha[40:60, 30:70] = 1.0  # 20x40 = 800 px main prop
    alpha[2:4, 2:4] = 1.0  # 2x2 = 4 px stray corner speckle (< 1%)
    out = _decontaminate_and_crop(rgb, alpha, max_side=256, prop_key="test_prop")
    assert crop_sizes == [(40, 20)] and out.size == (256, 128)

    tiny_alpha = np.zeros((100, 100), dtype=np.float32)
    tiny_alpha[10:15, 10:18] = 1.0  # 0.4% < 1%
    with pytest.raises(ValueError, match="test_prop"):
        _decontaminate_and_crop(rgb, tiny_alpha, max_side=256, prop_key="test_prop")

    full_alpha = np.ones((100, 100), dtype=np.float32)  # 100% > 92%
    with pytest.raises(ValueError, match="test_prop"):
        _decontaminate_and_crop(rgb, full_alpha, max_side=256, prop_key="test_prop")
