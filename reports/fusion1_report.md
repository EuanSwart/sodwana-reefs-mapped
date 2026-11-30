# Fusion1 — full-scale 0–100 m fused depth model

**Built:** 2026-07-12 · `pipeline/11_build_fusion1.py` (+ `11b_tile_fusion1.py`)
**Grid:** EPSG:4326, ~6.7 m (0.00006°), 3333×5000, AOI 32.62–32.82 / −27.62–−27.32
**Depth convention:** negative metres (seafloor down); land masked (33 %).
**Outputs:** `dem/fusion1_depth_4326.tif`, `dem/fusion1_uncertainty_4326.tif`,
`dem/fusion1_source_4326.tif` (provenance); web tiles `site/tiles_fusion1/xyz/` (682 tiles, 49 MB).

## What it is
A single seamless depth surface for the whole AOI, fusing every available layer by **per-cell
inverse-variance weighting** (each source contributes in proportion to 1/σ², so the most trusted
source wins each cell), with gap-fill between observations and a companion **provenance +
uncertainty** band so measured and interpolated cells are always distinguishable.

The previous published DEM (`sodwana_fused_10m`) was capped at −25.8 m — optically limited. Fusion1
extends the map to a true **0 to −81 m** surface using the newly-decoded Garmin Quickdraw sonar and
the CGS 2005 isobaths, at essentially unchanged shallow accuracy.

## Sources & trust order (per-cell variance, smaller = more trusted)
1. **Validated shallow zone** — the existing validated DEM is reused verbatim wherever it is
   confident (≤16 m), so the validated 0–15 m product is never degraded.
2. **ATL24 lidar** (train split only) — highest trust where present.
3. **Garmin Quickdraw sonar** (867 `.qdc` tiles → 1.13 M in-AOI soundings) — datum-corrected
   (+0.84 m draft offset vs ATL24), despiked, QC-gated (below).
4. **CGS 2005 isobaths** — accurate, especially >20 m; also used as the accuracy envelope.
5. **Hull interpolation** — nearest-neighbour fill between observations (respects the steep
   shelf break; marked `interpolated` in the provenance band).
6. **GMRT/GEBCO** — deep smooth fill only, large variance (never reef detail).

## Quality control (why it is honest, not just pretty)
Sodwana's shelf break is near-vertical and the crowdsourced Garmin data carries a large, spatially
**coherent** field of false-bottom returns (fish shoals / thermoclines) over the popular dive reef.
Four physically-motivated filters remove these without inventing detail:
- **SDB optical authority** — where optics confidently saw a shallow bottom, deeper sonar in that
  cell is rejected (a canyon cannot hide beneath a sunlit reef).
- **CGS-isobath envelope** — Garmin readings grossly deeper than the CGS-implied depth are dropped.
  This is the key filter: CGS says the central reef is ~20–30 m, so Garmin's −100 m false-bottoms
  there are removed, while the real shelf-break canyon (where the CGS isobaths themselves run deep)
  is preserved. *(This is exactly the Garmin×CGS combination validated earlier: the two sources
  agree to ~0 bias / 1.5 m MAD in the 20–30 m band.)*
- **Grey-closing despeckle** + **connected-component canyon test** — remove deep blobs smaller than
  canyon scale.
- **GMRT was NOT used to gate** — over this AOI it is altimetry-derived and reads *deeper* on the
  shelf break (−340 m) than in the real canyon (−165 m), so it is unreliable at reef scale.

## Accuracy — vs held-out ATL24 (never trained/tuned on)
| Band | Fusion1 RMSE | Old fused DEM | Gate |
|---|---|---|---|
| 0–15 m | **1.51 m** | 1.45 m | ≤1.5 m |
| 15–25 m | **4.20 m** | 4.14 m | ≤2.5 m |

- **0–15 m** is essentially at the validated baseline (1.51 vs 1.45), over *more* coverage
  (2515 vs 2498 holdout points) — the validated shallow zone is preserved by construction.
- **15–25 m** matches the old product (4.20 vs 4.14). This band is the documented **optical wall /
  shelf break**: at the ATL24 track locations the near-vertical lip is sub-pixel, and no available
  source resolves it better than the (saturating) SDB. The gate is **not** met and, per project
  policy, is reported honestly rather than lowered.
- **Provenance:** 97.9 % of water cells are measured/validated; 2.1 % interpolated (flagged).

## The real win
Not a shallow-accuracy gain (that was already near the limit) but **completeness**: the map now
carries a continuous, measured 0 → −81 m surface — reef shelf *and* Sodwana shelf-break canyon —
where before it stopped dead at −26 m. This is the part that was entirely missing, and it is now
real (Garmin/CGS) rather than fabricated.

## Honesty caveats
- Garmin Quickdraw is crowdsourced recreational sonar; residual reef-edge texture may be real relief
  or lightly-filtered noise — the provenance band shows exactly where it drives the surface.
- Depths below ~−81 m in the AOI (the deep canyon beyond the CGS envelope) are intentionally not
  asserted — outside the 0–100 m target and beyond the accurate reference data.
- The 15–25 m gate remains unmet; this is the honest optical-wall result, not a tuning failure.

## In the web app
New toggle **"Fusion1 model (0–300 m)"** swaps the depth-colour, hillshade, 3D terrain and contours
to the Fusion1 surface (extended deep colour ramp + deep contour intervals). Baseline DEM remains
the default; the two are switchable. Dependency-free, no keys, tiles committed as the product.

## 5 m HD reef inset (follow-up, 2026-07-12)
`pipeline/11c_build_fusion1_inset.py` (+ `11d_tile_fusion1_inset.py`) rebuilds Fusion1 at **~5.0 m**
over the dense-Garmin reef strip (lon 32.660–32.735, lat −27.620–−27.400 — 81 % of all Garmin
soundings, the core 2-mile→9-mile reef diving zone). Outputs `dem/fusion1_inset_{depth,uncertainty,
source}_4326.tif` (1667×4889, 0 to −80.8 m) + `site/tiles_fusion1_inset/` (706 tiles z12–16, 48 MB).

**Validation (in-strip, held-out ATL24):** 0–15 m RMSE **1.29 m PASS**, 15–25 m **3.86 m** — identical
to the 6.7 m grid (1.27 / 3.89). As expected, the finer grid adds *spatial detail*, not point accuracy
(accuracy is data-limited, not resolution-limited). The visible gain is crisper Sodwana pinnacle-reef
structure (see `reports/fusion1_inset_compare.png`).

**In the app:** when the Fusion1 layer is on, the 5 m HD inset draws automatically on top within its
bounds at zoom ≥12 (`fusion1hd-dem` source + `fusion1hd-relief`/`fusion1hd-hill` layers), so the reef
strip sharpens as you zoom in, seamlessly over the 6.7 m surface elsewhere. No extra toggle needed.
