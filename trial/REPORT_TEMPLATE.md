# Field-Trial Report — Template

Audience: reliability engineer, not an ML audience. Every number carries its denominator.
Fill every `[bracket]`; delete nothing. If an artifact does not contain a number, write
`not in artifacts` — never estimate.

## 0. Reporting language rules (binding)

1. **Every precision figure is printed as four things together, always:** (a) the fraction
   `TP/E` written as matched episodes over total episodes — **never a bare percentage**;
   (b) the number of real fault events `N_fault`; (c) the **Wilson 95% interval computed at that
   exact n** (`n = E`, z = 1.96; formula in PROTOCOL §10), printed to 3 decimals and **never
   rounded to look tighter than it is**; (d) one plain sentence reading the interval and naming how
   wide it is at that sample size.
2. **If `n = E < 10`, prefix the whole figure with `directional, small sample:`.**
3. **Never omit a metric because it looks weak** — print it with its caveat instead. A missing row
   reads as hidden; a weak row with its interval reads as honest.
4. ROC-AUC, if present, is a footnote (§5), never a headline.
5. Never claim diagnosis or root cause — only that a window *looked like previously labeled
   periods*. Never call the output a prediction.
6. **The precision figure must be self-consistent:** `TP ≤ E` and `TP ≤ N_fault`. This holds by
   construction because matching is nearest-only (one WO ↔ at most one episode, one episode ↔
   at most one WO); every collision loser is logged in §3b, not hidden. If the artifacts violate
   the invariant, the artifacts are wrong — fix them before publishing; never adjust a number
   to make the figure close.
7. **No site-identifying data in any published artifact** — sites and assets are pseudonymized at
   intake (`site S1`, `asset A1`); no names, locations, coordinates, or personnel in anything that
   enters a publish path. The publish guard scans for local paths, usernames, and the site
   identifier list (open question O9).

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
- Router mode: `[two-sided — reference library [N_windows] windows, [N_anomaly] anomaly
  (= [share]%, 1 decimal), library hash [..]]` **or** `[novelty-only — fewer than 3 pre-trial
  fault events, no anomaly class in reference library; see §5]`. The anomaly share tells the
  reader how much of the reference space is fault history — i.e. whether the two-sided matcher
  or the novelty detector is doing the work at this site.
- **No tuning was done on the trial period.** Reference library: `[pre-trial library, hash]`
  or `[published benchmark configs, repo link]`.
- Pre-registration manifest: `trial_manifest.json`, SHA-256 `[hash]`, created `[timestamp]`
  **before** scoring. Amendments: `[none / list with reasons]`.

## 2. Headline: the four numbers

| Metric | Value | Denominator |
|---|---|---|
| Alarm episodes per month | `[E/M]` | `[E] episodes / [M] months` |
| Precision | `[directional, small sample: if E<10] [TP]/[E]` | `[TP] matched episodes / [E] episodes` |
| Miss rate | `[(N_fault − M_w)/N_fault]` | `[N_fault − M_w] missed / [N_fault] real fault events` |
| Median lead time | `[h] h` | `n = [M_w] matched episodes` (0 → `n/a (0 matched)`) |

Real fault events in the period: **`[N_fault]`** (deduplicated work orders).

**Precision figure — print all four parts together (rule 0.1):**

- fraction: `TP/E = [TP]/[E]` (e.g. `3/3`; never a bare `100%`)
- real fault events: `N_fault = [N_fault]`
- Wilson 95% interval at this exact n (`p̂ = TP/E`, `n = E`, `z = 1.96`; formula in PROTOCOL §10):
  `[lo, hi]` to 3 decimals, never rounded tighter
- plain reading: *"With [E] episodes (n = [E][ — below 10, so this is directional, small
  sample]), the 95% interval runs [lo] to [hi], which is [hi−lo] wide, so the true precision
  could plausibly be anywhere in [lo, hi]."*

**Worked example (n = 3, all 3 episodes matched, N_fault = 3 — note TP ≤ N_fault must hold, so
3 matched episodes require ≥ 3 fault events):** the precision figure is
`3/3 = 1.000; N_fault = 3; Wilson 95% = [0.438, 1.000]`, read as: *"With only 3 episodes
(n = 3 < 10 — directional, small sample), the 95% interval runs 0.438 to 1.000, which is
0.562 wide: even a perfect 3/3 is consistent with a true precision anywhere in that range,
so treat it as a first read, not a guarantee."*

## 3. Every escalation (one row per episode)

| # | Episode start (UTC) | Episode end (UTC) | Verdict | Evidence summary (what the window looked like vs. labeled history: closeness to normal vs. anomaly, rule warnings) | Matched WO? (WO id, time) | Lead time (h) |
|---|---|---|---|---|---|---|
| 1 | … | … | route_to_human | … | yes/no | … |

### 3b. Matching collisions (required — nearest-only assignment losers)

The matching window (−72 h … +24 h = 96 h) is wider than the 48 h cool-down, so one work order
can fall in two episodes' windows (and vice versa). Only the nearest |Δt| is matched; every
collision is listed here. Losing episodes count as unmatched (precision FP); losing WOs count
as missed. `TP ≤ E` and `TP ≤ N_fault` hold by construction; this table is the proof.

| WO (id, time) | Episode (start) | |Δt| (h) | Won / lost | Losing candidate (episode or WO) | Its |Δt| (h) | Tie-break applied (if exact tie: earlier WO time / earlier episode start / lower id) |
|---|---|---|---|---|---|---|
| … | … | … | won | … | … | … |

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
- **Site privacy:** all published artifacts use the pseudonyms assigned at intake (`site S1`,
  `asset A1`). No site names, locations, coordinates, asset serials, or personnel appear in
  any file that enters a publish path; the publish guard scans for local paths, usernames, and the
  site identifier list (O9). The pseudonym mapping stays local and is never published.

## 7. Appendix — EXPLORATORY two-sided arm (NOT HEADLINE)

Only for sites with **1–2 pre-trial fault events**. The headline numbers in §2 remain
novelty-only for those sites. If a two-sided run is reported here: label the whole section
`EXPLORATORY — NOT HEADLINE — anomaly class of only [k] events`; its numbers **never** enter
§2 or any summary; the same four-part precision rules (rule 0.1) and the `directional, small
sample` prefix apply. With **0** pre-trial fault events there is no anomaly class (the scorer
errors loudly), so no exploratory arm is run — novelty-only only.
