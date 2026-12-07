#!/usr/bin/env python3
"""Compare an interval-mean reference hydrograph with a storm2flow result.

This is deliberately independent of storm2flow internals. It refuses incomplete
or point-observation manifests and reports peak, volume, and peak-time errors
separately.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

GRID_TOLERANCE = 1e-9

REQUIRED = (
    "flow_semantics",
    "time_step_h",
    "expected_peak_mean_flow_m3s",
    "expected_peak_interval_start_h",
    "expected_volume_m3",
)


def read_hydrograph(path: Path) -> list[tuple[float, float, float]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    required = {"start_time_h", "end_time_h", "mean_flow_m3s"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError(f"{path}: required columns are {sorted(required)}")
    values = []
    for row in rows:
        start, end, flow = (
            float(row["start_time_h"]),
            float(row["end_time_h"]),
            float(row["mean_flow_m3s"]),
        )
        if not all(math.isfinite(v) for v in (start, end, flow)):
            raise ValueError(f"{path}: non-finite value")
        if end <= start or flow < 0:
            raise ValueError(f"{path}: invalid interval or negative flow")
        if values and abs(start - values[-1][1]) > GRID_TOLERANCE:
            raise ValueError(f"{path}: intervals are not contiguous")
        values.append((start, end, flow))
    widths = [end - start for start, end, _ in values]
    if any(abs(width - widths[0]) > GRID_TOLERANCE for width in widths[1:]):
        raise ValueError(f"{path}: interval widths are inconsistent")
    return values


def summarize(rows: list[tuple[float, float, float]]) -> dict[str, float]:
    peak = max(rows, key=lambda item: item[2])
    return {
        "peak_mean_flow_m3s": peak[2],
        "peak_interval_start_h": peak[0],
        "peak_interval_end_h": peak[1],
        "volume_m3": sum((end - start) * 3600 * flow for start, end, flow in rows),
    }


def validate_grid(reference_rows, model_rows, step_h: float) -> None:
    if len(reference_rows) != len(model_rows):
        raise ValueError("observed and modeled grids have different lengths")
    for reference, model in zip(reference_rows, model_rows):
        if any(abs(a - b) > GRID_TOLERANCE for a, b in zip(reference[:2], model[:2])):
            raise ValueError("observed and modeled grids do not align")
        if abs((reference[1] - reference[0]) - step_h) > GRID_TOLERANCE:
            raise ValueError("hydrograph interval does not match manifest time_step_h")


def validate_manifest(manifest: dict) -> None:
    missing = [name for name in REQUIRED if manifest.get(name) is None]
    if missing:
        raise ValueError("incomplete manifest: " + ", ".join(missing))
    if manifest["flow_semantics"] != "interval_mean":
        raise ValueError("flow_semantics must be interval_mean")
    if not math.isfinite(float(manifest["time_step_h"])) or float(manifest["time_step_h"]) <= 0:
        raise ValueError("time_step_h must be finite and positive")
    for name in REQUIRED[2:]:
        if not math.isfinite(float(manifest[name])):
            raise ValueError(f"{name} must be finite")
    for name in ("acceptance_peak_relative_error", "acceptance_volume_relative_error"):
        value = manifest.get(name)
        if value is None:
            raise ValueError(f"{name} must be explicit")
        if not math.isfinite(float(value)) or float(value) < 0:
            raise ValueError(f"{name} must be finite and non-negative")
    time_tolerance = manifest.get("acceptance_peak_time_error_h")
    if time_tolerance is not None and (
        not math.isfinite(float(time_tolerance)) or float(time_tolerance) < 0
    ):
        raise ValueError(
            "acceptance_peak_time_error_h must be finite and non-negative"
        )


def compare(manifest: dict, observed_path: Path, modeled_path: Path) -> dict:
    validate_manifest(manifest)
    reference_rows = read_hydrograph(observed_path)
    model_rows = read_hydrograph(modeled_path)
    validate_grid(reference_rows, model_rows, float(manifest["time_step_h"]))
    reference = summarize(reference_rows)
    model = summarize(model_rows)

    peak_error = (
        model["peak_mean_flow_m3s"] / reference["peak_mean_flow_m3s"] - 1
        if reference["peak_mean_flow_m3s"]
        else None
    )
    volume_error = (
        model["volume_m3"] / reference["volume_m3"] - 1
        if reference["volume_m3"]
        else None
    )
    peak_time_error = (
        model["peak_interval_start_h"] - reference["peak_interval_start_h"]
    )
    acceptance = {
        "peak_flow_pass": peak_error is not None
        and abs(peak_error) <= float(manifest["acceptance_peak_relative_error"]),
        "volume_pass": volume_error is not None
        and abs(volume_error) <= float(manifest["acceptance_volume_relative_error"]),
        "peak_time_pass": (
            None
            if manifest.get("acceptance_peak_time_error_h") is None
            else abs(peak_time_error)
            <= float(manifest["acceptance_peak_time_error_h"])
        ),
    }
    return {
        "manifest_expected": {name: manifest[name] for name in REQUIRED[2:]},
        "reference": reference,
        "model": model,
        "errors": {
            "peak_flow_relative_error": peak_error,
            "volume_relative_error": volume_error,
            "peak_time_error_h": peak_time_error,
        },
        "acceptance": acceptance,
        "passed": bool(
            acceptance["peak_flow_pass"]
            and acceptance["volume_pass"]
            and acceptance["peak_time_pass"] is not False
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--observed", type=Path, required=True)
    parser.add_argument("--modeled", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    result = compare(manifest, args.observed, args.modeled)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
