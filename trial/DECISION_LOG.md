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
   construction; if pre-trial history is too thin, fall back to published benchmark router
   configs and disclose (see O6).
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

## Open questions for the site (answer before intake; do not assume)

- O1. Full tag list with units metadata for the historian export — which physical sensors, where
  mounted, what units as configured?
- O2. Timezone of the historian timestamps and of the WO log timestamps (UTC offset or IANA name)?
- O3. Is the native cadence uniform? What is the median interval? Any known outages/gaps?
- O4. WO granularity: is one WO written per fault event, or can several WOs belong to one event?
- O5. Does a nuisance-alarm log exist for this asset?
- O6. Is there any labeled history for this asset *before* the export start (prior trials,
  maintenance records with confirmed causes)?
- O7. Asset type/model and typical failure modes — needed to judge reference-library fit.
- O8. Acceptable gap threshold if 6× median is too strict for this site's telemetry?
