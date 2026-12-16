# Field-Trial Report — Template

Audience: reliability engineer, not an ML audience. Every number carries its denominator.
Fill every `[bracket]`; delete nothing. If an artifact does not contain a number, write
`not in artifacts` — never estimate.

---

## 1. What we ran, and on what

- Asset: `[asset ID, type, location]`
- Trial period: `[trial_start] → [trial_end] UTC` = `[X] days` = `[M = X/30.4375] months`
- Data: historian export `[file]`, `[N] rows at native cadence `[Δ]`, SHA-256 `[hash]`;
  work-order log `[file]`, `[K] raw work orders` → `[N_fault] real fault events` after
  72 h dedup; nuisance-alarm log: `[present / not provided]`.
- Router: deterministic trust router, frozen pre-trial reference library, config SHA-256
  `[hash]`. Window `[W] samples` = `[W×Δ] min`, step `[S] samples`, cool-down `48 h`,
  matching `[−72 h, +24 h]`.
- Router mode: `[two-sided — reference library [N_normal] normal / [N_anomaly] anomaly windows,
  library hash [..]]` **or** `[novelty-only — fewer than 3 pre-trial fault events, no anomaly
  class in reference library; see §5]`.
- **No tuning was done on the trial period.** Reference library: `[pre-trial library, hash]`
  or `[published benchmark configs, repo link]`.
- Pre-registration manifest: `trial_manifest.json`, SHA-256 `[hash]`, created `[timestamp]`
  **before** scoring. Amendments: `[none / list with reasons]`.

## 2. Headline: the four numbers

| Metric | Value | Denominator |
|---|---|---|
| Alarm episodes per month | `[E/M]` | `[E] episodes / [M] months` |
| Precision | `[TP/E]` | `[TP] matched episodes / [E] episodes` |
| Miss rate | `[(N_fault − M_w)/N_fault]` | `[N_fault − M_w] missed / [N_fault] real fault events` |
| Median lead time | `[h] h` | `n = [M_w] matched episodes` (0 → `n/a (0 matched)`) |

Real fault events in the period: **`[N_fault]`** (deduplicated work orders).

**Precision with 95% Wilson interval:** `p̂ = [TP/E] = [x.xx]`, `n = E = [E]` →
CI = `[lo, hi]`. *Plain language: with only [E] episodes, the true precision could
plausibly be anywhere in that interval — at this sample size the point estimate is a first
read, not a guarantee; the interval is the honest range.*

## 3. Every escalation (one row per episode)

| # | Episode start (UTC) | Episode end (UTC) | Verdict | Evidence summary (what the window looked like vs. labeled history: closeness to normal vs. anomaly, rule warnings) | Matched WO? (WO id, time) | Lead time (h) |
|---|---|---|---|---|---|---|
| 1 | … | … | route_to_human | … | yes/no | … |

## 4. Misses (real fault events with no matching episode)

| Fault event (WO id, time) | Why no episode matched (from artifacts: e.g. no flagged window in [−72 h, +24 h]) |
|---|---|
| … | … |

## 5. Limitations (plain words)

- Labels are **proxy rules** (a work order inside a window = faulty), `labels_confirmed: false`.
  They are not operator-confirmed failure ground truth.
- The fault count is small: `[N_fault]` real fault events in this period — all rates above are
  computed on that small denominator and the precision interval in §2 shows how wide that makes them.
- This is **one asset over [period]**. It is not a fleet claim, not a reliability guarantee, and
  not a prediction of future failures.
- The router says a window **looked like previously labeled periods**. It does not diagnose or
  name a root cause. Maintenance decisions remain with humans.
- `[If novelty-only]` This run was **novelty-only**: the site's pre-trial history contained fewer
  than 3 fault events, so the reference library had no usable anomaly class and the "looks like
  faulty periods" comparison was empty — the router could only measure closeness to *normal*
  operation. **That is a limitation of this site's history, not of the engine.** We did not seed
  this asset with another asset's behavior (no cross-domain fallback); that would be a different
  experiment with different numbers, reported separately if ever run.
- If ROC-AUC was computed: footnote only — `[value]`, not a headline, and not a deployment gate.

## 6. Artifacts and verification

- Protocol: `trial/PROTOCOL.md`; manifest + hashes: `trial_manifest.json` (SHA-256 `[hash]`).
- Published benchmark evidence: github.com/aiempaths/industrial-pm-gte-eval (locked holdouts),
  github.com/aiempaths/geomag-gte-eval.
- Reproduce: re-hash the inputs, compare to the manifest, rerun the metric code (hash in
  manifest), compare to §2.
