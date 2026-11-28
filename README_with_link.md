# MineAudit AI (`mineaudit.ai`) — Odisha Satellite Mine Audit Platform

An offline-ready Streamlit GIS & AI auditing workbench covering **all mining belts of Odisha, India** (`iron ore`, `manganese`, `chromite`, `bauxite`, `coal`, `limestone`, and `other`).

**🌐 Live demo:** [https://pose-seek-swaziland-arrived.trycloudflare.com](https://pose-seek-swaziland-arrived.trycloudflare.com)

> The live demo runs through a temporary Cloudflare tunnel, so the link only works while the app is running on the host machine and may change when it restarts.

---

## Project Structure

```text
├── app.py                              # Main Streamlit app (Auth guard, 10 pages, sidebar Mine Selector & Data Input)
├── .streamlit/config.toml              # Green/earth light theme
├── requirements.txt                    # Python dependencies (including bcrypt, geopandas, shapely)
├── README.md                           # Setup, auth guide, offline fallback note & input formats
├── users.db                            # Auto-created SQLite DB (users, lockout attempts, per-user mines & audits)
├── modules/
│   ├── auth.py                         # SQLite + bcrypt login/signup, 5-try lockout, 30m inactivity timeout, role guards
│   ├── odisha_directory.py             # Odisha state/district GeoJSON, real Odisha mine directory, bounds validation & search
│   ├── io_loader.py                    # File upload + URL download (requests w/ timeout), GeoTIFF/RGB/DEM loaders, thumbnails
│   ├── vegetation.py                   # True NDVI (NIR+Red) & Visible Greenness Index (ExG for RGB), trees lost & replanting
│   ├── extraction.py                   # DEM differencing volume (m³) & reserve ledger
│   ├── zones.py                        # Configurable NxN grid (5x5 to 20x20), proportional reserves & terrain slope
│   ├── classifier.py                   # Editable zone safety/compliance classifier & mine-labeled alerts
│   ├── replanting.py                   # Safe low-vegetation zone picker & native Indian species matcher
│   ├── map_viz.py                      # Folium MarkerCluster Odisha map + offline Plotly Odisha fallback + zone maps
│   ├── report_gen.py                   # HTML & ReportLab PDF summary report generator
│   └── demo_generator.py               # Per-mine synthetic SAMPLE DATA generator
├── sample_data/
│   ├── odisha_boundary.geojson
│   ├── odisha_districts.geojson
│   ├── odisha_mines.csv                # Seeded real Odisha mines across all major belts
│   ├── odisha_mines.geojson
│   └── native_species.csv
└── tests/
    └── test_mineaudit_streamlit.py
```

---

## How to Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Open **http://localhost:8501** (local) or the live demo at [https://pose-seek-swaziland-arrived.trycloudflare.com](https://pose-seek-swaziland-arrived.trycloudflare.com).

> **Offline Map Note:** Base OpenStreetMap tiles require internet access. When offline (or by toggling **"Offline vector map fallback"** in *Mine Finder* / *Odisha Overview*), the app renders an interactive **Plotly scatter map over the bundled Odisha boundary GeoJSON** so the mine selector and directory still work completely offline.

### Run Unit Tests
```bash
python -m pytest tests/test_mineaudit_streamlit.py -v
```

---

## Authentication, Roles & Direct Login

- **Local Prototype Login:** User accounts are stored in SQLite (`users.db`) with `bcrypt` password hashing (minimum 8 characters), 5-attempt / 5-minute lockout, and 30-minute inactivity auto-logout. *Note: This is a local prototype login; for production deployment, run behind HTTPS and a hosted identity provider.*
- **Roles:**
  - **Regulator:** Full access across Odisha, can upload/audit mines, export PDF/HTML reports, and view all users' audit summaries in *Odisha Overview*.
  - **Mine Operator:** Can add mines, upload data, run audits, and view alerts & report previews.
  - **Viewer:** Read-only access to maps, dashboards, and alerts (no uploads, no report exports).
- **Direct Login Profiles (Pre-seeded in `users.db`):**
  - **Arjun Patnaik (Regulator — Odisha DMG):** `arjun.patnaik@odishamineaudit.in` / `Odisha@Reg2026`
  - **Satyajit Mohanty (Mine Operator — Keonjhar):** `satyajit.mohanty@odishamineaudit.in` / `Odisha@Opr2026`
  - **Ananya Tripathy (Viewer — Public Audit Portal):** `ananya.tripathy@odishamineaudit.in` / `Odisha@View2026`
- **Opening the App:** Opening `http://localhost:8501` automatically logs in directly as **Arjun Patnaik (Regulator)** with a top-bar role switcher to jump directly between profiles.
- **Disabling Auto-Seeded Accounts for Production:**
  ```bash
  # PowerShell
  $env:DISABLE_DEFAULT_ACCOUNTS="true"; streamlit run app.py
  ```
  ```bash
  # Bash / macOS / Linux
  DISABLE_DEFAULT_ACCOUNTS=true streamlit run app.py
  ```

---

## Expected Input Formats

| Input | Accepted Formats | Example Values / Notes |
| :--- | :--- | :--- |
| **Satellite Before / After** | Upload or URL: `.tif` / `.tiff` (`R,G,B,NIR` for true NDVI) or `.png` / `.jpg` (RGB Excess Green approximation) | Years: `2020`, `2025` |
| **DEM Before / After** | Upload or URL: `.tif` / `.tiff` (metres) or grayscale `.png` / `.jpg` | Grayscale Min/Max elev: `100 m` – `550 m` |
| **Pixel Resolution** | Number (metres/pixel) | `30` (Landsat) or `10` (Sentinel-2) |
| **Mine Directory Upload** | `.csv` or `.geojson` | Columns: `mine_name, district, mineral, latitude, longitude, lease_area_ha` (rows outside Odisha are dropped) |
| **Mine Lease Boundary** | `.geojson` / `.json` | Polygo