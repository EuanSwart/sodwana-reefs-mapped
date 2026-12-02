"""12 - Ingest the official reef drop sites (GPX) and the Coral Divers reef-guide slates for the site.

Inputs
  --gpx      GPX of official drop sites (EPSG:4326 lat/lon waypoints). Default:
             data/reef_guide/sodwana_reef_drop_sites.gpx (copy of the "Sodwana Reef Co-ordinates
             2025-03-08" cleanup export).
  --slates   directory holding slates_part*.json: hand transcription of the 33 information slates in
             DigitalReefGuide/"Sodwana Bay Reef Guide.pdf" (Coral Divers briefing booklet).
  --aoi      config/aoi.geojson (drops outside the AOI are kept but flagged in_aoi=false).

Outputs (EPSG:4326)
  site/data/drop_sites_4326.geojson   one Point per GPX waypoint, depth NEGATIVE metres, `guide`
                                      = list of matching slate ids ([] = no slate yet).
  site/data/reef_guide.json           {slates: {id: {...}}, aliases: [[pattern, [ids]], ...]} -
                                      the app matches any site name against `aliases`.

Matching is by NAME only (the slates are schematic, not georeferenced). Ambiguous names that the
booklet splits into two slates (e.g. "Stringer" = Little + Big Stringer) list both ids.
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NS = {"g": "http://www.topografix.com/GPX/1/1"}

# slate id -> (display name, level) ; levels from the booklet's own index (DigitalReefGuide/src/app.js)
SLATES = {
    "overview": ("Sodwana overview", "Area"), "two-mile": ("2 Mile", "Area"),
    "two-buoy": ("Two Buoy", "OW"), "four-buoy": ("Four Buoy", "OW"), "seven-mile": ("7 Mile", "AOW"),
    "nine-mile": ("9 Mile", "AOW"), "antons": ("Antons", "OW"), "arches": ("Arches", "OW"),
    "bikini": ("Bikini", "AOW"), "caves-overhangs": ("Caves & Overhangs", "OW"),
    "coral-gardens": ("Coral Gardens", "OW"), "deep-sponge": ("Deep Sponge", "AOW"),
    "garden-route": ("Garden Route", "OW"), "gotham": ("Gotham", "Deep Spec"),
    "hopscotch": ("Hopscotch", "AOW"), "hotspot": ("Hotspot", "AOW"), "lettuce": ("Lettuce", "AOW"),
    "mellow-yellow": ("Mellow Yellow", "OW"), "mushroom-rocks": ("Mushroom Rocks", "AOW"),
    "northern-chain": ("Northern Chain", "OW"), "pinnacles": ("Pinnacles", "OW"),
    "pothole": ("Pothole", "AOW"), "quarter-mile": ("Quarter Mile", "OW"), "ramseys": ("Ramseys", "OW"),
    "big-ribbon": ("Big Ribbon", "OW"), "little-ribbon": ("Little Ribbon", "OW"),
    "roonies": ("Roonies", "AOW"), "simons-cave": ("Simon's Cave", "OW"),
    "snappers-college": ("Snappers College", "AOW"), "southern-chain": ("Southern Chain", "OW"),
    "big-stringer": ("Big Stringer", "OW"), "little-stringer": ("Little Stringer", "OW"),
    "waynes-world": ("Wayne's World", "OW"),
}

# (regex on the normalised name, slate ids). First match wins; order specific -> general.
# Normalised = lowercase, apostrophes dropped, other punctuation -> space, collapsed.
ALIASES: list[tuple[str, list[str]]] = [
    (r"\b(1 4|quarter) mile\b", ["quarter-mile"]),
    (r"\bhop ?scotch\b", ["hopscotch"]),
    (r"\bmellow yellow\b", ["mellow-yellow"]),
    (r"\bbikini\b", ["bikini"]),
    (r"\b(2|two) buoy\b", ["two-buoy"]),
    (r"\b(4|four) buoy\b", ["four-buoy"]),
    (r"\bantons?\b", ["antons"]),
    (r"\barches\b", ["arches"]),
    (r"^simons?( cave)?$", ["simons-cave"]),
    (r"^caves?( overhangs?| north)?$", ["caves-overhangs"]),
    (r"\bcaves (and )?overhangs\b", ["caves-overhangs"]),
    (r"\bcoral gardens?\b", ["coral-gardens"]),
    (r"\bhot ?spots?\b", ["hotspot"]),
    (r"^(s|south|southern) chain\b", ["southern-chain"]),
    (r"^(n|north|northern) chain\b", ["northern-chain"]),
    (r"^chain$", ["northern-chain"]),
    (r"\bpinnacles?( block| south| north)?$", ["pinnacles"]),
    (r"\bwaynes? world\b", ["waynes-world"]),
    (r"\bdeep sponge\b", ["deep-sponge"]),
    (r"^grave$", ["deep-sponge"]),          # memorial grave stone of Riaan Bower is on Deep Sponge
    (r"\broonies\b", ["roonies"]),
    (r"^little stringer\b", ["little-stringer"]),
    (r"^big stringer\b", ["big-stringer"]),
    (r"\bstringer\b", ["little-stringer", "big-stringer"]),
    (r"^little ribbon\b", ["little-ribbon"]),
    (r"^big ribbon\b", ["big-ribbon"]),
    (r"\bribbon\b", ["little-ribbon", "big-ribbon"]),
    (r"\blettuce\b", ["lettuce"]),
    (r"\bgotham\b", ["gotham"]),
    (r"\bpot ?hole\b", ["pothole"]),
    (r"\bmushroom rocks?\b", ["mushroom-rocks"]),
    (r"\bgarden route\b", ["garden-route"]),
    (r"\bsnappers? college\b", ["snappers-college"]),
    (r"\bramseys?\b", ["ramseys"]),
    (r"\b(7|seven) ?mile\b", ["seven-mile"]),
    (r"\b(9|nine) ?mile\b", ["nine-mile"]),
    (r"\b(green )?tree$", ["nine-mile"]),   # Green Tree Coral is 9 Mile's landmark
    (r"^(2|two) mile$", ["two-mile"]),
]
# Drops inside these GPX zones that match nothing else belong to a reef the slate covers whole.
ZONE_FALLBACK = {"7 Mile": ["seven-mile"], "9 Mile": ["nine-mile"]}


def norm(name: str) -> str:
    s = name.lower().replace("'", "").replace("’", "")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def strip_zone(n: str) -> str:
    """Normalised name without a leading "<N> mile " zone prefix."""
    return re.sub(r"^(\d+|1 4) mile ", "", n)


def match(name: str) -> list[str]:
    """Slate ids for a site name. Also tries the name without a leading "<N> Mile - " zone prefix,
    so Euan's "2 Mile - Northern Chain" style names match like "Northern Chain"."""
    n = norm(name)
    for cand in (n, strip_zone(n)):
        for pat, ids in ALIASES:
            if re.search(pat, cand):
                return ids
    return []


def load_renames(path: Path, pts: list[tuple[float, float, str]], tol_m: float) -> dict[int, str]:
    """Euan's renamed copy of the drop list (GeoJSON or GPX, EPSG:4326, same positions as the GPX).
    One-to-one nearest match within tol_m metres; where several GPX drops share a position the new
    name goes to the one whose old name is most similar. Returns {gpx index: new name}."""
    if path.suffix.lower() == ".gpx":
        r = ET.parse(path).getroot()
        src = [(float(w.get("lat")), float(w.get("lon")), (w.findtext("g:name", default="", namespaces=NS) or "").strip())
               for w in r.findall("g:wpt", NS)]
    else:
        src = [(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0], str(f["properties"].get("name", "")).strip())
               for f in json.loads(path.read_text(encoding="utf-8"))["features"]]
    coslat = math.cos(math.radians(27.5))
    pairs = []
    for j, (la, lo, nm) in enumerate(src):
        for i, (pla, plo, old) in enumerate(pts):
            d = math.hypot((la - pla) * 111320, (lo - plo) * 111320 * coslat)
            if d <= tol_m and nm:
                sim = difflib.SequenceMatcher(None, strip_zone(norm(old)), strip_zone(norm(nm))).ratio()
                pairs.append((round(d, 1), -sim, i, j))
    out: dict[int, str] = {}
    used: set[int] = set()
    for _d, _sim, i, j in sorted(pairs):
        if i in out or j in used:
            continue
        out[i] = re.sub(r"\s+", " ", src[j][2])
        used.add(j)
    return out


def parse_desc(desc: str) -> dict:
    out: dict = {}
    for part in [p.strip() for p in (desc or "").split(";") if p.strip()]:
        if ":" in part:
            k, v = part.split(":", 1)
            out.setdefault(k.strip().lower(), v.strip())
        else:
            out.setdefault("notes", part)
    return out


def depth_neg(s: str | None) -> tuple[float | None, float | None]:
    """'22 m' -> (-22,-22); '38-46 m' -> (-38,-46). Depths are NEGATIVE metres."""
    if not s:
        return None, None
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", s)]
    if not nums:
        return None, None
    return -min(nums), -max(nums)


def in_aoi(lon: float, lat: float, aoi_path: Path) -> bool:
    gj = json.loads(aoi_path.read_text(encoding="utf-8"))
    geom = gj["features"][0]["geometry"] if gj.get("type") == "FeatureCollection" else gj.get("geometry", gj)
    ring = geom["coordinates"][0] if geom["type"] == "Polygon" else geom["coordinates"][0][0]
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return min(xs) <= lon <= max(xs) and min(ys) <= lat <= max(ys)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gpx", type=Path, default=ROOT / "data/reef_guide/sodwana_reef_drop_sites.gpx")
    ap.add_argument("--slates", type=Path, default=ROOT / "data/reef_guide")
    ap.add_argument("--aoi", type=Path, default=ROOT / "config/aoi.geojson")
    ap.add_argument("--params", type=Path, default=ROOT / "config/params.yaml", help="unused; pipeline convention")
    ap.add_argument("--out-sites", type=Path, default=ROOT / "site/data/drop_sites_4326.geojson")
    ap.add_argument("--names", type=Path, default=ROOT / "data/reef_guide/drop_site_names_2026-07-25.geojson",
                    help="Euan's renamed copy of the drop list (GeoJSON/GPX at the same positions); "
                         "matched by position within 2 m. Pass a missing path to skip.")
    ap.add_argument("--out-guide", type=Path, default=ROOT / "site/data/reef_guide.json")
    a = ap.parse_args()

    # names renamed on the site (info panel -> "Download renamed sites" -> dropped into site/data/)
    # survive a re-run: keep any existing `name` that differs from the GPX name for the same id
    kept: dict[str, str] = {}
    if a.out_sites.exists():
        for f in json.loads(a.out_sites.read_text(encoding="utf-8")).get("features", []):
            q = f.get("properties", {})
            if q.get("id") and q.get("name") and q.get("name") != q.get("orig_name"):
                kept[q["id"]] = q["name"]

    root = ET.parse(a.gpx).getroot()
    wpts = root.findall("g:wpt", NS)
    renames = load_renames(a.names, [(float(w.get("lat")), float(w.get("lon")), w.findtext("g:name", default="", namespaces=NS) or "") for w in wpts], 2.0) if a.names.exists() else {}
    feats = []
    for i, w in enumerate(wpts, 1):
        lat, lon = float(w.get("lat")), float(w.get("lon"))
        name = (w.findtext("g:name", default="", namespaces=NS) or "").strip()
        meta = parse_desc(w.findtext("g:desc", default="", namespaces=NS) or "")
        zone = meta.get("zone", "")
        dmin, dmax = depth_neg(meta.get("depth"))
        # display name: renamed on the site (kept) > Euan's renamed list > GPX name
        shown = kept.get(f"drop-{i:03d}") or renames.get(i - 1) or name
        by_name = match(shown) or match(name)
        guide = by_name or ZONE_FALLBACK.get(zone, [])
        notes = meta.get("notes") or ""
        notes = notes.replace("�", "'")
        feats.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
            "properties": {
                "id": f"drop-{i:03d}", "name": shown, "orig_name": name, "zone": zone,
                "depth_min_m": dmin, "depth_max_m": dmax, "notes": notes,
                "guide": guide, "guide_match": ("name" if by_name else ("zone" if guide else "none")),
                "in_aoi": in_aoi(lon, lat, a.aoi),
                "source": "Sodwana Reef Co-ordinates 2025-03-08 (official drop list, GPX export)",
            },
        })
        assert dmax is None or dmax <= 0, f"positive depth on {name}"

    slates: dict = {}
    for p in sorted(a.slates.glob("slates_part*.json")):
        slates.update(json.loads(p.read_text(encoding="utf-8")))
    missing = set(SLATES) - set(slates)
    assert not missing, f"slates missing transcription: {sorted(missing)}"
    guide = {"source": "Coral Divers Sodwana Bay reef briefing slates (Sodwana Bay Reef Guide.pdf), transcribed 2026-11-30",
             "slates": {k: {"name": SLATES[k][0], "level": SLATES[k][1], **slates[k]} for k in SLATES},
             "aliases": [[p, ids] for p, ids in ALIASES]}

    a.out_sites.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False, indent=1), encoding="utf-8")
    a.out_guide.write_text(json.dumps(guide, ensure_ascii=False, indent=1), encoding="utf-8")
    n_match = sum(1 for f in feats if f["properties"]["guide"])
    print(f"{len(feats)} drop sites -> {a.out_sites} ({n_match} with a slate, {len(feats) - n_match} without)")
    print(f"{len(renames)} names taken from {a.names.name}" if renames else "no renamed list applied")
    if kept:
        print(f"kept {len(kept)} renamed drop-site name(s) from the existing output")
    print(f"{len(guide['slates'])} slates -> {a.out_guide}")
    for f in feats:
        p = f["properties"]
        print(f"  {p['name']:<28} {p['zone']:<12} {','.join(p['guide']) or '-':<32} {p['guide_match']}")


if __name__ == "__main__":
    main()
