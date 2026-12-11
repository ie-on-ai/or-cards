"""bin/onto, which runs the checker of the books at the commit tools/onto.pin names."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pinned_lines(text):
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


class PinTests(unittest.TestCase):
    def test_the_pin_is_one_full_commit_id(self):
        lines = pinned_lines((ROOT / "tools" / "onto.pin").read_text(encoding="utf-8"))
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], r"^[0-9a-f]{40}$")

    def test_a_wrong_pin_is_refused_before_anything_is_fetched_or_built(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp)
            (copy / "bin").mkdir()
            (copy / "tools").mkdir()
            shutil.copy(ROOT / "bin" / "onto", copy / "bin" / "onto")
            (copy / "tools" / "onto.pin").write_text("# a short id is not enough\nb596392\n", encoding="utf-8")
            env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "XDG_CACHE_HOME": str(copy / "cache")}
            run = subprocess.run(["bash", str(copy / "bin" / "onto"), "check"], capture_output=True, text=True, env=env)
            self.assertEqual(run.returncode, 70, run.stderr)
            self.assertIn("tools/onto.pin must hold one full commit id", run.stderr)
            self.assertFalse((copy / "cache").exists())

    def test_the_wrapper_builds_from_the_public_repository(self):
        text = (ROOT / "bin" / "onto").read_text(encoding="utf-8")
        self.assertIn("https://github.com/ie-on-ai/engineer-ontology.git", text)
        self.assertTrue(re.search(r'ONTO_COMMIT="\$pin"', text), "the index must record the pinned commit")


if __name__ == "__main__":
    unittest.main()
