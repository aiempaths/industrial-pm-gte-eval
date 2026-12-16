# nasa_ims_bearing — locked-holdout leakage summary

- split mode: `locked_stratified_random_holdout` (seed 13), holdout_fraction 0.3
- train windows: 130 (17 positive), holdout windows: 55 (3 positive)
- window-id overlap train vs holdout: 0 (must be 0)
- holdout windows content-identical to a train window: 0 / 55
  (overlapping sliding windows over quantized sensor values — a data property, disclosed)
- labels: domain proxy rules, `labels_confirmed: false` (see `holdouts/nasa_ims_bearing_router_config.json`)
- holdout sha256: `d1ab34a22bf8a7abe6157edd4e162cef4701400af08fa2a0eb83a039284a7e16`
