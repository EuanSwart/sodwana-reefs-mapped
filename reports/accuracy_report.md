# Accuracy report

DEM: `sodwana_fused_10m_4326.tif`

| depth band (m) | n | RMSE (m) | MAE (m) |
|---|---|---|---|
| 0–5 | 1641 | 1.54 | 0.85 |
| 5–10 | 662 | 1.04 | 0.75 |
| 10–15 | 195 | 1.79 | 1.04 |
| 15–20 | 112 | 3.82 | 2.00 |
| 20–25 | 50 | 4.76 | 4.53 |
| 25–30 | 4 | 7.58 | 7.54 |

## Gate windows (vs held-out ATL24)
- 0–15 m: RMSE 1.45 m (cap 1.5)
- 15–25 m: RMSE 4.14 m (cap 2.5)

_Euan's GPS points are validation only and never trained on. Where data is absent, values read N/A rather than being interpolated._
