# RESULTS — industrial PM trust engine (GTE)

Rendered by `scripts/publish_results.py`. The file is deterministic; the git commit
history records when each result set was published.

## Locked-holdout evaluation (train-only tuning, SHA-256-locked holdouts)

| dataset | split mode | holdout windows (pos) | train best F1 (P/R) | ROC-AUC | PR-AUC | best F1 @thr | confusion | holdout sha256 |
|---|---|---|---|---|---|---|---|---|
| nasa_ims_bearing | pending first build (`scripts/build_holdout.py --config datasets/nasa_ims_bearing.yaml`) | - | - | - | - | - | - | - |
| nln_emp_pump | pending first build (`scripts/build_holdout.py --config datasets/nln_emp_pump.yaml`) | - | - | - | - | - | - | - |
| uci_hydraulic | pending first build (`scripts/build_holdout.py --config datasets/uci_hydraulic.yaml`) | - | - | - | - | - | - | - |

## Caveats

- Labels are domain proxy rules (fault grades, pre-failure tail), not failure ground truth;
  `labels_confirmed: false` in the router configs. Validation Level 0 evidence on public
  benchmark datasets — not fleet performance claims.
- Leakage checks run every eval: holdout train/test disjoint by window id; reference-vs-test
  overlap (exact/contained/time) reported in the eval logs and summarized here when nonzero.
- Verdicts are `trust` / `route_to_human` (`allow_alert: false`): human-in-the-loop by design.
- An anomaly signal is not a root-cause diagnosis; maintenance decisions require human review.

## Reproduce

See `README.md`. Holdout SHA-256 locks are re-verified on every publish by this script.
