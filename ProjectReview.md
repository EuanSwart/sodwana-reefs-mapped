# ProjectReview.md — Critical Review of the Sodwana Bathymetry Project

**Date:** 2026-07-11 · **Reviewer:** Claude (Fable), with three independent audit subagents (pipeline/config, site/reports/git, plan/instructions/hooks). Every claim below was verified against the repo, not taken from memory.

**Objective under review:** *Create a high-resolution digital map of the Sodwana Bay shallow reef system.*

---

## 1. Verdict

The project is substantially real: a working 9-script pipeline, a fused 10 m DEM, a functioning MapLibre site with 3D terrain, CGS geology, dive logs, and an honesty culture (gates never lowered, failed experiments documented) that is genuinely rare. But it has drifted into a state where **the thing being shown is outrunning the thing being validated**, the instruction files have decayed into an unreliable journal, and the two facts that matter most to the objective are unresolved:

1. **You have no real ground truth.** `data/ground_truth/gps_points.csv` still contains 2 example rows. The entire accuracy story rests on ATL24 alone.
2. **The 15–25 m band — where much of Sodwana's shallow reef actually sits — fails its gate (4.14 m RMSE vs 2.5 m cap)** and there is a second, completely unvalidated DEM (fusion1) already wired into the live site UI.

Everything below is a specific finding with evidence and a fix. Section 6 is the sequenced plan of action.

---

## 2. The objective vs. what exists

"High-resolution map of the shallow reef system" decomposes into: (a) 10 m-or-better depth over the reefs, (b) known accuracy, (c) honest display of where resolution ends, (d) usable by divers. Status:

| Requirement | Status |
|---|---|
| 0–15 m depth @10 m | **Met** — RMSE 1.45 m vs ATL24 holdout (cap 1.5, thin margin) |
| 15–25 m depth | **Not met** — RMSE 4.14 m (cap 2.5). This is the documented optical wall, and it is not a tuning miss. But note: Sodwana's flagship reefs (Two-Mile through Nine-Mile) largely sit at 9–24 m, so this band is not an edge case — it is a large fraction of the objective itself. |
| Independent accuracy check | **Not met** — GPS ground truth is placeholder; ATL24 is both trainer (train split) and judge (holdout split), from the same instrument with the same error modes |
| Honest resolution display | Partially met (source band, uncertainty raster exist) — but undermined by fusion1 (see §3.B) |
| Diver-usable site | Largely met; deployment (git/Pages) incomplete; admin gating is cosmetic |

The plan's own exit criterion ("the build loop exits only when all gates pass") is unmeetable as written — the plan has no accept-with-documented-exception path, so the project can never formally finish under its own rules. That is a plan defect, not a data defect: **add an explicit exception mechanism** (gate fails N iterations → documented waiver with the honest number + a display consequence, e.g. hatched "reduced confidence" zone on the map for 15–25 m optical-only areas).

---

## 3. Findings

Severity: **H** = threatens correctness/the objective; **M** = will bite soon; **L** = hygiene.

### A. Data & accuracy — the fundamentals

**A1 (H) — Ground-truth vacuum.** `gps_points.csv` = 2 rows labeled "example - replace me". validate.py reads it (line 29, 116–122) but the GPS-bias line it prints is meaningless. You promised ±10 cm points; none exist. *Fix:* this is the single highest-leverage hour of work in the whole project, and only you can do it — collect/paste ~20–30 real GPS+depth fixes (anchor drops with a dive computer + tide note is enough). Until then, every accuracy claim should carry the caveat "vs ATL24 only".

**A2 (H) — Circular validation risk.** Train and holdout both come from ATL24 (split by track — good), so systematic ATL24 errors (datum, refraction residuals, turbidity bias) are invisible to validate.py. The GPS points (A1) are the designed antidote and don't exist. *Fix:* A1, plus when the Green/Ramsay multibeam (§6, step 3) or any independent source lands, score the existing DEM against it *before* fusing it.

**A3 (M) — Accuracy report presents statistically empty bands.** `accuracy_report.md` shows 25–30 m RMSE 7.58 on **n=4** and 20–25 m on n=50, in the same table as well-sampled bands, no caveat. *Fix:* print n per band and suppress or flag bands under a minimum (e.g. n<100).

**A4 (M) — The dive-site two-source rule never ran, and `verified` changed meaning.** Plan §2/§7: coords need ≥2 independent sources or `verified:false`. Actual: 33/36 sites are `verified:true` sourced solely from `garmin_dive_log` — legitimate under the "Euan's GPS overrides" rule, but it is one source, and the mandated site-researcher web pass is still open. The flag now means "from Euan's logs", not "independently corroborated". *Fix:* either rename the property (`source_class: "owner_gps" | "two_source" | "unverified"`) or run the two-source pass and keep the original semantics. Don't leave a field whose meaning silently changed.

### B. The fusion1 shadow pipeline — biggest engineering risk

Scripts `11_build_fusion1.py`/`11b_tile_fusion1.py` are a second fusion engine (inverse-variance, ~6.7 m grid, nearest-neighbour hull fill) producing `dem/fusion1_*` and `site/tiles_fusion1/` — **and the site UI already has a working toggle to display it** (app.js 223–226, 455–478).

**B1 (H) — It is completely unvalidated.** validate.py tests only `sodwana_fused_10m_4326.tif` / `sdb_10m.tif` (line 71). Nothing gates fusion1, yet a visitor can flip to it. This violates the project's core rule — honesty over prettiness — more than anything else in the repo: an inverse-variance blend with NN hull-fill *interpolates detail the data doesn't support* between ATL24 tracks and around sonar points, exactly what the 2026-07-08 gotcha proved harmful and turned off in 05. *Fix:* pick one: (i) **promote** — give 11 the full treatment (validate.py runs both DEMs, both must pass or the toggle ships disabled), or (ii) **quarantine** — remove the toggle from the shipped site until validated. Do not ship both silently.

**B2 (H) — It breaks every project convention at once.** Hardcoded paths to a *dead prior session* (`/sessions/upbeat-serene-babbage/...`, lines 24–25 — the scripts currently FileNotFound on rerun); hardcoded AOI bbox (line 27) violating "aoi.geojson is the single source of truth"; no `--aoi/--params` CLI; doesn't import `_common`; consumes `qdc_aoi_points_4326.csv` (Garmin sonar) that no pipeline script produces — an undeclared input that makes the whole product non-reproducible; writes via raw `/tmp` paths instead of `_common.raster_writer`. *Fix:* refactor 11/11b onto `_common` + params like every other script, check the Garmin points CSV into `data/` (or a documented fetch script), or delete both scripts and keep the experiment in `reports/eval_scratch/`.

**B3 (M) — It silently clamps sign errors.** `depth=np.where(depth>0,0.0,depth)` (line 143) instead of calling `assert_no_positive_over_water` — it *masks* the exact bug class the convention exists to catch. Also its trust ranking (SDB>ATL24>Garmin>CGS>interp>GMRT) contradicts 05's (ATL24 above SDB) — two unreconciled source hierarchies. *Fix:* assert, don't clamp; reconcile the hierarchy in one place (params) and make both engines read it.

**B4 (L) — Undocumented.** No script 10; 11/11b appear in no Gotcha, no plan phase, no README. The "write everything down" rule already failed for the newest work.

### C. Pipeline & config integrity

**C1 (H) — `fusion.priority` is dead config.** 05's docstring says the order comes from `params.fusion.priority`; the code hardcodes the lay sequence (lines 223–247). Reordering the YAML changes nothing, and `dewet_compton` sits in the list and in `SOURCE_CODES` but is never laid. Tier order effectively lives in three places (YAML list, `SOURCE_CODES`, the `lay()` call sequence). *Fix:* make `fuse()` iterate `params.fusion.priority`; delete the phantom tier or gate it behind a file-exists check.

**C2 (M) — Config rot.** Dead parameters referenced by no script: `depth.sdb_max_reliable_m`, `depth.sdb_max_scene_m`, `gates.max_iterations`, `gates.bias_report_only`, `prospect.bpi_inner_m`, `sdb.glint.*`, `fusion.atl24_grid.blockmedian_res_m`/`surface_tension`, `sentinel2.composite`, `cgs.reef_classes`, `dive_logs.reef_candidates_csv`, the whole `ramp:` block. Meanwhile real tunables are hardcoded in scripts (ATL24 CONF_MAP 02:38, S2 coverage 0.98 03:54, median composite 03:106, `LAND_FILL_M=10.0` duplicated in 07:77 and 11b:18). `sdb_fusion_cutoff_m` is referenced in 05's docstring but exists nowhere. This inverts the project's own rule ("all tunables live in params.yaml"). *Fix:* one pass — delete dead params, hoist hardcoded tunables, and add a tiny check script that fails if a param is read by nothing (grep-based is fine).

**C3 (H) — validate.py enforces less than it claims.** Only the two RMSE caps can fail the run. Coverage, nodata holes, and positive-over-water are *logged, not gated* (lines 135–144), though the docstring implies they're enforced. Missing DEM/holdout ⇒ returns 0 = pass (74–77). Gate window bounds (0/15/25) are hardcoded; only the caps come from params. *Fix:* gate positive-over-water at 0 px (it's a bug by definition); gate nodata against an expected-water-mask coverage threshold; make missing inputs a hard fail; move window bounds to params.

**C4 (M) — `_guard_no_leakage` is a no-op.** 04:37–42 asserts validation paths aren't the script's own filename — always true, pure false assurance. *Fix:* assert the actual invariant (e.g. holdout parquet path and `gps_points.csv` never appear in the training-data load list; or hash-check that train/holdout are disjoint by track id).

**C5 (M) — Script 03 can fail successfully.** `except Exception` at 119–120 swallows the whole composite build and exits 0 with no output; downstream 04 then fails confusingly or runs on a stale composite. *Fix:* re-raise, or exit non-zero with a clear message.

**C6 (H) — Zero unit tests.** No `test_*.py` anywhere. The negative-depth convention is asserted in exactly one code path (05 via `_common`); 04 masks, 11 clamps. Given this mount's proven file-truncation quirks, tests are not a luxury — they are the only thing that catches a silently truncated script whose tail functions vanished. *Fix:* a small `tests/` with pytest: `_common` invariants, a synthetic-raster fuse() round-trip, validate.py's window RMSE math, salvage-loader vs a truncated fixture (the 08 salvage bug shipped "0 features, silently" for exactly this reason), and an import-and-`--help` smoke test over every pipeline script (catches truncation instantly).

**C7 (L/M) — Smaller integrity items.** smoke_site.py's key scan regex matches `api_key|access_token|mapbox` but only errors on `pk.` tokens (50 vs 55) — a committed key of any other shape passes CI; it also validates `data/dive_sites.geojson`, not the served `site/data/` copy. Copernicus NetCDF is assumed to share the grid CRS (05:158–161) — silent misregistration risk if a future file arrives untagged. requirements.txt declares pygmt, mbutil, geemap, earthengine-api, rio-rgbify, earthaccess — none imported by the pipeline. 01 loads params and ignores them. *Fixes:* make the scan error on every match; point smoke test at `site/data/`; assert/require CRS tags; prune requirements.

### D. Web app & security

**D1 (H, if hidden content matters; else M) — Admin gating is theater.** `ADMIN_HASH` (app.js:86) is verified to be `sha256("sodwana")` — the documented default, never rotated, unsalted, in public client JS. "Auth" is a sessionStorage flag anyone can set in devtools. **D2:** hidden sites aren't hidden — the full `dive_sites.geojson`, `hidden:true` features included, is served to every visitor and filtered client-side (app.js:318–327). On a static GitHub Pages site there is *no way* to do real access control. *Fix:* decide what "hidden" means. If some sites/prospects must stay private (your reef-prospecting leads plausibly do), the only honest static-site answer is **don't ship them**: build step emits a public geojson with private features stripped, and you view the full map locally. If nothing is truly secret, keep the toggle but rename it "curator view" and stop calling it security. Either way rotate the password out of the repo history or accept it's decorative.

**D3 (M) — "Keyless / dependency-free / $0" is overstated.** The basemap vector tiles and glyphs come from `tiles.openfreemap.org` (external service — free and keyless today, but a third-party availability dependency), and index.html falls back to unpkg CDN. Budget $0 is intact; "self-contained" is not. *Fix:* state the dependency honestly in README; optionally add a no-basemap fallback so the bathymetry still renders if openfreemap dies.

### E. Repository & operations

**E1 (H) — Unpublished, unvalidated working state.** 18 uncommitted changes (incl. params.yaml, 04, app.js, style.json) sit on `feature/plan-route-and-sidebar-collapse`; CI runs only on `main`, so none of it has passed the smoke gate; a stale `.git/index.lock` blocks git ops until deleted host-side. STILL-OPEN items say "repo not yet git init" — actually the repo exists with remote `EuanSwart/sodwana-reefs-mapped` and 10 commits; the docs are behind reality. *Fix:* clear the lock, commit in coherent chunks (see E2 first), merge to main, let CI run.

**E2 (H) — A `git add -A` right now commits ~67 MB of avoidable weight.** Committed tiles are already 48.7 MB ≈ 77% of `.git`. Untracked: `site/tiles_fusion1/` (51 MB) and `reports/screenshots/` (16 MB, referenced by nothing). Neither is in `.gitignore`. Tiles-as-product is a legitimate choice, but two full tile pyramids doubles it for an unvalidated DEM (B1). *Fix:* gitignore `reports/screenshots/`; do not commit `tiles_fusion1/` until fusion1 passes validation (B1 decision); check total against the 300 MB budget with `07 --dry-run` discipline.

**E3 (M) — Dual source of truth for web data.** `dive_sites/dive_entries/prospects/icesat2_tracks.geojson` exist byte-identical in both `data/` and `site/data/`; CI tests one, the site serves the other. *Fix:* make `site/data/` build-output only (pipeline writes it, CI validates it), or symlink/copy in one direction with a check.

### F. Instruction files & governance — CLAUDE.md, plan, hooks, agents

This category matters more than it looks: these files are the *program* that runs every future session. They have decayed.

**F1 (H) — CLAUDE.md has become a journal, not an operating manual.** ~396 lines, of which the append-only Gotchas section is ~73%. It contains: **26 empty boilerplate stubs** (`[session ...] review pipeline output; append real discoveries here.`) mechanically injected by the Stop hook — the hook literally manufactures the noise the "append real discoveries" rule forbids, and 3 of the repo's 10 commits are nothing but these stamps; **two corrupted fragments** (line starting `=0 as nodata` — orphaned tail; line starting `irmed-cause` — truncated head), artifacts of the documented truncation churn; and **unreconciled contradictions** (line 110 still recommends rio-rgbify as live guidance; line 129 says it never worked and was replaced). Long research-log entries (500–800 words) duplicate reports that already exist in `reports/`. *Fix:* one restructuring session: (i) delete the Stop-hook auto-append or make it write to `reports/session_log.md` instead; (ii) compress Gotchas to one-to-three-line durable lessons with a pointer to the full report (`see reports/x.md`) — the reports directory is the right home for narrative, and it's already good; (iii) repair/delete the two corrupted lines; (iv) mark superseded gotchas explicitly ("SUPERSEDED by 2026-07-08 entry"). Target: CLAUDE.md under ~150 lines again.

**F2 (H) — The hook documentation in CLAUDE.md installs broken hooks.** The canonical sketch uses `$CLAUDE_TOOL_INPUT`, which is not how hook input is delivered (it arrives as JSON on stdin) — every sketched hook reduces to a silent no-op; and the sketched push gate ends in `|| true`, which means it *never blocks* even when validation fails. The live `.claude/settings.json` fixed both (stdin via `jq`, explicit `exit 2`) — but anyone reinstalling from the doc, as the doc instructs on "first run", gets dead gates. This is precisely the failure the doc itself warns about ("a broken hook that silently no-ops is worse than none"). *Fix:* replace the sketch in CLAUDE.md with the actual working settings.json content, or just say "install `.claude/settings.json` as-is".

**F3 (H) — The syntax-gate hook structurally misses the riskiest writes.** Because Edit truncates >~6 KB files on this mount, large pipeline files are (correctly) written via bash heredoc — but the py_compile hook only fires on `Edit|Write` tool calls. Heredoc writes are Bash calls, so the gate never runs on exactly the files most likely to be truncated (05 is 15 KB, 04 is 8.8 KB). *Fix:* add a Bash-matcher hook: if the command contains `cat >` targeting `pipeline/*.py` or `config/*.yaml`, run py_compile/yaml.safe_load on the target afterward. Also narrow the existing 04/05 quick-validate Bash hook, which currently fires on any command *containing* the substring `pipeline/0[45]` (including `cat`/heredocs), triggering full quick-validations on reads.

**F4 (M) — Agent tool scopes disagree across three sources.** Plan §8, CLAUDE.md's table, and the actual `.claude/agents/*.md` frontmatter give three different scopes per agent. Concretely: frontend-builder is mandated to "screenshot-test after every change" with playwright, but its frontmatter grants no browser tool at all; sdb-modeler's body allows editing params.yaml beyond "pipeline/04 only". *Fix:* make the frontmatter authoritative, fix frontend-builder's tools, and reduce the plan/CLAUDE.md tables to "see .claude/agents/".

**F5 (M) — Plan document is materially stale.** Still mandates rio-rgbify (removed); repo layout omits scripts 08/09/11/11b, `_common.py`, `smoke_site.py`, and the geology/dive-log data dirs; setup says `source .venv/bin/activate` but the venv is Windows-layout (`Scripts/`, no `bin/`) — the very first command in Plan, CLAUDE.md *and* README fails on the actual machine. *Fix:* one update pass on the plan (add Phase 3.5: CGS+dive-log integration; correct the tiler; correct env commands for Windows and the sandbox), and add the accept-with-exception gate mechanism from §2.

**F6 (L/M) — Stated process vs practice.** "Small per-phase commits": 10 commits, mostly omnibus or hook-noise. "Before/after screenshots committed for DEM/ramp/tile changes": zero screenshots tracked; three of the 19 on disk are byte-identical (same frame captured for "different" UI states — the visual-evidence trail is partly fake). *Fix:* either follow the rules or amend them to what you actually (reasonably) do — e.g. screenshots stored outside git with hashes referenced in commit messages. A rule that's never followed trains every future session to ignore the rulebook.

---

## 4. What is working well

Credit where due, because it should be preserved: the honesty discipline is real and observable (the optical wall reported at 4.90 → 4.14 rather than gate-lowering; Copernicus band-override tested, measured *worse*, disabled and documented; CGS isobaths rejected as a depth trainer with a diagnosed reason; k-NN stacking rejected on evidence). Fill-only fusion protecting the validated optical zone is the right design. The spatial-leakage catch (dropping x,y features) and the by-track holdout are professional-grade choices. `_common.raster_writer` and the mount-quirk documentation show hard-won operational learning. The reports directory is genuinely good — the problem is that CLAUDE.md tries to duplicate it.

---

## 5. Root-cause reading

Three patterns explain most of the findings, and they're worth naming because fixing them prevents recurrence:

1. **Experiments graduate to production without crossing the validation boundary.** fusion1 (B), the site toggle for it, the Garmin CSV — all shipped-adjacent without a validate.py gate. The project has excellent gates and then built a bypass lane around them. Rule to adopt: *nothing reaches `site/` unless validate.py knows about it.*
2. **Truth is duplicated, then diverges.** Fusion tier order in 3 places; agent scopes in 3 places; RMSE numbers in 3 reports (PROJECT_MEMORY still says 1.37/4.90, accuracy_loop/accuracy_report agree on 1.45/4.14); geojsons in 2 directories; hooks in doc + settings. Rule: every fact gets one home; everything else points at it.
3. **Append-only without consolidation becomes append-only noise.** The Gotchas section, the stub-generating Stop hook, superseded entries never marked. Append-only is the right *write* discipline; it needs a periodic *compaction* discipline to stay useful.

---

## 6. Future plan of action (sequenced)

**Step 0 — Hygiene sprint (one session, do first, no science).**
Delete stale `.git/index.lock` (host side). Gitignore `reports/screenshots/`. Fix PROJECT_MEMORY.md to iteration-2 numbers. Repair CLAUDE.md's two corrupted lines, delete the 26 stubs, kill or redirect the Stop-hook auto-append. Replace CLAUDE.md's broken hook sketch with the working settings.json. Prune requirements.txt and dead params (C2). Commit the 18 pending changes in coherent chunks (site UI / pipeline+params / reports), *excluding* tiles_fusion1, merge to main, let CI run.

**Step 1 — Decide fusion1: promote or quarantine (one session).**
This is the highest-priority *engineering* decision because it's user-visible. To promote: refactor 11/11b onto `_common`+params (kills the dead-session paths and hardcoded AOI), declare the Garmin input, replace the clamp with the assert, extend validate.py to gate `fusion1_depth_4326.tif` with the same bands, and add an explicit policy for interpolated cells (they must be flagged in the source band and visually distinguishable — the honesty rule applies to NN hull-fill more than anything). Only then commit tiles_fusion1. To quarantine: remove the site toggle, move 11/11b to `reports/eval_scratch/`, keep the idea for after Step 3. If the Garmin sonar points are sparse over the reefs, quarantine is probably right.

**Step 2 — Ground truth (needs you, ~1 hour of your time, highest leverage per minute).**
Paste 20–30 real GPS+depth points into `gps_points.csv`. Then make validate.py's GPS check a real report (bias, RMSE, per-site table) — still report-only vs gates, but finally meaningful. This converts every past and future accuracy number from "vs ATL24" to "independently sanity-checked".

**Step 3 — Attack the 15–25 m band on three fronts (the objective's real frontier).**
(a) **Email for the Reson 8111 multibeam** — Dr Andrew Green (greena1@ukzn.ac.za) and/or Peter Ramsay/Marine GeoSolutions, cc CGS Marine Geoscience Unit. This is the one dataset that solves the band outright (~1 m resolution, 392 km², exactly your reefs); everything found since (ACEP review) confirms it's the same single real lead. Draft: who you are, noncommercial diver-training map, AOI bbox, offer co-credit. (b) **Run the two already-scoped bounded experiments**: residual kriging/GP on SDB residuals (feasibility report exists, no new deps) and S2Shores wave-kinematics on your own 10 m scenes (different physics — doesn't share the optical wall). Each: one sdb-modeler iteration, same exit criteria (pass → wire in; improve-but-fail → honest number; no gain → discard + document). (c) **Decide on the SAEON 100 m national grid** — you download it in your browser (sandbox is allowlist-blocked), drop it in the project; it's likely redundant with CGS but costs one evaluation with the existing `rmse_against_holdout.py` harness. Accept in advance that the honest end-state may be: 15–25 m stays ATL24-along-tracks + hatched reduced-confidence elsewhere, until multibeam arrives. That is a legitimate finish under the amended acceptance gate (§2).

**Step 4 — Harden the machinery (background, interleave with 3).**
Unit tests (C6, start with the import/--help smoke over all scripts — it catches mount truncation instantly); validate.py gating fixes (C3); make `fusion.priority` real (C1); heredoc-aware syntax hook (F3); fix the leakage guard (C4) and 03's swallow (C5); smoke_site key-scan + served-copy fixes (C7).

**Step 5 — Finish the definition of done.**
Update the plan document (F5) including the exception-gate mechanism; run the site-researcher two-source pass or rename the verified field (A4); decide the hidden-sites question honestly (D1/D2) — strip-private-at-build is the recommended answer; deploy to Pages (guide already written); confirm total committed tiles+data against the 300 MB budget.

**Standing decision heuristics** (from §5): nothing user-visible bypasses validation; one home per fact; compact the Gotchas every ~5 sessions; a rule nobody follows gets amended, not ignored.

---

*Method note: findings compiled from three parallel read-only audit subagents (pipeline/config; site/reports/git; plan/instructions/hooks), with the highest-stakes claims (validate.py scope, fusion1 paths/clamp, gps_points.csv, ADMIN_HASH=sha256("sodwana"), dead fusion.priority) independently re-verified against the working tree on 2026-07-11.*
