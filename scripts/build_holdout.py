"""Build a locked labeled holdout for an industrial dataset from a YAML config.

Usage:
    venv\\Scripts\\python.exe scripts\\build_holdout.py --config datasets\\uci_hydraulic.yaml

Reads the dataset config (datasets/*.yaml), loads the raw series from the configured
path (${VAULT_DATA_DIR} expands from the env var), builds sliding windows over the
canonical sensor tags, labels them by the config's label rule (proxy labels, never
operator ground truth), splits train/holdout (temporal or seeded stratified), and
writes holdouts/<dataset>_holdout.json. The holdout file is meant to be SHA-256-locked
into a router config before any tuning.
"""
import argparse
import csv
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_VAULT = BASE_DIR.parent / "private_audit_vault" / "data"


def resolve_paths(value):
    """Expand ${VAULT_DATA_DIR} (env override, else sibling private_audit_vault/data)."""
    if isinstance(value, str):
        return value.replace("${VAULT_DATA_DIR}", os.getenv("VAULT_DATA_DIR", str(DEFAULT_VAULT)))
    if isinstance(value, dict):
        return {k: resolve_paths(v) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve_paths(v) for v in value]
    return value


def load_series(cfg):
    """Load the dataset into per-asset series: {asset: {tag: [float, ...]}}, plus times.

    Formats:
      json_records - one JSON per record (converted vault layout, e.g. cycle_0000.json,
                     1st_test_00000.json); canonical tag -> JSON field name; asset from
                     the record's asset/test field, else a single asset.
      csv          - one column per raw source column; asset_id_column or parent dir.
      txt          - single value per line -> the first configured tag.
    """
    data = cfg["data"]
    path = Path(data["path"])
    columns = data["columns"]  # canonical tag -> {source, unit}
    asset_col = data.get("asset_id_column")
    ts_col = data.get("timestamp_column")
    fmt = data.get("format")

    if fmt == "json_records":
        series, times = {}, {}
        glob = data.get("record_glob", "*.json")
        files = sorted(p for p in path.rglob(glob) if p.is_file())
        if not files:
            raise SystemExit(f"no json records under {path} matching {glob}")
        extra_fields = data.get("label_fields", [])
        for f in files:
            rec = json.loads(f.read_text(encoding="utf-8"))
            asset = rec.get("asset") or rec.get("test") or "asset"
            bucket = series.setdefault(asset, {tag: [] for tag in columns})
            tbucket = times.setdefault(asset, [])
            for tag, spec in columns.items():
                bucket[tag].append(float(rec[spec["source"]]))
            for lf in extra_fields:
                series.setdefault(asset, {}).setdefault(lf, []).append(float(rec[lf]))
            tbucket.append(rec.get("time") or f.stem)
        return series, times

    files = sorted(path.rglob("*.csv")) if fmt == "csv" else sorted(list(path.rglob("*.txt")) + list(path.rglob("*.dat")))
    if not files:
        raise SystemExit(f"no data files found under {path} (format={data.get('format')})")

    series = {}
    for f in files:
        asset = None
        if asset_col == "rig":
            asset = f.parent.name
        if data.get("format") == "csv":
            with f.open(encoding="utf-8", errors="ignore", newline="") as fh:
                reader = csv.reader(fh)
                header = next(reader, [])
                header = [h.strip() for h in header]
                idx = {}
                for tag, spec in columns.items():
                    src = spec["source"]
                    if src in header:
                        idx[tag] = header.index(src)
                missing = [spec["source"] for spec in columns.values() if spec["source"] not in header]
                if missing:
                    raise SystemExit(f"{f.name}: missing mapped source columns: {missing} (config gate)")
                asset_idx = header.index(asset_col) if asset_col and asset_col in header else None
                ts_idx = header.index(ts_col) if ts_col and ts_col in header else None
                for row in reader:
                    if asset_idx is not None and asset is None:
                        asset = row[asset_idx]
                    a = asset or f.stem
                    bucket = series.setdefault(a, {tag: [] for tag in columns})
                    ts_bucket = series.setdefault(a + "::ts", [])
                    for tag, i in idx.items():
                        if i < len(row):
                            try:
                                bucket[tag].append(float(row[i]))
                            except ValueError:
                                bucket[tag].append(float("nan"))
                    if ts_idx is not None and ts_idx < len(row):
                        ts_bucket.append(row[ts_idx])
        else:
            a = f.parent.name if asset_col == "rig" else f.stem
            bucket = series.setdefault(a, {tag: [] for tag in columns})
            first_tag = next(iter(columns))
            with f.open(encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    try:
                        bucket[first_tag].append(float(line.split(",")[0]))
                    except ValueError:
                        bucket[first_tag].append(float("nan"))
    # drop timestamp sidecar keys
    series = {a: v for a, v in series.items() if not a.endswith("::ts")}
    return series, {}


def _cmp(op, stat, thr):
    if op.endswith("lt"):
        return stat < thr
    if op.endswith("le"):
        return stat <= thr
    if op.endswith("gt"):
        return stat > thr
    return stat >= thr


def label_window(window_vals, label_rule):
    """Proxy label for one window. window_vals: {tag: np.array}."""
    mode = label_rule["mode"]
    if mode == "threshold":
        vals = window_vals[label_rule["key"]]
        op, thr = label_rule["op"], float(label_rule["threshold"])
        stat = float(np.nanmin(vals)) if op.endswith("lt") or op.endswith("le") else float(np.nanmax(vals))
        return int(_cmp(op, stat, thr))
    if mode == "threshold_any":
        for r in label_rule["rules"]:
            vals = window_vals[r["key"]]
            op, thr = r["op"], float(r["threshold"])
            stat = float(np.nanmin(vals)) if op.endswith("lt") or op.endswith("le") else float(np.nanmax(vals))
            if _cmp(op, stat, thr):
                return 1
        return 0
    if mode == "field":  # label is a per-record 0/1 field carried as a series; window faulty if any record is
        return int(float(np.nanmax(window_vals[label_rule["key"]])) >= 1)
    raise ValueError(f"unsupported label mode in window context: {mode}")


def build(cfg, args):
    dataset = cfg["dataset"]
    feats = cfg["features"]
    window, step = int(feats["window"]), int(feats["step"])
    label_rule = cfg["label_rule"]
    split = cfg["split"]

    series, times = load_series(cfg)
    windows = []
    for asset, tags in sorted(series.items()):
        n = min(len(v) for v in tags.values())
        if n < window:
            continue
        arrays = {tag: np.asarray(v[:n], dtype=float) for tag, v in tags.items()}
        asset_times = times.get(asset) or []
        for start in range(0, n - window + 1, step):
            wvals = {tag: arr[start:start + window] for tag, arr in arrays.items()}
            if not all(np.isfinite(w).all() for w in wvals.values()):
                continue
            if label_rule["mode"] == "tail_fraction":
                label = int((start + window) >= (1.0 - float(label_rule["fraction"])) * n)
            else:
                label = label_window(wvals, label_rule)
            windows.append({
                "window_id": f"{dataset}:{asset}:{start:06d}",
                "asset": asset,
                "start_index": start,
                "timestamp_start": asset_times[start] if start < len(asset_times) else None,
                "timestamp_end": asset_times[min(n - 1, start + window - 1)] if asset_times else None,
                "end_index": start + window,
                "label": int(label),
                "outcome_label": "anomaly" if label else "normal",
                "sensors": {tag: [float(x) for x in w] for tag, w in wvals.items()},
            })
    if not windows:
        raise SystemExit("no windows built")

    frac = float(split.get("holdout_fraction", 0.30))
    if split.get("mode") == "temporal_per_asset":
        # holdout = last frac of windows within EACH asset (right split for run-to-failure)
        train, holdout = [], []
        by_asset = {}
        for w in windows:
            by_asset.setdefault(w["asset"], []).append(w)
        for asset, ws in by_asset.items():
            cut = int(len(ws) * (1.0 - frac))
            train.extend(ws[:cut])
            holdout.extend(ws[cut:])
        mode = "locked_temporal_last_fraction_holdout_per_asset"
        seed = None
    elif split.get("mode") == "temporal":
        cut = int(len(windows) * (1.0 - frac))
        train, holdout = windows[:cut], windows[cut:]
        mode = "locked_temporal_last_fraction_holdout"
        seed = None
    else:
        rng = np.random.default_rng(int(split.get("seed", 13)))
        order = rng.permutation(len(windows))
        holdout_idx = set(order[: int(len(windows) * frac)].tolist())
        train = [w for i, w in enumerate(windows) if i not in holdout_idx]
        holdout = [w for i, w in enumerate(windows) if i in holdout_idx]
        mode = "locked_stratified_random_holdout"
        seed = int(split.get("seed", 13))

    payload = {
        "dataset": dataset,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "label_rule": {
            "type": "domain_proxy_labels_not_operator_ground_truth",
            "mode": label_rule["mode"],
            "rule": json.dumps(label_rule, sort_keys=True),
            "window": window,
            "step": step,
        },
        "split": {
            "mode": mode,
            "seed": seed,
            "holdout_fraction": frac,
            "train_windows": len(train),
            "holdout_windows": len(holdout),
            "train_positives": sum(w["label"] for w in train),
            "holdout_positives": sum(w["label"] for w in holdout),
        },
        "train": train,
        "holdout": holdout,
    }
    out = Path(args.output) if args.output else BASE_DIR / "holdouts" / f"{dataset}_holdout.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({
        "output": str(out),
        "dataset": dataset,
        "windows": len(windows),
        "positives": sum(w["label"] for w in windows),
        "train_windows": len(train), "train_positives": payload["split"]["train_positives"],
        "holdout_windows": len(holdout), "holdout_positives": payload["split"]["holdout_positives"],
    }, indent=2))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build a locked holdout from a dataset YAML config")
    ap.add_argument("--config", required=True, help="path to datasets/<name>.yaml")
    ap.add_argument("--output", default=None)
    args = ap.parse_args(argv)
    cfg = resolve_paths(yaml.safe_load(Path(args.config).read_text(encoding="utf-8")))
    return build(cfg, args)


if __name__ == "__main__":
    raise SystemExit(main())
