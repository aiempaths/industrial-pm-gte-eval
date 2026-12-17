# Decision Log — single-asset field trial

One line per judgment call. Anything not decidable from the inputs is an open question for the
site (bottom), not an assumption.

## Decisions

1. **Window W=60 samples, step S=30 (50% overlap)** — middle of the published benchmark range
   (UCI hydraulic 50/25, NASA IMS 100/50); anchored to prior published configs, not trial data.
2. **Cool-down 48 h** — one fault event should collapse to one episode; run-to-failure evidence
   shows multi-day degradation and WO logging is at best daily; 48 h merges re-flags of the same
   event without merging distinct events. Fixed before scoring.
3. **Matching window [−72 h look-back, +24 h look-forward] around episode start** — detection
   is expected before the WO is written (positive lead time); 72 h absorbs shift-log batching,
   24 h absorbs WOs written immediately after an escalation. Fixed before scoring.
4. **WO dedup at 72 h → N_fault real fault events** — prevents one fault split across several
   WOs from inflating the miss-rate denominator; same 72 h as matching for consistency.
5. **Label source = pre-trial work orders only (proxy, labels_confirmed: false); trial-period
   WOs used solely for evaluation matching** — keeps precision non-circular and keeps the
   trial out of the label path entirely.
6. **Reference library frozen pre-trial (library hashed into manifest); strict time-order
   replay with no trial windows ever added** — makes "never tune on the trial" enforceable by
   construction. **No cross-domain fallback**: published benchmark configs are never used to
   seed a live asset — that is a cross-domain transfer experiment with different numbers, not a
   fallback. If a site lacks pre-trial history, the trial runs novelty-only and says so (see 15).
7. **Gap threshold = 6× median native interval; duplicate timestamps or naive timezones →
   hard abort** — intake fails loudly; nothing is imputed, resampled, or guessed.
8. **Units: allowed set per canonical tag (bar/kPa, l/min, °C, mm/s RMS or g, W/kW); unknown or
   missing unit → abort; conversion only with a site-certified factor, logged** — never guess
   units or sensor placement.
9. **Tags without a canonical mapping are dropped and listed here** — `[list dropped tags]`.
10. **Vibration unit must be stated once (mm/s RMS or g), never both** — mixing units silently
    would corrupt the window geometry.
11. **Nuisance-alarm log, if provided, is context only** — reported as the site's existing alarm
    baseline; never used as labels or matching.
12. **ROC-AUC is a footnote at most** — the trial's headline is the four operational numbers with
    denominators; ranking metrics are not the product claim.
13. **No threshold search on the trial period, ever; router config is the frozen pre-trial
    library or the published benchmark configs; any post-hoc change is an amendment with a
    reason, never silent** — manifest hash gates scoring.
14. **Reporting language: "looked like previously labeled periods", never "predicted/diagnosed
    the fault"** — the output is a trust/escalation signal, not a forecast or root cause.
15. **Headline two-sided mode requires ≥3 deduplicated pre-trial fault events.** 1–2 pre-trial
    faults → headline is novelty-only, with an optional clearly labeled `EXPLORATORY — NOT
    HEADLINE` two-sided arm in REPORT_TEMPLATE §7 (never in §2, same reporting rules). 0 faults →
    novelty-only only: the two-sided scorer errors loudly (`insufficient_history`) on an empty
    anomaly class, so the "looks like faulty periods" half of the space is empty and the router
    is novelty detection only. That caveat is stated in REPORT_TEMPLATE §5 and attributed to the
    site's history, not the engine.
16. **Precision is always printed as four parts together — TP/E as a fraction (never a bare
    percentage), N_fault, the Wilson 95% interval at that exact n to 3 decimals (never rounded to
    look tighter), and one plain sentence naming the interval's width at that n; n < 10 gets
    the prefix "directional, small sample:"; weak metrics are printed with caveats, never
    omitted** — at n=3 a "100%" is really "[0.438, 1.000]", and hiding the interval is how
    credibility dies in technical review. Worked n=3 example is embedded in REPORT_TEMPLATE §2.
17. **Worked example closes: 3/3 with N_fault = 3** — TP ≤ E and TP ≤ N_fault are invariants of
    the matching rule (each episode matches ≤1 WO, each WO ≤1 episode), so 3 matched episodes
    require ≥3 fault events; a figure that doesn't close means the artifacts are wrong, never the
    number. The report self-checks this before publishing.
18. **Reference-library anomaly share is reported** (manifest + report §1: N_windows, N_anomaly,
    share %) so a reader can see whether the two-sided matcher or the novelty detector is doing
    the work at their site.
19. **Site-identifying data never enters a publish path** — pseudonyms (site S1 / asset A1) assigned
    at intake (C9); publish guard covers local paths, usernames, and the site identifier list (O9);
    the pseudonym mapping stays local.
20. **Nearest-only matching with logged collisions** — the 96 h matching window (−72 h … +24 h) is
    wider than the 48 h cool-down, so one WO can sit in two episodes' windows (and one episode can
    cover several WOs). Greedy nearest |Δt| wins; each WO matches ≤1 episode and each episode
    ≤1 WO, so `TP ≤ N_fault` and `TP ≤ E` hold by construction. Every collision loser is logged in
    the matching artifact and printed in report §3b (losing episode = precision FP, losing WO = miss)
    — counted, never silently dropped, never double-counted.
21. **Exact |Δt| ties break deterministically: earlier WO timestamp, then earlier episode start,
    then lower WO id, then lower episode id** — a total order over candidate pairs, greedy match
    requiring both sides unmatched; ties are logged in §3b with the rule applied. The metric code
    implementing exactly this order is SHA-256-hashed into the pre-registration manifest, pinning
    the rule to the code: replays are bit-identical, and reproducibility is the claim, so the
    tie-break may not be left to whatever the code happens to do.

## Open questions for the site (answer before intake; do not assume)

- O1. Full tag list with units metadata for the historian export — which physical sensors, where
  mounted, what units as configured?
- O2. Timezone of the historian timestamps and of the WO log timestamps (UTC offset or IANA name)?
- O3. Is the native cadence uniform? What is the median interval? Any known outages/gaps?
- O4. WO granularity: is one WO written per fault event, or can several WOs belong to one event?
- O5. Does a nuisance-alarm log exist for this asset?
- O6. How many fault events (deduplicated work orders) exist in this asset's history *before*
  the export start? Fewer than 3 → the trial is novelty-only and the report is labeled that way.
  Also: any maintenance records with confirmed causes (usable as reference-period labels)?
- O7. Asset type/model and typical failure modes — needed to judge reference-library fit.
- O8. Acceptable gap threshold if 6× median is too strict for this site's telemetry?
- O9. The pseudonym to use for this site/asset in all published artifacts (`site S1`, `asset A1`),
  plus the list of site-identifying strings the publish guard must scan for (site name, address,
  asset serials, personnel names). The real mapping stays local and is never published.
