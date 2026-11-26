"""Automated Anti-Chaos Tripwires (CI-Enforced): Import Fence, Size Cap, Doc Cap & Anti-Graveyard."""

from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

from studio.config import PROJECT_ROOT

EXPECTED_ROOT_DOCS = {"README.md", "AGENTS.md", "SCARS.md"}
EXPECTED_SKILLS = ("v2-story", "v2-audio", "v2-video", "v2-direction", "v2-ops")
SEALED_CRAFT_MODULES = ("kernel", "audio", "direction", "video")
GRAVEYARD_RE = re.compile(r"(_old|_legacy|_backup)", re.IGNORECASE)
MAX_SOURCE_LINES = 350
MAX_AGENTS_LINES = 35


def _iter_imported_modules(py_path: Path) -> set[str]:
    tree = ast.parse(py_path.read_text(encoding="utf-8"))
    found: set[str] = set()
    rel_parts = py_path.relative_to(PROJECT_ROOT).with_suffix("").parts
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level > 0:
                base = rel_parts[:-node.level]
                target = ".".join((*base, node.module)) if node.module else ".".join(base)
                found.add(target)
                for alias in node.names:
                    found.add(f"{target}.{alias.name}" if target else alias.name)
            elif node.module:
                found.add(node.module)
                for alias in node.names:
                    found.add(f"{node.module}.{alias.name}")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name)
    return found


class RepoDisciplineTests(unittest.TestCase):
    def test_agents_md_under_35_lines_and_has_founder_laws(self) -> None:
        agents = PROJECT_ROOT / "AGENTS.md"
        self.assertTrue(agents.exists(), "AGENTS.md missing at repo root")
        lines = agents.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(
            len(lines), MAX_AGENTS_LINES,
            f"AGENTS.md has {len(lines)} lines; hard cap is {MAX_AGENTS_LINES}",
        )
        text = "\n".join(lines)
        for token in (
            "SCARS.md", "4 GB", "$0/mo", "Single Voice Engine", "One In, One Out",
            "3-Lane", "1 Task = 1 Sealed", "git diff --stat", "Artifact Gate",
        ):
            self.assertIn(token, text, f"Required law '{token}' missing from AGENTS.md")

    def test_root_markdown_docs_strictly_three(self) -> None:
        root_mds = {p.name for p in PROJECT_ROOT.glob("*.md")}
        self.assertEqual(
            root_mds, EXPECTED_ROOT_DOCS,
            f"Root .md files must be strictly {sorted(EXPECTED_ROOT_DOCS)}; found {sorted(root_mds)}",
        )
        # Also forbid stray repo docs outside .agents/skills/ and ephemeral episodes/*/bakeoff/
        all_mds = {
            p.relative_to(PROJECT_ROOT).as_posix()
            for p in PROJECT_ROOT.rglob("*.md")
            if ".agents/skills/" not in p.as_posix()
            and "/bakeoff/" not in p.as_posix()
            and "/.git/" not in p.as_posix()
        }
        self.assertEqual(
            all_mds, EXPECTED_ROOT_DOCS,
            f"Stray markdown docs outside root 3-doc cap: {sorted(all_mds - EXPECTED_ROOT_DOCS)}",
        )

    def test_five_sealed_workspace_skills_exist_with_fences(self) -> None:
        skills_root = PROJECT_ROOT / ".agents" / "skills"
        for name in EXPECTED_SKILLS:
            skill_md = skills_root / name / "SKILL.md"
            self.assertTrue(skill_md.exists(), f"Missing skill: {skill_md}")
            body = skill_md.read_text(encoding="utf-8")
            self.assertIn("Write Fence", body)
            self.assertIn("studio/contracts/", body)
            self.assertIn("Isolated Local Test Command", body)

    def test_source_file_size_cap_350_lines_py_and_js(self) -> None:
        offenders: list[str] = []
        for ext in ("*.py", "*.js"):
            for src in sorted(PROJECT_ROOT.rglob(ext)):
                rel = src.relative_to(PROJECT_ROOT).as_posix()
                if rel.startswith((".git/", ".venv/", "venv/", "node_modules/")):
                    continue
                count = len(src.read_text(encoding="utf-8").splitlines())
                if count > MAX_SOURCE_LINES:
                    offenders.append(f"{rel} ({count} lines)")
        self.assertEqual(offenders, [], f"Source files exceeding {MAX_SOURCE_LINES}-line cap: {offenders}")

    def test_ast_import_fence_sealed_craft_subsystems_never_cross_import(self) -> None:
        """studio/{kernel,audio,direction,video} may NEVER import each other (only studio.contracts + own deps)."""
        violations: list[str] = []
        for own in SEALED_CRAFT_MODULES:
            own_dir = PROJECT_ROOT / "studio" / own
            if not own_dir.exists():
                continue
            forbidden_prefixes = tuple(f"studio.{other}" for other in SEALED_CRAFT_MODULES if other != own)
            for py in sorted(own_dir.rglob("*.py")):
                for mod in _iter_imported_modules(py):
                    if mod.startswith(forbidden_prefixes) or mod.startswith("studio.episodes"):
                        violations.append(f"{py.relative_to(PROJECT_ROOT)} imports forbidden '{mod}'")
        # Also block cloud/ from importing Step 1 (studio.episodes / studio.kernel)
        for py in sorted((PROJECT_ROOT / "cloud").rglob("*.py")):
            for mod in _iter_imported_modules(py):
                if mod.startswith(("studio.episodes", "studio.kernel")):
                    violations.append(f"{py.relative_to(PROJECT_ROOT)} imports forbidden '{mod}'")
        self.assertEqual(violations, [], f"AST import fence violations: {violations}")

    def test_anti_graveyard_no_legacy_names_or_unreferenced_dead_modules(self) -> None:
        """Fail if any *_old*, *_legacy*, *_backup* file or unreferenced dead module exists in studio/."""
        graveyard_hits: list[str] = []
        for path in sorted(PROJECT_ROOT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(PROJECT_ROOT).as_posix()
            if rel.startswith((".git/", "__pycache__/")):
                continue
            if GRAVEYARD_RE.search(path.name):
                graveyard_hits.append(rel)
        self.assertEqual(graveyard_hits, [], f"Graveyard files forbidden: {graveyard_hits}")

        # Build global import reference graph across studio/, cloud/, tests/ + pyproject.toml
        referenced: set[str] = set()
        for folder in ("studio", "cloud", "tests"):
            folder_path = PROJECT_ROOT / folder
            if not folder_path.exists():
                continue
            for py in folder_path.rglob("*.py"):
                referenced.update(_iter_imported_modules(py))
        pyproject_text = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")

        dead_modules: list[str] = []
        for py in sorted((PROJECT_ROOT / "studio").rglob("*.py")):
            if py.name == "__init__.py":
                continue
            mod_name = ".".join(py.relative_to(PROJECT_ROOT).with_suffix("").parts)
            text = py.read_text(encoding="utf-8")
            is_cli = 'if __name__ == "__main__":' in text or mod_name in pyproject_text
            is_imported = any(r == mod_name or r.startswith(f"{mod_name}.") for r in referenced)
            if not is_imported and not is_cli:
                dead_modules.append(py.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual(dead_modules, [], f"Unreferenced dead modules in studio/: {dead_modules}")


if __name__ == "__main__":
    unittest.main()
