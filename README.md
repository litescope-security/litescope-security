# LiteScope Security Submission Package

This package contains the verified, submission-ready scripts and data for the unified 500 lite-full app pairs used in the revised experiments.

## Directory layout

- `data/`
  - `liteapps_unified_500_pairs.csv`: master list of the 500 lite-full pairs.
  - `ui_retention_unified_500_pairs.csv`: Figure 3 input.
  - `component_stats_unified_500_pairs.csv`: Table 3 and Table 4 input.
  - `detection_outcomes_unified_500_pairs.csv`: Figure 8 input.
  - `statistical_test_inputs_unified_500_pairs.csv`: compact merged input table used by the statistical test script.
- `results/`
  - `unified_500_pair_results.json`: summary results for the unified 500-pair subset.
  - `statistical_tests_results.json`: statistical test output generated from the packaged input table.
  - `verification_report.json`: bundle integrity and anonymization check output.
- `scripts/`
  - `statistical_tests.py`: reruns the paired statistical tests from the packaged data only.
  - `verify_submission_bundle.py`: checks row counts, pair-set consistency, and forbidden identifiers/paths.

## Reproduce packaged results

1. Install dependencies:

```bash
python3 -m pip install -r requirements.txt
```

2. Recompute statistical tests:

```bash
python3 scripts/statistical_tests.py
```

3. Run the bundle verification:

```bash
python3 scripts/verify_submission_bundle.py
```

## Scope

This package is intentionally limited to the verified 500-pair submission subset. It excludes local logs, auxiliary LaTeX files, incomplete intermediate artifacts, and larger repository-only resources that are not needed for the packaged results.
