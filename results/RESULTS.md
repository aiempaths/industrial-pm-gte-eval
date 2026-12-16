# RESULTS — industrial PM trust engine (GTE)

Rendered by `scripts/publish_results.py`. The file is deterministic; the git commit
history records when each result set was published.

## Locked-holdout evaluation (train-only tuning, SHA-256-locked holdouts)

| dataset | split mode | holdout windows (pos) | train best F1 (P/R) | ROC-AUC | PR-AUC | best F1 @thr | confusion | holdout sha256 |
|---|---|---|---|---|---|---|---|---|
| nasa_ims_bearing | locked_stratified_random_holdout (seed 13) | 55 (3) | 0.970 (1.000/0.941) | 1.000 | 1.000 | 1.000 @ 3467220973.2152 | [52, 0] / [0, 3] | `d1ab34a22bf8a7ab…` |
| uci_hydraulic | locked_stratified_random_holdout (seed 13) | 26 (21) | 0.874 (0.776/1.000) | 0.614 | 0.903 | 0.894 @ 1.7835 | [0, 5] / [0, 21] | `eb0b2ada59625caf…` |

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
