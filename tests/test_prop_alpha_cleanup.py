"""Offline unit tests for Slice 3A CPU stray-island cleanup & coverage guard."""
from __future__ import annotations

import sys
import types
from typing import Any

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


# ---- Slice 2 TDD: Positive-Framing Linter, RapidOCR Gibberish Guard & Pin Contracts ----


@pytest.mark.parametrize(
    "bad_subject",
    [
        "boarding pass with ZERO LETTERING",
        "ticket stub with zero numbers on front",
        "paper envelope with no text",
        "archival tag with No Lettering",
        "cream card with no letters",
        "passport cover with no words",
        "claim stub with no numbers",
        "paper label without text",
        "matte tag without lettering",
        "kraft card without words",
        "blank form without numbers",
        "jet tail fin with no logos",
        "archival plate with no watermark",
        "cream frame with no captions",
        "bottle with no labels",
        "poster with no typography",
        "notebook with no writing",
    ],
)
def test_check_prop_negation_prompt_flags_all_triggers(bad_subject: str) -> None:
    from scripts.ffmpeg_metrics import check_prop_negation_prompt

    hits = check_prop_negation_prompt(bad_subject)
    assert hits, f"Expected negation hit for {bad_subject!r}"


@pytest.mark.parametrize(
    "clean_subject",
    [
        "completely blank smooth unprinted archival paper surface",
        "flat matte cream paper color blocks with bold dark charcoal ink outlines",
        "single isolated minimalist terracotta wax seal on unprinted cream envelope",
    ],
)
def test_check_prop_negation_prompt_allows_positive_framing(clean_subject: str) -> None:
    from scripts.ffmpeg_metrics import check_prop_negation_prompt

    assert check_prop_negation_prompt(clean_subject) == []


def test_house_style_suffix_and_build_house_prompt_enforce_positive_framing() -> None:
    from scripts.ffmpeg_metrics import check_prop_negation_prompt
    from scripts.prop_gen import HOUSE_STYLE_SUFFIX, build_house_prompt

    assert check_prop_negation_prompt(HOUSE_STYLE_SUFFIX) == []
    with pytest.raises(ValueError, match="zero lettering|negation|positive"):
        build_house_prompt("flat matte paper pass, zero lettering")
    with pytest.raises(ValueError, match="no text|negation|positive"):
        build_house_prompt("flat matte paper tag with no text")
    ok = build_house_prompt("flat matte paper tag with completely blank unprinted surface.")
    assert "completely blank unprinted surface," in ok and HOUSE_STYLE_SUFFIX in ok


def test_stage0_validate_script_rejects_negation_and_passes_ep006() -> None:
    import copy
    import json
    from pathlib import Path
    from scripts.validate import validate_script

    ep6_path = Path(__file__).resolve().parent.parent / "episodes/ep006_airline_miles_bank/1_script.json"
    ep6 = json.loads(ep6_path.read_text(encoding="utf-8"))

    assert validate_script(ep6)["status"] == "PASS"

    for bad_phrase in ("zero lettering", "no text"):
        mutated = copy.deepcopy(ep6)
        mutated["props"][0]["subject"] += f", {bad_phrase}"
        with pytest.raises(ValueError, match=bad_phrase):
            validate_script(mutated)


def test_detect_prop_gibberish_text_filters_confidence_and_alnum_noise() -> None:
    from scripts.ffmpeg_metrics import detect_prop_gibberish_text

    dummy_arr = np.zeros((32, 32, 3), dtype=np.uint8)
    box = [[0, 0], [10, 0], [10, 10], [0, 10]]

    # High-confidence multi-alnum gibberish -> flagged (including PIL-like .convert("RGB") input)
    class _FakePIL:
        def convert(self, mode: str) -> np.ndarray:
            assert mode == "RGB"
            return dummy_arr

    hits = detect_prop_gibberish_text(
        _FakePIL(),
        ocr_fn=lambda arr: ([[box, "AIRLINE 42B", "0.88"], [box, "AX", 0.30], [box, "|", 0.90], [box, "I", 0.70]], [0.01]),
    )
    assert len(hits) == 1
    assert hits[0]["text"] == "AIRLINE 42B" and hits[0]["confidence"] == pytest.approx(0.88)

    # Clean / empty / None / noise-only results -> []
    assert detect_prop_gibberish_text(dummy_arr, ocr_fn=lambda _: (None, None)) == []
    assert detect_prop_gibberish_text(dummy_arr, ocr_fn=lambda _: ([], [0.01])) == []
    assert detect_prop_gibberish_text(dummy_arr, ocr_fn=lambda _: ([[box, "AX", 0.30]], [0.01])) == []
    assert detect_prop_gibberish_text(dummy_arr, ocr_fn=lambda _: ([[box, "|", 0.90], [box, "I", 0.70]], [0.01])) == []


def test_generate_prop_with_ocr_guard_retry_matrix_and_exhaustion() -> None:
    from scripts.ffmpeg_metrics import generate_prop_with_ocr_guard

    box = [[0, 0], [10, 0], [10, 10], [0, 10]]

    def _run_case(clean_attempt: int | None) -> tuple[list[int], Any]:
        called: list[int] = []

        def _render(seed: int) -> np.ndarray:
            idx = len(called)
            called.append(seed)
            return np.full((8, 8, 3), idx, dtype=np.uint8)

        def _ocr(arr: np.ndarray) -> tuple[Any, Any]:
            idx = int(arr[0, 0, 0])
            if clean_attempt is not None and idx == clean_attempt:
                return (None, None)
            return ([[box, f"GIBBER_{idx}", 0.91]], [0.01])

        res = generate_prop_with_ocr_guard(_render, 621, prop_key="boarding_pass", ocr_fn=_ocr)
        return called, res

    c0, (img0, s0, r0) = _run_case(0)
    assert c0 == [621] and (s0, r0) == (621, 0) and int(img0[0, 0, 0]) == 0

    c1, (img1, s1, r1) = _run_case(1)
    assert c1 == [621, 1621] and (s1, r1) == (1621, 1) and int(img1[0, 0, 0]) == 1

    c2, (img2, s2, r2) = _run_case(2)
    assert c2 == [621, 1621, 2621] and (s2, r2) == (2621, 2) and int(img2[0, 0, 0]) == 2

    with pytest.raises(ValueError) as exc_info:
        _run_case(None)
    msg = str(exc_info.value)
    assert "boarding_pass" in msg and "621" in msg and "1621" in msg and "2621" in msg and "GIBBER_2" in msg


def test_prop_gpu_image_pinned_deps_rapidocr_and_birefnet_sha_contract() -> None:
    import ast
    import re
    from pathlib import Path

    src = (Path(__file__).resolve().parent.parent / "scripts/prop_gen.py").read_text(encoding="utf-8")
    tree = ast.parse(src)

    pip_specs: list[str] = []
    has_scripts_mount = False
    biref_rev: str | None = None

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "prop_gpu_image" for t in node.targets):
            for sub in ast.walk(node.value):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                    if sub.func.attr == "pip_install":
                        for arg in sub.args:
                            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                pip_specs.append(arg.value)
                    elif sub.func.attr == "add_local_python_source":
                        if any(isinstance(a, ast.Constant) and a.value == "scripts" for a in sub.args):
                            has_scripts_mount = True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "from_pretrained":
            if node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "ZhengPeng7/BiRefNet":
                for kw in node.keywords:
                    if kw.arg == "revision" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        biref_rev = kw.value.value

    assert has_scripts_mount, "prop_gpu_image must retain .add_local_python_source('scripts')"
    assert any(s.startswith("rapidocr-onnxruntime") for s in pip_specs), "rapidocr-onnxruntime missing from prop_gpu_image"
    assert "sentencepiece==0.2.3" in pip_specs, f"sentencepiece must be pinned to 0.2.3 to match protobuf gencode 7.36.1: {pip_specs}"
    assert "protobuf>=7.36.1,<8" in pip_specs, f"protobuf must be >=7.36.1,<8 for sentencepiece 0.2.3 gencode: {pip_specs}"
    unbounded = [s for s in pip_specs if "==" not in s and "<" not in s]
    assert not unbounded, f"Unbounded specs in prop_gpu_image: {unbounded}"
    assert biref_rev and re.fullmatch(r"[0-9a-f]{40}", biref_rev), f"BiRefNet revision must be 40-char hex SHA, got {biref_rev!r}"


