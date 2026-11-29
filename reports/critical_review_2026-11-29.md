# Critical Review & Implementation Plan — Sodwana Reefs Mapped

**Date:** 2026-11-29 · **Method:** orchestrator + two fresh-context subagents (`qa-validator` adversarial DEM audit; general-purpose site/deploy/dive-site audit), with the highest-stakes claims re-verified by hand. Supersedes the open items of `ProjectReview.md` (2026-07-11).

**Goal under review:** a live page with an accurate map of the reefs and dive sites, focused on depth and interpolation accuracy.

---

## 1. Verdict

The page is live and looks good, but the map it serves **does not meet the accuracy story it tells**:

| Claim on the site | What an adversarial re-run measured |
|---|---|
| 0–15 m RMSE 1.47 m — PASS | **1.95 m on all holdout points** (n=2481). 1.43 m only on the subset the DEM itself marks "confident" (`Fable2/pipeline/04_validate.py:83`) — and that confidence is computed from the DEM's own disagreement with SDB, so the model picks which points it is graded on. Excluded points: RMSE 11.1 m. |
| 15–25 m ~4.8 m, waived & hatched | **15.4 m on all points**; 5.15 m on confident subset. 40 % of 15–25 m holdout points read **"0 m"** on the shipped tiles. |
| Honest resolution boundary | 49 % of wet cells are IDW interpolation, 40 % SDB. 27 % of wet cells are >500 m from any real sounding, yet the reduced-confidence mask flags cells *near* data more often (69 %) than cells far from it (31 %) — inverted. |
| Clean surface | **Fabricated cliffs up to 314 m** where saturated SDB (~−15 m) fills canyon water beyond the IDW reach (verified: lon 32.7642, lat −27.4328, −328.4 m beside −14.2 m). 6,768 single-pixel steps >5 m. 8,966 enclosed nodata holes. |
| Independent check | Ground truth `gps_points.csv` is still 2 placeholder rows — 5 months after the July review flagged it as the #1 item. |

What is genuinely good and must be kept: no holdout leakage into fusion/training (verified, identical md5s across repos); depths correctly negative everywhere (0 positive wet cells); shipped tiles faithfully match the DEM (0.15 m RMS); payload 46 MB of a 300 MB budget; the honest-failure culture in `reports/`.

**Meta-finding:** the July 2026 review produced a correct plan that was mostly not executed (stubs in CLAUDE.md grew 26 → 36; ground truth, admin password, smoke test, hooks all unchanged). Instructions alone do not hold. **This plan therefore moves enforcement out of prose and into machinery** — CI gates, working hooks, tests — so a regression cannot ship regardless of which session or agent touches the repo.

---

## 2. Findings

Severity H = threatens the goal; M = will bite; L = hygiene.

### A. Depth & interpolation accuracy
- **A1 (H) Self-selected validation.** Gate scores only `uncertainty ≤ 2.5`; 293 holdout points on DEM nodata are silently dropped. Fix: gate on **all** holdout points over water; nodata-over-water counts as a miss; report confident-subset as a secondary row only.
- **A2 (H) Holdout is not spatially independent.** All 4 RGTs appear in train and holdout; median holdout→train distance 58.5 m; 48.5 % of 0–15 m holdout points within 50 m of a train photon. This flatters interpolated areas. Fix: **spatial block cross-validation** (e.g. 1 km blocks / whole RGTs held out) and **leave-one-source-out** (hold out Garmin tiles, score the surface built without them).
- **A3 (H) No error-vs-distance model.** Interpolation accuracy is never measured as a function of distance to data, so uncertainty and hatching are not grounded. Fix: from A2's CV, fit RMSE(distance, source, depth) and use it *as* the uncertainty raster and the hatch/mask rule.
- **A4 (H) SDB-over-canyon cliffs.** `Fable2/pipeline/03_fuse_dem.py:155-157` excludes SDB only within the 150 m IDW reach. Fix: exclude SDB wherever CGS/GMRT/Garmin trend says depth > `sdb.dense_max_depth_m`, and gate "no step > 20 m at a source boundary deeper than −30 m".
- **A5 (M) IDW is the wrong interpolator for half the map.** It gives no variance and creates bullseyes/seams (Garmin↔interp max 105 m). Fix: ordinary/universal kriging or GP on residuals vs a smooth trend (CGS+GMRT), which yields per-cell variance for A3 — the residual-kriging feasibility report already exists.
- **A6 (M) Garmin false-bottoms unguarded where CGS is absent** (99k soundings >500 m from CGS; 79k deeper than −40 m guarded by MAD only).
- **A7 (M) Ground truth placeholder.** Only Euan can fix this; ~20–30 anchor-drop GPS+depth fixes with tide time.

### B. The live product
- **B1 (H) Two live sites.** `euanswart.github.io/sodwana-reefs-mapped` (fuller) and `euanswart.github.io/sodwana-reef-map` (still serving the 32,768 m spike tiles). Two repos, two pipelines, two validators, two sets of agents/hooks.
- **B2 (H) Depth readout lies.** `site/app.js:267` accepts any value <5 m, so nodata/land reads "−0.0 m" and 15–25 m water reads 0 m; within ~150 m of shore it shows the nearest-fill invented depth. No ± shown anywhere.
- **B3 (H) Prospect leads are stale:** 54/100 sit on Fusion2 nodata (built from the retired SDB DEM); corrupted "�" in `confidence`.
- **B4 (M) Dive sites:** all 36 single-source (`garmin_dive_log`) yet 33 `verified:true`; 21/36 depth "ranges" are one dive's max; duplicate names; "Deep Blue" log −33 m vs DEM −51 m.
- **B5 (M) Privacy/security:** admin password = "sodwana" (unsalted sha256 in client JS); `dive_drop_sites_raw.json` (112 raw drops with remarks), `dive_entries.geojson`, `dive_site_editor.html` and all prospects are public by URL. A static site cannot hide anything it ships.
- **B6 (H) Deploy gate checks nearly nothing.** `smoke_site.py` passes while checking two strings in index.html, a deleted `style.json` (skipped silently) and the repo-root geojson, not `site/data`.

### C. Agentic machinery
- **C1 (H) All Fable hooks are dead.** They parse stdin with `jq`, which is not installed; verified by feeding the push gate a simulated `git push` → `jq: command not found` → gate skipped. The deployment gate has never blocked anything. Fable2's Python hooks (`.claude/hooks/*.py`) work.
- **C2 (H) The one hook that works is harmful:** the Stop hook appends an empty stub to CLAUDE.md every session (36 so far), burying the operating manual.
- **C3 (M) CLAUDE.md is ~550 lines, mostly journal;** corrupted fragments remain; the hook sketch in it is still the broken `$CLAUDE_TOOL_INPUT` version.
- **C4 (M) Agents drift from reality:** frontend-builder mandated to screenshot-test but has no browser tool; agent docs reference `style.json`/maplibre-contour that no longer exist; qa-validator cannot file tasks (no task tool), so findings evaporate.
- **C5 (M) No CI accuracy gate in Fable;** Pages deploys on smoke test alone. Fable2 has `ci.yml` (pytest) — the right pattern, wrong repo.

---

## 3. Root causes
1. **The validator is graded by the thing it validates** (confidence-filtered gate, location-correlated holdout). Accuracy numbers drifted optimistic without anyone lowering a gate.
2. **Interpolation was treated as fill, not as an estimate with error.** No distance model → no honest uncertainty → hatching that cannot be trusted.
3. **Two repos = every fact twice.** The fix to one (spike tiles) never reached the other.
4. **Rules lived in prose; enforcement silently no-oped.** Dead hooks, a smoke test that tests nothing, and a CI that doesn't run accuracy.

---

## 4. Implementation plan

Each phase: owner agent(s), concrete outputs, and an **exit gate enforced by CI**, then a fresh-context `qa-validator` review whose findings must be empty or explicitly deferred before the next phase.

### Phase 0 — Consolidate & make enforcement real (1 session)
*Owner: orchestrator. Decision needed from Euan: which repo/URL survives.*
- **Recommended:** keep `sodwana-reefs-mapped` (the live, fuller site) as the single repo; import Fable2's pipeline (`01_clean_garmin` … `07`, `_common`, `tests/`) as canonical, keep Fable's `08`/`09` ingestors; archive Fable2's pipeline 01–09 duplicates; replace the Fable2 Pages site with a redirect page, then disable it.
- Replace `.claude/settings.json` hooks with Fable2's Python hooks (no `jq`), extended:
  - `PostToolUse(Edit|Write|Bash)`: py_compile / yaml / json parse on any touched pipeline/config/site-data file, **including heredoc and `cp` targets** (mount truncation).
  - `PreToolUse(Bash)` push gate: `validate.py` + `pytest` + `smoke_site.py`, exit 2 on failure.
  - **Delete the Stop hook.** If a session log is wanted, write `reports/session_log.md`.
  - A hook self-test in `tests/test_hooks.py` that pipes fake events into each hook and asserts block/allow — so a dead hook fails CI.
- CI (`ci.yml`) on every PR: pytest, validate (Phase 1 version), smoke (Phase 3 version); `pages.yml` deploys only if CI passed on that commit.
- Compact CLAUDE.md to <150 lines: durable rules + one-line gotchas pointing at `reports/`. Fix agent frontmatter (frontend-builder gets the Playwright/preview tool; qa-validator gets a findings file `reports/qa_findings.md` it appends to, since it can't create tasks).
- **Exit:** one live URL; `tests/test_hooks.py` green; a deliberately broken commit is blocked by the push hook *and* CI.

### Phase 1 — An honest validator (1 session)
*Owner: qa-validator designs checks, orchestrator implements (qa-validator never edits).*
- Gate on **all** holdout points over water; nodata-on-water = scored as a miss (or reported as a separate failing coverage gate).
- Add **spatial block CV** (hold out whole RGTs / 1 km blocks) and **leave-one-source-out** for Garmin; report RMSE by band × source × distance-to-data, with n, suppressing n<100 bands.
- New gates: positive-over-water = 0; no source-boundary step >20 m below −30 m; enclosed nodata holes over water ≤ threshold; tile-vs-DEM RMS ≤0.3 m; readout never returns a value on nodata (headless test).
- Publish `reports/accuracy_report.md` generated by the validator (no hand-edited numbers), and have the site's About panel read its numbers from a generated JSON so the page can never claim more than the report.
- **Exit:** validator reproduces today's honest baseline (≈1.95 / 15.4 m) and fails on the cliffs — i.e. it *can* fail.

### Phase 2 — Fix the DEM and interpolation (bounded loop, max 6 iterations)
*Owner: sdb-modeler (SDB tier) + a new `fusion-modeler` agent scoped to `pipeline/03_fuse_dem.py` and `config/params.yaml`; may read train split only. Each iteration logs the Phase 1 table before the next.*
1. Kill the cliffs: exclude SDB wherever any trend source says deeper than the optical wall, not only inside IDW reach.
2. Replace IDW with residual kriging/GP over a smooth CGS+GMRT trend; keep its variance.
3. Build the **error-vs-distance model** from block CV and make it the uncertainty raster; hatch = predicted RMSE > band cap; **mask to nodata** where predicted RMSE exceeds a hard ceiling (no depth shown rather than a fabricated one).
4. Garmin guard where CGS is absent: compare against kriged trend + local MAD, reject >k·σ.
5. Re-tile; land/nodata stays transparent and **reads no value**.
- **Exit:** block-CV 0–15 m ≤1.5 m on all points; no cliff/hole gate failures; 15–25 m reported honestly (expected to remain waived until multibeam). If not met at 6 iterations: keep best, publish real numbers, don't lower gates.

### Phase 3 — Product correctness (1–2 sessions, parallel with Phase 2 once Phase 1 lands)
*Owner: frontend-builder (site/ only), screenshot-tested via the preview tool after each change.*
- Depth readout: `−18.4 m ± 3.1 m` with source ("lidar", "sonar", "satellite", "interpolated"); "no data" over nodata/land; waiver note in hatched cells. Needs a small uncertainty/source tile pyramid (or a coarse JSON grid) shipped alongside terrain.
- Regenerate prospects against the new DEM; drop any lead on nodata; fix encoding.
- Dive sites: replace `verified` with `source_class: owner_gps | two_source | unverified`; run `site-researcher` two-source pass; show depth as "max logged" unless a real range exists; dedupe names; flag DEM/log disagreements >8 m.
- Privacy: build step emits a **public** geojson set; raw drops, entries, editor page, and any private prospects stay out of `site/`. Retire the client-side admin password (it cannot be secure); curate locally.
- `smoke_site.py` rewritten: Playwright headless load, zero console errors, every layer toggle, readout returns "no data" on a land point and a sane depth on a known site, all `site/data` parse + AOI + sign checks, key scan errors on any match.
- **Exit:** CI smoke green with screenshots attached as CI artifacts (not committed).

### Phase 4 — Ground truth & new data (needs Euan; runs in background)
- Euan: 20–30 real GPS + depth + time fixes → `gps_points.csv`; validator reports bias/RMSE per site (report-only).
- Euan: email request for the 2002 Reson SeaBat 8111 multibeam (Green / Ramsay / CGS) — the only source that solves 15–25 m. Pipeline already supports drop-in.
- data-scout: retry ATL24 refresh (archive ends 2024-10-29; ~2 years of passes missing) when the endpoints are reachable; re-run Phases 1–2 if new data lands.

### Phase 5 — Release
- Fresh-context qa-validator full review → empty findings or documented deferrals.
- Merge to main → CI → Pages. One URL, About panel numbers generated from the validator.

---

## 5. How the agentic workflow should run from here

| Mechanism | Role in this plan |
|---|---|
| **Orchestrator (main session)** | Owns the plan/task list, integrates, never does the adversarial review itself. |
| **Subagents** | `qa-validator` (read-only, fresh context, every phase gate); `sdb-modeler` + new `fusion-modeler` (bounded loops, train split only); `frontend-builder` (site/ only, preview screenshots); `site-researcher` (two-source); `data-scout` (refresh). Each gets a narrow file scope in frontmatter and must return numbers/paths/pass-fail. |
| **Hooks** | Python, portable, self-tested: syntax gate on every write path, push gate, no journal-spamming Stop hook. |
| **CI** | The real enforcement layer — runs the same validator/tests/smoke as the push hook, and gates Pages. |
| **Review** | Per-phase adversarial gate; findings persisted to `reports/qa_findings.md`; phase closes only when empty or deferred with a note. |
| **Loops** | Phase 2 max 6 iterations; tile/visual QA max 3 passes; every iteration's metrics logged before the next. |
| **Parallel sessions** | After Phase 1: Phase 2 (DEM) and Phase 3 (site) can run in separate sessions/worktrees — disjoint files (`pipeline/03`, `params` vs `site/`). |

## 6. Decisions only Euan can make
1. Which repo/URL survives (recommended: `sodwana-reefs-mapped`).
2. Are prospect leads and raw dive drops public? (Recommended: prospects public only if you're happy sharing leads; raw drops never.)
3. Provide GPS ground truth and send the multibeam request.
