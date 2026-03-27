#!/usr/bin/env python3
"""
Run the paired statistical tests for the submission package.

This script uses only the packaged merged input table:
  data/statistical_test_inputs_unified_500_pairs.csv

It writes:
  results/statistical_tests_results.json
"""

from __future__ import annotations

import csv
import json
import math
import statistics
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from scipy import stats


ROOT = Path(__file__).resolve().parents[1]
INPUT_CSV = ROOT / "data" / "statistical_test_inputs_unified_500_pairs.csv"
OUTPUT_JSON = ROOT / "results" / "statistical_tests_results.json"

NumberPair = Tuple[float, float]
BinaryPair = Tuple[int, int]


def load_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def parse_float(value: str) -> Optional[float]:
    text = (value or "").strip()
    if not text:
        return None
    return float(text)


def parse_bool(value: str) -> Optional[bool]:
    text = (value or "").strip().lower()
    if not text:
        return None
    if text in {"true", "1", "yes"}:
        return True
    if text in {"false", "0", "no"}:
        return False
    return None


def safe_mean(values: Sequence[float]) -> float:
    return statistics.mean(values) if values else math.nan


def safe_median(values: Sequence[float]) -> float:
    return statistics.median(values) if values else math.nan


def significance_label(p_value: float) -> str:
    if p_value < 0.001:
        return "***"
    if p_value < 0.01:
        return "**"
    if p_value < 0.05:
        return "*"
    return "n.s."


def format_p(p_value: float) -> str:
    if p_value < 1e-4:
        return f"{p_value:.2e}"
    return f"{p_value:.4f}"


def collect_number_pairs(
    rows: Sequence[Dict[str, str]],
    lite_field: str,
    full_field: str,
) -> List[NumberPair]:
    pairs: List[NumberPair] = []
    for row in rows:
        lite_value = parse_float(row[lite_field])
        full_value = parse_float(row[full_field])
        if lite_value is None or full_value is None:
            continue
        pairs.append((lite_value, full_value))
    return pairs


def collect_binary_pairs(
    rows: Sequence[Dict[str, str]],
    lite_field: str,
    full_field: str,
) -> List[BinaryPair]:
    pairs: List[BinaryPair] = []
    for row in rows:
        lite_value = parse_bool(row[lite_field])
        full_value = parse_bool(row[full_field])
        if lite_value is None or full_value is None:
            continue
        pairs.append((int(lite_value), int(full_value)))
    return pairs


def add_number_columns(row: Dict[str, str], out_field: str, fields: Sequence[str]) -> Optional[float]:
    total = 0.0
    for field in fields:
        value = parse_float(row[field])
        if value is None:
            return None
        total += value
    return total


def collect_total_component_pairs(rows: Sequence[Dict[str, str]]) -> List[NumberPair]:
    pairs: List[NumberPair] = []
    lite_fields = [
        "lite_activity_count",
        "lite_service_count",
        "lite_receiver_count",
        "lite_provider_count",
    ]
    full_fields = [
        "full_activity_count",
        "full_service_count",
        "full_receiver_count",
        "full_provider_count",
    ]
    for row in rows:
        lite_total = add_number_columns(row, "lite_total", lite_fields)
        full_total = add_number_columns(row, "full_total", full_fields)
        if lite_total is None or full_total is None:
            continue
        pairs.append((lite_total, full_total))
    return pairs


def collect_total_exported_pairs(rows: Sequence[Dict[str, str]]) -> List[NumberPair]:
    pairs: List[NumberPair] = []
    lite_fields = [
        "lite_exported_activities",
        "lite_exported_services",
        "lite_exported_receivers",
        "lite_exported_providers",
    ]
    full_fields = [
        "full_exported_activities",
        "full_exported_services",
        "full_exported_receivers",
        "full_exported_providers",
    ]
    for row in rows:
        lite_total = add_number_columns(row, "lite_total_exported", lite_fields)
        full_total = add_number_columns(row, "full_total_exported", full_fields)
        if lite_total is None or full_total is None:
            continue
        pairs.append((lite_total, full_total))
    return pairs


def ratio_summary(pairs: Sequence[NumberPair]) -> Dict[str, Optional[float]]:
    ratios = [lite / full for lite, full in pairs if full > 0]
    return {
        "ratio_count": len(ratios),
        "mean_ratio": safe_mean(ratios) if ratios else None,
        "median_ratio": safe_median(ratios) if ratios else None,
    }


def run_wilcoxon(pairs: Sequence[NumberPair], include_ratio: bool = False) -> Dict[str, object]:
    lite_values = [lite for lite, _ in pairs]
    full_values = [full for _, full in pairs]
    deltas = [lite - full for lite, full in pairs]
    result: Dict[str, object] = {
        "test": "wilcoxon",
        "n_pairs": len(pairs),
        "n_nonzero_differences": sum(delta != 0 for delta in deltas),
        "lite_mean": safe_mean(lite_values),
        "full_mean": safe_mean(full_values),
        "lite_median": safe_median(lite_values),
        "full_median": safe_median(full_values),
        "mean_delta": safe_mean(deltas),
        "median_delta": safe_median(deltas),
        "ratio_count": 0,
        "mean_ratio": None,
        "median_ratio": None,
    }
    if include_ratio:
        result.update(ratio_summary(pairs))
    if not pairs:
        result.update({"statistic": None, "p_value": None, "significance": "skipped"})
        return result
    if result["n_nonzero_differences"] == 0:
        result.update({"statistic": 0.0, "p_value": 1.0, "significance": "n.s."})
        return result
    wilcoxon_result = stats.wilcoxon(
        lite_values,
        full_values,
        alternative="two-sided",
        zero_method="wilcox",
    )
    p_value = float(wilcoxon_result.pvalue)
    result.update(
        {
            "statistic": float(wilcoxon_result.statistic),
            "p_value": p_value,
            "significance": significance_label(p_value),
        }
    )
    return result


def run_mcnemar(pairs: Sequence[BinaryPair]) -> Dict[str, object]:
    lite_positive = sum(lite for lite, _ in pairs)
    full_positive = sum(full for _, full in pairs)
    lite_only = sum(1 for lite, full in pairs if lite == 1 and full == 0)
    full_only = sum(1 for lite, full in pairs if lite == 0 and full == 1)
    both_positive = sum(1 for lite, full in pairs if lite == 1 and full == 1)
    both_negative = sum(1 for lite, full in pairs if lite == 0 and full == 0)
    discordant = lite_only + full_only
    result: Dict[str, object] = {
        "test": "mcnemar",
        "n_pairs": len(pairs),
        "lite_positive": lite_positive,
        "full_positive": full_positive,
        "lite_prevalence_pct": lite_positive / len(pairs) * 100 if pairs else math.nan,
        "full_prevalence_pct": full_positive / len(pairs) * 100 if pairs else math.nan,
        "both_positive": both_positive,
        "both_negative": both_negative,
        "lite_only": lite_only,
        "full_only": full_only,
        "discordant_pairs": discordant,
    }
    if not pairs:
        result.update({"chi2_cc": None, "exact_p_value": None, "significance": "skipped"})
        return result
    if discordant == 0:
        result.update({"chi2_cc": 0.0, "exact_p_value": 1.0, "significance": "n.s."})
        return result
    chi2_cc = (abs(lite_only - full_only) - 1) ** 2 / discordant
    exact_p_value = stats.binomtest(
        min(lite_only, full_only),
        n=discordant,
        p=0.5,
        alternative="two-sided",
    ).pvalue
    result.update(
        {
            "chi2_cc": float(chi2_cc),
            "exact_p_value": float(exact_p_value),
            "significance": significance_label(float(exact_p_value)),
        }
    )
    return result


def print_wilcoxon(name: str, result: Dict[str, object]) -> None:
    print(name)
    print(f"  n = {result['n_pairs']} paired apps")
    print(
        "  Lite mean / median = "
        f"{result['lite_mean']:.4f} / {result['lite_median']:.4f}"
    )
    print(
        "  Full mean / median = "
        f"{result['full_mean']:.4f} / {result['full_median']:.4f}"
    )
    print(
        "  Wilcoxon W = "
        f"{result['statistic']:.4f}, p = {format_p(result['p_value'])} "
        f"({result['significance']})"
    )
    if result["mean_ratio"] is not None:
        print(
            "  Lite / Full ratio mean / median = "
            f"{result['mean_ratio']:.4f} / {result['median_ratio']:.4f}"
        )
    print()


def print_mcnemar(name: str, result: Dict[str, object]) -> None:
    print(name)
    print(f"  n = {result['n_pairs']} paired apps")
    print(
        "  Lite prevalence = "
        f"{result['lite_positive']}/{result['n_pairs']} "
        f"({result['lite_prevalence_pct']:.2f}%)"
    )
    print(
        "  Full prevalence = "
        f"{result['full_positive']}/{result['n_pairs']} "
        f"({result['full_prevalence_pct']:.2f}%)"
    )
    print(
        "  McNemar exact p = "
        f"{format_p(result['exact_p_value'])}; "
        f"chi2 with continuity correction = {result['chi2_cc']:.4f} "
        f"({result['significance']})"
    )
    print()


def main() -> None:
    rows = load_rows(INPUT_CSV)
    tests = {
        "apk_size": run_wilcoxon(
            collect_number_pairs(rows, "lite_size_mb", "full_size_mb"),
            include_ratio=True,
        ),
        "ui_component_count": run_wilcoxon(
            collect_number_pairs(rows, "lite_ui_components", "full_ui_components")
        ),
        "component_count_total": run_wilcoxon(collect_total_component_pairs(rows)),
        "exported_components_total": run_wilcoxon(collect_total_exported_pairs(rows)),
        "exported_activities": run_wilcoxon(
            collect_number_pairs(rows, "lite_exported_activities", "full_exported_activities")
        ),
        "exported_services": run_wilcoxon(
            collect_number_pairs(rows, "lite_exported_services", "full_exported_services")
        ),
        "exported_receivers": run_wilcoxon(
            collect_number_pairs(rows, "lite_exported_receivers", "full_exported_receivers")
        ),
        "exported_providers": run_wilcoxon(
            collect_number_pairs(rows, "lite_exported_providers", "full_exported_providers")
        ),
        "ad_library_presence": run_mcnemar(
            collect_binary_pairs(rows, "lite_has_ad_library", "full_has_ad_library")
        ),
        "ad_declaration_google_play": run_mcnemar(
            collect_binary_pairs(rows, "lite_ad_declaration", "full_ad_declaration")
        ),
        "complaint_rate": run_wilcoxon(
            collect_number_pairs(rows, "lite_complaint_rate", "full_complaint_rate")
        ),
        "tracker_count": run_wilcoxon(
            collect_number_pairs(rows, "lite_tracker_count", "full_tracker_count")
        ),
        "malware_prevalence": run_mcnemar(
            collect_binary_pairs(rows, "lite_malware", "full_malware")
        ),
        "adware_prevalence": run_mcnemar(
            collect_binary_pairs(rows, "lite_adware_only", "full_adware_only")
        ),
    }

    results = {
        "input_csv": "data/statistical_test_inputs_unified_500_pairs.csv",
        "output_json": "results/statistical_tests_results.json",
        "master_pair_count": len(rows),
        "tests": tests,
        "notes": [
            "Complaint rate is defined as (1-star + 2-star) / total ratings.",
            "Adware prevalence uses the adware-only definition: adware == True and malware == False.",
        ],
    }

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_JSON.open("w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=2)

    print(f"Input CSV: {INPUT_CSV.relative_to(ROOT)}")
    print(f"Master pair count: {len(rows)}")
    print()
    print_wilcoxon("APK Size", tests["apk_size"])
    print_wilcoxon("UI Component Count", tests["ui_component_count"])
    print_wilcoxon("Total Manifest Component Count", tests["component_count_total"])
    print_wilcoxon("Exported Components", tests["exported_components_total"])
    print_wilcoxon("Exported Activities", tests["exported_activities"])
    print_wilcoxon("Exported Services", tests["exported_services"])
    print_wilcoxon("Exported Receivers", tests["exported_receivers"])
    print_wilcoxon("Exported Providers", tests["exported_providers"])
    print_mcnemar("Ad Library Presence", tests["ad_library_presence"])
    print_mcnemar("Ad Declaration", tests["ad_declaration_google_play"])
    print_wilcoxon("Complaint Rate", tests["complaint_rate"])
    print_wilcoxon("Tracker Count", tests["tracker_count"])
    print_mcnemar("Malware Prevalence", tests["malware_prevalence"])
    print_mcnemar("Adware Prevalence", tests["adware_prevalence"])
    print(f"JSON summary written to: {OUTPUT_JSON.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
