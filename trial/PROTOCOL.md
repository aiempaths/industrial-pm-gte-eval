# Field-Trial Evaluation Protocol — Single-Asset Trust Router

Deterministic, training-free trust router over equipment telemetry. The router reads a
sliding window of sensor readings and returns `trust` / `route_to_human` / (`alert`,
disabled by policy). **It never forecasts and never acts autonomously.** This protocol
governs one real asset over one stated period. It is written before any scoring runs and
is hash-locked at pre-registration (Section 11).

Hard rules (binding): never tune anything on the trial period; never report a metric without
its denominator; ROC-AUC is a footnote, never the headline; never claim diagnosis or root
cause — only that a window *looked like previously labeled periods*; never describe the output
as a prediction; never state a result the artifacts do not contain. **Reporting language:**
every precision figure is printed as four parts together — `TP/E` as a fraction (never a bare
percentage), `N_fault`, the Wilson 95% interval at that exact n (3 decimals, never rounded to
look tighter), and one plain sentence naming the interval's width at that n; if `n = E < 10`
the figure is prefixed `directional, small sample:`; a weak-looking metric is printed with its
caveat, never omitted. The precision figure must be self-consistent — `TP ≤ E` and
`TP ≤ N_fault` (each episode matches at most one work order and vice versa); on violation the
artifacts are wrong, not the number. No site-identifying data (names, locations, coordinates,
personnel) in any artifact that enters a publish path — pseudonyms `site S1` / `asset A1` from
intake (C9); the publish guard scans for local paths, usernames, and the site identifier list.

---

## 1. Asset and period

| Field | Value (fixed at pre-registration) |
|---|---|
| Asset ID / description | `<asset>` — e.g. pump-skid, bearing housing; type recorded for reference-library fit |
| Historian export | `historian_<asset>_<start>_<end>.csv` — 6–12 months, native cadence |
| Work-order (WO) log | `workorders_<asset>_<start>_<end>.csv` — same asset, same period |
| Nuisance-alarm log | `nuisance_<asset>.csv` — if it exists (open question O5); context only, never labels |
| Reference period | the portion of the export strictly before `trial_start` (or site-provided prior history); see §6 |
| Trial period | `[trial_start, trial_end]` UTC, from the export; fixed at intake |

## 2. Inputs and data-intake checklist (fail loudly — no silent fixes)

Intake runs before anything else. Any failure aborts the trial with a written error listing the
offending rows; nothing is imputed, resampled, or guessed.

- **C1 Tags.** All canonical tags (table in §3) must be present in the export. A missing tag
  aborts with the list of missing tags. Extra site tags without a canonical mapping are
  dropped and listed in the decision log — never guessed.
- **C2 Units.** Every canonical tag must carry a unit from the allowed set in §3. Unknown,
  missing, or ambiguous unit → abort. Unit conversion happens only with a site-certified
  factor, recorded in the decision log. **Never guess units or sensor placement.**
- **C3 Timezone.** The timestamp column must be timezone-aware (UTC offset per row) or
  accompanied by a stated IANA timezone field. Naive timestamps with no timezone → abort; ask
  the site (open question O2).
- **C4 Duplicates.** Any duplicate timestamp → abort with count and examples.
- **C5 Gaps.** Let `Δ` = median inter-sample interval (native cadence, reported at intake).
  Any gap > **6× Δ** inside the trial period → abort; gaps inside the reference period are
  quarantined and logged. Threshold fixed here, before looking at the data.
- **C6 WO log.** Requires timezone-aware timestamp, asset ID, and description per row.
  Missing columns → abort. WO granularity question → open question O4.
- **C7 Cadence.** Native cadence must be uniform (C5 enforces); the median interval is reported
  and used to express window/cool-down in hours.
- **C8 Integrity.** SHA-256 of each raw export is recorded in the pre-registration manifest (§11).
- **C9 Site privacy.** At intake, assign pseudonyms (`site S1`, `asset A1`) and use them in every
  filename and artifact. No site names, locations, coordinates, asset serials, or personnel in
  any file that will enter a publish path. The publish guard scans for local paths, usernames, and
  the site identifier list (open question O9). The pseudonym mapping stays local, never published.

## 3. Tag-to-canonical mapping with units

| Canonical tag | Allowed units | Source tag in export | Required |
|---|---|---|---|
| `pressure` | bar (or kPa with site-certified factor) | `<site tag>` | yes |
| `flow` | l/min | `<site tag>` | yes |
| `temperature` | degC | `<site tag>` | yes |
| `vibration` | mm/s RMS (or g — must be stated once, not both) | `<site tag>` | yes |
| `motor_power` | W (or kW with certified factor) | `<site tag>` | yes |

The filled-in mapping (source tag names) is part of the trial config YAML, hashed at
pre-registration. A tag that cannot be mapped to a canonical tag with a known unit is dropped
and listed in the decision log.

## 4. Window length and step

- Window **W = 60 samples at native cadence**; step **S = 30 samples** (50% overlap).
  At 1-minute cadence this is a 60-minute window stepping 30 minutes. Rationale (decision log):
  sits in the middle of the published benchmark configs (UCI hydraulic 50/25; NASA IMS 100/50),
  so the choice is anchored to prior published work, not to the trial data.
- A window is scored only if all required canonical tags have ≥ 95% non-missing samples in it.

## 5. Label rule (proxy — `labels_confirmed: false`)

> A reference-period window is labeled `anomaly` if it contains **at least one pre-trial
> work-order timestamp** within `[window_start, window_end]`; otherwise `normal`.
> These are **domain proxy labels, not operator ground truth**: `labels_confirmed: false`.

Trial-period work orders are used **only** for evaluation matching (§9–§10), never for labels,
never for tuning, never in the reference library — this is what keeps precision from being
circular.

## 6. Reference library definition (frozen before the trial)

- Built from the **reference period only** (all data strictly before `trial_start`; if the site
  provides earlier history, it may be added, and the source is logged).
- Windows per §4, labeled per §5, using **pre-trial** work orders only.
- The library file is serialized deterministically, SHA-256-hashed, and recorded in the manifest.
- During replay, every trial window is scored against **this frozen library only**. Because
  every library window ends before `trial_start`, the strictly-before condition holds by
  construction. **No trial-period window ever enters the library. No exceptions.**
- **No cross-domain fallback, ever.** The published benchmark configs (geomag/industrial-pm-eval)
  are never used to seed a live asset: that would turn the trial into a cross-domain transfer
  experiment with different numbers, and would break the claim that the router is measured against
  the asset's own history. Cross-domain transfer, if ever run, is a separate experiment with its
  own protocol and its own report.
- **Anomaly-class requirement.** Headline two-sided scoring requires at least **3 deduplicated
  pre-trial fault events** in the reference library. With **1–2** pre-trial fault events the
  headline is **novelty-only**; a two-sided run may additionally be reported only in a clearly
  labeled `EXPLORATORY — NOT HEADLINE` appendix (REPORT_TEMPLATE §7), excluded from the headline
  numbers, with the same reporting rules. With **0** pre-trial fault events there is no anomaly
  class — the two-sided scorer fails loudly (`insufficient_history`) — so the trial is
  **novelty-only** full stop: each window is scored against *normal* history only, and the report
  is labeled `novelty-only — no anomaly class in reference library` (REPORT_TEMPLATE §5).
  This is an operational property of the scorer, not just a reporting choice.
- **Library composition is reported.** The manifest records `N_windows`, `N_normal`, `N_anomaly`
  and the anomaly share (`N_anomaly / N_windows`) of the reference library; the report (§1) shows
  it, so a reader can see whether the two-sided matcher or the novelty detector is doing the work
  at that site.

## 7. Strict time-order replay rule

Windows are scored in timestamp order. Window `w` ending at time `t` is scored only against
history windows ending strictly before `t`. Because the library is frozen pre-trial (§6), this
holds with no exceptions. The router's own prior *trial* outputs are never added to any history.

## 8. Episode definition and cool-down

- A window is **flagged** if the router verdict is `route_to_human` (or `alert`, though disabled).
- Consecutive flagged windows are collapsed into one **episode** when the gap between the end of
  one flagged window and the start of the next is ≤ **cool-down = 48 h**.
- Episode start = first flagged window's start; episode end = last flagged window's end.
- Rationale (decision log): one fault event should produce one episode; run-to-failure evidence
  shows multi-day degradation, and WO logging is at best daily, so 48 h collapses re-flags of
  the same event without merging distinct events.

## 9. Matching rule (episode ↔ work order)

- An episode `e` matches a work order `w` iff `w.time ∈ [e.start − 72 h, e.start + 24 h]`
  (**look-back 72 h, look-forward 24 h**, both fixed here). The window is 96 h wide, which is
  **wider than the 48 h cool-down**, so one WO can sit in two episodes' windows (and one episode's
  window can contain several WOs). That is expected, not an error.
- **Assignment is nearest-only, and collisions are logged, never hidden.** Greedy by smallest
  `|w.time − e.start|`: each episode matches at most one WO, each WO is matched by at most one
  episode — so `TP ≤ E` and `TP ≤ N_fault` hold **by construction**, not by hope. Every episode/WO
  pair that fell inside a matching window but lost the assignment is a **collision**: the
  losing episode is counted as unmatched (a false positive in precision's denominator), the
  losing WO is counted as unmatched (a miss), and every collision is written to the matching
  artifact and printed in the report (§3b) with both timestamps and the |Δt| values.
- **Exact ties in |Δt| are broken deterministically.** Candidate (episode, WO) pairs are totally
  ordered by: (1) smaller `|Δt|` wins; (2) exact tie → **earlier WO timestamp wins**; (3) still tied →
  earlier episode start wins; (4) still tied → **lower WO id, then lower episode id**
  (lexicographic). Greedy assignment walks the pairs in this order and matches only if both sides
  are still unmatched. Ties and their resolution are logged in the matching artifact and shown in
  report §3b with the rule applied. The metric code implementing exactly this order is hashed into
  the pre-registration manifest (§11), so the tie-break is pinned to the code and replays are
  bit-identical — without a stated rule the tie-break would be whatever the code happens to do.
- Rationale (decision log): detection is expected *before* the WO is written (positive lead
  time); 72 h look-back absorbs shift-log batching, 24 h look-forward absorbs WOs written
  immediately after an escalation.
- **Fault events:** WOs on the asset within 72 h of each other are deduplicated into one
  *real fault event*; `N_fault` = number of deduplicated fault events in the trial period.

## 10. The four metrics (exact formulas)

Let `E` = number of episodes in the trial period; `M` = trial duration in months =
`(trial_end − trial_start) / 30.4375 days`; `TP` = episodes matched to ≥1 WO;
`N_fault` = deduplicated real fault events; matched WOs = `M_w`.

1. **Alarm episodes per month** = `E / M` (denominator: `M` months, stated).
2. **Precision** = `TP / E` (denominator: `E` episodes, stated). Reported with a 95% Wilson
   interval (template, Document 2): with `p̂ = TP/E`, `n = E`, `z = 1.96`:
   center = `(p̂ + z²/2n) / (1 + z²/n)`, half-width = `z·sqrt(p̂(1−p̂)/n + z²/4n²) / (1 + z²/n)`.
3. **Miss rate** = `(N_fault − M_w) / N_fault` (denominator: `N_fault` real fault events, stated).
4. **Median lead time** = median over matched episodes of `(w.time − e.start)` in hours
   (positive = escalation before the work order). Reported with `n = M_w`; if `M_w = 0`,
   report `n/a (0 matched)` — never omit.

ROC-AUC, if computed at all, appears only as a footnote in the report, never as a headline.

## 11. Pre-registration block (before any scoring runs)

Write `trial_manifest.json` containing, for each artifact, its SHA-256 and role:

| Artifact | Role |
|---|---|
| historian CSV export | scoring input |
| work-order log export | evaluation matching / fault events |
| nuisance-alarm log (if any) | context only |
| trial config YAML (tags+units mapping, W, S, cool-down, matching windows, label rule, router config ref, scorer params) | configuration |
| metric code file (implements §10 formulas exactly) | metric code |
| reference library file (§6) | frozen history — manifest also records its composition: `N_windows`, `N_normal`, `N_anomaly`, anomaly share |

Plus `created_utc`, analyst name, and `labels_confirmed: false`. **Scoring may not start until
the manifest exists and its own SHA-256 is recorded.** Any change after this point is an
amendment: new manifest, reason logged in the decision log, old one kept. Nothing is tuned on
the trial period — the router config is either the frozen pre-trial library or the published
benchmark configs; thresholds are not searched on trial data under any circumstances.
