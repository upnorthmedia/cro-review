"""Packaging consistency tests: frontmatter spelling, version single-truth,
Codex edition packaged as a skill (not a deprecated custom prompt)."""

import glob
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as f:
        return f.read()


class ClaudeSkillMetadata(unittest.TestCase):
    skill = property(lambda self: read("skills", "cro-review", "SKILL.md"))

    def test_user_invocable_spelling(self):
        self.assertIn("user-invocable: true", self.skill)
        self.assertNotIn("user-invokable", self.skill)

    def test_argument_indexing_is_zero_based(self):
        # Claude Code skill arguments are 0-based: $0 is the first argument
        self.assertNotIn("`$1` / URL", self.skill)
        self.assertIn("$0", self.skill)


class VersionConsistency(unittest.TestCase):
    def test_skill_version_matches_readme_and_zip(self):
        m = re.search(r'version: "(\d+\.\d+\.\d+)"', read("skills", "cro-review", "SKILL.md"))
        self.assertIsNotNone(m, "no version in SKILL.md metadata")
        version = m.group(1)

        readme = read("README.md")
        changelog_top = re.search(r"^- \*\*(\d+\.\d+\.\d+)\*\*", readme, re.M)
        self.assertIsNotNone(changelog_top, "no changelog entry in README")
        self.assertEqual(changelog_top.group(1), version)

        zips = [os.path.basename(p) for p in glob.glob(os.path.join(REPO, "*.zip"))]
        self.assertEqual(zips, [f"cro-review-{version}.zip"])

    def test_readme_zip_link_matches_version(self):
        m = re.search(r'version: "(\d+\.\d+\.\d+)"', read("skills", "cro-review", "SKILL.md"))
        version = m.group(1)
        zip_refs = set(re.findall(r"cro-review-(\d+\.\d+\.\d+)\.zip", read("README.md")))
        self.assertEqual(zip_refs, {version})


class CodexEdition(unittest.TestCase):
    skill_path = os.path.join(REPO, "codex", "cro-review", "SKILL.md")

    def test_packaged_as_skill_not_custom_prompt(self):
        self.assertTrue(
            os.path.isfile(self.skill_path),
            "Codex edition must be a skill (codex/cro-review/SKILL.md); "
            "custom prompts are deprecated",
        )
        content = read("codex", "cro-review", "SKILL.md")
        head = content.split("---")[1] if content.startswith("---") else ""
        self.assertIn("name: cro-review", head)
        self.assertIn("description:", head)

    def test_uses_parallel_subagents(self):
        content = read("codex", "cro-review", "SKILL.md")
        self.assertIn("parallel", content.lower())
        self.assertNotIn("no subagent runtime", content.lower())

    def test_no_claude_only_tools(self):
        self.assertNotIn("SendUserFile", read("codex", "cro-review", "SKILL.md"))


class Installer(unittest.TestCase):
    installer = property(lambda self: read("install.sh"))

    def test_codex_installs_to_agents_skills(self):
        self.assertIn(".agents/skills/cro-review", self.installer)
        self.assertNotIn(".codex/prompts", self.installer)

    def test_no_stale_subagent_claim(self):
        self.assertNotIn("no subagent runtime", self.installer.lower())


class RepositoryHygiene(unittest.TestCase):
    def test_private_journal_is_ignored(self):
        gitignore = read(".gitignore").splitlines()
        self.assertIn(".private-journal/", gitignore)


class Readme(unittest.TestCase):
    def test_no_stale_codex_subagent_claim(self):
        self.assertNotIn("no subagent runtime", read("README.md").lower())


if __name__ == "__main__":
    unittest.main()
