# Additional depth & reef data sources for the Sodwana map

Scope note: the fusion pipeline is designed so *any* of these can be dropped in without rework.
A GeoTIFF goes in `data/priority/` (highest priority, auto-fused by `05`); point soundings go in a
`lon,lat,depth_m` CSV wired as the `dewet_compton` tier; polygons/contours are ingested like the CGS
data in `09`. Partial-AOI coverage is fine — first-write-wins fusion just uses each source where it
exists. Depths are negative metres everywhere.

## Already integrated this session
- **CGS Maputaland Marine Geoscience 2005** (Council for Geoscience) — seafloor substrate polygons
  (Reef / Prominent / Scattered Reef, Coarse Shelly Sediment, Sand) + real depth isobaths (0 to −95 m).
  Now drives the geology + isobath overlays and prospect corroboration; isobaths fill deep gaps.
  Re-pullable from the CGS ArcGIS FeatureServer (see `pipeline/09` / `updated_map/update.py`).
- **ICESat-2 ATL24** lidar and **Sentinel-2 SDB** — the core depth model.
- **Your Garmin dive-log clusters** — 36 named sites as verified markers + depth-range context.

## High-value upgrades to pursue (ranked)

### 1. ACEP / SAEON canyon multibeam  ★ best deep-water upgrade
Metre-scale multibeam of the Sodwana submarine canyons (Jesser, Wright, Diepgat, Chaka, Leadsman,
Leven, Mabibi, White Sands) exists from the African Coelacanth Ecosystem Programme surveys, processed
with the Council for Geoscience. It is **request-only** (not a public download). This is the single
biggest improvement available for the >30 m canyon heads the optical DEM cannot see.
- Request via SAEON / MIMS data portal (data.ocean.gov.za → request data), CGS, or ACEP.
- Drop any delivered GeoTIFF into `data/priority/` and rerun `05→07` — it becomes the top tier automatically.
- Covers the canyon heads/slopes, not the whole AOI — exactly what "partial coverage is fine" is for.

### 2. Allen Coral Atlas  ★ best shallow-reef-tops upgrade (keyless)
5 m benthic-habitat + geomorphic-zonation maps, plus bathymetry to ~10–15 m, over shallow coral reefs.
Free: download per-area with a free login at allencoralatlas.org, **or** pull keyless from Google
Earth Engine (`ACA/reef_habitat/v2_0`). Best over the shallow reef tops (Two-Mile, Quarter-Mile,
Red Sands). Use as: a benthic overlay, an independent QA cross-check of the SDB shallows, and a second
hard-bottom source to strengthen prospect corroboration (like the CGS substrate step). Verify Sodwana
falls in a mapped region first.

### 3. Your own boat sonar  ★ best DIY upgrade
A weekend logging a fishfinder / Garmin / Deeper / Navionics unit on dive-boat runs over Two-Mile,
Five-Mile and the 20–35 m reefs beats every satellite in exactly the band SDB fails (15–30 m). Export
NMEA/GPX → a `lon,lat,depth_m` CSV → wire as the point-sounding tier (`dewet_compton`). Tide-correct to
chart datum if possible. This is the highest-leverage thing *you* can do without waiting on anyone.

### 4. IHO DCDB crowdsourced bathymetry (keyless)
NOAA-hosted global archive of depth soundings logged by vessels; free CSV download via the DCDB Viewer.
Coverage off Sodwana is sparse but real — worth a look for any ski-boat/charter tracks, and you can
contribute your own via a Trusted Node / OpenCPN / Navionics logging. Feeds the same point-sounding tier.

## Lower-priority / reference
- **GEBCO 2024/2025** — already the coarse deep base (~450 m here; smooth fill only, never detail).
- **Published research bathymetry** — Ramsay, *Marine geology of the Sodwana Bay shelf*; Green et al.
  canyon studies; and the 2024 *Ocean Dynamics* paper "Refining the role of bathymetry… at Sodwana Bay"
  (check its supplementary data). These are mostly figures, not downloadable grids, but good ground-truth
  for canyon positions and shelf morphology.
- **Navionics SonarChart / community edits** — recreational sonar-derived contours over the reefs;
  viewable in-app but proprietary (not a bulk free download). Useful as a visual sanity check.
- **EMODnet Bathymetry** — excellent, but Europe-only; not applicable to South Africa.

## What each can and cannot do
- **Improve depth** (fuse into the DEM): canyon multibeam (deep), your sonar logs (15–30 m band),
  DCDB soundings (sparse), Allen Coral Atlas bathy (shallow QA).
- **Improve the reef / prospect model** (not depth): Allen Coral Atlas benthic classes and CGS substrate
  — two-source hard-bottom corroboration of prospect leads.
- **Context / QA only**: GEBCO, published figures, Navionics.

Sources: see the linked references in the session summary.

## Session 2026-07-09 addendum — new candidates checked (see reports/new_data_sources_evaluation_2026-07-09.md for full detail)

### New, worth pursuing
- **de Wet & Compton (2021) SA shelf bathymetry** — free 28 MB zip, no login, at
  johnscompton.com/maps/. This is the real source behind the `dewet_compton` fusion tier that's
  already wired in `config/params.yaml` but has never had a file. Download → `data/raw/dewet_compton_points.csv`
  (lon,lat,depth_m) → test with `reports/eval_scratch/rmse_against_holdout.py` before trusting it.
- **Copernicus Marine BATHYMETRY_GLO_PHY_COASTAL_L4_MY_016_001** — 100 m Sentinel-2 SDB, free
  account required. 3 of its 4 bands share our own optical-wall weakness; the `phy_wk`
  (wave-kinematics) band uses different physics and is the one worth testing past 15-20 m once
  Euan registers a free account. Coverage over Sodwana not yet confirmed either way.
- **OSM Overpass seamark depths** — keyless, but likely sparse off this coastline; quick manual
  check at overpass-turbo.eu worth doing, expect reference-tier value only.

### Reference only (not fusion candidates)
- UKZN integrated KZN bathymetric GIS (Young 2009 thesis) — coarser than what's already integrated;
  useful only as a bibliography of historical KZN surveys.

### Rejected
- NOAA ETOPO 2022 — same resolution class as already-integrated GEBCO/GMRT, redundant.
- SA Navy Hydrographic Office charts — commercial only, violates $0 budget.
- iSimangaliso Wetland Park downloads — visitor PDF maps only, no GIS data.

## Session 2026-07-10 addendum — alternative data TYPES beyond bathymetry surveys (not just more sources)

### ★★ Top new lead: S2Shores wave-kinematics bathymetry — different physics, runs on data we already have
`github.com/CNES/S2Shores` (CNES/LEGOS/SHOM, Apache-2.0, pip/conda-installable Python). Derives depth
from wave dispersion (celerity/wavelength via Radon-transform/FFT on paired Sentinel-2 frames), NOT
light penetration — a completely different signal than our optical SDB, so it doesn't share the same
failure mode. Runs directly on Sentinel-2 L1C `.SAFE` products (we already pull these), takes a
`--roi_file` geojson to clip to an AOI (our `config/aoi.geojson` works as-is), needs no login, no new
imagery, no paid tier. Just published in *Scientific Data* (Dec 2025) with a companion global 1 km
product: validated RMSE 2-5 m specifically in the 10-40 m band (our exact 15-25 m failure zone),
reaching up to 60 m in energetic coasts. Caveats: the published global grid is only 1 km resolution
(too coarse for reef-scale detail — would only help as a coarse cross-check/bias-correction reference,
same role Copernicus `phy_wk` was meant to play and failed at); running the actual S2Shores *toolbox*
ourselves on our own 10 m Sentinel-2 scenes could in principle do much better, but needs real testing
(wave signal must be visible in our specific scenes/swell conditions; not guaranteed to work at Sodwana,
which is a fairly sheltered/coral-fringed bay with limited long-swell penetration compared to open
energetic coasts like the paper's validation sites). Flagged as a bounded `sdb-modeler` iteration
candidate for a future session, same exit criteria as the accuracy loop (pass → wire in + document;
partial or no improvement → report honestly, discard or keep as reference only).

## Session 2026-07-10 addendum #2 — open-source PROCESSING tools (not new data, better use of what we have)

### ★★★ Top find: Bathymetrix-AI (github.com/Nasef2017/Bathymetrix-AI, Apache-2.0, Zenodo-citable)
A QGIS/Python toolkit that runs almost exactly our own stack — Sentinel-2 + ICESat-2 ATL24 via
`sliderule`/`icepyx` (same libraries we already use) — through a 4-phase pipeline: (1) sun-glint
removal (Hedley et al. 2005, the same standard reference our custom deglinting should be checked
against) + Otsu water masking + Stumpf log-ratio features; (2) RANSAC-based robust filtering of
ICESat-2 training photons (removes outliers before training, rather than trusting all ATL24 points
equally); (3) AutoML benchmark across 11 regression models (not just XGBoost) scored on R²/RMSE/wMAPE;
(4) **residual-based spatial stacking via k-NN** — interpolating the model's own prediction errors
and using them to correct the final depth map. Phase 4 is *exactly* the "residual kriging on top of
the existing SDB model" idea already recommended in `reports/ml_spline_fusion_feasibility_2026-07-09.md`
as a future bounded iteration — someone has already built and shipped it (v4.8, May 2026, 15 releases,
actively maintained). Pure pip-installable Python dependencies (`sliderule icepyx geopandas numpy
pandas rasterio scikit-learn scipy` etc.), no new data or cost. Worth a bounded trial: run its
pipeline (or port just the RANSAC-filter + residual-stacking phases into our own script 04/05) against
our held-out ATL24 tracks and compare honestly against the current 1.35 m / 4.90 m baseline.

### Other real, usable finds
- **ACOLITE** (`github.com/acolite/acolite`, RBINS, GPL-3.0) — the standard, widely-cited open-source
  atmospheric + sun-glint correction tool for Sentinel-2/Landsat over water (same Hedley et al. 2005
  glint algorithm Bathymetrix-AI cites). Could replace or validate our own custom deglinting step in
  script 03 with a peer-reviewed, actively maintained implementation instead of bespoke code.
- **PyKrige / GSTools / Verde** (GeoStat-Framework ecosystem, pure Python, mature, pip-installable) —
  proper variogram-based kriging/gridding libraries. Directly relevant to the CGS isobath interpolation
  problem already diagnosed as broken (`scipy.griddata` produced a spurious +28 m shift, see the
  2026-07-09 CGS isobath Gotcha) — a real geostatistical library is the textbook-correct fix, and the
  same library could implement the residual-correction idea in #1 above using an established,
  tested method instead of raw `RBFInterpolator`/`GaussianProcessRegressor`.
- **S2Shores** (already flagged 2026-07-10 earlier this session) — belongs in this same category:
  an open-source tool to process our existing Sentinel-2 imagery differently (wave kinematics),
  not a new data source.

### Reference only — already effectively superseded by what we use
- **C-SHELPh / OpenOceans++ / CoastNet / BathyPathFinder** (the individual ICESat-2 photon
  classifiers, some with standalone GitHub/PyPI packages e.g. `cshelph`) — important context: these
  are literally the same algorithms NASA's official ATL24 product already runs as an ensemble and
  reconciles into a consensus result (confirmed via the ATL24 ATBD and SlideRule docs). Running one
  of them standalone on raw ATL03 wouldn't obviously beat the official ensemble product we already
  pull; the only plausible upside is recovering a few extra marginal photons for QA, not a clear
  accuracy win. Lower priority than the four above.
- **SDB GUI, SDBCNN** (smaller individual GitHub repos for SDB via GUI / CNN) — real projects, but
  less mature and less matched to our exact stack than Bathymetrix-AI; not pursued further.
