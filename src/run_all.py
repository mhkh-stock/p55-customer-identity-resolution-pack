"""Rebuild everything deterministically, then verify (P55 SAMPLE).

Order: generate SAMPLE data -> matching pipeline + SQLite + CSVs/
JSON/charts -> workbook -> PDF -> checks -> record the check count
in the summary -> rebuild PDF -> checks again. Safe to re-run;
outputs are overwritten identically. One command from repo root:
    python src/run_all.py
"""
import json
from pathlib import Path

import build_outputs
import build_report
import build_workbook
import checks
import generate_data

ROOT = Path(__file__).resolve().parent.parent


def main():
    print("data:", generate_data.generate())
    summary, _ = build_outputs.build()
    print("workbook:", build_workbook.build().name)
    print("report:", build_report.build().name)
    passed, total, failures = checks.run_checks()
    print(f"checks: {passed}/{total}")
    for f in failures:
        print("FAIL:", f)
    if failures:
        raise SystemExit(1)
    summary_path = ROOT / "outputs" / "identity_summary_SAMPLE.json"
    summary = json.loads(summary_path.read_text())
    summary["verification_checks"] = total
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    build_report.build()
    build_workbook.build()
    passed, total, failures = checks.run_checks()
    print(f"final checks: {passed}/{total}")
    for f in failures:
        print("FAIL:", f)
    if failures:
        raise SystemExit(1)
    print(f"records {summary['source_records']} -> golden "
          f"{summary['golden_records']} (truth {summary['true_customers']}); "
          f"precision {summary['precision_pct']}% recall "
          f"{summary['recall_pct']}% F1 {summary['f1_pct']}%; "
          f"review queue {summary['review_queue']}")


if __name__ == "__main__":
    main()
