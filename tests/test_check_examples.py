"""The OR track's re-run script: how it compares an example's output with the stored one."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_examples", ROOT / "check_examples.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class NormalizeTests(unittest.TestCase):
    def numbers(self, text):
        return check.numbers(text)

    def test_timings_are_dropped(self):
        a = "HiGHS: {'obj': 480.0, 'secs': 0.0048}\nSciPy + HiGHS: optimal (1.0 ms)\nrun time=0.01s total 12 s"
        b = "HiGHS: {'obj': 480.0, 'secs': 0.0024}\nSciPy + HiGHS: optimal (0.4 ms)\nrun time=0.02s total 15 s"
        self.assertEqual(self.numbers(a), self.numbers(b))

    def test_real_values_are_kept(self):
        self.assertEqual(self.numbers("profit = 2000.0, duals 10 8 4"), [2000.0, 10.0, 8.0, 4.0])
        self.assertNotEqual(self.numbers("profit = 2000.0"), self.numbers("profit = 2100.0"))

    def test_words_that_start_with_s_are_not_timings(self):
        self.assertEqual(self.numbers("12 stops, 2 vehicles, 5 sources"), [12.0, 2.0, 5.0])

    def test_a_ratio_of_two_timings_is_dropped(self):
        a = "n= 7: tours=    720,     0.27 ms (  5.7x vs prev), optimum=216"
        b = "n= 7: tours=    720,     0.21 ms (  5.8x vs prev), optimum=216"
        self.assertEqual(self.numbers(a), self.numbers(b))
        self.assertEqual(self.numbers(a), [7.0, 720.0, 216.0])

    def test_scientific_notation_and_signs(self):
        self.assertEqual(self.numbers("kappa = +7.137344e-04, err -1.1e-09"), [7.137344e-04, -1.1e-09])


class CompareTests(unittest.TestCase):
    def test_same_numbers_pass(self):
        self.assertEqual(check.compare("a 1.0 2.0", "b 1.0 2.0"), [])

    def test_a_changed_number_is_reported_with_its_position(self):
        problems = check.compare("x 1.0 2.5", "x 1.0 2.0")
        self.assertEqual(len(problems), 1)
        self.assertIn("2.5", problems[0])
        self.assertIn("stored 2", problems[0])

    def test_a_different_count_is_reported(self):
        self.assertTrue(check.compare("1 2 3", "1 2"))

    def test_tolerance_allows_tiny_float_noise(self):
        self.assertEqual(check.compare("v 0.30000000000000004", "v 0.3", rtol=1e-9), [])
        self.assertTrue(check.compare("v 0.31", "v 0.3", rtol=1e-9))


class StructureTests(unittest.TestCase):
    def test_missing_files_and_missing_summary_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ex = root / "examples" / "01-demo"
            ex.mkdir(parents=True)
            (ex / "model.py").write_text("print(1)\n")
            (ex / "run.sh").write_text('cd "$(dirname "$0")" && python model.py\n')
            problems = check.structure(ex, root / "summaries")
            joined = " ".join(problems)
            self.assertIn("output.txt", joined)
            self.assertIn("VERIFY.md", joined)
            self.assertIn("requirements.txt", joined)
            self.assertIn("summary", joined)

    def test_a_run_script_that_does_not_change_directory_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ex = root / "examples" / "01-demo"
            ex.mkdir(parents=True)
            for name in ("model.py", "output.txt", "VERIFY.md", "requirements.txt"):
                (ex / name).write_text("x\n")
            (root / "summaries").mkdir()
            (root / "summaries" / "01.md").write_text("x\n")
            (ex / "run.sh").write_text("python model.py\n")
            self.assertTrue(any("run.sh" in p for p in check.structure(ex, root / "summaries")))
            (ex / "run.sh").write_text('cd "$(dirname "$0")" && python model.py\n')
            self.assertEqual(check.structure(ex, root / "summaries"), [])

    def test_the_summary_is_named_by_the_card_number_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ex = root / "examples" / "14-network-flow-model"
            ex.mkdir(parents=True)
            for name in ("model.py", "output.txt", "VERIFY.md", "requirements.txt"):
                (ex / name).write_text("x\n")
            (ex / "run.sh").write_text('cd "$(dirname "$0")" && python model.py\n')
            (root / "summaries").mkdir()
            (root / "summaries" / "14-network-flow-model.md").write_text("x\n")
            self.assertTrue(any("14.md" in p for p in check.structure(ex, root / "summaries")))
            (root / "summaries" / "14.md").write_text("x\n")
            self.assertEqual(check.structure(ex, root / "summaries"), [])


class NumberingTests(unittest.TestCase):
    def tree(self, root, folders, summaries):
        for name in folders:
            (root / "examples" / name).mkdir(parents=True)
        (root / "summaries").mkdir()
        for name in summaries:
            (root / "summaries" / name).write_text("x\n")
        return root / "examples", root / "summaries"

    def test_contiguous_folders_with_one_summary_each_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            ex, su = self.tree(Path(tmp), ["00-a", "01-b", "02-c-d"], ["00.md", "01.md", "02.md"])
            self.assertEqual(check.numbering(ex, su, cards=3), [])

    def test_a_gap_a_duplicate_an_extra_and_an_orphan_summary_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            ex, su = self.tree(Path(tmp), ["00-a", "02-c", "02-other", "03-d", "Notes"], ["00.md", "01.md", "02.md"])
            joined = " | ".join(check.numbering(ex, su, cards=3))
            self.assertIn("examples/Notes: not named", joined)
            self.assertIn("card 02 has 2 folders", joined)
            self.assertIn("no example folder for card 01", joined)
            self.assertIn("beyond card 02: 03", joined)
            self.assertIn("summaries without an example folder: 01.md", joined)

    def test_the_release_has_26_cards_numbered_00_to_25(self):
        self.assertEqual(check.CARDS, 26)
        self.assertEqual(check.numbering(ROOT / "examples", ROOT / "summaries"), [])
        self.assertEqual(sorted(p.name[:2] for p in (ROOT / "examples").iterdir() if p.is_dir()),
                         [f"{n:02d}" for n in range(26)])


class RustTests(unittest.TestCase):
    def test_every_rust_example_has_its_output_and_its_card(self):
        self.assertTrue(check.rust_examples(ROOT / "rust"))
        self.assertEqual(check.rust_structure(ROOT / "rust", ROOT / "examples"), [])

    def test_a_missing_output_and_an_unknown_card_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "rust" / "examples").mkdir(parents=True)
            (root / "examples" / "05-a").mkdir(parents=True)
            for name in ("card05", "card31"):
                (root / "rust" / "examples" / f"{name}.rs").write_text("fn main() {}\n")
            (root / "rust" / "output-card31.txt").write_text("1\n")
            self.assertEqual(check.rust_examples(root / "rust"), ["card05", "card31"])
            joined = " | ".join(check.rust_structure(root / "rust", root / "examples"))
            self.assertIn("output-card05.txt missing", joined)
            self.assertIn("card31.rs has no example folder 31-*", joined)


class NotebookTests(unittest.TestCase):
    NB = {"cells": [
        {"cell_type": "markdown", "source": ["# 12 stops"]},
        {"cell_type": "code", "outputs": [
            {"output_type": "stream", "name": "stdout", "text": ["Running HiGHS 1.16.0 (git hash: f3f113d)\n",
                                                                "plan = [20. 15. 15.]  profit = 2000.0\n"]},
            {"output_type": "execute_result", "data": {"text/plain": ["2010.0"]}}]}]}

    def test_stream_text_keeps_streams_and_results_and_drops_banners(self):
        text = check.output_text(self.NB)
        self.assertIn("profit = 2000.0", text)
        self.assertIn("2010.0", text)
        self.assertNotIn("1.16.0", text)

    def test_numbers_missing_from_the_summary_are_reported(self):
        summary = "최적 계획은 20, 15, 15이고 최대 이익은 2000입니다."
        self.assertEqual(check.figures_outside(check.output_text(self.NB), summary), [2010.0])

    def test_numbers_in_the_summary_pass(self):
        summary = "계획 20, 15, 15, 이익 2000, 증가 2010"
        self.assertEqual(check.figures_outside(check.output_text(self.NB), summary), [])

    def test_a_missing_notebook_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            ex = Path(tmp) / "01-demo"; ex.mkdir()
            self.assertEqual(check.notebook_problems(ex, Path(tmp), timeout=5, execute=False), [])


class MeasureTests(unittest.TestCase):
    def test_macos_reports_bytes_linux_reports_kib(self):
        self.assertEqual(check.maxrss_bytes(150_000_000, "darwin"), 150_000_000)
        self.assertEqual(check.maxrss_bytes(146_484, "linux"), 146_484 * 1024)

    def test_the_report_line_carries_time_and_memory(self):
        self.assertEqual(check.figures(3.2, 142_000_000), "3 s, 142 MB")

    def test_a_measured_run_returns_output_time_and_a_peak(self):
        code, out, seconds, peak = check.run_measured(["python3", "-c", "print('hi'); x = bytearray(50_000_000)"], 60)
        self.assertEqual((code, out.strip()), (0, "hi"))
        self.assertGreater(peak, 50_000_000)
        self.assertGreater(seconds, 0)

    def test_the_peak_is_not_printed_in_the_examples_output(self):
        code, out, _, _ = check.run_measured(["python3", "-c", "print('x')"], 60)
        self.assertEqual(out, "x\n")

    def test_a_timeout_returns_124(self):
        self.assertEqual(check.run_measured(["python3", "-c", "import time; time.sleep(30)"], 1)[0], 124)


class FormulationTests(unittest.TestCase):
    def test_every_notebook_has_a_dollar_block_or_a_listed_exemption(self):
        self.assertEqual(check.notebooks_without_math(ROOT / "examples"), [])

    def test_exemptions_are_only_for_unconverted_cards_with_a_reason(self):
        examples = ROOT / "examples"
        for name, reason in check.NO_MATH_YET.items():
            self.assertTrue(reason.startswith("not yet converted ("), f"{name}: give the reason it is not converted")
            source = examples / name / "notebook.py"
            if source.is_file():
                self.assertNotIn("$$", source.read_text(encoding="utf-8"), f"{name} is converted: remove its exemption")

    def test_a_notebook_without_math_and_without_exemption_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in (("01-a", "# no math\n"), ("02-b", "# $$x$$\n"), ("03-c", "# none\n")):
                (root / name).mkdir()
                (root / name / "notebook.py").write_text(text)
            self.assertEqual(check.notebooks_without_math(root, {"03-c": "reason"}), ["01-a"])


if __name__ == "__main__":
    unittest.main()
