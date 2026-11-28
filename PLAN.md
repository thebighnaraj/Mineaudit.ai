# MineAudit (`mineaudit.ai`) — Implementation Plan

**Team:** NEXORA  
**Tagline:** *"One state. Every mine. One verdict."*  
**Scope:** State-wide satellite mine auditing prototype covering Odisha, India (`State > District > Mine/Lease > 250 m Zone Grid`).

---

## 1. System Architecture

MineAudit uses a decoupled **FastAPI geospatial backend** + **React/MapLibre frontend** backed by **SQLite (GeoJSON + processed zone/mine cache, PostGIS-ready schema)** and a **local file raster store**.

```
+-------------------------------------------------------------------------+
|                       Frontend (React + Vite + Tailwind)                |
|  - Landing ("mineaudit.ai") + Public Read-Only / Regulator Mode         |
|  - MapLibre GL JS (Odisha-bounded, District/Mine/250m Zone Drill-down)  |
|  - Recharts (NDVI, Volume, Reserve Ledger, Alert Trail)                 |
+------------------------------------+------------------------------------+
                                     | REST / JSON / PNG / ZIP / PDF
+------------------------------------v------------------------------------+
|                         Backend (Python + FastAPI)                      |
|  - API Routers: /mines, /zones, /audits, /alerts, /upload, /export      |
|  - Async Job Queue (in-process worker + SQLite job tracking)            |
|  - Geospatial Pipeline:                                                 |
|      1. Odisha Boundary Clip & 250 m Zone Grid Generator (Shapely/GPD)  |
|      2. STAC Client (Element84 Sentinel-2 L2A) + DEM Fetcher / Cache    |
|      3. Auto-Boundary Detector (BSI/Bare-Soil + OSM Quarry Seed)        |
|      4. NDVI Change Engine (Forest/Veg Loss in Hectares)                |
|      5. DEM Differencing & Approved Plan Audit (Volume m3 + Labels)     |
|      6. Mineral-Indicative Engine (Band Ratios + Random Forest)         |
|      7. Reserve Ledger, Depletion Threshold & Safety Slope Stub         |
|      8. Confidence Scorer (0-100%) & Statewide Risk Ranker              |
|      9. Closed-Loop Verifier (Alert Lifecycle Trail)                    |
|     10. Evidence Pack Generator (ReportLab PDF + ZIP + Raster PNGs)     |
+------------------------------------+------------------------------------+
                                     |
        +----------------------------+----------------------------+
        v                                                         v
+-------------------------------+                 +-------------------------------+
|  SQLite Cache & State Store   |                 |   Data & Raster Cache         |
|  - Districts, Mines, Zones    |                 |   - Odisha & District GeoJSON |
|  - Audits, Alerts, StatusLog  |                 |   - Precomputed Demo Rasters  |
|  - Audit Jobs, Approved Plans |                 |   - Generated Evidence Packs  |
+-------------------------------+                 +-------------------------------+
```

### Key Architectural Decisions
1. **Odisha Enforcement:** All map bounds, search queries, uploaded lease geometries, and AOI requests are validated and clipped against a bundled Odisha state boundary GeoJSON (`data/odisha/odisha_boundary.geojson`) covering Odisha's mining districts (Keonjhar, Sundargarh, Jajpur, Angul, Jharsuguda, Koraput, Rayagada, Kalahandi, Bargarh, etc.).
2. **DEMO_MODE=true (Fail-Safe Offline Mode):** Pre-generates and ships realistic GeoTIFF/NumPy rasters (`B02`, `B04`, `B08`, `B11`, `B12`, `DEM_A`, `DEM_B`, `DEM_C`) and seeded SQLite state for **6 mines** across Odisha's main mineral belts so every feature—including live re-audits, closed-loop verification, and PDF/ZIP export—completes in `< 10 seconds` offline. All demo records carry `is_demo = true` and clear UI badges.
3. **Live Open-Data Mode (`DEMO_MODE=false` or live STAC trigger):** Queries Element84 Earth Search STAC (`https://earth-search.aws.element84.com/v1`, `sentinel-2-l2a`) and Copernicus GLO-30 DEM / SRTM; if external STAC/network times out or returns high cloud cover, degrades gracefully to cached rasters and penalizes the confidence score.
4. **One-Command Execution:** Supported via `docker-compose up --build`, `Makefile` (`make dev` / `make up`), and a cross-platform `run.py` launcher (helpful on Windows environments without Docker).

---

## 2. Data Model (SQLite / PostGIS-Compatible Schema)

| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `districts` | `id`, `name`, `code`, `mineral_belts_json`, `geometry_geojson`, `rolled_verdict`, `risk_score`, `total_mines` | District-level aggregation & boundary geometry within Odisha |
| `mines` | `id`, `name`, `district_id`, `mineral_type`, `boundary_source` (`official_lease` \| `uploaded` \| `auto_detected`), `geometry_geojson`, `lease_area_ha`, `confidence`, `verdict`, `risk_score`, `is_demo`, `osm_seed_id`, `updated_at` | Mine/lease master record & cached roll-up state |
| `approved_plans` | `id`, `mine_id`, `plan_name`, `permitted_total_m3`, `zone_permits_json`, `uploaded_by`, `created_at` | Lease boundary + permitted extraction volume per zone |
| `zones` | `id`, `mine_id`, `cell_row`, `cell_col`, `cell_size_m`, `geometry_geojson`, `centroid_lat`, `centroid_lon`, `in_lease`, `ndvi_a`, `ndvi_b`, `ndvi_delta`, `forest_loss_ha`, `vol_extracted_m3`, `vol_permitted_m3`, `extraction_status`, `mineral_class`, `mineral_score`, `ferric_index`, `ferrous_index`, `laterite_index`, `reserve_start_t`, `extracted_t`, `remaining_t`, `worthwhile_threshold_t`, `is_depleted`, `slope_deg`, `safety_tier`, `verdict`, `risk_score`, `confidence`, `confidence_reasons_json` | 250 m × 250 m grid cells holding every computed metric |
| `audit_runs` | `id`, `mine_id`, `date_a`, `date_b`, `status` (`queued` \| `running` \| `completed` \| `failed`), `cloud_cover_pct`, `resolution_m`, `data_source`, `is_demo`, `summary_json`, `created_at`, `completed_at` | Tracks async per-mine audit jobs and parameters |
| `alerts` | `id`, `mine_id`, `zone_id`, `district_id`, `alert_type` (`over_mined` \| `illegal_outside_lease` \| `forest_loss` \| `depleted` \| `safety_red`), `severity`, `risk_score`, `confidence`, `status` (`open` \| `persisting` \| `resolved` \| `escalated`), `title`, `metrics_json`, `first_seen_at`, `last_verified_at` | Statewide ranked inspector queue & alert state |
| `alert_history` | `id`, `alert_id`, `audit_run_id`, `previous_status`, `new_status`, `note`, `observed_date`, `created_at` | Closed-loop verification audit trail |
| `assumptions_config` | `id`, `mine_id`, `mineral_type`, `bulk_density_t_m3`, `worthwhile_threshold_t`, `ndvi_loss_threshold`, `max_permitted_overage_pct`, `updated_at` | Live reserve ledger & threshold parameters |

---

## 3. API Endpoints (`FastAPI`, prefixed `/api/v1`)

### State, Hierarchy & Discovery
- `GET /api/v1/health` — Service health, `DEMO_MODE` flag, cached mine count.
- `GET /api/v1/odisha/boundary` — Odisha state boundary & district boundaries GeoJSON.
- `GET /api/v1/dashboard/summary` — State-wide KPIs, district roll-ups, mineral filters, `is_demo` flag.
- `GET /api/v1/districts` — List Odisha districts with rolled-up verdicts, alerts count, hectares lost, remaining reserves.
- `GET /api/v1/mines` — Filterable by `district`, `mineral_type`, `verdict`, `search` (Odisha-scoped).
- `GET /api/v1/mines/{mine_id}` — Full mine detail, rolled-up reserve ledger, confidence breakdown, latest audit metadata.
- `GET /api/v1/mines/{mine_id}/zones` — GeoJSON FeatureCollection of 250 m zone cells with all per-zone layers (`ndvi`, `extraction`, `mineral`, `safety`, `verdict`, `confidence`).
- `GET /api/v1/mines/{mine_id}/rasters/{layer}` — Rendered PNG overlay + bounding box for `ndvi_diff`, `dem_diff`, `mineral_indicative`, `safety` (for MapLibre image source).

### Auditing, Boundary Import & Closed-Loop Verification
- `POST /api/v1/audits/run` — Enqueues per-mine (or district/AOI) audit job for `date_a`, `date_b`, optional `mine_id` or AOI GeoJSON; returns `job_id`.
- `GET /api/v1/audits/jobs/{job_id}` — Poll async job progress & result summary.
- `POST /api/v1/mines/import-lease` — Upload GeoJSON (or zipped Shapefile) lease boundary + optional approved per-zone volume plan; clips/validates inside Odisha.
- `POST /api/v1/mines/auto-detect` — Auto-detect active mine footprint inside an Odisha AOI using Sentinel-2 bare-soil/pit index + OSM quarry seeding (marks `auto_detected` with reduced confidence).
- `POST /api/v1/mines/{mine_id}/verify` — Re-run audit on a newer date (`date_c`) and compute closed-loop alert transitions (`open` -> `resolved` / `persisting` / `escalated`).
- `PATCH /api/v1/mines/{mine_id}/assumptions` — Update bulk density, worthwhile depletion threshold, or NDVI loss threshold and recompute ledger/verdicts immediately.

### Ranked Alerts & Evidence Packs
- `GET /api/v1/alerts` — State-wide ranked alert list sorted by `risk_score DESC`, filterable by `district`, `mineral_type`, `status`, `severity`.
- `GET /api/v1/alerts/{alert_id}/trail` — Full closed-loop verification timeline for an alert.
- `GET /api/v1/alerts/{alert_id}/evidence-pack?format=zip|pdf` — Generates and streams a regulator Evidence Pack (`.zip` with PDF report + dated Date A/Date B/Diff PNG maps + zone GeoJSON + CSV metrics, or standalone `.pdf`).

---

## 4. Core Geospatial & ML Modules (`backend/app/engine/`)

1. **`odisha_scope.py`**: Loads `odisha_boundary.geojson` & district polygons; validates every coordinate/polygon is within Odisha; rejects or clips out-of-state geometries.
2. **`grid.py`**: Generates deterministic `250 m × 250 m` EPSG:32645 (UTM Zone 45N for Odisha) square cells clipped/intersected with the mine boundary + 250 m outer buffer (`in_lease = True/False`), projected back to WGS84 GeoJSON.
3. **`ndvi.py`**: Computes `NDVI = (B08 - B04) / (B08 + B04 + 1e-6)` for Date A and Date B; computes `ΔNDVI = NDVI_B - NDVI_A`; calculates forest/vegetation loss hectares per zone (`pixel_count_lost * pixel_area_ha` where `NDVI_A >= 0.35` and `ΔNDVI <= -0.15`).
4. **`extraction.py`**: Differences `DEM_A - DEM_B` per zone -> `volume_removed_m3 = sum(max(0, dz)) * pixel_area_m2`. Compares against approved zone plan (`vol_permitted_m3`) -> classifies `over-mined`, `under-mined`, `untouched`, or `outside_lease`.
5. **`mineral.py`**: Computes Sentinel-2 band ratios (`ferric = B04/B02`, `ferrous = B12/B08`, `laterite = B11/B12`) + runs a trained `scikit-learn` `RandomForestClassifier` on spectral bands/ratios to predict `mineral_class` (`iron_laterite`, `chromite_ultramafic`, `bauxite_aluminous`, `coal_carbonaceous`, `background`) and `mineral_score`. Explicitly tagged `"mineral-indicative, not sub-surface proof"`.
6. **`ledger.py`**: Computes `extracted_t = vol_extracted_m3 * bulk_density_t_m3`, `remaining_t = max(0, reserve_start_t - extracted_t)`, flags `is_depleted = remaining_t < worthwhile_threshold_t`.
7. **`safety.py`**: Computes slope degrees from DEM gradient + elevation change rate -> `green` / `yellow` / `red` stability tier; embeds `insar_status = "roadmap"` metadata (`Sentinel-1 InSAR deformation planned`).
8. **`scoring.py`**:
   - **Verdict hierarchy:** `illegal` (outside lease with extraction) > `over-mined` > `depleted` > `caution` (forest loss or yellow/red safety) > `safe`.
   - **Confidence score (0–100%):** Starts at `100`, subtracts deterministic penalties for `auto_detected` boundary (`-25`), missing approved plan (`-15`), cloud cover (`-0.5 * cloud_pct`), coarse 20–30 m bands/DEM (`-10`), and demo/synthetic fallback notice.
   - **Roll-ups:** Aggregates zone metrics -> mine -> district -> state.
9. **`verify.py`**: Diffs newly computed zone alerts against prior audit alerts to produce `resolved`, `persisting`, `escalated`, or `new` transitions in `alert_history`.
10. **`evidence.py`**: Renders dated before/after matplotlib PNG maps + builds a multi-section ReportLab PDF + packages `.zip` archive with GeoJSON/JSON metadata and *"Honest limits"* footer.

---

## 5. Seeded Odisha Demo Dataset (`DEMO_MODE=true`)

6 realistic sample mines covering Odisha's primary mineral belts (clearly labeled `SAMPLE / DEMO DATA`):

1. **Joda-Barbil Iron Ore Block** — *Keonjhar* (`Iron Ore`) — Over-mined pits + significant forest loss (`~18 ha` simulated).
2. **Koira-Barsuan Iron & Manganese Lease** — *Sundargarh* (`Iron & Manganese`) — Approaching depletion threshold + caution slope zones.
3. **Sukinda Valley Chromite Zone** — *Jajpur* (`Chromite`) — Auto-detected boundary extension (`lower confidence`) + `outside_lease` illegal expansion + `red` safety slope.
4. **Talcher Coalfield Block** — *Angul* (`Coal`) — Multi-date closed-loop verification demo (some alerts `resolved`, one `persisting`).
5. **Panchpatmali Bauxite Plateau** — *Koraput* (`Bauxite`) — Strong laterite/bauxite spectral signature + plateau vegetation loss.
6. **IB Valley Coal & Limestone Belt** — *Jharsuguda* (`Coal & Limestone`) — Compliant / `safe` + `under-mined` baseline contrast.

---

## 6. Frontend UI Plan (`frontend/`)

- **Branding:** `mineaudit.ai` logo, Team NEXORA badge, tagline *"One state. Every mine. One verdict."*, page titles set to `MineAudit (mineaudit.ai) — Odisha Satellite Mine Audit`.
- **Views & Modes:**
  1. **Landing Section:** Hero with tagline, 4 core audit questions answered, Odisha coverage stats (demo-badged), `"Enter Odisha Dashboard"` CTA, and `"Public Read-Only"` vs `"Regulator View"` quick selector.
  2. **Top Bar:** Odisha district/mine search autocomplete, Date A / Date B pickers, `"Run Audit"` button, Mode switch (`Public Read-Only` / `Regulator`), `DEMO DATA` indicator pill.
  3. **Left Sidebar:** Layer switcher (`Verdict`, `NDVI Loss`, `Extraction`, `Mineral-Indicative`, `Safety [Slope + InSAR Roadmap]`), District & Mineral-Type filters, Regulator Lease/Plan Upload & Auto-Detect AOI drawer.
  4. **Centre Map (MapLibre GL JS):** Locked to Odisha maxBounds, interactive drill-down (`Odisha` -> `District` -> `Mine` -> `250 m Zone`), zone popup inspector, raster overlay toggle, clear `"Mineral-indicative, not sub-surface proof"` & `"DEMO SAMPLE DATA"` contextual banners.
  5. **Right Inspector Panel:** KPI summary cards, State-wide Ranked Alert List (click to fly & inspect), Live Reserve Ledger + editable Assumptions Panel (Recharts bar/area charts), Confidence Breakdown bar, Closed-Loop Verify button & Alert Status Trail, Evidence Pack Export (`ZIP` / `PDF` in Regulator mode).
  6. **Footer ("Honest limits"):** Clear scientific caveats on surface-only satellite sensing, 10–30 m resolution vs drones, depletion alerts as field-test hypotheses, and demo-mode labeling.

---

## 7. Implementation Task List

- [ ] **Phase 1: Project Scaffolding & Odisha Geo-Data**
  - Create repo layout (`backend/`, `frontend/`, `data/`, `tests/`, `docker-compose.yml`, `Makefile`, `run.py`, `README.md`).
  - Build Odisha state + district boundary GeoJSON generator/fetcher and OSM-seeded mine definitions for the 6 demo belts.
- [ ] **Phase 2: Core Geospatial & ML Engine (`backend/app/engine/`)**
  - Implement `odisha_scope.py`, `grid.py` (250 m UTM grid), `ndvi.py`, `extraction.py`, `mineral.py` (band ratios + Random Forest), `ledger.py`, `safety.py`, `scoring.py`, `verify.py`.
  - Build synthetic-but-realistic multi-date GeoTIFF raster generator (`DEMO_MODE=true`) + Element84 STAC live adapter (`DEMO_MODE=false` fallback).
- [ ] **Phase 3: FastAPI Backend, Job Queue, Cache & Evidence Export**
  - Implement SQLite schema, precomputed cache loader, async audit job worker, lease GeoJSON/shapefile & approved-plan upload, auto-detect endpoint, closed-loop verification, and ReportLab PDF/ZIP Evidence Pack generator.
- [ ] **Phase 4: Automated Backend Tests (`tests/`)**
  - Unit & integration tests for 250 m zone grid generation, NDVI loss calculation, DEM volume differencing & plan comparison, mineral RF classifier, reserve ledger & depletion threshold, confidence scoring, state/district/mine roll-ups, statewide alert ranking, and closed-loop verification.
- [ ] **Phase 5: React + Vite + MapLibre Frontend (`frontend/`)**
  - Build landing hero + Odisha MapLibre dashboard, layer toggles, Public vs Regulator views, Recharts reserve ledger & NDVI/extraction charts, assumptions panel, lease upload / auto-detect modals, closed-loop verify flow, and Evidence Pack download.
- [ ] **Phase 6: Verification, Browser Testing & Docs**
  - Run `pytest` and frontend build.
  - Launch full stack locally, open in headless/live browser via browser subagent, verify every flow, capture screenshots, fix any visual/functional bugs.
  - Finalize `README.md` with setup, one-command run, and 5-minute demo script.

