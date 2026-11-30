#!/usr/bin/env python3
"""Bounded sdb-modeler experiment (2026-07-10): port Bathymetrix-AI's two novel ideas
(github.com/Nasef2017/Bathymetrix-AI) on top of our existing SDB model and score them
HONESTLY against the untouched, by-track ATL24 holdout.

Ideas ported (see reports/data_sources.md 2026-07-10 addendum #2 for the source):
  Phase 2: RANSAC-filter the ATL24 TRAIN photons before fitting (drop noisy/erroneous
           training points via a robust linear fit) instead of trusting every photon.
  Phase 4: Residual-based spatial stacking -- fit a k-NN model on (lon,lat) -> residual
           (true - predicted) at TRAIN points, then use it to correct predictions
           elsewhere. This is exactly the "residual kriging on top of the SDB model"
           idea already recommended in ml_spline_fusion_feasibility_2026-07-09.md.

HARD RULES (same as pipeline/04_train_sdb.py):
  - Fits ONLY on data/raw/atl24_train.parquet (+ the k-NN residual corrector, also
    fit only on train points -- never on holdout).
  - Reads atl24_holdout.parquet ONLY to SCORE (same role as pipeline/validate.py and
    rmse_against_holdout.py), never to fit anything.
  - Never touches data/ground_truth/gps_points.csv.
  - Evaluated point-wise at holdout lon/lat (S2 reflectance sampled there), not via an
    intermediate raster -- faster, and numerically identical to what a raster+sample_gen
    round-trip would give since sampling is nearest/bilinear either way at these coords.

This is a READ-ONLY eval: it does not touch dem/sdb_10m.tif, pipeline/04_train_sdb.py,
or config/params.yaml. Wiring into the real pipeline is a separate decision made AFTER
reviewing this script's honest output, per the project's bounded-iteration convention
(same pattern as the Copernicus phy_wk and CGS-isobath-gridding experiments).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.sample import sample_gen
from sklearn.linear_model import LinearRegression, RANSACRegressor
from sklearn.neighbors import KNeighborsRegressor
import xgboost as xgb

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
from _common import load_params  # noqa: E402

RAW = ROOT / "data" / "raw"
TRAIN_PATH = RAW / "atl24_train.parquet"
HOLDOUT_PATH = RAW / "atl24_holdout.parquet"
S2_PATH = RAW / "s2_composite_10m_4326.tif"

GATE_0_15_M = 1.5
GATE_15_25_M = 2.5


def build_features(refl: dict) -> dict:
    """Identical to pipeline/04_train_sdb.py's build_features (duplicated -- 04's
    module name starts with a digit so it can't be `import`ed directly; kept in sync
    by hand, matches the docstring reference exactly)."""
    eps = 1e-6
    ln = {b: np.log(np.clip(refl[b], eps, None)) for b in ["B1", "B2", "B3", "B4"]}
    return {
        "ln_B1": ln["B1"], "ln_B2": ln["B2"], "ln_B3": ln["B3"], "ln_B4": ln["B4"],
        "B8": refl["B8"],
        "ratio_B2_B3": ln["B2"] / (ln["B3"] + eps),
        "ratio_B2_B4": ln["B2"] / (ln["B4"] + eps),
    }


def stumpf_baseline(refl: dict) -> np.ndarray:
    eps = 1e-6
    return np.log(np.clip(refl["B2"], eps, None)) / np.log(np.clip(refl["B3"], eps, None) + eps)


def sample_reflectance(lons, lats, band_names) -> dict:
    with rasterio.open(S2_PATH) as src:
        band_idx = {name: i + 1 for i, name in enumerate(band_names)}
        samples = np.array(list(sample_gen(src, list(zip(lons, lats)))))
    return {b: samples[:, band_idx[b] - 1].astype(float) for b in band_idx}


def rmse_by_gate(pred: np.ndarray, obs: np.ndarray, label: str) -> dict:
    depth_abs = np.abs(obs)
    out = {}
    print(f"\n--- {label} ---")
    for lo, hi, gate in [(0, 15, GATE_0_15_M), (15, 25, GATE_15_25_M)]:
        m = (depth_abs >= lo) & (depth_abs < hi) & np.isfinite(pred) & np.isfinite(obs)
        if m.sum() == 0:
            print(f"  {lo}-{hi} m: n=0")
            continue
        err = pred[m] - obs[m]
        rmse = float(np.sqrt(np.mean(err ** 2)))
        bias = float(np.mean(err))
        verdict = "PASS" if rmse <= gate else "FAIL"
        print(f"  {lo}-{hi} m: n={m.sum():4d}  RMSE={rmse:5.2f} m  bias={bias:+5.2f} m  "
              f"(gate {gate} m) -> {verdict}")
        out[(lo, hi)] = rmse
    return out


def main() -> int:
    params = load_params()
    feat_names = params["sdb"]["features"]
    band_names = params["sentinel2"]["bands"]
    xgb_p = params["sdb"]["xgboost"]

    if not TRAIN_PATH.exists() or not HOLDOUT_PATH.exists() or not S2_PATH.exists():
        print("Missing required inputs (atl24_train/holdout.parquet, s2 composite). "
              "Run pipeline 02/03 first.")
        return 1

    tr = pd.read_parquet(TRAIN_PATH)
    ho = pd.read_parquet(HOLDOUT_PATH)
    print(f"train photons={len(tr)} tracks={tr['track'].nunique()}  "
          f"holdout photons={len(ho)} tracks={ho['track'].nunique()} (disjoint by track)")
    assert set(tr["track"]) & set(ho["track"]) == set(), "train/holdout track leakage!"

    refl_tr = sample_reflectance(tr["lon"], tr["lat"], band_names)
    refl_ho = sample_reflectance(ho["lon"], ho["lat"], band_names)

    feats_tr = build_features(refl_tr)
    feats_tr["x"] = tr["lon"].to_numpy()
    feats_tr["y"] = tr["lat"].to_numpy()
    X_tr = pd.DataFrame(feats_tr)[feat_names]
    y_tr = tr["depth_m"].to_numpy()
    ok_tr = np.isfinite(X_tr.to_numpy()).all(axis=1) & np.isfinite(y_tr)
    X_tr, y_tr = X_tr[ok_tr].reset_index(drop=True), y_tr[ok_tr]
    lon_tr = tr["lon"].to_numpy()[ok_tr]
    lat_tr = tr["lat"].to_numpy()[ok_tr]

    feats_ho = build_features(refl_ho)
    feats_ho["x"] = ho["lon"].to_numpy()
    feats_ho["y"] = ho["lat"].to_numpy()
    X_ho = pd.DataFrame(feats_ho)[feat_names]
    y_ho = ho["depth_m"].to_numpy()
    ok_ho = np.isfinite(X_ho.to_numpy()).all(axis=1) & np.isfinite(y_ho)
    X_ho, y_ho = X_ho[ok_ho].reset_index(drop=True), y_ho[ok_ho]

    # ---- Baseline: exact re-implementation of pipeline/04's current model ----
    model_base = xgb.XGBRegressor(
        n_estimators=xgb_p["n_estimators"], max_depth=xgb_p["max_depth"],
        learning_rate=xgb_p["learning_rate"], subsample=xgb_p["subsample"],
        colsample_bytree=xgb_p["colsample_bytree"], reg_lambda=xgb_p["reg_lambda"],
        objective="reg:squarederror", n_jobs=-1,
    ).fit(X_tr, y_tr)
    pred_base_ho = model_base.predict(X_ho)
    base_gates = rmse_by_gate(pred_base_ho, y_ho, "BASELINE (re-implementation of pipeline/04, sanity check vs known 1.35/4.90)")

    # ---- Phase 2: RANSAC-filter train photons on the Stumpf log-ratio ----
    stumpf_tr = stumpf_baseline(refl_tr)[ok_tr].reshape(-1, 1)
    ransac = RANSACRegressor(LinearRegression(), random_state=params["sdb"]["split_seed"])
    ransac.fit(stumpf_tr, y_tr)
    inlier_mask = ransac.inlier_mask_
    n_dropped = int((~inlier_mask).sum())
    print(f"\nRANSAC: dropped {n_dropped}/{len(y_tr)} train photons as outliers "
          f"({100 * n_dropped / len(y_tr):.1f}%)")

    model_ransac = xgb.XGBRegressor(
        n_estimators=xgb_p["n_estimators"], max_depth=xgb_p["max_depth"],
        learning_rate=xgb_p["learning_rate"], subsample=xgb_p["subsample"],
        colsample_bytree=xgb_p["colsample_bytree"], reg_lambda=xgb_p["reg_lambda"],
        objective="reg:squarederror", n_jobs=-1,
    ).fit(X_tr[inlier_mask], y_tr[inlier_mask])
    pred_ransac_ho = model_ransac.predict(X_ho)
    ransac_gates = rmse_by_gate(pred_ransac_ho, y_ho, "RANSAC-FILTERED training points only")

    # ---- Phase 4: k-NN residual spatial stacking on top of the BASELINE model ----
    # Fit correction using TRAIN points only: residual = true - predicted at train locations.
    pred_base_tr = model_base.predict(X_tr)
    resid_tr = y_tr - pred_base_tr
    for k in (5, 8, 15):
        knn = KNeighborsRegressor(n_neighbors=k, weights="distance")
        knn.fit(np.column_stack([lon_tr, lat_tr]), resid_tr)
        resid_ho = knn.predict(np.column_stack([ho["lon"].to_numpy()[ok_ho],
                                                  ho["lat"].to_numpy()[ok_ho]]))
        pred_corrected_ho = pred_base_ho + resid_ho
        rmse_by_gate(pred_corrected_ho, y_ho,
                     f"RESIDUAL-CORRECTED (baseline + k-NN residual, k={k})")

    # ---- Combined: RANSAC-filtered model + residual correction fit on the same inliers ----
    pred_ransac_tr = model_ransac.predict(X_tr[inlier_mask])
    resid_tr2 = y_tr[inlier_mask] - pred_ransac_tr
    knn2 = KNeighborsRegressor(n_neighbors=8, weights="distance")
    knn2.fit(np.column_stack([lon_tr[inlier_mask], lat_tr[inlier_mask]]), resid_tr2)
    resid_ho2 = knn2.predict(np.column_stack([ho["lon"].to_numpy()[ok_ho],
                                               ho["lat"].to_numpy()[ok_ho]]))
    pred_combined_ho = pred_ransac_ho + resid_ho2
    rmse_by_gate(pred_combined_ho, y_ho, "COMBINED (RANSAC-filtered + k-NN residual, k=8)")

    print("\nDone. This script writes nothing -- decide keep/discard from the numbers above, "
          "then wire the winner (if any) into pipeline/04_train_sdb.py behind a config flag, "
          "same pattern as the Copernicus phy_wk experiment.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
