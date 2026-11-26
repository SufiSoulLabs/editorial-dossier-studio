"""Automated Anti-Ripple, Anti-Amnesia & Simplicity Law Discipline Tests."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from studio.config import PROJECT_ROOT

EXPECTED_DOCS = {"README.md", "AGENTS.md", "SCARS.md"}
EXPECTED_SKILLS = ("v2-story", "v2-audio", "v2-video", "v2-direction", "v2-ops")
MAX_PY_LINES = 300
MAX_AGENTS_LINES = 35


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
        for token in ("SCARS.md", "4 GB", "$0/mo", "Single Voice Engine", "3-Lane", "1 Task = 1 Sealed"):
            self.assertIn(token, text)

    def test_strictly_three_repo_markdown_docs(self) -> None:
        md_files = [
            p.relative_to(PROJECT_ROOT).as_posix()
            for p in PROJECT_ROOT.rglob("*.md")
            if ".agents/skills/" not in p.as_posix() and "/.git/" not in p.as_posix()
        ]
        self.assertEqual(
            set(md_files), EXPECTED_DOCS,
            f"Repo docs must be strictly {sorted(EXPECTED_DOCS)}; found {sorted(md_files)}",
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

    def test_simplicity_law_every_python_file_max_300_lines(self) -> None:
        offenders: list[str] = []
        for folder in ("studio", "cloud", "tests"):
            for py in sorted((PROJECT_ROOT / folder).rglob("*.py")):
                count = len(py.read_text(encoding="utf-8").splitlines())
                if count > MAX_PY_LINES:
                    offenders.append(f"{py.relative_to(PROJECT_ROOT)} ({count} lines)")
        self.assertEqual(offenders, [], f"Files exceeding {MAX_PY_LINES}-line Simplicity Law: {offenders}")

    def test_zero_cross_step_imports_step2_never_imports_step1(self) -> None:
        """File-only pipeline law: Step 2 (studio/audio, cloud) reads 1_story.json, never imports Step 1."""
        for folder in ("studio/audio", "cloud"):
            for py in sorted((PROJECT_ROOT / folder).rglob("*.py")):
                tree = ast.parse(py.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module:
                        self.assertFalse(
                            node.module.startswith(("studio.episodes", "studio.kernel")),
                            f"Forbidden cross-step import '{node.module}' in {py}",
                        )
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            self.assertFalse(
                                alias.name.startswith(("studio.episodes", "studio.kernel")),
                                f"Forbidden cross-step import '{alias.name}' in {py}",
                            )


if __name__ == "__main__":
    unittest.main()
