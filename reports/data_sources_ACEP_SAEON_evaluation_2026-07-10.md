# Data Source Evaluation: ACEP Algoa Cruises & SAEON Catalogue (2026-07-10)

Evaluated 10 ACEP "Algoa" cruises and 20 SAEON catalogue entries Euan supplied, against
the Sodwana Bay AOI (lon 32.62–32.82, lat −27.62 to −27.32, EPSG:4326) and the project's
$0/keyless-only budget rule. Two parallel research passes; no pipeline/data/config/site
files touched. Nothing downloaded without noting it below — one large file (#14) was
deliberately left for Euan's go-ahead given its size (~888 MB).

## Part 1 — ACEP Algoa cruises

| Cruise | Area | Data found? | Access | Recommendation |
|---|---|---|---|---|
| Alg 107 | Apr 2002, Sodwana Bay | No public catalogue record | DVD archive at SAIAB only, "not for re-distribution" per ACEP's own policy | Not usable |
| Alg 112 | Jul/Aug 2002, WIO | No public record | Same DVD-archive policy | Not usable, not a priority (outside AOI focus anyway) |
| Alg 119 | Apr 2003, Sodwana Bay | No public record | Same | Not usable |
| Alg 122 | Jul/Aug 2003, WIO | No public record | Same | Not usable, not a priority |
| Alg 127 | Apr 2004, Sodwana Bay | No public record | Same | Not usable |
| Alg 130 | Jul/Aug 2004, WIO | No public record | Same | Not usable, not a priority |
| Alg 134 | Apr 2005, Sodwana Bay | No public record | Same | Not usable |
| Alg 139 | Sep 2005, SA/Mozambique | No public record | Same | Not usable |
| Alg 147 | Apr 2006, SA/Mozambique | No public record | Same | Not usable |
| Alg 150 | Aug 2006, SA/Mozambique | No public record | Same | Not usable |

**Why:** all 10 cruises predate every digital ACEP/SAEON catalogue searched (SAEON/DEA
MIMS ocean data catalogue, DataCite, ACEP's own site, SAIAB, the ASCLME/IW:LEARN
archive) by roughly a decade. Per ACEP's own published Phase-1 data policy, the raw
material from these 2001–2006 cruises exists only as DVD archives at SAIAB and a copy
at South Africa's national oceanographic data centre — both request-only, neither
indexed online. Two repositories (core.ac.uk, vital.seals.ac.za) that might hold related
PDFs were unreachable this session (rendering/blocklist issue, not confirmed absent).

**The one dataset that actually matters was never an Algoa cruise.** Per Ramsay & Miller
(2008, *Hydro International*), the real multibeam bathymetry behind this whole
2002–2006 Sodwana coelacanth program was a Reson SeaBat 8111 survey run by **Marine
GeoSolutions (Pty) Ltd** in March–April 2002 (23 canyons gridded/contoured at 10 m,
five survey blocks), commissioned specifically to pick dive targets *before* the
Algoa/Jago submersible seasons began. This is the identical unpublished survey already
flagged in the project's prior session (see `CLAUDE.md` Gotchas, 2026-07-09, Green 2009
PhD review) — held by Dr Andrew Green (UKZN, greena1@ukzn.ac.za), Peter Ramsay/Marine
GeoSolutions, and the Council for Geoscience Marine Geoscience Unit. **No new source
was found here — this confirms the existing lead is the correct one and the only
actionable path is a direct request to Green/Ramsay, not a portal search.**

## Part 2 — SAEON catalogue entries

Locations below are read directly from each record's own geoLocation bounding box
(SAEON GraphQL / DataCite API), not assumed from place names.

| # | Entry | Location vs AOI | Access | Recommendation |
|---|---|---|---|---|
| 1 | Tongaat Pinnacles, Feb 2022 | ~210 km S (lat −29.5) | Embargoed, external Wix download page | Reject |
| 2 | Lens Ledge, Apr 2022 | ~175 km S (lat −29.2) | Embargoed | Reject |
| 3 | SA mainland submarine canyons (shapefile) | National, bbox contains AOI | Nominally open (CC BY-SA 4.0) but **both download links are dead** ("Share not found") | Access-blocked, not out-of-scope — see note below |
| 4 | Zini Hard Ledge, Mar 2022 | ~168 km S | Embargoed | Reject |
| 5 | Pats Paradise, Mar 2022 | ~168 km S | Embargoed | Reject |
| 6 | uMdloti Kob, Jul 2021 | ~226 km S | Embargoed | Reject |
| 7 | Richards Bay, Nov 2021 | ~130 km S (closest of the ACEP series) | Embargoed | Reject |
| 8 | uMdloti Steep, Jul 2021 | ~231 km S | Embargoed | Reject |
| 9 | Seascapes, Dec 2022 | ~720 km S (Plettenberg Bay) | Embargoed | Reject |
| 10 | Durnford Hats, Mar 2022 | ~148 km S | Embargoed | Reject |
| 11 | uMhlanga, Jan 2020 | ~238 km S | Embargoed | Reject |
| 12 | Rosie Snowball, Jul 2021 | ~239 km S | Embargoed | Reject |
| 13 | Ballito Birthday, Nov 2021 | ~204 km S | Embargoed | Reject |
| 14 | SA mainland bathymetric grid (Manikam et al. 2024, 100 m TIFF) | National, bbox fully contains AOI | **Open, keyless, working link** (~888 MB) | Worth pulling — see note below |
| 15 | uMdloti Main Reef, Dec 2020 | ~225 km S | Embargoed | Reject |
| 16 | Zinkwazi, Nov 2021 | ~194 km S | Embargoed | Reject |
| 17 | Mobile Epibenthic Invertebrate Stations, Nov 2022 | ~236 km S | Embargoed | Reject |
| 18 | SANAE IV Relief Cruise (Antarctica) | ~4,700 km S, different ocean | CSV, open | Reject — no plausible relevance |
| 19 | Blood Reef, Dec 2021 | ~249 km S | Embargoed | Reject |
| 20 | Port St Johns CTD/Bathymetry, May 2013 | ~420 km S (Wild Coast) | — | Reject |

**18 of 20 entries are confirmed far outside the AOI** (130 km to 4,700 km away) — this
matches the suspicion that the ACEP "Smart Zones MPA" site series clusters around
Durban/Ballito/Richards Bay, not Sodwana. All of them also carry an "Embargoed" license
routed through an external Wix page, so they'd be inaccessible even if relevant. Rejected
on both counts; not worth chasing further.

### #14 — SA mainland 100 m bathymetric grid — recommend downloading, pending your go-ahead

- Direct link (verified via WebDAV, keyless): `https://repository.saeon.ac.za/index.php/s/E7P3mx9YqTmFeAb` → `SA_bathymetry_100m_v1.zip` (931,559,581 bytes / ~888 MB).
- Bounding box (lat −38.18/−26.85, lon 13.34/36.58) fully contains the AOI.
- Resolution (100 m) sits **between** our existing GEBCO/GMRT (~120–450 m) and CGS 2005 survey (~1–2 m vertex density) — plausibly a useful mid-tier fill layer.
- **Caveat:** several authors (Green, Cawthra, de Wet) are the same CGS/UKZN geoscientists behind the 2005 CGS survey already integrated into this project. There's a real chance this national grid partially re-derives the same underlying survey over Sodwana rather than adding new detail — this can only be confirmed by opening the raster itself.
- Not downloaded this session (size + wanted your sign-off first). If you say go, next step is: pull it, `gdalinfo` to check the AOI window, diff against existing CGS/GEBCO tiers, and only wire it into fusion if it adds real information (same fill-only, never-override-good-SDB rule as everything else in the fusion tier).

### #3 — SA mainland submarine canyons (shapefile) — access problem, not a fit problem

- Bbox contains the AOI, and this is genuinely relevant — the project's own Gotchas already reference Green/Ramsay canyon work near Mabibi/Sodwana (Wright Canyon, White Sands, Leven Point/Island Rock).
- Both the catalogue's own download link and its supplementary technical-report link returned "Share not found" — a real broken link, not a network block.
- Recommended action: either email the SANBI contact (Jock Currie, J.Currie@sanbi.org.za) directly, or retry the link later — this project's own prior lesson is that link/network availability isn't fixed and has flipped before (Copernicus was unreachable one session, fine the next).

## Overall verdict

Nothing from either list was integrated into the pipeline. Of the 30 sources checked,
28 are dead ends for this project: the 10 Algoa cruises are locked in a 20-year-old
DVD archive (and their real underlying bathymetry was collected by a different survey
entirely — Marine GeoSolutions 2002, already identified and pending a human request to
Green/Ramsay), and 18 of 20 SAEON entries are geographically far outside the AOI and
separately access-embargoed anyway. Two items are worth a decision from you: **#14**
(the national 100 m grid — open and downloadable now, just large, and possibly
redundant with data already in the pipeline) and **#3** (the canyon shapefile — clearly
relevant but blocked by a dead link that may just need an email or a retry).

## Follow-up (2026-07-10, same day): attempted to actually pull #14 and re-check #3

Installed `rasterio`/`fiona` in the sandbox and attempted the real download of both
`repository.saeon.ac.za` links. Result: **this session's sandbox network proxy hard-blocks
the `repository.saeon.ac.za` and `catalogue.saeon.ac.za` domains outright** — `curl` gets an
explicit `403 blocked-by-allowlist` from the sandbox's own proxy (not a timeout, not a
login wall, not a dead upstream link). Confirmed this is domain-specific, not a general
outage: `github.com` returned a normal `200` from the same sandbox in the same test batch.
This is a different failure mode than the earlier research pass, which reached SAEON's
GraphQL/DataCite metadata APIs fine (those live on different subdomains/paths that
apparently aren't on the same block list) — the block is specifically on the Nextcloud
share-download paths.

Per the project's own standing lesson (this sandbox's outbound reachability isn't fixed
and has flipped before, e.g. Copernicus), it's worth retrying in a future session — but
this looks like a deliberate allowlist entry rather than a transient failure, so it may
not clear on its own. **Practical unblock for Euan:** download `SA_bathymetry_100m_v1.zip`
yourself (`https://repository.saeon.ac.za/index.php/s/E7P3mx9YqTmFeAb`) and drop it in
`data/raw/` (or anywhere in the project folder) — I can then run `gdalinfo`, check the AOI
window, and compare it against the existing CGS/GEBCO tiers without needing the network
call at all. Same offer applies to the canyon shapefile if you can reach
`https://repository.saeon.ac.za/index.php/s/jBiTt8fBwdKJono` from your own browser (worth
trying — dead links and blocked-domains are two different failures, so your browser may
succeed where this sandbox failed either way).
