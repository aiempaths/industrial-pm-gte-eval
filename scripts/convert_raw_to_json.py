"""Convert raw industrial datasets on disk into clean per-record JSON files.

UCI hydraulic: one JSON per cycle (cycle_0000.json ...) with the mean of every
sensor file plus the 5 label fields from profile.txt.
NASA IMS: one JSON per snapshot (<test>_<idx:05d>.json) with mean-abs of the first
channel, pre_failure flag on the last 10% of files per test, ISO time from filename.

Stdlib + numpy only. Originals are never modified or deleted.
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parents[1]
VAULT = Path(os.getenv("VAULT_DATA_DIR", str(BASE_DIR.parent / "private_audit_vault" / "data")))

UCI = VAULT / "raw" / "uci_hydraulic"
IMS = VAULT / "raw" / "nasa_ims_bearing"

UCI_SENSORS = [
    ("pressure_ps1", "PS1.txt"), ("pressure_ps2", "PS2.txt"), ("pressure_ps3", "PS3.txt"),
    ("pressure_ps4", "PS4.txt"), ("pressure_ps5", "PS5.txt"), ("pressure_ps6", "PS6.txt"),
    ("motor_power", "EPS1.txt"),
    ("flow_fs1", "FS1.txt"), ("flow_fs2", "FS2.txt"),
    ("temp_ts1", "TS1.txt"), ("temp_ts2", "TS2.txt"), ("temp_ts3", "TS3.txt"), ("temp_ts4", "TS4.txt"),
    ("vibration", "VS1.txt"),
    ("cooling_efficiency", "CE.txt"), ("cooling_power", "CP.txt"), ("efficiency_factor", "SE.txt"),
]
PROFILE_COLS = ["cooler_condition", "valve_condition", "pump_leakage", "accumulator_pressure", "stable_flag"]


def num(x):
    f = float(x)
    return int(f) if f == int(f) else f


def convert_uci():
    print("== UCI hydraulic ==")
    profile = np.loadtxt(UCI / "profile.txt", dtype=float)
    n_cycles = profile.shape[0]
    print(f"profile: {n_cycles} cycles x {profile.shape[1]} label cols")
    means = {}
    for tag, fname in UCI_SENSORS:
        path = UCI / fname
        if not path.exists():
            # nested copy e.g. uci_hydraulic/uci_hydraulic/PS1.txt
            nested = list(UCI.rglob(fname))
            if not nested:
                raise SystemExit(f"missing sensor file {fname}")
            path = nested[0]
        arr = np.loadtxt(path, dtype=float)
        if arr.ndim == 1:
            arr = arr.reshape(-1, 1)
        if arr.shape[0] != n_cycles:
            raise SystemExit(f"{fname}: {arr.shape[0]} rows != {n_cycles} cycles")
        means[tag] = arr.mean(axis=1)
        print(f"  {fname}: {arr.shape} -> mean per cycle OK")
    written = []
    t0 = time.time()
    for i in range(n_cycles):
        cid = f"cycle_{i:04d}"
        rec = {"cycle_id": cid}
        for j, col in enumerate(PROFILE_COLS):
            rec[col] = num(profile[i, j])
        for tag, _ in UCI_SENSORS:
            rec[tag] = float(means[tag][i])
        out = UCI / f"{cid}.json"
        out.write_text(json.dumps(rec), encoding="utf-8")
        written.append(out.name)
        if (i + 1) % 500 == 0:
            print(f"  progress: {i+1}/{n_cycles} cycles ({time.time()-t0:.0f}s)")
    print(f"UCI done: {len(written)} JSON files in {time.time()-t0:.0f}s")
    return written


def load_ims_file(path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    first = text.splitlines()[0]
    ncols = len(first.split())
    vals = np.array(text.split(), dtype=float)
    arr = vals.reshape(-1, ncols)
    return arr


def fname_to_iso(name):
    # '2003.10.22.12.06.24' -> '2003-10-22T12:06:24'
    parts = name.split(".")
    if len(parts) >= 6:
        return f"{parts[0]}-{parts[1]}-{parts[2]}T{parts[3]}:{parts[4]}:{parts[5]}"
    return name


def convert_ims():
    print("== NASA IMS bearing ==")
    written = []
    t0 = time.time()
    for test in ("1st_test", "2nd_test", "3rd_test"):
        tdir = IMS / test
        files = sorted(p for p in tdir.rglob("*") if p.is_file() and not p.name.startswith("._"))
        n = len(files)
        cutoff = int(round(0.9 * n))
        print(f"  {test}: {n} files, pre_failure from index {cutoff} (last {n - cutoff})")
        for idx, f in enumerate(files):
            arr = load_ims_file(f)
            channel = arr[:, 0] if arr.ndim == 2 else arr
            vib = float(np.mean(np.abs(channel)))
            rec = {
                "test": test,
                "file_index": idx,
                "time": fname_to_iso(f.name),
                "vibration": vib,
                "pre_failure": bool(idx >= cutoff),
                "filename": f.name,
            }
            out = IMS / f"{test}_{idx:05d}.json"
            out.write_text(json.dumps(rec), encoding="utf-8")
            written.append(out.name)
            if (idx + 1) % 500 == 0:
                print(f"    {test} progress: {idx+1}/{n} ({time.time()-t0:.0f}s)")
    print(f"IMS done: {len(written)} JSON files in {time.time()-t0:.0f}s")
    return written


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    uci_written = convert_uci()
    ims_written = convert_ims()
    print()
    print("===== FINAL COUNTS =====")
    print(f"uci_hydraulic JSON files: {len(uci_written)}")
    print(f"nasa_ims_bearing JSON files: {len(ims_written)}")
    for label, lst in (("uci_hydraulic", uci_written), ("nasa_ims_bearing", ims_written)):
        print(f"== first 3 {label} ==")
        for x in lst[:3]:
            print("  ", x)
        print(f"== last 3 {label} ==")
        for x in lst[-3:]:
            print("  ", x)
