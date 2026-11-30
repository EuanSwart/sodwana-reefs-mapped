"""Add / import / check Euan's GPS + depth ground-truth points (EPSG:4326, depths NEGATIVE metres).

VALIDATION ONLY: these points are never used to train, calibrate or tune anything. validate.py
reads them to report bias/RMSE of the DEM. This tool only makes entering them painless and safe.

Usage (from the repo root):
    python pipeline/add_ground_truth.py add                  # guided prompts, one point at a time
    python pipeline/add_ground_truth.py import my_points.csv # bulk: spreadsheet CSV (flexible headers)
    python pipeline/add_ground_truth.py import waypoints.gpx # bulk: GPS/chartplotter waypoints
    python pipeline/add_ground_truth.py check                # validate the whole file, list points

Coordinates accept decimal (-27.5305, 32.6905), pasted pairs ("-27.5305, 32.6905"), or
degrees-decimal-minutes / DMS ("27 31.83 S", "27°31'49.8\"S"). Depth accepts 14.2 or -14.2
(always stored negative). Rows marked "example - replace me" are dropped on the first real write.

Good ground truth = depth measured AT the GPS fix: shot-line/anchor drop (boat GPS at the buoy,
computer depth at the weight), or descending a fixed line. NOT a dive's max depth at the entry fix:
Sodwana drift dives move a median ~280 m between entry and exit, so that is not point truth.
Always record date+time so a tide correction can be applied.
"""
from __future__ import annotations

import argparse
import csv
import math
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import DEFAULT_AOI, load_aoi  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GT = ROOT / "data" / "ground_truth" / "gps_points.csv"
FIELDS = ["name", "lat", "lon", "depth_m", "datetime_local", "method", "tide_note", "notes"]
METHODS = ["shot_line", "anchor", "fixed_line", "computer_on_bottom", "other"]
HEADER = [
    "# Euan's ground-truth points. VALIDATION ONLY - never used to train/calibrate/tune.",
    "# depth_m is NEGATIVE metres (seafloor). datetime_local = when the depth was read (for tide correction).",
    "# method: " + " | ".join(METHODS) + ". Edit with: python pipeline/add_ground_truth.py add",
]
MIN_DEPTH, MAX_DEPTH = 0.3, 60.0       # plausible diver-measured depth range (m)
DUP_RADIUS_M = 5.0
ALIASES = {
    "name": ["name", "site", "label", "point", "waypoint"],
    "lat": ["lat", "latitude", "y"],
    "lon": ["lon", "lng", "long", "longitude", "x"],
    "depth_m": ["depth_m", "depth", "depth (m)", "depth_meters", "z"],
    "datetime_local": ["datetime_local", "datetime", "time", "date", "timestamp"],
    "method": ["method", "how"],
    "tide_note": ["tide_note", "tide"],
    "notes": ["notes", "note", "comment", "remarks", "desc", "description"],
}


# ---------- parsing ----------
def parse_coord(text: str, kind: str) -> float:
    """Parse decimal / DDM / DMS into signed decimal degrees (EPSG:4326)."""
    s = text.strip().upper().replace(",", ".") if text.count(",") == 1 and "." not in text else text.strip().upper()
    hemi = re.search(r"[NSEW]", s)
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", s)]
    if not nums:
        raise ValueError(f"no number in {text!r}")
    deg = abs(nums[0]) + (nums[1] / 60 if len(nums) > 1 else 0) + (nums[2] / 3600 if len(nums) > 2 else 0)
    neg = nums[0] < 0 or (hemi is not None and hemi.group() in "SW")
    if hemi is None and kind == "lat" and nums[0] > 0:
        neg = True  # Sodwana is in the southern hemisphere; a bare positive latitude is a typo
    return -deg if neg else deg


def parse_pair(text: str) -> tuple[float, float] | None:
    """'-27.53, 32.69' or '27 31.83 S 32 41.43 E' -> (lat, lon), else None."""
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*[,; ]\s*(-?\d+(?:\.\d+)?)\s*$", text)
    if m:
        return parse_coord(m.group(1), "lat"), parse_coord(m.group(2), "lon")
    m = re.match(r"^(.*?[NS])\s*,?\s*(.*?[EW])\s*$", text.strip().upper())
    if m:
        return parse_coord(m.group(1), "lat"), parse_coord(m.group(2), "lon")
    return None


def parse_depth(text: str) -> float:
    nums = re.findall(r"-?\d+(?:[.,]\d+)?", str(text))
    if not nums:
        raise ValueError(f"no depth in {text!r}")
    return -abs(float(nums[0].replace(",", ".")))


# ---------- file io ----------
def is_example(row: dict) -> bool:
    return any("example" in str(row.get(k, "")).lower() for k in ("tide_note", "notes", "name"))


def read_points() -> list[dict]:
    if not GT.exists():
        return []
    lines = [ln for ln in GT.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    return [{k: (r.get(k) or "") for k in FIELDS} for r in csv.DictReader(lines)]


def write_points(rows: list[dict]) -> None:
    real = [r for r in rows if not is_example(r)]
    GT.parent.mkdir(parents=True, exist_ok=True)
    with GT.open("w", encoding="utf-8", newline="") as f:  # in-place overwrite (mount-safe)
        f.write("\n".join(HEADER) + "\n")
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(real)


# ---------- validation ----------
def dist_m(a: dict, b: dict) -> float:
    la1, lo1, la2, lo2 = map(math.radians, map(float, (a["lat"], a["lon"], b["lat"], b["lon"])))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def problems(row: dict, others: list[dict], bbox) -> list[str]:
    out = []
    lon0, lat0, lon1, lat1 = bbox
    lat, lon, d = float(row["lat"]), float(row["lon"]), float(row["depth_m"])
    if not (lat0 <= lat <= lat1 and lon0 <= lon <= lon1):
        out.append(f"outside AOI ({lat:.5f}, {lon:.5f}) - check sign / lat-lon order")
    if d > 0:
        out.append("depth is positive (must be negative)")
    if not (MIN_DEPTH <= abs(d) <= MAX_DEPTH):
        out.append(f"depth {d} m outside plausible {MIN_DEPTH}-{MAX_DEPTH} m")
    if not row.get("datetime_local"):
        out.append("no date/time - tide correction impossible (warning)")
    for o in others:
        if o is not row and dist_m(row, o) < DUP_RADIUS_M:
            out.append(f"within {DUP_RADIUS_M:.0f} m of '{o['name']}' (duplicate?)")
    return out


def normalise(raw: dict) -> dict:
    row = {k: str(raw.get(k, "") or "").strip() for k in FIELDS}
    if not row["lon"] and (pair := parse_pair(row["lat"])):
        row["lat"], row["lon"] = map(str, pair)
    row["lat"] = f"{parse_coord(row['lat'], 'lat'):.7f}"
    row["lon"] = f"{parse_coord(row['lon'], 'lon'):.7f}"
    row["depth_m"] = f"{parse_depth(row['depth_m']):.2f}"
    if row["method"] and row["method"] not in METHODS:
        row["notes"] = (row["notes"] + f" method={row['method']}").strip()
        row["method"] = "other"
    return row


# ---------- commands ----------
def ask(prompt: str, default: str = "") -> str:
    v = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return v or default


def cmd_add(bbox) -> int:
    rows = read_points()
    print("Add ground-truth points. Leave name blank to finish.\n")
    while True:
        name = ask("Name (e.g. 'Two-Mile shot line 1')")
        if not name:
            break
        try:
            pos = ask("Position (paste 'lat, lon' or just lat)")
            pair = parse_pair(pos)
            lat, lon = pair if pair else (parse_coord(pos, "lat"), parse_coord(ask("Longitude"), "lon"))
            depth = parse_depth(ask("Depth in metres (14.2 or -14.2)"))
        except ValueError as e:
            print(f"  ! {e} - point not added\n")
            continue
        when = ask("Date + time depth was read", datetime.now().strftime("%Y-%m-%d %H:%M"))
        method = ask("Method " + "/".join(METHODS), "shot_line")
        row = normalise({"name": name, "lat": lat, "lon": lon, "depth_m": depth, "datetime_local": when,
                         "method": method, "tide_note": ask("Tide note (optional)"), "notes": ask("Notes (optional)")})
        issues = problems(row, rows, bbox)
        for i in issues:
            print(f"  ! {i}")
        hard = [i for i in issues if "warning" not in i and "duplicate" not in i]
        if hard and ask("Save anyway? y/N", "n").lower() != "y":
            print("  not saved\n")
            continue
        rows.append(row)
        write_points(rows)
        print(f"  saved: {row['name']} {row['lat']}, {row['lon']} {row['depth_m']} m\n")
    return cmd_check(bbox)


def _read_table(path: Path) -> list[dict]:
    if path.suffix.lower() == ".gpx":
        out = []
        for wpt in ET.parse(path).getroot().iter():
            if not wpt.tag.endswith("wpt"):
                continue
            kids = {c.tag.split("}")[-1]: (c.text or "") for c in wpt}
            depth = kids.get("depth") or (kids["ele"] if kids.get("ele", "").startswith("-") else "") \
                or kids.get("desc") or kids.get("cmt") or ""
            out.append({"name": kids.get("name", ""), "lat": wpt.get("lat"), "lon": wpt.get("lon"),
                        "depth_m": depth, "datetime_local": kids.get("time", ""), "notes": "imported from GPX"})
        return out
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(ln for ln in f if not ln.startswith("#"))
        cols = {c.lower().strip(): c for c in (reader.fieldnames or [])}
        mapping = {k: next((cols[a] for a in al if a in cols), None) for k, al in ALIASES.items()}
        if not mapping["lat"] or not mapping["depth_m"]:
            raise SystemExit(f"Could not find latitude/depth columns in {list(cols)}")
        return [{k: (r.get(c) if c else "") for k, c in mapping.items()} for r in reader]


def cmd_import(path: Path, bbox) -> int:
    rows = read_points()
    added = skipped = 0
    for i, raw in enumerate(_read_table(path), 1):
        try:
            row = normalise(raw)
        except ValueError as e:
            print(f"  row {i}: skipped ({e})")
            skipped += 1
            continue
        row["name"] = row["name"] or f"{path.stem}_{i}"
        hard = [p for p in problems(row, rows, bbox) if "warning" not in p and "duplicate" not in p]
        if hard:
            print(f"  row {i} '{row['name']}': skipped - {'; '.join(hard)}")
            skipped += 1
            continue
        rows.append(row)
        added += 1
    write_points(rows)
    print(f"Imported {added}, skipped {skipped} -> {GT.relative_to(ROOT)}\n")
    return cmd_check(bbox)


def cmd_check(bbox) -> int:
    rows = read_points()
    real = [r for r in rows if not is_example(r)]
    if len(real) < len(rows):
        print(f"NOTE: {len(rows) - len(real)} example row(s) still in the file (ignored by validate.py).")
    bad = 0
    for r in real:
        try:
            issues = problems(r, real, bbox)
        except ValueError as e:
            issues = [f"unparseable: {e}"]
        hard = [i for i in issues if "warning" not in i and "duplicate" not in i]
        bad += bool(hard)
        flag = "FIX " if hard else ("warn" if issues else " ok ")
        print(f"[{flag}] {r['name'][:30]:30} {r['lat']:>12} {r['lon']:>12} {r['depth_m']:>8} m  {r['method']:<18} "
              + "; ".join(issues))
    print(f"\n{len(real)} real point(s), {bad} with problems. Target: 20-30 spread across the reefs, 3-30 m deep.")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--aoi", default=str(DEFAULT_AOI), help="AOI geojson (single source of truth)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("add", help="guided entry, one point at a time")
    imp = sub.add_parser("import", help="bulk import a CSV (spreadsheet export) or GPX waypoints file")
    imp.add_argument("file", type=Path)
    sub.add_parser("check", help="validate and list all points")
    a = ap.parse_args()
    bbox = load_aoi(a.aoi).bbox
    if a.cmd == "add":
        return cmd_add(bbox)
    if a.cmd == "import":
        return cmd_import(a.file, bbox)
    return cmd_check(bbox)


if __name__ == "__main__":
    raise SystemExit(main())
