#!/usr/bin/env python3
"""
Verify the submission bundle for completeness and anonymization.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Set, Tuple


ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
REPORT_PATH = RESULTS_DIR / "verification_report.json"

FORBIDDEN_PATTERNS = [
    "hk" + "us3lab",
    "/" + "users" + "/",
    "shi" + " " + "yuan" + "xiang",
    "shi" + " " + "yaun" + "xiang",
    "yuan" + "xiang",
    "hk" + "u ",
    "hk" + "u/",
    "hk" + "u-",
    "(" + "hk" + "u",
]

REQUIRED_FILES = [
    ROOT / "README.md",
    ROOT / "requirements.txt",
    ROOT / "data" / "liteapps_unified_500_pairs.csv",
    ROOT / "data" / "ui_retention_unified_500_pairs.csv",
    ROOT / "data" / "component_stats_unified_500_pairs.csv",
    ROOT / "data" / "detection_outcomes_unified_500_pairs.csv",
    ROOT / "data" / "statistical_test_inputs_unified_500_pairs.csv",
    ROOT / "results" / "unified_500_pair_results.json",
    ROOT / "results" / "statistical_tests_results.json",
    ROOT / "scripts" / "statistical_tests.py",
    ROOT / "scripts" / "verify_submission_bundle.py",
]


def load_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def pair_set(rows: Sequence[Dict[str, str]]) -> Set[Tuple[str, str]]:
    return {(row["lite_id"], row["full_id"]) for row in rows}


def scan_text_files(root: Path) -> List[Dict[str, object]]:
    findings: List[Dict[str, object]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if ".git" in path.parts:
            continue
        if path == REPORT_PATH:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        lower_text = text.lower()
        for pattern in FORBIDDEN_PATTERNS:
            if pattern in lower_text:
                findings.append(
                    {
                        "file": str(path.relative_to(root)),
                        "pattern": pattern,
                    }
                )
    return findings


def main() -> None:
    missing_files = [str(path.relative_to(ROOT)) for path in REQUIRED_FILES if not path.exists()]

    pairs_rows = load_csv(ROOT / "data" / "liteapps_unified_500_pairs.csv")
    ui_rows = load_csv(ROOT / "data" / "ui_retention_unified_500_pairs.csv")
    component_rows = load_csv(ROOT / "data" / "component_stats_unified_500_pairs.csv")
    detection_rows = load_csv(ROOT / "data" / "detection_outcomes_unified_500_pairs.csv")
    stats_input_rows = load_csv(ROOT / "data" / "statistical_test_inputs_unified_500_pairs.csv")

    master_pairs = pair_set(pairs_rows)
    pair_checks = {
        "liteapps_unified_500_pairs.csv": len(master_pairs),
        "ui_retention_unified_500_pairs.csv": len(pair_set(ui_rows)),
        "component_stats_unified_500_pairs.csv": len(pair_set(component_rows)),
        "detection_outcomes_unified_500_pairs.csv": len(pair_set(detection_rows)),
        "statistical_test_inputs_unified_500_pairs.csv": len(pair_set(stats_input_rows)),
    }
    identical_pair_sets = {
        "ui_retention_matches_master": pair_set(ui_rows) == master_pairs,
        "component_stats_matches_master": pair_set(component_rows) == master_pairs,
        "detection_matches_master": pair_set(detection_rows) == master_pairs,
        "statistical_inputs_matches_master": pair_set(stats_input_rows) == master_pairs,
    }

    with (ROOT / "results" / "unified_500_pair_results.json").open("r", encoding="utf-8") as handle:
        unified_summary = json.load(handle)
    with (ROOT / "results" / "statistical_tests_results.json").open("r", encoding="utf-8") as handle:
        stats_summary = json.load(handle)

    anonymity_findings = scan_text_files(ROOT)

    report = {
        "required_files_present": not missing_files,
        "missing_files": missing_files,
        "row_counts": {
            "liteapps_unified_500_pairs.csv": len(pairs_rows),
            "ui_retention_unified_500_pairs.csv": len(ui_rows),
            "component_stats_unified_500_pairs.csv": len(component_rows),
            "detection_outcomes_unified_500_pairs.csv": len(detection_rows),
            "statistical_test_inputs_unified_500_pairs.csv": len(stats_input_rows),
        },
        "unique_pair_counts": pair_checks,
        "pair_set_consistency": identical_pair_sets,
        "summary_checks": {
            "unified_selection_pairs": unified_summary["selection"]["selected_pairs"],
            "figure8_pairs": unified_summary["figure8_detection_outcomes"]["paired_known_subset"]["pairs"],
            "statistical_test_master_pair_count": stats_summary["master_pair_count"],
            "statistical_test_count": len(stats_summary["tests"]),
        },
        "anonymity": {
            "findings": anonymity_findings,
            "finding_count": len(anonymity_findings),
        },
    }

    report["ok"] = (
        report["required_files_present"]
        and all(value == 500 for value in report["row_counts"].values())
        and all(value == 500 for value in report["unique_pair_counts"].values())
        and all(report["pair_set_consistency"].values())
        and report["summary_checks"]["unified_selection_pairs"] == 500
        and report["summary_checks"]["figure8_pairs"] == 500
        and report["summary_checks"]["statistical_test_master_pair_count"] == 500
        and report["summary_checks"]["statistical_test_count"] == 14
        and not anonymity_findings
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)

    print(f"Verification report written to: {REPORT_PATH.relative_to(ROOT)}")
    print(f"Overall status: {'PASS' if report['ok'] else 'FAIL'}")
    if missing_files:
        print("Missing files:")
        for item in missing_files:
            print(f"  - {item}")
    if anonymity_findings:
        print("Forbidden-pattern findings:")
        for item in anonymity_findings:
            print(f"  - {item['file']}: {item['pattern']}")


if __name__ == "__main__":
    main()
