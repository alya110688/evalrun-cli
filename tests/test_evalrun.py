import tempfile
import unittest
from pathlib import Path

from evalrun import cli
from evalrun.cases import CaseError, StubModel, load_cases, parse_cases
from evalrun.scoring import exact, get_scorer, normalized
from evalrun.store import connect, finish_run, recent_runs, record_result, results_for_run, start_run

CASES_INI = """
[greeting]
prompt = say hello
expected = say hello

[pinned]
prompt = say hi
expected = hi
stub = hi
"""

FAIL_INI = """
[shout]
prompt = say hi
expected = HI
"""


class ParseCasesTest(unittest.TestCase):
    def test_reads_sections(self):
        cases = parse_cases(CASES_INI)
        self.assertEqual([c.case_id for c in cases], ["greeting", "pinned"])
        self.assertEqual(cases[1].stub_reply, "hi")
        self.assertEqual(cases[0].stub_reply, "")

    def test_missing_expected_is_an_error(self):
        with self.assertRaises(CaseError):
            parse_cases("[broken]\nprompt = hi\n")

    def test_empty_file_is_an_error(self):
        with self.assertRaises(CaseError):
            parse_cases("[meta]\nname = demo\n")

    def test_load_cases_missing_path(self):
        with self.assertRaises(CaseError):
            load_cases("/nonexistent/cases.ini")


class StubModelTest(unittest.TestCase):
    def test_echo_collapses_whitespace(self):
        case = parse_cases("[a]\nprompt =  say   hello \nexpected = hello\n")[0]
        self.assertEqual(StubModel("echo").respond(case), "say hello")

    def test_upper_mode(self):
        case = parse_cases("[a]\nprompt = say hello\nexpected = SAY HELLO\n")[0]
        self.assertEqual(StubModel("upper").respond(case), "SAY HELLO")

    def test_empty_mode_returns_blank(self):
        case = parse_cases("[a]\nprompt = say hello\nexpected = hello\n")[0]
        self.assertEqual(StubModel("empty").respond(case), "")

    def test_pinned_reply_wins(self):
        case = parse_cases("[a]\nprompt = say hello\nexpected = hey\nstub = hey\n")[0]
        self.assertEqual(StubModel("upper").respond(case), "hey")

    def test_rejects_unknown_mode(self):
        with self.assertRaises(CaseError):
            StubModel("shouty")


class ScoringTest(unittest.TestCase):
    def test_exact_matches_only_identical_text(self):
        self.assertTrue(exact("hello", "hello"))
        self.assertFalse(exact("hello", "Hello"))

    def test_normalized_ignores_case_and_spacing(self):
        self.assertTrue(normalized("Hello  World", " hello world "))

    def test_unknown_scorer(self):
        with self.assertRaises(KeyError):
            get_scorer("fuzzy")


class StoreTest(unittest.TestCase):
    def test_run_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect(Path(tmp) / "runs.sqlite3")
            run_id = start_run(conn, "cases.ini", "exact")
            record_result(conn, run_id, "greeting", True, "hello", "hello")
            record_result(conn, run_id, "shout", False, "HI", "hi")
            finish_run(conn, run_id, 1, 2)
            rows = results_for_run(conn, run_id)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1]["actual"], "hi")
            self.assertEqual(recent_runs(conn)[0]["passed"], 1)
            conn.close()


class CliTest(unittest.TestCase):
    def test_cli_reports_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            case_path = Path(tmp) / "cases.ini"
            case_path.write_text(CASES_INI, encoding="utf-8")
            db_path = Path(tmp) / "runs.sqlite3"
            code = cli.main([str(case_path), "--db", str(db_path), "--json"])
            self.assertEqual(code, 0)
            self.assertTrue(db_path.exists())

    def test_cli_reports_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            case_path = Path(tmp) / "cases.ini"
            case_path.write_text(FAIL_INI, encoding="utf-8")
            code = cli.main([str(case_path), "--db", str(Path(tmp) / "runs.sqlite3")])
            self.assertEqual(code, 1)

    def test_cli_missing_file_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = cli.main([str(Path(tmp) / "absent.ini"), "--db", str(Path(tmp) / "r.sqlite3")])
            self.assertEqual(code, 2)
