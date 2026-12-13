"""Run the ladder benchmark over every declared pair that has ground truth.

    python -m swsn.run_benchmark --protocol evaluation/protocol.yaml
    python -m swsn.run_benchmark --extension              # M4 baselines and ablations
    python -m swsn.run_benchmark --modes attribution      # one dimension at a time
    python -m swsn.run_benchmark --datasets olist         # restrict to one dataset

Two modes, and the difference matters:

  attribution  each level's operators are applied to the original frame. Answers "which
               dimension of dirt breaks which matcher signal". A later level is not
               necessarily worse than an earlier one, because the corruptions do not stack.
  cumulative   levels 0..n are applied in order. Answers "how does recovery decay as dirt
               accumulates". This is the curve for the notebook-06 figure.

Pairs with no transcribed schema (every C-nat pair, until the annotation round lands) are
skipped and counted, not silently dropped.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from .benchmark import drop_degenerate_recovery, run_pair
from .probe import load_protocol
from .registry import load_registry
from .schema_doc import SCHEMA_DIR, load_schema
from .tables import load_table

DEFAULT_OUT = Path("evaluation")
EXTENSION_OUT = DEFAULT_OUT / "m4"
LADDER = Path("corruption/ladder.yaml")
MANIFEST_PACKAGES = ("valentine", "pandas", "rapidfuzz", "pyyaml")


def _schema_for(dataset_id: str, schema_dir: Path) -> dict | None:
    path = schema_dir / f"{dataset_id}.yaml"
    return load_schema(path) if path.exists() else None


def _extension_matchers(protocol: dict, seed: int | None = None) -> list[dict]:
    """Baselines, the full extension, the four leave-one-out variants, and (if declared)
    the all-cleanup-disabled variant.

    ``seed`` overrides the protocol seed for *every* stage of the run — row sampling,
    corruption, and distinct-value sampling. They have to agree: sampling a different
    1,000 distinct values than the ones the corruption saw would make the instance signal
    measure the seed rather than the matcher.
    """
    ablation = protocol["extension_ablation"]
    by_class = {
        entry["class"].rsplit(".", 1)[-1]: entry
        for entry in protocol["matchers"]
        if entry.get("class")
    }
    baselines = [by_class[name.rsplit(".", 1)[-1]] for name in ablation["compare_against"]]
    sampling = protocol.get("sampling") or {}
    params = {
        "max_distinct_values": int(sampling.get("distinct_values_for_similarity", 1000)),
        "seed": int(seed if seed is not None else sampling.get("sample_seed", protocol.get("seed", 42))),
    }
    variants = ["normalised_coma"] + [
        f"normalised_coma_without_{component}" for component in ablation["switch_off_one_at_a_time"]
    ]
    entries = [{"id": variant, "params": params} for variant in variants]
    all_off = ablation.get("all_off_variant")
    if all_off:
        # The COMA-parity control takes Valentine COMA's own instance sample and
        # selection; NormalisedComa's distinct-value cap and seed do not apply to it.
        # The historical Jaccard variant keeps NormalisedComa's parameters.
        coma_parity = all_off == "normalised_coma_no_cleanup"
        entries.append({"id": all_off, "params": {} if coma_parity else params})
    return baselines + entries


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _code_revision() -> dict:
    """The git commit the run came from, and whether tracked files differed from it."""

    def git(*args: str) -> str | None:
        try:
            done = subprocess.run(
                ["git", *args], capture_output=True, text=True, check=True, timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout.strip()

    commit = git("rev-parse", "HEAD")
    status = git("status", "--porcelain", "--untracked-files=no")
    return {"commit": commit, "dirty": bool(status) if status is not None else None}


def _manifest(
    protocol_path: Path,
    registry_path: Path,
    out_dir: Path,
    seed: int,
    modes: list[str],
) -> dict:
    """Everything needed to say what was run: commands, versions, checksums, seeds."""
    registry = load_registry(registry_path)
    checksums = {
        ds.id: {"version": ds.version, "files": ds.sha256}
        for ds in registry.datasets.values()
        if ds.admitted
    }
    versions = {}
    for package in MANIFEST_PACKAGES:
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "command": [sys.executable, *sys.argv],
        "python": platform.python_version(),
        "platform": platform.platform(),
        "seed": seed,
        "modes": modes,
        "protocol_version": (load_protocol(protocol_path).get("version")),
        "code": _code_revision(),
        "outputs": sorted(p.name for p in out_dir.glob("*.csv")),
        "inputs_sha256": {
            "protocol": _sha256(protocol_path),
            "registry": _sha256(registry_path),
            "ladder": _sha256(LADDER),
            "uv_lock": _sha256(Path("uv.lock")),
        },
        "packages": versions,
        "datasets": checksums,
    }


def run(
    protocol_path: Path = Path("evaluation/protocol.yaml"),
    registry_path: Path = Path("data/datasets.yaml"),
    schema_dir: Path = SCHEMA_DIR,
    modes: list[str] | None = None,
    datasets: list[str] | None = None,
    pairs: list[str] | None = None,
    out_dir: Path | None = None,
    extension: bool = False,
    seed: int | None = None,
    save_predictions: bool = False,
) -> dict[str, pd.DataFrame]:
    protocol = load_protocol(protocol_path)
    registry = load_registry(registry_path)

    seed = int(seed if seed is not None else protocol.get("seed", 42))
    entries = (
        _extension_matchers(protocol, seed) if extension else (protocol.get("matchers") or [])
    )
    matchers = [entry["id"] for entry in entries]
    matcher_params = {entry["id"]: (entry.get("params") or {}) for entry in entries}
    levels = list((protocol.get("sets", {}).get("c_syn", {}) or {}).get("levels") or [])
    max_rows = int((protocol.get("sampling") or {}).get("max_rows_per_table", 5000))
    modes = modes or ["attribution", "cumulative"]
    if out_dir is None:
        out_dir = EXTENSION_OUT if extension else DEFAULT_OUT

    results: dict[str, pd.DataFrame] = {}
    predictions: dict[str, list[dict]] = {mode: [] for mode in modes}
    skipped: list[str] = []

    for pair in registry.pairs:
        if pairs and pair.id not in pairs:
            continue
        if datasets and pair.a.dataset not in datasets and pair.b.dataset not in datasets:
            continue
        schema = _schema_for(pair.a.dataset, schema_dir)
        if schema is None:
            skipped.append(f"{pair.id} (no transcribed schema for {pair.a.dataset})")
            continue

        try:
            tables = {
                pair.a.table: load_table(pair.a.dataset, pair.a.table),
                pair.b.table: load_table(pair.b.dataset, pair.b.table),
            }
        except FileNotFoundError as exc:
            skipped.append(f"{pair.id} (not downloaded: {exc})")
            continue

        for mode in modes:
            before = len(predictions[mode])
            frame = run_pair(
                dataset_id=pair.a.dataset,
                table_a=pair.a.table,
                table_b=pair.b.table,
                schema=schema,
                tables=tables,
                matcher_ids=matchers,
                levels=levels,
                max_rows=max_rows,
                seed=seed,
                join_key=pair.join_key,
                cumulative=(mode == "cumulative"),
                matcher_params=matcher_params,
                collect_predictions=predictions[mode] if save_predictions else None,
                # p_split is the one pair type whose two sides are meant to be disjoint:
                # sampling B to A's keys would empty it instead of leaving zero overlap.
                independent_sampling=pair.pair_type.value == "p_split",
            )
            if save_predictions:
                for row in predictions[mode][before:]:
                    row["pair_id"] = pair.id
                    row["seed"] = seed
            if frame.empty:
                continue
            frame["pair_id"] = pair.id
            frame["pair_type"] = pair.pair_type.value
            frame["seed"] = seed
            results.setdefault(mode, pd.DataFrame())
            results[mode] = pd.concat([results[mode], frame], ignore_index=True)

    out_dir.mkdir(parents=True, exist_ok=True)
    for mode in list(results):
        frame = drop_degenerate_recovery(results[mode])
        results[mode] = frame  # the flags have to survive into `summary`
        path = out_dir / f"results_{mode}.csv"
        frame.to_csv(path, index=False)
        print(f"[out ] {path}  ({len(frame)} runs, {int((frame.status != 'ok').sum())} errors)")
        if save_predictions:
            pred_path = out_dir / f"predictions_{mode}.csv"
            pd.DataFrame(predictions[mode]).to_csv(pred_path, index=False)
            print(f"[out ] {pred_path}  ({len(predictions[mode])} scored pairs)")

    manifest = _manifest(protocol_path, registry_path, out_dir, seed, list(results))
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[out ] {out_dir / 'manifest.json'}")

    if skipped:
        print("\n[skip] pairs without ground truth or data:")
        for item in skipped:
            print("       -", item)

    return results


def summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Recovery@1 by level and matcher, excluding degenerate pairs."""
    ok = frame[(frame.status == "ok") & (~frame.recovery_at_1_degenerate)]
    return ok.pivot_table(
        index="level", columns="matcher", values="recovery_at_1", aggfunc="mean"
    ).round(3)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=Path("evaluation/protocol.yaml"))
    parser.add_argument("--registry", type=Path, default=Path("data/datasets.yaml"))
    parser.add_argument("--schema-dir", type=Path, default=SCHEMA_DIR)
    parser.add_argument("--modes", nargs="*", default=["attribution", "cumulative"])
    parser.add_argument("--datasets", nargs="*", help="restrict to these dataset ids")
    parser.add_argument("--pairs", nargs="*", help="restrict to these pair ids")
    parser.add_argument("--extension", action="store_true", help="run M4 baselines and ablations")
    parser.add_argument(
        "--seed", type=int, help="override the protocol seed for sampling and corruption"
    )
    parser.add_argument("--out", type=Path, help="output directory (evaluation/m4 for --extension)")
    parser.add_argument(
        "--predictions", action="store_true", help="also save ranked predictions per run"
    )
    args = parser.parse_args(argv)

    results = run(
        protocol_path=args.protocol,
        registry_path=args.registry,
        schema_dir=args.schema_dir,
        modes=args.modes,
        datasets=args.datasets,
        pairs=args.pairs,
        out_dir=args.out,
        extension=args.extension,
        seed=args.seed,
        save_predictions=args.predictions,
    )
    for mode, frame in results.items():
        print(f"\n=== {mode}: recovery@1 by level ===")
        print(summary(frame).to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
