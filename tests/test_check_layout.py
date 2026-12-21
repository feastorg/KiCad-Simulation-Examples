"""Tests of scripts/check_layout.py."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))  # check_layout imports its neighbour generate_sim_pages
spec = importlib.util.spec_from_file_location("check_layout", ROOT / "scripts" / "check_layout.py")
check_layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_layout)


class CheckLinks(unittest.TestCase):
    def errors(self, link):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("one", "two"):
                (Path(tmp) / name).mkdir()
                (Path(tmp) / name / "README.md").write_text(f"# {name}\n\nSee [two]({link}).\n", encoding="utf-8")
            return check_layout.check_links(Path(tmp) / "one")

    def test_only_existing_examples_can_be_linked(self):
        self.assertEqual(self.errors("../two/"), [])
        self.assertEqual(self.errors("https://ngspice.sourceforge.io/"), [])
        for link in ("../three/", "../two", "two.md"):
            self.assertEqual(
                self.errors(link),
                [f"one: README.md links {link}: use ../<example>/ for an existing example, or an https:// address"],
            )


class CheckReadme(unittest.TestCase):
    GOOD = "# RC Charge\n\nA step.\n\n## Circuit\n\nV1.\n\n## How To Run\n\nOpen it.\n"

    def test_what_the_page_generator_needs(self):
        self.assertEqual(check_layout.check_readme(self.GOOD), [])
        for good, bad in (
            ("# RC", "RC"),
            ("# RC Charge", "# "),
            ("A step.\n\n", ""),
            ("A step.", "A step,\nwrapped."),
            ("A step.", "A [step](../two/)."),
            ("## How To Run", "## Running It"),
        ):
            self.assertEqual(len(check_layout.check_readme(self.GOOD.replace(good, bad))), 1, bad)


class CheckTitles(unittest.TestCase):
    def test_a_title_may_be_used_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            folders = [Path(tmp) / name for name in ("one", "two", "three")]
            for folder, title in zip(folders, ("Integrator", "Integrator", "Op-Amps")):
                folder.mkdir()
                (folder / "README.md").write_text(f"# {title}\n", encoding="utf-8")
            self.assertEqual(
                check_layout.check_titles(folders, {"Op-Amps"}),
                [
                    "two: README.md title 'Integrator' is already used by one",
                    "three: README.md title 'Op-Amps' is already used by another page of the site",
                ],
            )


class Main(unittest.TestCase):
    def test_every_check_reaches_the_exit_status(self):
        for name in ("check_folder", "check_links", "check_traces", "check_titles", "check_chapters"):
            with (
                mock.patch.object(check_layout, name, return_value=["broken"]),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(check_layout.main(), 1, name)

    def test_chapters_and_the_other_pages_have_their_titles_taken(self):
        with (
            mock.patch.object(check_layout, "check_titles", return_value=[]) as check_titles,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(check_layout.main(), 0)
        self.assertLessEqual({"Op-Amps", "Getting Started"}, check_titles.call_args.args[1])


class CheckTraces(unittest.TestCase):
    def errors(self, signal, analysis="TRAN", settings=(), directive="", user=()):
        """Check an example with one trace; directive is the text item on its sheet."""
        with tempfile.TemporaryDirectory() as tmp:
            example = Path(tmp)
            (example / "a.kicad_sch").write_text(f'(kicad_sch (text "{directive}"))', encoding="utf-8")
            tab = {"analysis": analysis, "commands": list(settings), "traces": [{"signal": signal}]}
            book = {"tabs": [tab], "user_defined_signals": list(user)}
            (example / "a.wbk").write_text(json.dumps(book), encoding="utf-8")
            return check_layout.check_traces(example)

    def assert_listed(self, *args, **kwargs):
        self.assertEqual(self.errors(*args, **kwargs), [])

    def assert_dropped(self, *args, **kwargs):
        self.assertEqual(len(self.errors(*args, **kwargs)), 1)

    def test_a_setting_lists_its_own_kind(self):
        settings = {"V(/Out)": ".save all", "I(Q1:c)": ".probe alli", "P(R1)": ".probe allp"}
        for signal, setting in settings.items():
            with self.subTest(signal=signal):
                self.assert_listed(signal, settings=[setting])
                self.assert_dropped(signal, settings=set(settings.values()) - {setting})

    def test_a_setting_lists_nothing_in_other_analyses(self):
        self.assert_dropped("P(R1)", analysis="AC", settings=[".probe allp"])

    def test_a_directive_lists_the_signal_it_names(self):
        for directive in (".save", ".probe"):
            with self.subTest(directive=directive):
                self.assert_listed("I(L1)", directive=f".options method=gear\\n{directive} I(L1)")
                self.assert_dropped("I(L1)", directive=f"{directive} I(L2)")

    def test_a_directive_lists_the_name_in_upper_case(self):
        self.assert_dropped("V(Out)", directive=".save V(Out)")

    def test_an_expression_must_be_user_defined(self):
        self.assert_dropped("V(In1)-V(In2)", settings=[".save all"])
        self.assert_listed("V(In1)-V(In2)", user=["V(In1)-V(In2)"])

    def test_the_gain_suffix_is_not_part_of_the_name(self):
        self.assert_listed("V(Out) (gain)", analysis="AC", settings=[".save all"])
        self.assert_listed("I(L1) (gain)", analysis="AC", directive=".save I(L1)")
        self.assert_listed("V(A)-V(B) (phase)", analysis="AC", user=["V(A)-V(B)"])

    def test_the_noise_spectra_are_listed_on_a_noise_tab(self):
        self.assert_listed("onoise_spectrum", analysis="NOISE")
        self.assert_dropped("onoise_spectrum")

    def test_main_reports_a_dropped_trace(self):
        self.enterContext(mock.patch.object(check_layout, "check_traces", lambda sim_dir: ["dropped"]))
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(check_layout.main(), 1)
        self.assertIn("error: dropped", err.getvalue())


if __name__ == "__main__":
    unittest.main()
