"""Regenerate the published results and optionally commit + push them.

Steps:
  1. discover datasets from datasets/*.yaml
  2. verify each router config's holdout_sha256 against the actual holdout file
  3. rerun locked-holdout evals via the private engine (ENGINE_DIR, default sibling
     'geometry api' checkout) when present, normalizing path fields in the output
  4. render results/RESULTS.md
  5. path-leak guard, then git add allowlist, commit, push (skip push with --no-push)

Usage:
    venv\\Scripts\\python.exe scripts\\publish_results.py
    venv\\Scripts\\python.exe scripts\\publish_results.py --no-push
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

BASE_DIR = Path(__file__).resolve().parents[1]
DATASETS_DIR = BASE_DIR / "datasets"
HOLDOUTS_DIR = BASE_DIR / "holdouts"
EVAL_DIR = BASE_DIR / "eval"
RESULTS_DIR = BASE_DIR / "results"
RESULTS_DIR.mkdir(exist_ok=True)

ENGINE_DIR = Path(os.getenv("ENGINE_DIR", str(BASE_DIR.parent / "geometry api")))

PUBLISH_PATHS = [
    ".gitignore", "README.md", "LICENSE", "requirements.txt",
    "datasets", "schemas", "holdouts", "eval", "results", "scripts", "trial",
]


def dataset_names():
    return sorted(p.stem for p in DATASETS_DIR.glob("*.yaml"))


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}


def verify_locks(names):
    ok = True
    for name in names:
        holdout = HOLDOUTS_DIR / f"{name}_holdout.json"
        config = HOLDOUTS_DIR / f"{name}_router_config.json"
        if not (holdout.exists() and config.exists()):
            continue
        expected = load_json(config).get("holdout_sha256")
        actual = sha256_file(holdout)
        status = "OK" if expected == actual else "MISMATCH"
        if expected != actual:
            ok = False
        print(f"[lock] {name}: holdout sha256 {status} ({actual[:16]}...)")
    return ok


def run_evals(names):
    engine_eval = ENGINE_DIR / "evaluate_gte_holdout.py"
    engine_py = ENGINE_DIR / "venv" / "Scripts" / "python.exe"
    if not (engine_eval.exists() and engine_py.exists()):
        print(f"[eval] private engine not found at {ENGINE_DIR}; using committed metrics")
        return
    for name in names:
        holdout = HOLDOUTS_DIR / f"{name}_holdout.json"
        config = HOLDOUTS_DIR / f"{name}_router_config.json"
        if not (holdout.exists() and config.exists()):
            continue
        output = HOLDOUTS_DIR / f"{name}_gte_metrics.json"
        cmd = [str(engine_py), str(engine_eval), "--holdout", str(holdout),
               "--output", str(output), "--router-config", str(config)]
        print("[eval]", name)
        subprocess.run(cmd, cwd=ENGINE_DIR, check=True)
        # normalize path fields in the metrics output to repo-relative forward slashes
        metrics = load_json(output)
        for key in ("holdout", "router_config"):
            if key in metrics and isinstance(metrics[key], str):
                p = Path(metrics[key])
                try:
                    metrics[key] = p.resolve().relative_to(BASE_DIR).as_posix()
                except ValueError:
                    metrics[key] = p.name
        output.write_text(json.dumps(metrics, indent=2, sort_keys=True), encoding="utf-8")


def fmt(value, digits=3):
    return "n/a" if value is None else f"{value:.{digits}f}"


def render_results_md(names):
    lines = [
        "# RESULTS — industrial PM trust engine (GTE)",
        "",
        "Rendered by `scripts/publish_results.py`. The file is deterministic; the git commit",
        "history records when each result set was published.",
        "",
        "## Locked-holdout evaluation (train-only tuning, SHA-256-locked holdouts)",
        "",
        "| dataset | split mode | holdout windows (pos) | train best F1 (P/R) | ROC-AUC | PR-AUC | best F1 @thr | confusion | holdout sha256 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    summary = []
    for name in names:
        holdout = load_json(HOLDOUTS_DIR / f"{name}_holdout.json")
        config = load_json(HOLDOUTS_DIR / f"{name}_router_config.json")
        metrics = load_json(HOLDOUTS_DIR / f"{name}_gte_metrics.json")
        if not holdout:
            lines.append(f"| {name} | pending first build (`scripts/build_holdout.py --config datasets/{name}.yaml`) | - | - | - | - | - | - | - |")
            continue
        split = holdout.get("split") or {}
        train_best = (config.get("train_best") or {}) if config else {}
        if not metrics:
            lines.append(f"| {name} | {split.get('mode', '?')} | {split.get('holdout_windows')} ({split.get('holdout_positives')}) | tuned | pending eval | - | - | - | - |")
            continue
        confusion = metrics.get("confusion_at_best_f1_threshold") or []
        conf_str = " / ".join(str(row) for row in confusion) if confusion else "n/a"
        sha = ((config.get("holdout_sha256") or "")[:16] + "…") if config else "n/a"
        lines.append(
            "| {name} | {mode} | {hw} ({hp}) | {f1} ({p}/{r}) | {auc} | {prauc} | {bf1} @ {thr} | {conf} | `{sha}` |".format(
                name=name,
                mode=(split.get("mode") or "?") + (f" (seed {split.get('seed')})" if split.get("seed") else ""),
                hw=metrics.get("holdout_windows_scored"), hp=metrics.get("positives"),
                f1=fmt(train_best.get("f1")), p=fmt(train_best.get("precision")), r=fmt(train_best.get("recall")),
                auc=fmt(metrics.get("roc_auc")), prauc=fmt(metrics.get("pr_auc_average_precision")),
                bf1=fmt(metrics.get("best_f1")), thr=fmt(metrics.get("best_f1_threshold"), 4),
                conf=conf_str, sha=sha,
            )
        )
        summary.append(f"{name}: holdout ROC-AUC {fmt(metrics.get('roc_auc'))}, best F1 {fmt(metrics.get('best_f1'))}")
    lines += [
        "",
        "## Caveats",
        "",
        "- Labels are domain proxy rules (fault grades, pre-failure tail), not failure ground truth;",
        "  `labels_confirmed: false` in the router configs. Validation Level 0 evidence on public",
        "  benchmark datasets — not fleet performance claims.",
        "- Leakage checks run every eval: holdout train/test disjoint by window id; reference-vs-test",
        "  overlap (exact/contained/time) reported in the eval logs and summarized here when nonzero.",
        "- Verdicts are `trust` / `route_to_human` (`allow_alert: false`): human-in-the-loop by design.",
        "- An anomaly signal is not a root-cause diagnosis; maintenance decisions require human review.",
        "",
        "## Reproduce",
        "",
        "See `README.md`. Holdout SHA-256 locks are re-verified on every publish by this script.",
        "",
    ]
    out = RESULTS_DIR / "RESULTS.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"[render] wrote {out}")
    return summary


def path_leak_guard():
    patterns = ["C:" + "\\Users\\", "C:" + "/Users/"]
    username = os.environ.get("USERNAME", "")
    if username:
        patterns.append(username)
    bad = []
    for rel in PUBLISH_PATHS:
        p = BASE_DIR / rel
        files = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        for f in files:
            if f.suffix == ".pyc":
                continue
            text = f.read_text(encoding="utf-8", errors="ignore")
            for pat in patterns:
                if pat in text:
                    bad.append(f"{f.relative_to(BASE_DIR)} contains {pat!r}")
    if bad:
        raise SystemExit("path-leak guard: refusing to publish:\n  " + "\n  ".join(sorted(set(bad))))
    print("[guard] no local paths / username in publish set")


def git(*args, check=True):
    result = subprocess.run(["git", "-C", str(BASE_DIR), *args], capture_output=True, text=True)
    if check and result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed:\n{result.stdout}\n{result.stderr}")
    return result


def main():
    parser = argparse.ArgumentParser(description="Regenerate and publish industrial-PM results")
    parser.add_argument("--no-push", action="store_true")
    args = parser.parse_args()

    names = dataset_names()
    print(f"[datasets] {', '.join(names)}")
    if not verify_locks(names):
        raise SystemExit("holdout sha256 mismatch — refusing to publish")
    run_evals(names)
    summary = render_results_md(names)
    path_leak_guard()

    if args.no_push:
        print("[git] --no-push: results regenerated, nothing committed")
        return 0

    git("add", *PUBLISH_PATHS)
    status = git("status", "--porcelain", check=False)
    if not status.stdout.strip():
        print("[git] no changes to commit")
        return 0
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    message = "results: " + stamp + (" | " + "; ".join(summary) if summary else "(scaffold)")
    git("commit", "-m", message)
    print(f"[git] committed: {message}")
    git("push")
    print("[git] pushed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
