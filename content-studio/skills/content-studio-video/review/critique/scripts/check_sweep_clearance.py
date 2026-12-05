"""Conservatively test a rotating part's full swept disc against scene planes."""

import argparse
import hashlib
import json
import math
from pathlib import Path


def vector(value, label):
    if not isinstance(value, list) or len(value) != 3 or any(
        type(number) not in (int, float) or not math.isfinite(number) for number in value
    ):
        raise ValueError(f"{label} must contain three finite numbers")
    return value


def norm(value, label):
    size = math.sqrt(sum(number * number for number in value))
    if size <= 0:
        raise ValueError(f"{label} must not be zero")
    return [number / size for number in value]


def score_check(check):
    name = check["id"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Each clearance check needs an id")
    pivot = vector(check["pivot"], f"{name}.pivot")
    axis = norm(vector(check["axis"], f"{name}.axis"), f"{name}.axis")
    plane = check["plane"]
    normal = norm(vector(plane["normal"], f"{name}.plane.normal"), f"{name}.plane.normal")
    offset = plane["offset"]
    radius = check["radius"]
    axial_half_extent = check["axial_half_extent"]
    margin = check["margin"]
    if any(type(value) not in (int, float) or not math.isfinite(value)
           for value in (offset, radius, axial_half_extent, margin)):
        raise ValueError(f"{name}: offset, radius, axial extent and margin must be finite numbers")
    if radius <= 0 or axial_half_extent < 0 or margin < 0:
        raise ValueError(f"{name}: radius must be positive; axial extent and margin nonnegative")
    if check["side"] not in ("positive", "negative"):
        raise ValueError(f"{name}: side must be positive or negative")
    if not isinstance(check.get("geometry_evidence"), str) or not check["geometry_evidence"].strip():
        raise ValueError(f"{name}: trace the declared radius to the actual geometry")
    # Bound both the rotating disc and its finite thickness along the axis.
    alignment = sum(a * b for a, b in zip(axis, normal))
    extent = radius * math.sqrt(max(0, 1 - alignment * alignment)) + axial_half_extent * abs(alignment)
    signed = sum(a * b for a, b in zip(pivot, normal)) - offset
    clearance = (signed if check["side"] == "positive" else -signed) - extent
    return {"id": name, "clearance": round(clearance, 6), "required_margin": margin,
            "status": "pass" if clearance + 1e-9 >= margin else "review",
            "geometry_evidence": check["geometry_evidence"]}


def score_manifest(manifest):
    checks = manifest.get("checks")
    if not isinstance(checks, list) or not checks:
        raise ValueError("Supply a nonempty checks list")
    rows = [score_check(check) for check in checks]
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Clearance check ids must be unique")
    return {"status": "pass" if all(row["status"] == "pass" for row in rows) else "review",
            "checks": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = args.manifest.read_bytes()
    report = score_manifest(json.loads(raw))
    report["manifest_sha256"] = hashlib.sha256(raw).hexdigest()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['status']}: {len(report['checks'])} swept clearances checked")
    return 0 if report["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
