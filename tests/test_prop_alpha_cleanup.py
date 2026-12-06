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


def test_prop_gpu_image_pinned_deps_and_birefnet_sha_contract() -> None:
    import ast
    import re
    from pathlib import Path

    from scripts.prop_gen import HOUSE_STYLE_PREFIX, HOUSE_STYLE_SUFFIX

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
    assert "diffusers==0.42.1" in pip_specs, f"diffusers must be pinned to 0.42.1: {pip_specs}"
    assert "transformers>=5.0.0,<6" in pip_specs, f"transformers must be >=5.0.0,<6: {pip_specs}"
    assert "sentencepiece==0.2.3" in pip_specs, f"sentencepiece must be pinned to 0.2.3: {pip_specs}"
    assert "protobuf>=7.36.1,<8" in pip_specs, f"protobuf must be >=7.36.1,<8 for sentencepiece 0.2.3: {pip_specs}"
    assert not any("rapidocr-onnxruntime" in s.lower() for s in pip_specs), f"rapidocr-onnxruntime must be removed: {pip_specs}"
    unbounded = [s for s in pip_specs if "==" not in s and "<" not in s]
    assert not unbounded, f"Unbounded specs in prop_gpu_image: {unbounded}"
    assert biref_rev == "e2bf8e4460fc8fa32bba5ea4d94b3233d367b0e4" and re.fullmatch(r"[0-9a-f]{40}", biref_rev)
    assert "The New Yorker" in HOUSE_STYLE_PREFIX and "Monocle magazine" in HOUSE_STYLE_PREFIX
    assert "Blank matte paper surfaces" in HOUSE_STYLE_SUFFIX and "#E6E6E6" in HOUSE_STYLE_SUFFIX
    assert "unprinted paper" not in HOUSE_STYLE_SUFFIX and "zero lettering" not in HOUSE_STYLE_SUFFIX
    assert "flat" not in HOUSE_STYLE_SUFFIX.lower()


def test_z_image_turbo_style_toggle_and_cache_contract() -> None:
    import ast
    import hashlib
    from pathlib import Path

    from scripts.prop_gen import DEFAULT_STYLE, GENERATOR_MODEL, STYLE_MODIFIERS, build_house_prompt, prompt_sha256

    assert GENERATOR_MODEL == "Tongyi-MAI/Z-Image-Turbo"
    assert DEFAULT_STYLE == "pen_hatch" and set(STYLE_MODIFIERS.keys()) == {"pen_hatch", "flat"}

    subj = "vintage brass balance scale."
    p_def = build_house_prompt(subj)
    p_hatch = build_house_prompt(subj, style="pen_hatch")
    p_flat = build_house_prompt(subj, style="flat")
    assert p_def == p_hatch and p_hatch != p_flat
    assert p_hatch.startswith("Editorial pen-and-ink crosshatched illustration")
    assert p_flat.startswith("Minimalist 2D flat matte gouache")
    assert "Minimalist 2D flat" not in p_hatch
    assert "smooth solid-fill" in p_flat and "smooth" not in p_hatch
    assert "parallel diagonal ink hatching" in p_hatch
    assert "The New Yorker" in p_hatch and "Monocle magazine" in p_hatch
    assert "Blank matte paper surfaces" in p_hatch and "#E6E6E6" in p_hatch
    assert prompt_sha256(p_hatch, 42) != prompt_sha256(p_flat, 42)
    with pytest.raises(ValueError, match="Unknown prop style"):
        build_house_prompt(subj, style="bogus")

    legacy_hash = hashlib.sha256(f"{p_def}|seed=42".encode("utf-8")).hexdigest()[:16]
    assert prompt_sha256(p_def, 42) != legacy_hash

    src = (Path(__file__).resolve().parent.parent / "scripts/prop_gen.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    has_zimage = any(
        isinstance(n, ast.ImportFrom) and n.module == "diffusers" and any(a.name == "ZImagePipeline" for a in n.names)
        for n in ast.walk(tree)
    )
    has_steps_9 = any(
        isinstance(n, ast.Call)
        and any(kw.arg == "num_inference_steps" and isinstance(kw.value, ast.Constant) and kw.value.value == 9 for kw in n.keywords)
        for n in ast.walk(tree)
    )
    assert has_zimage, "scripts/prop_gen.py must import ZImagePipeline from diffusers"
    assert has_steps_9, "scripts/prop_gen.py must set num_inference_steps=9 for Z-Image-Turbo"
    assert 'manifest["generator_model"]' in src and 'manifest["style_preset"]' in src


def test_prop_gen_main_manifest_cache_and_hook_variant_reuse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Round 12 #8: prop_gen.main() writes props+manifest, hits $0 cache on repeat, and reuses parent props/ on hook_variants."""
    import json
    from pathlib import Path
    import scripts.prop_gen as pg

    ep_dir = tmp_path / "episodes" / "ep007_coffee"
    v_dir = ep_dir / "hook_variants" / "v1"
    v_dir.mkdir(parents=True)
    doc = {
        "episode_id": "ep007_coffee",
        "prop_style": "pen_hatch",
        "props": [{"key": "coffee_cup", "subject": "matte cream paper coffee cup", "seed": 71}],
    }
    base_script = ep_dir / "1_script.json"
    var_script = v_dir / "1_script.json"
    base_script.write_text(json.dumps(doc), encoding="utf-8")
    var_script.write_text(json.dumps({**doc, "episode_id": "ep007_coffee_hook_v1"}), encoding="utf-8")

    remote_calls: list[list[dict]] = []

    def _fake_remote(specs: list[dict]) -> dict:
        remote_calls.append(specs)
        return {
            "elapsed_s": 4.2,
            "props": {
                sp["key"]: {
                    "hero_png": b"\x89PNGhero",
                    "xray_png": b"\x89PNGxray",
                    "bbox": {"width": 768, "height": 512},
                    "sha256_hero": "aaaa1111bbbb2222",
                    "sha256_xray": "cccc3333dddd4444",
                }
                for sp in specs
            },
        }

    monkeypatch.setattr(pg.generate_props_batch_l40s, "remote", _fake_remote)
    monkeypatch.setattr(pg, "run_billed_modal", lambda _st, _tier, _est, _ep, fn, **_kw: (fn(), {"cost_usd": 0.01}))

    # 1. Cache miss generates PNGs + props_manifest.json once
    pg.main.info.raw_f(script=str(base_script))
    assert len(remote_calls) == 1 and remote_calls[0][0]["key"] == "coffee_cup"
    assert (ep_dir / "props/coffee_cup.png").read_bytes() == b"\x89PNGhero"
    assert (ep_dir / "props/coffee_cup_xray.png").read_bytes() == b"\x89PNGxray"
    man = json.loads((ep_dir / "props/props_manifest.json").read_text(encoding="utf-8"))
    assert man["generator_model"] == pg.GENERATOR_MODEL and "coffee_cup" in man["items"]

    # 2. Repeat run on base script is a $0 cache HIT (zero remote calls)
    pg.main.info.raw_f(script=str(base_script))
    assert len(remote_calls) == 1

    # 3. hook_variants child script resolves parent props/ and hits $0 cache without creating nested props/
    pg.main.info.raw_f(script=str(var_script))
    assert len(remote_calls) == 1
    assert not (v_dir / "props").exists()

