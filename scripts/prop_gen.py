#!/usr/bin/env python3
"""Stage 0.5 Hybrid Prop Generator (v5.4): Batched Z-Image-Turbo (Apache-2.0) + BiRefNet (MIT).

Generates isolated matte New Yorker/Monocle gouache cutouts + gold Blueprint X-Ray twins
for all entries in 1_script.json["props"] inside ONE Modal L40S container boot (~$0.015/ep).
Skips any prop whose SHA-256 prompt hash already matches props_manifest.json ($0.00 hit).
"""
from __future__ import annotations

import hashlib
import io
import json
import time
from pathlib import Path
from typing import Any

import modal

from scripts.budget import run_billed_modal
from scripts.choreography import check_matte_prop_subject

APP_NAME = "editorial-dossier-prop-gen"
VOLUME_NAME = "reel-maker-model-cache"
CACHE_MOUNT = "/cache/reel-maker"
TORCH_CU124 = "https://download.pytorch.org/whl/cu124"
GENERATOR_MODEL = "Tongyi-MAI/Z-Image-Turbo"
DEFAULT_STYLE = "pen_hatch"

STYLE_MODIFIERS: dict[str, str] = {
    "pen_hatch": (
        "Editorial pen-and-ink crosshatched illustration with warm matte gouache washes in the style of "
        "The New Yorker and Monocle magazine. Fine hand-drawn dark charcoal ink outlines and neat parallel "
        "diagonal ink hatching lines shade the edges and recessed folds, colored in warm ochre-gold, cream "
        "ivory, terracotta, and dark slate matte gouache, depicting "
    ),
    "flat": (
        "Minimalist 2D flat matte gouache editorial illustration in the style of The New Yorker and "
        "Monocle magazine. Crisp hand-drawn dark charcoal ink outlines surround smooth solid-fill warm "
        "ochre-gold, cream ivory, terracotta, and dark slate gouache color blocks with unshaded flat paper "
        "surfaces, depicting "
    ),
}
HOUSE_STYLE_PREFIX = STYLE_MODIFIERS[DEFAULT_STYLE]
HOUSE_STYLE_SUFFIX = (
    ". Blank matte paper surfaces marked only with simple geometric bands and emblems, front-three-quarter "
    "editorial view. Isolated cleanly as a single centered object with generous margin on a uniform solid "
    "pale light-grey #E6E6E6 background."
)

app = modal.App(APP_NAME)
model_cache = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

prop_gpu_image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.11")
    .env(
        {
            "DEBIAN_FRONTEND": "noninteractive",
            "HF_HOME": f"{CACHE_MOUNT}/hf",
            "HF_HUB_DISABLE_XET": "1",
            "TORCH_HOME": f"{CACHE_MOUNT}/torch",
            "PYTHONUNBUFFERED": "1",
        }
    )
    .apt_install("libgl1", "libglib2.0-0", "libatomic1")
    .pip_install("torch==2.6.0", "torchvision==0.21.0", index_url=TORCH_CU124)
    .pip_install(
        "diffusers==0.42.1", "transformers>=5.0.0,<6", "accelerate>=1.3.0,<2",
        "safetensors>=0.4.5,<1", "sentencepiece==0.2.3", "protobuf>=7.36.1,<8",
        "timm>=1.0.9,<2", "einops>=0.8.0,<1", "kornia>=0.7.3,<1",
        "opencv-python-headless>=4.10.0,<5", "Pillow>=10.4.0,<14", "numpy>=2.0.0,<3", "scipy>=1.14.0,<2",
    )
    .add_local_python_source("scripts")
)


def build_house_prompt(subject: str, style: str = DEFAULT_STYLE) -> str:
    """Wrap any episode prop subject in our locked matte New Yorker gouache house style."""
    if style not in STYLE_MODIFIERS:
        raise ValueError(f"Unknown prop style {style!r}; expected one of {sorted(STYLE_MODIFIERS)}")
    banned = check_matte_prop_subject(subject)
    if banned:
        raise ValueError(
            f"Prop subject contains banned gloss/3D trigger word(s) {banned}: {subject!r}. "
            "Use flat matte paper/ink wording only."
        )
    clean = str(subject).strip().rstrip(".")
    return f"{STYLE_MODIFIERS[style]}{clean}{HOUSE_STYLE_SUFFIX}"


def prompt_sha256(prompt: str, seed: int, max_side: int = 768) -> str:
    tag = f"{GENERATOR_MODEL}|{prompt}|seed={seed}" + ("" if max_side == 768 else f"|max_side={max_side}")
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()[:16]


def _clean_alpha_and_check_coverage(rgba: Any, *, prop_key: str = "") -> Any:
    """Zero stray <1% alpha islands (8-connected) and reject degenerate (<1% or >92%) cutouts."""
    import numpy as np
    from scipy.ndimage import label

    out = np.asarray(rgba, dtype=np.uint8).copy()
    mask = out[:, :, 3] > 14
    labeled, num_features = label(mask, structure=np.ones((3, 3), dtype=np.int8))
    if num_features > 0:
        counts = np.bincount(labeled.ravel())[1:]
        keep = np.zeros(num_features + 1, dtype=bool)
        keep[1:] = counts >= max(1.0, float(counts.max()) * 0.01)
        out[mask & ~keep[labeled]] = 0
    cov = float(np.mean(out[:, :, 3] > 14))
    if cov < 0.01 or cov > 0.92:
        tag = f" for '{prop_key}'" if prop_key else ""
        raise ValueError(f"Degenerate prop matte coverage{tag}: {cov * 100.0:.2f}% (expected 1%..92%).")
    return out


def _decontaminate_and_crop(raw_rgb: Any, alpha_f32: Any, max_side: int = 512, *, prop_key: str = "") -> Any:
    """Remove background bleed on edge pixels while keeping interior cream pixels 100% solid."""
    import numpy as np
    from PIL import Image

    rgb = np.asarray(raw_rgb, dtype=np.float32)
    h, w, _ = rgb.shape
    a = np.clip((alpha_f32 - 0.08) / 0.88, 0.0, 1.0)

    border = np.zeros((h, w), dtype=bool)
    border[:12, :] = border[-12:, :] = border[:, :12] = border[:, -12:] = True
    bg_mask = border & (a < 0.15)
    c_bg = np.median(rgb[bg_mask], axis=0) if np.any(bg_mask) else np.array([212.0, 207.0, 196.0])

    fg = rgb.copy()
    fringe = (a > 0.02) & (a <= 0.95)
    if np.any(fringe):
        af = a[fringe, None]
        fg[fringe] = np.clip((rgb[fringe] - (1.0 - af) * c_bg[None, :]) / np.maximum(af, 0.16), 0.0, 255.0)

    rgba = np.dstack([fg.astype(np.uint8), (a * 255.0).round().astype(np.uint8)])
    rgba = _clean_alpha_and_check_coverage(rgba, prop_key=prop_key)
    ys, xs = np.where(rgba[:, :, 3] > 14)
    crop = Image.fromarray(rgba[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1], mode="RGBA")
    cw, ch = crop.size
    scale = max_side / max(cw, ch)
    return crop.resize((max(1, round(cw * scale)), max(1, round(ch * scale))), Image.Resampling.LANCZOS)


def _build_blueprint_xray(hero_rgba: Any) -> Any:
    """Synthesize a clean bilateral-smoothed Prussian-Slate + Gold Blueprint X-Ray twin."""
    import cv2
    import numpy as np
    from PIL import Image

    arr = np.asarray(hero_rgba, dtype=np.uint8)
    alpha = arr[:, :, 3]
    bgr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)

    sm = cv2.bilateralFilter(bgr, d=9, sigmaColor=58, sigmaSpace=58)
    sm = cv2.bilateralFilter(sm, d=7, sigmaColor=42, sigmaSpace=42)
    gray = cv2.cvtColor(sm, cv2.COLOR_BGR2GRAY)

    fg_bin = (alpha > 128).astype(np.uint8) * 255
    inner = cv2.erode(fg_bin, np.ones((3, 3), np.uint8), iterations=2)
    rim = cv2.subtract(fg_bin, inner)

    edges_hi = cv2.dilate(cv2.Canny(gray, 62, 145) & inner, np.ones((2, 2), np.uint8), iterations=1)
    edges_lo = cv2.Canny(gray, 32, 85) & inner

    out = np.zeros((*alpha.shape, 4), dtype=np.uint8)
    out[:, :, :3] = [24, 38, 66]
    out[:, :, 3] = np.round((alpha.astype(np.float32) / 255.0) * 212).astype(np.uint8)

    lo_m = edges_lo > 0
    out[lo_m, :3] = [184, 198, 222]
    out[lo_m, 3] = np.maximum(out[lo_m, 3], 175)

    hi_m = (edges_hi > 0) | (rim > 0)
    out[hi_m, :3] = [242, 197, 107]
    out[hi_m, 3] = 255
    return Image.fromarray(out, mode="RGBA")


@app.function(
    image=prop_gpu_image,
    gpu="L40S",
    timeout=600,
    retries=0,
    scaledown_window=2,
    volumes={CACHE_MOUNT: model_cache},
)
def generate_props_batch_l40s(specs: list[dict[str, Any]]) -> dict[str, Any]:
    """Generate all missing episode props in one L40S container boot."""
    import gc
    import numpy as np
    import torch
    from diffusers import ZImagePipeline
    from PIL import Image
    from torchvision import transforms
    from transformers import AutoModelForImageSegmentation

    t_start = time.perf_counter()
    try:
        model_cache.reload()
    except Exception as exc:
        print(f"[prop-gen] Volume reload skipped: {exc}", flush=True)

    _cc = lambda: sum(1 for _ in Path(CACHE_MOUNT).rglob("*")) if Path(CACHE_MOUNT).exists() else 0
    cache_n = [_cc()]
    _commit_if_changed = lambda: (model_cache.commit(), cache_n.__setitem__(0, cur)) if (cur := _cc()) != cache_n[0] else None

    # 1. Generate all raw images in one Z-Image-Turbo (Apache-2.0) pass
    pipe = ZImagePipeline.from_pretrained(GENERATOR_MODEL, torch_dtype=torch.bfloat16)
    _commit_if_changed()
    pipe.to("cuda")

    raw_map: dict[str, Any] = {}
    for sp in specs:
        gen = torch.Generator(device="cuda").manual_seed(int(sp.get("seed", 42)))
        raw_map[sp["key"]] = pipe(
            prompt=sp["prompt"],
            width=768,
            height=768,
            num_inference_steps=9,
            guidance_scale=0.0,
            generator=gen,
        ).images[0]
    torch.cuda.synchronize()
    del pipe
    gc.collect()
    torch.cuda.empty_cache()

    # 2. Run BiRefNet (MIT) + edge decontamination + Blueprint X-Ray across all generated props
    biref = AutoModelForImageSegmentation.from_pretrained("ZhengPeng7/BiRefNet", revision="e2bf8e4460fc8fa32bba5ea4d94b3233d367b0e4", trust_remote_code=True)
    biref.to("cuda").eval()
    biref_dtype = next(biref.parameters()).dtype
    tfm = transforms.Compose(
        [
            transforms.Resize((1024, 1024)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )

    def _to_png(im: Any) -> bytes:
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        return buf.getvalue()

    results: dict[str, dict[str, Any]] = {}
    for sp in specs:
        key = sp["key"]
        raw_img = raw_map[key]
        inp = tfm(raw_img).unsqueeze(0).to("cuda", dtype=biref_dtype)
        with torch.no_grad():
            pred = biref(inp)[-1].sigmoid().float().cpu()[0, 0].numpy()
        alpha_768 = np.asarray(
            Image.fromarray((pred * 255).astype(np.uint8)).resize(raw_img.size, Image.Resampling.BILINEAR),
            dtype=np.float32,
        ) / 255.0
        hero = _decontaminate_and_crop(raw_img, alpha_768, max_side=int(sp.get("max_side", 768)), prop_key=key)
        xray = _build_blueprint_xray(hero)
        hb, xb = _to_png(hero), _to_png(xray)
        results[key] = {
            "hero_png": hb,
            "xray_png": xb,
            "bbox": {"width": hero.size[0], "height": hero.size[1]},
            "sha256_hero": hashlib.sha256(hb).hexdigest()[:16],
            "sha256_xray": hashlib.sha256(xb).hexdigest()[:16],
        }
    torch.cuda.synchronize()
    _commit_if_changed()
    return {"props": results, "elapsed_s": round(time.perf_counter() - t_start, 3)}


@app.local_entrypoint()
def main(
    script: str = "episodes/ep002_memory_rewrite/1_script.json",
    force: bool = False,
    override_soft_halt: bool = False,
    style: str = "",
) -> None:
    script_path = Path(script).resolve()
    ep_dir = script_path.parent
    doc = json.loads(script_path.read_text(encoding="utf-8"))
    prop_specs = doc.get("props") or []
    if not prop_specs:
        print(f"[prop-gen] No 'props' declared in {script_path.name}; skipping ($0.00).")
        return

    active_style = style or str(doc.get("prop_style") or DEFAULT_STYLE)
    parent_props = ep_dir.parent.parent / "props"
    props_dir = parent_props if (ep_dir.parent.name == "hook_variants" and parent_props.is_dir()) else (ep_dir / "props")
    props_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = props_dir / "props_manifest.json"
    manifest: dict[str, Any] = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {
            "schema": "editorial-dossier/props-manifest-v1",
            "generator_model": GENERATOR_MODEL,
            "generator_spdx": "Apache-2.0",
            "style_preset": active_style,
            "matting_model": "ZhengPeng7/BiRefNet",
            "matting_spdx": "MIT",
            "items": {},
        }
    )

    to_run: list[dict[str, Any]] = []
    for sp in prop_specs:
        key = sp["key"]
        seed = int(sp.get("seed", 42))
        max_side = int(sp.get("max_side", 768))
        prompt = build_house_prompt(sp["subject"], style=active_style)
        p_hash = prompt_sha256(prompt, seed, max_side=max_side)
        cached = manifest["items"].get(key, {})
        if (
            not force
            and cached.get("prompt_hash") == p_hash
            and (props_dir / f"{key}.png").exists()
            and (props_dir / f"{key}_xray.png").exists()
        ):
            print(f"[prop-gen] Cache HIT for '{key}' ({p_hash}); $0.00.")
            continue
        to_run.append({"key": key, "prompt": prompt, "seed": seed, "max_side": max_side, "prompt_hash": p_hash})

    if not to_run:
        return

    res, usage = run_billed_modal(
        "prop_gen", "l40s", 25.0 + 4.0 * len(to_run), str(doc.get("episode_id", ep_dir.name)),
        lambda: generate_props_batch_l40s.remote(to_run),
        extract_billed_s=lambda r: float(r["elapsed_s"]) + 2.0, override_soft_halt=override_soft_halt,
    )
    for sp in to_run:
        key = sp["key"]
        item = res["props"][key]
        (props_dir / f"{key}.png").write_bytes(item["hero_png"])
        (props_dir / f"{key}_xray.png").write_bytes(item["xray_png"])
        manifest["items"][key] = {
            "prompt_hash": sp["prompt_hash"],
            "seed": sp["seed"],
            "bbox": item["bbox"],
            "sha256_hero": item["sha256_hero"],
            "sha256_xray": item["sha256_xray"],
            "spdx": ["Apache-2.0", "MIT"],
        }
    manifest["generator_model"] = GENERATOR_MODEL
    manifest["generator_spdx"] = "Apache-2.0"
    manifest["style_preset"] = active_style
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"generated": [s["key"] for s in to_run], "elapsed_s": res["elapsed_s"], "usage": usage}, indent=2))
