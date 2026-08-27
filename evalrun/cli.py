"""Command line entry point for the prompt eval runner."""

import argparse
import json
import sys

from evalrun.cases import CaseError, StubModel, load_cases
from evalrun.scoring import SCORERS, get_scorer
from evalrun.store import connect, finish_run, recent_runs, record_result, start_run


def build_parser():
    parser = argparse.ArgumentParser(
        prog="evalrun",
        description="Score prompt cases against a local stub model.",
    )
    parser.add_argument("cases", help="ini file with one section per case")
    parser.add_argument("--scorer", default="exact", choices=sorted(SCORERS))
    parser.add_argument("--stub-mode", default="echo", choices=StubModel.MODES)
    parser.add_argument("--db", default="evalruns.sqlite3", help="sqlite file for run history")
    parser.add_argument("--json", action="store_true", help="print the run summary as json")
    parser.add_argument("--history", action="store_true", help="list recent runs and exit")
    parser.add_argument("--limit", type=int, default=5, help="rows shown by --history")
    return parser


def run_cases(cases, cases_path, scorer_name, stub_mode, db_path):
    scorer = get_scorer(scorer_name)
    model = StubModel(stub_mode)
    conn = connect(db_path)
    run_id = start_run(conn, cases_path, scorer_name)
    rows = []
    passed = 0
    for case in cases:
        actual = model.respond(case)
        ok = scorer(case.expected, actual)
        passed += 1 if ok else 0
        record_result(conn, run_id, case.case_id, ok, case.expected, actual)
        rows.append(
            {"case": case.case_id, "passed": ok, "expected": case.expected, "actual": actual}
        )
    finish_run(conn, run_id, passed, len(cases))
    conn.close()
    return {
        "run_id": run_id,
        "scorer": scorer_name,
        "passed": passed,
        "total": len(cases),
        "results": rows,
    }


def format_text(summary):
    lines = []
    for row in summary["results"]:
        lines.append(("ok   " if row["passed"] else "fail ") + row["case"])
        if not row["passed"]:
            lines.append(f"     expected {row['expected']!r}")
            lines.append(f"     actual   {row['actual']!r}")
    lines.append(f"{summary['passed']}/{summary['total']} passed in run {summary['run_id']}")
    return "\n".join(lines)


def print_history(db_path, limit):
    conn = connect(db_path)
    for row in recent_runs(conn, limit):
        print(f"{row['id']:>4}  {row['scorer']:<10}  {row['passed']}/{row['total']}  {row['started_at']}")
    conn.close()


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.history:
        print_history(args.db, args.limit)
        return 0
    try:
        cases = load_cases(args.cases)
    except CaseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    summary = run_cases(cases, args.cases, args.scorer, args.stub_mode, args.db)
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(format_text(summary))
    return 0 if summary["passed"] == summary["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
