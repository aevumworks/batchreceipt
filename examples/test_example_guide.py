"""Keep the source example index connected to the actual files."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class GuideTests(unittest.TestCase):
    def test_root_readme_links_to_guide(self):
        self.assertIn("(examples/README.md)", (ROOT/"README.md").read_text(encoding="utf-8"))

    def test_guide_local_links_exist(self):
        guide = ROOT/"examples/README.md"
        targets = re.findall(r"\]\(([^)]+)\)", guide.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(targets), 10)
        for target in targets:
            if "://" in target:
                continue
            path = (guide.parent/target.split("#",1)[0]).resolve()
            self.assertTrue(path.is_relative_to(ROOT), target)
            self.assertTrue(path.is_file(), target)

    def test_all_example_markdown_guides_are_indexed(self):
        directory = ROOT / "examples"
        index = directory / "README.md"
        targets = set(re.findall(r"\]\(([^)]+)\)", index.read_text(encoding="utf-8")))
        expected = {guide.name for guide in directory.glob("*.md") if guide != index}
        self.assertEqual(expected - targets, set(), "Unindexed example guides")


if __name__ == "__main__":
    unittest.main()
