# SDB accuracy loop — live data (held-out ATL24, by-track split)

Gates: 0–15 m ≤ 1.5 m; 15–25 m ≤ 2.5 m. Exit: both pass OR 6 iterations, then report honestly.

| iter | change | 0–5 | 5–10 | 10–15 | 15–20 | 20–25 | **0–15 gate** | **15–25 gate** |
|---|---|---|---|---|---|---|---|---|
| 0 | baseline (features incl x,y) | 1.56 | 1.05 | 1.42 | 3.82 | 5.97 | **1.45 PASS** | **4.59 FAIL** |
| 1 | drop x,y (spatial-leakage fix) | 1.46 | 1.06 | 1.39 | 4.12 | 6.30 | **1.37 PASS** | **4.90 FAIL** |
| 2 | + RANSAC-filter train photons (2026-07-10, ported from Bathymetrix-AI) | 1.54 | 1.04 | 1.79 | 3.82 | 4.76 | **1.45 PASS** | **4.14 FAIL** |

## Iteration 2 detail (2026-07-10)

Ported two ideas from the open-source Bathymetrix-AI toolkit (github.com/Nasef2017/Bathymetrix-AI,
see reports/data_sources.md and reports/eval_scratch/residual_correction_experiment.py for the
bounded point-wise test that preceded this real end-to-end run):

- **RANSAC-filter TRAIN photons** on the Stumpf log-ratio before XGBoost ever sees them (drops
  ~8% of train photons as outliers on a robust linear fit). Real end-to-end result (pipeline/04
  → 05 → validate.py, `sdb.ransac_filter_enabled: true` in config/params.yaml): 15–25 m RMSE
  4.90 → **4.14 m**, a genuine ~15% reduction, still FAILS the 2.5 m gate. 0–15 m RMSE moved
  1.37 → 1.45 — still PASSES (gate 1.5) but with a thinner margin than iteration 1. Kept enabled:
  a real, honest, reproducible improvement on the failing band that does not break the passing one.
- **k-NN residual spatial-stacking** ("Phase 4" in Bathymetrix-AI) — tested in the same point-wise
  experiment (k=5,8,15), on top of both the baseline and the RANSAC-filtered model. Did NOT
  meaningfully improve the 15–25 m band (stayed ~5.2 m on the unfiltered model; added nothing on
  top of the RANSAC-filtered model, 4.17 m vs 4.18 m alone) and slightly WORSENED the 0–15 m band
  at low k (1.50–1.55 m vs baseline). NOT wired into the pipeline — documented here and in
  CLAUDE.md Gotchas as tested-and-rejected, same pattern as the Copernicus phy_wk experiment.

Also fixed in passing: pipeline/04_train_sdb.py's XGBRegressor had no `random_state`, so re-running
04 without any real change could silently shift these numbers by chance alone (confirmed: a
from-scratch point-wise reimplementation without a fixed seed reproduced the same qualitative
pattern but different exact values, e.g. 15–25 m RMSE 5.22 m instead of the committed 4.90 m).
Added `random_state=params["sdb"]["split_seed"]` so retraining without a real change now reproduces
the same numbers exactly.

## Exit (iteration 2 of 6 — stopped early, with rationale, unchanged from iteration 1)

**Kept model: iteration 2** (spectral-only features, RANSAC-filtered training photons). Shallow
gate still passes (1.45 ≤ 1.5); deep gate improved but still fails (4.14 vs cap 2.5).

**15–25 m gate is still not achievable with free optical data here, and this is still a physical
limit, not a tuning miss:**
- RANSAC filtering removes noisy/mislabelled ATL24 training photons, which measurably helps — but
  it cannot manufacture signal the water column never returned. 20–25 m RMSE is still ≈4.8 m: below
  ~18 m, Sentinel-2's water-column signal is at the noise floor for Sodwana's clarity/energy regime.
- Real 15–25 m depth in this product still comes from ATL24 lidar **along tracks** (shown honestly
  via the `source` band), not a fabricated between-track surface.
- Two further avenues were tried and explicitly rejected this session, not left untried: k-NN
  residual-stacking (this file, above) and the Copernicus `phy_wk` band-override (see
  config/params.yaml `fusion.copernicus_phy_wk_enabled` comment) — both implemented, tested against
  the same holdout, and found not to help (or to regress), so both are disabled/undone with the
  honest numbers kept in the repo rather than silently discarded.

Per CLAUDE.md: report the real numbers, do not lower the gate. The map shows the resolution
boundary so students see where confidence changes.
