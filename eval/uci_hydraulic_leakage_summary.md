# uci_hydraulic — locked-holdout leakage summary

- split mode: `locked_stratified_random_holdout` (seed 13), holdout_fraction 0.3
- train windows: 61 (45 positive), holdout windows: 26 (21 positive)
- window-id overlap train vs holdout: 0 (must be 0)
- holdout windows content-identical to a train window: 0 / 26
  (overlapping sliding windows over quantized sensor values — a data property, disclosed)
- labels: domain proxy rules, `labels_confirmed: false` (see `holdouts/uci_hydraulic_router_config.json`)
- holdout sha256: `eb0b2ada59625caf7d1e99292c20121c2f619468c3dc2eec04c8948f0978f4eb`
