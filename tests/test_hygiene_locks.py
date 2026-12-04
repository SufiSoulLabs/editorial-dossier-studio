#!/usr/bin/env python3
"""Offline mechanical hygiene locks for editorial-dossier-studio (v5.0).

Enforces 6-stage AST import fence (including prop_gen), fail-loud exception handling,
zero hardcoded secrets or skipped tests, <=350-line file caps, root-doc discipline,
v5.0 SPDX license-manifest parity, and .gitignore safety.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FENCED_STAGES = {"prop_gen", "audio", "score_engine", "direct", "render", "qa"}
SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"MODAL_TOKEN_SECRET\s*=\s*['\"][^'\"]+['\"]"),
)
SKIP_MARKERS = ("@pytest.mark.skip", "@unittest.skip", "pytest.skip(")


def test_six_stage_ast_import_fence() -> None:
    for mod in FENCED_STAGES:
        src = ROOT / "scripts" / f"{mod}.py"
        tree = ast.parse(src.read_text(encoding="utf-8"), filename=str(src))
        others = FENCED_STAGES - {mod}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not (set(alias.name.split(".")) & others), f"{mod}.py imports {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not (set(node.module.split(".")) & others), f"{mod}.py imports {node.module}"


def test_fail_loud_zero_silent_except_pass() -> None:
    targets = [ROOT / "modal_app.py", *sorted((ROOT / "scripts").glob("*.py"))]
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ExceptHandler):
                continue
            assert node.type is not None, f"Bare 'except:' forbidden in {path.name}:{node.lineno}"
            is_silent_pass = len(node.body) == 1 and isinstance(node.body[0], (ast.Pass, ast.Continue))
            is_ellipsis = (
                len(node.body) == 1
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and node.body[0].value.value is Ellipsis
            )
            assert not (is_silent_pass or is_ellipsis), f"Silent except swallow in {path.name}:{node.lineno}"


def test_zero_hardcoded_secrets_or_skipped_tests() -> None:
    code_files = [
        ROOT / "modal_app.py",
        *sorted((ROOT / "scripts").glob("*.py")),
        *sorted((ROOT / "web").glob("*.js")),
        *sorted((ROOT / ".github/workflows").glob("*.yml")),
    ]
    for path in code_files:
        text = path.read_text(encoding="utf-8")
        for pat in SECRET_PATTERNS:
            assert not pat.search(text), f"Possible hardcoded secret in {path.relative_to(ROOT)}"

    for test_file in sorted((ROOT / "tests").glob("test_*.py")):
        if test_file.name == "test_hygiene_locks.py":
            continue
        text = test_file.read_text(encoding="utf-8")
        for marker in SKIP_MARKERS:
            assert marker not in text, f"Weakened/skipped test marker {marker!r} in {test_file.name}"


def test_root_docs_line_caps_and_zero_graveyards() -> None:
    root_mds = sorted(p.name for p in ROOT.glob("*.md"))
    assert root_mds == ["AGENTS.md", "README.md", "SCARS.md"], f"Unexpected root docs: {root_mds}"
    agents_lines = len((ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines())
    assert agents_lines <= 30, f"AGENTS.md has {agents_lines} lines (> 30 limit)"

    all_code = [
        ROOT / "modal_app.py",
        *sorted((ROOT / "scripts").glob("*.py")),
        *sorted((ROOT / "web").glob("*.js")),
        *sorted((ROOT / "tests").glob("*.py")),
    ]
    for path in all_code:
        n_lines = len(path.read_text(encoding="utf-8").splitlines())
        assert n_lines <= 350, f"{path.relative_to(ROOT)} has {n_lines} lines (> 350 limit)"

    tracked = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    for rel in tracked:
        low = rel.lower()
        for bad in ("_old", "_legacy", "_backup"):
            assert bad not in low, f"Graveyard file tracked in git: {rel}"


def test_v5_license_manifest_and_gitignore_hygiene() -> None:
    manifest = json.loads((ROOT / "references/license_manifest.json").read_text(encoding="utf-8"))
    allowed = set(manifest["allowed_spdx"])
    models = {m["id"]: m["spdx"] for m in manifest["models"]}
    for req_id in ("Tongyi-MAI/Z-Image-Turbo", "ZhengPeng7/BiRefNet"):
        assert req_id in models, f"Missing v5.4 model in license_manifest.json: {req_id}"
        assert models[req_id] in allowed, f"Disallowed SPDX for {req_id}: {models[req_id]}"
    assert "unsloth/FLUX.1-schnell" not in models, "Legacy FLUX.1-schnell must be removed (One In, One Out)"

    gi_lines = {line.strip() for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()}
    for required in (".env", ".env.*", "episodes/*/props/", "episodes/*/4_video.mp4", "episodes/*/2_audio.wav"):
        assert required in gi_lines, f"Missing required .gitignore entry: {required}"
