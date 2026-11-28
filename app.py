"""MineAudit AI (mineaudit.ai) — Unified Single-Page Odisha Satellite & 3D Mine Audit Platform."""
from __future__ import annotations

import hashlib
from datetime import date, timedelta
from typing import Any

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from modules.auth import (
    DEFAULT_ACCOUNTS,
    assert_role,
    can_export_report,
    can_upload_or_audit,
    direct_login_profile,
    dispatch_govt_notice,
    list_dispatched_notices,
    load_audit_summaries,
    load_user_mines,
    logout_session,
    require_login,
    save_user_audit_summary,
    save_user_mine,
    update_notice_status,
)
from modules.classifier import classify_zones, generate_alerts
from modules.demo_generator import load_demo_bundle_for_mine
from modules.extraction import compute_extraction_audit
from modules.io_loader import (
    align_inputs,
    download_from_url,
    load_mine_pdf_package,
)
from modules.map_viz import (
    build_3d_cross_section,
    build_3d_mine_surface,
    build_folium_zone_map,
    build_odisha_directory_map,
    build_offline_odisha_plotly_map,
    build_zone_matrix_heatmap,
    chart_extraction_by_zone,
    chart_ndvi_canopy_shift,
    chart_replanting_sites,
    chart_tree_compliance_budget,
    chart_veg_loss_by_zone,
)
from modules.odisha_directory import (
    MINERAL_COLORS,
    MINERAL_DENSITIES,
    MINERAL_TYPES,
    build_manual_mine_record,
    filter_mines,
    get_districts_geojson,
    get_odisha_geojson,
    load_base_odisha_mines,
    merge_user_mines,
    validate_and_parse_uploaded_mines,
)
from modules.replanting import BUILTIN_NATIVE_SPECIES, SPECIES_NOTICE, plan_replanting
from modules.report_gen import generate_html_report, generate_mine_package_pdf, generate_pdf_report
from modules.vegetation import FOREST_DENSITY_PRESETS, analyze_vegetation
from modules.zones import build_zone_grid


st.set_page_config(
    page_title="MineAudit AI (mineaudit.ai) — Odisha 3D Mine Audit",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="auto",
)

# Unified Dark-Emerald Command-Center Theme + Smooth Single-Page Anchor Nav
st.markdown(
    """
    <style>
      html { scroll-behavior: smooth; }
      .stApp {
        background: radial-gradient(circle at top right, #0e2026 0%, #081014 55%, #060b0e 100%);
        color: #f1f5f9;
      }
      section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0c171c 0%, #091216 100%);
        border-right: 1px solid #1b3138;
      }
      .top-nav-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        background: rgba(12, 23, 28, 0.92);
        border: 1px solid #1e353d;
        border-radius: 12px;
        padding: 8px 12px;
        margin-bottom: 14px;
      }
      .top-nav-pill {
        display: inline-block;
        padding: 5px 12px;
        border-radius: 999px;
        background: rgba(16, 185, 129, 0.10);
        border: 1px solid rgba(52, 211, 153, 0.25);
        color: #e2e8f0 !important;
        text-decoration: none !important;
        font-size: 12px;
        font-weight: 600;
        transition: all 0.15s ease;
      }
      .top-nav-pill:hover {
        background: rgba(16, 185, 129, 0.28);
        border-color: #34d399;
        color: #ffffff !important;
      }
      .side-nav-link {
        display: block;
        padding: 6px 10px;
        margin-bottom: 4px;
        border-radius: 8px;
        color: #cbd5e1 !important;
        text-decoration: none !important;
        font-size: 13px;
        font-weight: 600;
        background: rgba(15, 27, 33, 0.55);
        border: 1px solid #192d34;
      }
      .side-nav-link:hover {
        background: rgba(16, 185, 129, 0.18);
        border-color: #10b981;
        color: #ffffff !important;
      }
      .hero-card {
        background: linear-gradient(135deg, rgba(16,185,129,0.14) 0%, rgba(14,165,233,0.08) 55%, rgba(15,27,33,0.95) 100%);
        border: 1px solid rgba(52, 211, 153, 0.28);
        border-radius: 16px;
        padding: 22px 26px;
        margin-bottom: 16px;
        box-shadow: 0 18px 42px rgba(0,0,0,0.35);
      }
      .problem-card {
        background: rgba(15, 27, 33, 0.88);
        border: 1px solid #1e353d;
        border-top: 3px solid #10b981;
        border-radius: 12px;
        padding: 14px 13px;
        min-height: 128px;
      }
      .kpi-card {
        background: linear-gradient(180deg, #101e25 0%, #0c161b 100%);
        border: 1px solid #1e353d;
        border-radius: 12px;
        padding: 12px 14px;
        box-shadow: 0 6px 18px rgba(0,0,0,0.25);
      }
      .kpi-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.7px; color: #94a3b8; font-weight: 600; }
      .kpi-value { font-size: 22px; font-weight: 800; color: #f8fafc; margin: 3px 0 2px 0; white-space: nowrap; }
      .kpi-sub { font-size: 11px; color: #34d399; font-weight: 600; }
      .auth-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(16, 185, 129, 0.14);
        border: 1px solid rgba(52, 211, 153, 0.35);
        color: #a7f3d0;
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
      }
      .mine-banner {
        background: linear-gradient(90deg, rgba(16,185,129,0.14) 0%, rgba(15,27,33,0.92) 100%);
        border: 1px solid rgba(52, 211, 153, 0.32);
        border-left: 5px solid #10b981;
        border-radius: 12px;
        padding: 11px 16px;
        margin-bottom: 12px;
        font-size: 13px;
        color: #e2e8f0;
      }
      .section-anchor {
        padding-top: 8px;
        margin-top: 22px;
        border-top: 1px solid #1b3138;
      }
      .limits-box {
        background: rgba(15, 27, 33, 0.9);
        border: 1px solid #1e353d;
        border-left: 4px solid #38bdf8;
        padding: 12px 16px;
        border-radius: 8px;
        font-size: 12.5px;
        color: #cbd5e1;
        margin-top: 12px;
      }
      @media (max-width: 768px) {
        .hero-card { padding: 14px 16px; }
        .hero-card h1 { font-size: 22px !important; line-height: 1.25; }
        .top-nav-pill { padding: 6px 10px; font-size: 11.5px; }
        .kpi-card { padding: 10px 11px; margin-bottom: 6px; }
        .kpi-value { font-size: 18px; white-space: normal; }
        .mine-banner { font-size: 12px; padding: 9px 12px; }
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# DIRECT LOGIN / AUTHENTICATION GUARD
# ==============================================================================
current_user = require_login()
user_id = int(current_user["id"])
user_role = str(current_user["role"])

SECTIONS = [
    ("sec-home", "🏠 Home"),
    ("sec-finder", "🗺️ Mine Finder"),
    ("sec-input", "📂 Data Input"),
    ("sec-dashboard", "📊 Dashboard"),
    ("sec-3d", "⛰️ 3D Mine View"),
    ("sec-safety", "🦺 Safety Map"),
    ("sec-trees", "🌳 Trees"),
    ("sec-alerts", "🚨 Alerts & Dispatch"),
    ("sec-report", "📄 Report"),
]


def _default_mine_state(mine_row: dict[str, Any]) -> dict[str, Any]:
    mineral = str(mine_row.get("mineral", "iron ore")).lower()
    lease_ha = float(mine_row.get("lease_area_ha") or 500.0)
    baseline = load_demo_bundle_for_mine(mine_row)
    return {
        **baseline,
        "mine_name": str(mine_row["mine_name"]),
        "state": "Odisha",
        "district": str(mine_row["district"]),
        "mineral_type": mineral,
        "mine_area_ha_override": lease_ha,
    }


def _init_app_state(all_mines_df: pd.DataFrame) -> None:
    if "mine_store" not in st.session_state:
        st.session_state["mine_store"] = {}
    if "selected_mine_id" not in st.session_state:
        st.session_state["selected_mine_id"] = str(all_mines_df.iloc[0]["mine_id"])
    if "offline_map_mode" not in st.session_state:
        st.session_state["offline_map_mode"] = False
    if "show_all_mines" not in st.session_state:
        st.session_state["show_all_mines"] = True


def _get_mine_state(mine_row: dict[str, Any]) -> dict[str, Any]:
    mid = str(mine_row["mine_id"])
    store = st.session_state["mine_store"]
    if mid not in store:
        store[mid] = _default_mine_state(mine_row)
    return store[mid]


def _render_kpi_cards(items: list[tuple[str, str, str, str]]) -> None:
    cols = st.columns(len(items))
    for col, (label, value, sub, accent) in zip(cols, items):
        col.markdown(
            f"""
            <div class="kpi-card" style="border-top:3px solid {accent};">
              <div class="kpi-label">{label}</div>
              <div class="kpi-value">{value}</div>
              <div class="kpi-sub" style="color:{accent};">{sub}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_assumptions_box(veg_label: str | None = None) -> None:
    extra = f"<br>• <b>Vegetation Index:</b> {veg_label}" if veg_label else ""
    st.markdown(
        f"""
        <div class="limits-box">
          <b>Assumptions &amp; Limitations:</b>
          Satellite imagery captures surface signatures only—not sub-surface ore bodies.
          Reserve numbers, remaining tonnage, and tree loss counts are <b>estimates</b>.
          Mine directory coordinates marked <i>approximate</i> should be verified on site.
          Upload site-specific GeoTIFFs or DEMs in <b>Data Input</b> to override the pre-loaded Odisha baseline dataset.
          {extra}
        </div>
        """,
        unsafe_allow_html=True,
    )


base_mines_df = load_base_odisha_mines()
user_added_mines = load_user_mines(user_id)
all_mines_df = merge_user_mines(base_mines_df, user_added_mines)
_init_app_state(all_mines_df)

# ==============================================================================
# SIDEBAR — Jump Links, Odisha Mine Selector, Mine Details & Rules
# ==============================================================================
with st.sidebar:
    st.markdown(
        "<div style='font-size:22px;font-weight:800;color:#34d399;'>🌿 MineAudit AI</div>"
        "<div style='font-size:12px;color:#94a3b8;margin-bottom:10px;'>mineaudit.ai · Single-Page Odisha Workspace</div>",
        unsafe_allow_html=True,
    )

    st.markdown("**Quick Jump (All on One Page)**")
    side_links_html = "".join(
        f"<a class='side-nav-link' href='#{sec_id}'>{sec_lbl}</a>" for sec_id, sec_lbl in SECTIONS
    )
    st.markdown(side_links_html, unsafe_allow_html=True)

    st.divider()
    st.subheader("📍 Odisha Mine Selector")

    districts_list = ["All"] + sorted(all_mines_df["district"].dropna().astype(str).unique().tolist())
    minerals_list = ["All"] + sorted(all_mines_df["mineral"].dropna().astype(str).unique().tolist())

    f_dist = st.selectbox("District (Odisha only)", districts_list)
    f_min = st.selectbox("Mineral type", minerals_list)
    f_search = st.text_input("Search mine name", placeholder="e.g. Joda, Sukinda, Talcher...")

    filtered_df = filter_mines(all_mines_df, district=f_dist, mineral=f_min, search_text=f_search)
    st.session_state["show_all_mines"] = st.checkbox("Show all mines on map", value=st.session_state["show_all_mines"])

    if filtered_df.empty:
        st.warning("No Odisha mines match those filters.")
        active_mine_row = all_mines_df.iloc[0].to_dict()
    else:
        mine_options = filtered_df["mine_id"].tolist()
        label_map = {
            r["mine_id"]: f"{r['mine_name']} ({r['district']} · {r['mineral']})"
            for _, r in filtered_df.iterrows()
        }
        cur_id = st.session_state["selected_mine_id"]
        idx_sel = mine_options.index(cur_id) if cur_id in mine_options else 0
        chosen_id = st.selectbox(
            f"Matching mines ({len(filtered_df)})",
            mine_options,
            index=idx_sel,
            format_func=lambda x: label_map.get(x, x),
        )
        if chosen_id != cur_id:
            st.session_state["selected_mine_id"] = chosen_id
            st.rerun()
        active_mine_row = all_mines_df[all_mines_df["mine_id"] == st.session_state["selected_mine_id"]].iloc[0].to_dict()

    mine_id = str(active_mine_row["mine_id"])
    mstate = _get_mine_state(active_mine_row)

    with st.expander("⛏️ Mine Details Form (Odisha)", expanded=False):
        readonly_form = not can_upload_or_audit(user_role)
        mstate["mine_name"] = st.text_input("Mine name", mstate["mine_name"], disabled=readonly_form, key=f"mname_{mine_id}")
        st.text_input("State (locked)", value="Odisha", disabled=True, key=f"mstate_{mine_id}")
        mstate["district"] = st.text_input("District", mstate["district"], disabled=readonly_form, key=f"mdist_{mine_id}")
        min_idx = MINERAL_TYPES.index(mstate["mineral_type"]) if mstate["mineral_type"] in MINERAL_TYPES else 0
        chosen_min = st.selectbox("Mineral type", MINERAL_TYPES, index=min_idx, disabled=readonly_form, key=f"mmin_{mine_id}")
        if chosen_min != mstate["mineral_type"]:
            mstate["mineral_type"] = chosen_min
            mstate["density_t_m3"] = MINERAL_DENSITIES.get(chosen_min, 3.0)

        mstate["density_t_m3"] = st.number_input("Density (t/m³)", 0.5, 8.0, float(mstate["density_t_m3"]), 0.1, disabled=readonly_form, key=f"mden_{mine_id}")
        mstate["approved_total_reserve_t"] = st.number_input("Approved total reserve (tonnes)", 1000.0, value=float(mstate["approved_total_reserve_t"]), step=1_000_000.0, disabled=readonly_form, key=f"mres_{mine_id}")
        mstate["approved_extraction_limit_t"] = st.number_input("Approved extraction limit (tonnes)", 1000.0, value=float(mstate["approved_extraction_limit_t"]), step=500_000.0, disabled=readonly_form, key=f"mlim_{mine_id}")
        mstate["trees_permitted_cut"] = st.number_input("Trees permitted to cut", 0, value=int(mstate["trees_permitted_cut"]), step=500, disabled=readonly_form, key=f"mtree_{mine_id}")
        mstate["replanting_ratio"] = st.selectbox("Replanting ratio", ["1:1", "1:2", "1:3"], index=["1:1", "1:2", "1:3"].index(mstate["replanting_ratio"]), disabled=readonly_form, key=f"mrat_{mine_id}")
        mstate["soil_rainfall_notes"] = st.text_area("Soil / rainfall notes", mstate["soil_rainfall_notes"], disabled=readonly_form, key=f"msoil_{mine_id}")

    with st.expander("🎛️ Zone Grid & Rules", expanded=True):
        default_gn = int(mstate.get("default_grid_n", 8))
        grid_n = st.slider("Zone grid size (N × N)", 5, 20, default_gn, key=f"gn_{mine_id}")
        mstate["min_worthwhile_reserve_pct"] = st.slider("Min worthwhile reserve (%)", 5.0, 50.0, float(mstate["min_worthwhile_reserve_pct"]), 1.0, key=f"mw_{mine_id}")
        default_msl = float(mstate.get("default_max_slope_deg", 45.0))
        max_slope_deg = st.slider("Max safe slope (degrees)", 15.0, 70.0, default_msl, 1.0, key=f"msl_{mine_id}")
        default_mdr = float(mstate.get("default_max_drop_m", 28.0))
        max_recent_drop_m = st.slider("Max safe drop (m)", 5.0, 60.0, default_mdr, 1.0, key=f"mdr_{mine_id}")
        preset_keys = list(FOREST_DENSITY_PRESETS.keys())
        default_fp = mstate.get("default_forest_preset", preset_keys[0])
        fp_idx = preset_keys.index(default_fp) if default_fp in preset_keys else 0
        forest_preset = st.selectbox("Forest type density", preset_keys, index=fp_idx, key=f"fp_{mine_id}")
        tree_density_per_ha = st.number_input("Tree density (trees/ha)", 10, 1500, FOREST_DENSITY_PRESETS[forest_preset], key=f"td_{mine_id}")


# ==============================================================================
# COMPUTE AUDIT FOR SELECTED MINE
# ==============================================================================
sb, sa, db, da = mstate["sat_before"], mstate["sat_after"], mstate["dem_before"], mstate["dem_after"]
sb, sa, db, da, align_notes = align_inputs(sb, sa, db, da)
px_m = float(mstate["pixel_size_m"])
density = float(mstate["density_t_m3"])
reserve_t = float(mstate["approved_total_reserve_t"])
limit_t = float(mstate["approved_extraction_limit_t"])

veg_res = analyze_vegetation(sb, sa, pixel_res_m=px_m, tree_density_per_ha=float(tree_density_per_ha), replanting_ratio=mstate["replanting_ratio"])
ext_res = compute_extraction_audit(db.elevation_m, da.elevation_m, pixel_res_m=px_m, density_t_m3=density, approved_total_reserve_t=reserve_t, approved_extraction_limit_t=limit_t)
bounds = db.bounds_wgs84 or sb.bounds_wgs84
zones_df = build_zone_grid(
    grid_n=grid_n, dem_before_m=db.elevation_m, dem_after_m=da.elevation_m, extraction=ext_res, vegetation=veg_res,
    pixel_res_m=px_m, density_t_m3=density, approved_total_reserve_t=reserve_t, approved_extraction_limit_t=limit_t,
    bounds_wgs84=bounds, default_center=(float(active_mine_row["latitude"]), float(active_mine_row["longitude"])),
)
classified_df = classify_zones(zones_df, min_worthwhile_reserve_pct=float(mstate["min_worthwhile_reserve_pct"]), max_slope_deg=float(max_slope_deg), max_recent_drop_m=float(max_recent_drop_m))
alerts = generate_alerts(classified_df, replanting_required=veg_res.replanting_required, trees_lost_est=veg_res.trees_lost_est, trees_permitted_cut=int(mstate["trees_permitted_cut"]))
replant_df, species_note = plan_replanting(classified_df, replanting_required=veg_res.replanting_required, soil_rainfall_notes=mstate["soil_rainfall_notes"], custom_species_df=mstate.get("species_df"))

statuses = set(classified_df["status"])
overall_verdict = (
    "unsafe" if "Unsafe" in statuses
    else "over-mined" if "Over-mined" in statuses
    else "depleted" if "Depleted" in statuses
    else "caution" if "Caution" in statuses
    else "safe"
)
save_user_audit_summary(
    user_id,
    {
        "mine_id": mine_id, "mine_name": mstate["mine_name"], "district": mstate["district"],
        "mineral": mstate["mineral_type"], "verdict": overall_verdict,
        "extracted_tonnes": ext_res.extracted_tonnes, "remaining_pct": ext_res.pct_remaining,
        "veg_lost_ha": veg_res.area_lost_ha, "trees_to_replant": veg_res.replanting_required,
        "is_demo": False,
    },
)

# ==============================================================================
# TOP BAR (Direct Login Session Status + Profile Switcher + Selected Mine + Pill Jump Bar)
# ==============================================================================
hdr_l, hdr_mid, hdr_r = st.columns([3.0, 2.2, 1.0])
with hdr_l:
    st.markdown(
        f"<div style='padding-top:4px;'>"
        f"<span class='auth-badge'>● Direct Login Active: {current_user['full_name']} ({user_role})</span> "
        f"<span style='font-size:12px;color:#94a3b8;margin-left:8px;'>{current_user['organisation']}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )
with hdr_mid:
    profile_labels = [f"{p[0]} · {p[3]}" for p in DEFAULT_ACCOUNTS]
    profile_emails = [p[1] for p in DEFAULT_ACCOUNTS]
    cur_email = current_user["email"]
    cur_p_idx = profile_emails.index(cur_email) if cur_email in profile_emails else 0
    picked_profile = st.selectbox("Direct Role Switch", profile_labels, index=cur_p_idx, label_visibility="collapsed", key="top_role_switch")
    picked_email = profile_emails[profile_labels.index(picked_profile)]
    if picked_email != cur_email and cur_email in profile_emails:
        direct_login_profile(picked_email)
        st.rerun()
with hdr_r:
    if st.button("Logout", key="top_logout", use_container_width=True):
        logout_session(st.session_state, notice="Signed out. Use direct login or enter credentials below.")
        st.rerun()

qual = str(active_mine_row.get("coordinates_quality", "approximate"))
qual_msg = "⚠️ Approximate coordinates — verify location on site" if qual == "approximate" else "✅ Exact coordinates"
st.markdown(
    f"""
    <div class="mine-banner">
      <b style="color:#34d399;">Selected Mine:</b> <b>{active_mine_row['mine_name']}</b> ({mine_id}) &nbsp;|&nbsp;
      <b>District:</b> {active_mine_row['district']}, Odisha &nbsp;|&nbsp;
      <b>Mineral:</b> {str(active_mine_row['mineral']).title()} &nbsp;|&nbsp;
      <b>Lease:</b> {active_mine_row.get('lease_area_ha', '—')} ha &nbsp;|&nbsp;
      <span style="color:#fbbf24;">{qual_msg}</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# Top pill jump bar across every section on this single page
pills_html = "".join(f"<a class='top-nav-pill' href='#{sid}'>{slbl}</a>" for sid, slbl in SECTIONS)
st.markdown(f"<div class='top-nav-bar'>{pills_html}</div>", unsafe_allow_html=True)

# ==============================================================================
# SECTION 1: HOME OVERVIEW
# ==============================================================================
st.markdown("<div id='sec-home'></div>", unsafe_allow_html=True)
st.markdown(
    f"""
    <div class="hero-card">
      <div style="font-size:12px;font-weight:700;letter-spacing:1.2px;color:#34d399;text-transform:uppercase;">
        mineaudit.ai · Unified Single-Page Odisha Workspace · Signed in as {current_user['full_name']} ({user_role})
      </div>
      <h1 style="margin:6px 0 8px 0;font-size:34px;color:#ffffff;">One state. Every mine. One workspace.</h1>
      <p style="font-size:14.5px;color:#cbd5e1;max-width:900px;margin:0;">
        Scroll or jump to any tool below — Odisha Mine Finder, Data Input, Audit Dashboard, Interactive 3D Mine Terrain,
        Worker Safety Map, Tree Loss &amp; Replanting Planner, Government Alert Dispatch, and Report Export are all live on this page.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

cols_p = st.columns(5)
for col, (t, d) in zip(
    cols_p,
    [
        ("1. Reserve Tracking", "Measures excavated m³ & tonnes from DEM drops vs approved reserve."),
        ("2. Over-Mining Alerts", "Flags grid zones exceeding permitted extraction limits."),
        ("3. 3D Slope & Safety", "Inspects interactive 3D pit benches & flags steep unsafe slopes."),
        ("4. Tree Loss Audit", "Quantifies forest ha & estimated trees lost (NDVI or RGB ExG)."),
        ("5. Replanting Planner", "Matches safe open zones with native Odisha tree species."),
    ],
):
    col.markdown(
        f"<div class='problem-card'><div style='font-weight:700;color:#34d399;margin-bottom:5px;font-size:13.5px;'>{t}</div>"
        f"<div style='font-size:12px;color:#cbd5e1;line-height:1.4;'>{d}</div></div>",
        unsafe_allow_html=True,
    )

# ==============================================================================
# SECTION 2: ODISHA MINE FINDER & DIRECTORY
# ==============================================================================
st.markdown("<div id='sec-finder' class='section-anchor'></div>", unsafe_allow_html=True)
st.header("🗺️ 1. Odisha Mine Finder & Directory")
odisha_geo = get_odisha_geojson()
districts_geo = get_districts_geojson()

ctrl_1, ctrl_2, ctrl_3 = st.columns([1.8, 1.5, 2.7])
basemap_choice = ctrl_1.selectbox(
    "Live Map Layer",
    ["Real Satellite (Hybrid)", "Topographic Terrain", "Dark Command Base", "Street Map"],
    key="finder_basemap_mode",
)
st.session_state["offline_map_mode"] = ctrl_2.toggle("Offline vector fallback", value=st.session_state["offline_map_mode"])
ctrl_3.markdown(
    "<div style='padding-top:26px;'>Legend: " + " ".join(
        f"<span style='display:inline-block;padding:2px 8px;border-radius:99px;background:{col};color:#fff;font-size:11px;margin-right:4px;'>{m.title()}</span>"
        for m, col in MINERAL_COLORS.items()
    ) + "</div>",
    unsafe_allow_html=True,
)

if st.session_state["offline_map_mode"]:
    st.plotly_chart(
        build_offline_odisha_plotly_map(
            filtered_df if st.session_state["show_all_mines"] else filtered_df[filtered_df["mine_id"] == mine_id],
            odisha_geo, selected_mine=active_mine_row,
        ),
        use_container_width=True,
        key="offline_finder_plotly",
    )
else:
    dir_map = build_odisha_directory_map(
        mines_df=filtered_df, odisha_geojson=odisha_geo, districts_geojson=districts_geo,
        selected_mine=active_mine_row, show_all_mines=st.session_state["show_all_mines"],
        selected_boundary_geojson=mstate.get("boundary_geojson"),
        basemap_mode=basemap_choice,
    )
    map_ret = st_folium(dir_map, height=470, use_container_width=True, key=f"odisha_finder_map_{mine_id}_{basemap_choice}")
    clicked_tip = (map_ret or {}).get("last_object_clicked_tooltip")
    if clicked_tip:
        for _, mr in all_mines_df.iterrows():
            if mr["mine_name"] in str(clicked_tip) and mr["mine_id"] != mine_id:
                st.session_state["selected_mine_id"] = mr["mine_id"]
                st.rerun()

with st.expander(f"📋 View Odisha Mine Directory Table ({len(filtered_df)} matching) & Add Mines", expanded=False):
    st.dataframe(
        filtered_df[["mine_id", "mine_name", "operator", "district", "block_area", "mineral", "latitude", "longitude", "lease_area_ha", "coordinates_quality"]],
        use_container_width=True, hide_index=True,
    )
    if can_upload_or_audit(user_role):
        t_up, t_man = st.tabs(["Upload CSV / GeoJSON of Mines", "Add Single Mine Manually"])
        with t_up:
            up_dir = st.file_uploader("Upload mines CSV or GeoJSON (must lie inside Odisha)", type=["csv", "geojson", "json"], key="dir_upload")
            if up_dir is not None and st.button("Import Mines to My Directory"):
                try:
                    valid_rows, warns = validate_and_parse_uploaded_mines(up_dir.getvalue(), up_dir.name)
                    for w in warns:
                        st.warning(w)
                    for vr in valid_rows:
                        save_user_mine(user_id, vr)
                    st.success(f"Added {len(valid_rows)} Odisha mine(s).")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        with t_man:
            with st.form("add_manual_mine"):
                mc1, mc2, mc3 = st.columns(3)
                m_name = mc1.text_input("Mine name")
                m_dist = mc2.text_input("Odisha District", value="Keonjhar")
                m_min = mc3.selectbox("Mineral", MINERAL_TYPES)
                mc4, mc5, mc6 = st.columns(3)
                m_lat = mc4.number_input("Latitude (°N)", value=21.98, format="%.5f")
                m_lon = mc5.number_input("Longitude (°E)", value=85.42, format="%.5f")
                m_ha = mc6.number_input("Lease area (ha)", value=350.0, min_value=1.0)
                m_qual = st.radio("Coordinates quality", ["exact", "approximate"], horizontal=True)
                if st.form_submit_button("Add Mine to Odisha Directory"):
                    try:
                        rec = build_manual_mine_record(m_name, m_dist, m_min, m_lat, m_lon, lease_area_ha=m_ha, coordinates_quality=m_qual)
                        save_user_mine(user_id, rec)
                        st.session_state["selected_mine_id"] = rec["mine_id"]
                        st.success(f"Added {rec['mine_name']}!")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

# ==============================================================================
# SECTION 3: DATA INPUT & IMAGERY PREVIEW
# ==============================================================================
st.markdown("<div id='sec-input' class='section-anchor'></div>", unsafe_allow_html=True)
st.header(f"📂 2. Data Input & Imagery Preview — {active_mine_row['mine_name']}")
st.caption(f"Active dataset source: **{mstate.get('data_source_label', 'Odisha Baseline Satellite & DEM')}**")

for note in align_notes:
    st.warning(note)

c_img1, c_img2, c_img3, c_img4 = st.columns(4)
c_img1.image(sb.rgb_preview, caption=f"Satellite Before ({mstate['year_before']})", use_container_width=True)
c_img2.image(sa.rgb_preview, caption=f"Satellite After ({mstate['year_after']})", use_container_width=True)
c_img3.image(db.preview_rgb, caption="DEM Before (Elevation)", use_container_width=True)
c_img4.image(da.preview_rgb, caption="DEM After (Elevation)", use_container_width=True)

if can_upload_or_audit(user_role):
    with st.expander("📄 Upload Single All-in-One Mine Audit PDF (All Mine Info, Sat Before/After, DEM Before/After & Species)", expanded=True):
        act_c1, act_c2, act_c3 = st.columns([2.1, 1.4, 1.3])
        src_mode = act_c1.radio(
            "PDF Input Method",
            ["Upload All-in-One PDF", "Paste PDF URL"],
            horizontal=True,
            key=f"pdf_src_{mine_id}",
            label_visibility="collapsed",
        )
        pkg_pdf_bytes = generate_mine_package_pdf(mstate, active_mine_row)
        act_c2.download_button(
            "⬇️ Sample Mine PDF",
            data=pkg_pdf_bytes,
            file_name=f"MineAudit_Package_{mine_id}.pdf",
            mime="application/pdf",
            key=f"dl_pkg_{mine_id}",
            use_container_width=True,
        )
        if act_c3.button("🔄 Restore Baseline", key=f"rst_{mine_id}", use_container_width=True):
            mstate.update(_default_mine_state(active_mine_row))
            mstate.pop("last_pdf_digest", None)
            mstate.pop("pdf_summary", None)
            st.rerun()

        if src_mode == "Upload All-in-One PDF":
            up_pdf = st.file_uploader(
                "Upload 1 PDF containing mine details, Satellite Before/After, DEM Before/After, Lease Boundary & Native Species",
                type=["pdf"],
                key=f"up_pdf_{mine_id}",
            )
            if up_pdf is not None:
                raw_pdf = up_pdf.getvalue()
                digest = hashlib.md5(raw_pdf).hexdigest()
                if mstate.get("last_pdf_digest") != digest:
                    try:
                        assert_role(user_role, "upload_or_audit")
                        parsed = load_mine_pdf_package(raw_pdf, up_pdf.name, fallback_state=mstate)
                        mstate.update(parsed["updates"])
                        mstate["last_pdf_digest"] = digest
                        mstate["pdf_summary"] = parsed["summary"]
                        st.rerun()
                    except Exception as exc:
                        st.error(f"PDF parsing failed: {exc}")
        else:
            pdf_url = st.text_input("Direct URL to MineAudit PDF", key=f"url_pdf_{mine_id}", placeholder="https://.../mine_package.pdf")
            if st.button("Fetch & Load PDF", key=f"btn_pdf_{mine_id}"):
                if not pdf_url.strip():
                    st.warning("Please paste a valid http/https PDF URL first.")
                else:
                    try:
                        assert_role(user_role, "upload_or_audit")
                        raw_pdf, fname = download_from_url(pdf_url)
                        parsed = load_mine_pdf_package(raw_pdf, fname, fallback_state=mstate)
                        mstate.update(parsed["updates"])
                        mstate["last_pdf_digest"] = hashlib.md5(raw_pdf).hexdigest()
                        mstate["pdf_summary"] = parsed["summary"]
                        st.rerun()
                    except Exception as exc:
                        st.error(f"PDF download/parse failed: {exc}")

        if mstate.get("pdf_summary"):
            ps = mstate["pdf_summary"]
            st.success(
                f"✅ Loaded All-in-One PDF **{ps['filename']}** ({ps['pages']} pages · {ps['images_extracted']} rasters extracted · "
                f"DEM scale {ps['dem_range_m'][0]:.1f}m – {ps['dem_range_m'][1]:.1f}m) — Extracted: {', '.join(ps['parsed_fields'][:10])}"
            )
            for w in ps.get("warnings", []):
                st.caption(f"ℹ️ {w}")

        with st.expander("⚙️ Active Mine Calibration Parameters", expanded=False):
            pc1, pc2, pc3, pc4 = st.columns(4)
            mstate["year_before"] = pc1.number_input("Year BEFORE", 1990, 2030, int(mstate["year_before"]), key=f"yb_{mine_id}")
            mstate["year_after"] = pc2.number_input("Year AFTER", 1990, 2030, int(mstate["year_after"]), key=f"ya_{mine_id}")
            mstate["pixel_size_m"] = pc3.number_input("Pixel size (m)", 0.5, 250.0, float(mstate["pixel_size_m"]), key=f"px_{mine_id}")
            mstate["mine_area_ha_override"] = pc4.number_input("Mine area (ha)", 0.0, value=float(mstate["mine_area_ha_override"]), key=f"ha_{mine_id}")

# ==============================================================================
# SECTION 4: AUDIT DASHBOARD & ODISHA OVERVIEW
# ==============================================================================
st.markdown("<div id='sec-dashboard' class='section-anchor'></div>", unsafe_allow_html=True)
st.header(f"📊 3. Extraction Audit Dashboard — {mstate['mine_name']}")

if not veg_res.is_true_ndvi:
    st.info(f"ℹ️ **Index Notice:** {veg_res.index_label}")

_render_kpi_cards(
    [
        ("Reserve at Start", f"{ext_res.reserve_start_tonnes / 1e6:.1f}M t", f"{mstate['mineral_type'].title()}", "#38bdf8"),
        ("Extracted So Far", f"{ext_res.extracted_tonnes / 1e6:.1f}M t", f"{ext_res.volume_extracted_m3 / 1e6:.2f}M m³", "#f97316"),
        ("Remaining Reserve", f"{ext_res.remaining_tonnes / 1e6:.1f}M t", f"Limit {ext_res.limit_utilization_pct:.0f}% used", "#10b981"),
        ("% Reserve Left", f"{ext_res.pct_remaining:.1f}%", f"Verdict: {overall_verdict.upper()}", "#a855f7"),
        ("Vegetation Lost", f"{veg_res.area_lost_ha:.1f} ha", f"-{veg_res.pct_lost:.1f}% canopy", "#ef4444"),
        ("Trees to Replant", f"{veg_res.replanting_required:,}", f"Est. {veg_res.trees_lost_est:,} lost", "#22c55e"),
    ]
)
st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

tab_zone_map, tab_odisha_ov = st.tabs(["🗺️ Mine Zone Audit Map & Charts", "🏛️ Odisha State-wide Overview"])
with tab_zone_map:
    dm1, dm2 = st.columns([2.4, 1.4])
    overlay_choice = dm1.radio("Map image layer", ["Satellite After", "Satellite Before", "Vegetation Loss (Red)"], horizontal=True, key=f"dash_layer_radio_{mine_id}")
    dash_opacity = dm2.slider("Raster Opacity (%)", 0, 100, 42, 5, key=f"dash_op_{mine_id}") / 100.0
    overlay_img = (
        sb.rgb_preview if overlay_choice == "Satellite Before"
        else veg_res.change_map_rgb if overlay_choice == "Vegetation Loss (Red)"
        else sa.rgb_preview
    )
    fmap_dash = build_folium_zone_map(
        classified_df,
        overlay_rgb=overlay_img,
        overlay_name=overlay_choice,
        boundary_geojson=mstate.get("boundary_geojson"),
        raster_opacity=dash_opacity,
    )
    st_folium(fmap_dash, height=470, use_container_width=True, returned_objects=[], key=f"dashboard_zone_map_{mine_id}_{grid_n}_{int(dash_opacity*100)}")

    st.subheader(f"🧩 Precision {grid_n}×{grid_n} Engineering Zone Grid Matrix — {mstate['mine_name']}")
    mtx_mode = st.radio(
        "Matrix Metric View",
        ["Cut Depth & Safety", "Max Excavated Depth (m)", "Bench Slope P90 (°)", "% Reserve Remaining"],
        horizontal=True,
        key=f"mtx_mode_{mine_id}",
    )
    st.plotly_chart(
        build_zone_matrix_heatmap(classified_df, metric_mode=mtx_mode, mine_name=mstate["mine_name"]),
        use_container_width=True,
        key=f"zone_matrix_hm_{mine_id}_{grid_n}_{mtx_mode}",
    )

    ch1, ch2 = st.columns(2)
    ch1.plotly_chart(chart_extraction_by_zone(classified_df), use_container_width=True, key=f"chart_ext_zone_{mine_id}_{grid_n}")
    ch2.plotly_chart(chart_veg_loss_by_zone(classified_df), use_container_width=True, key=f"chart_veg_zone_{mine_id}_{grid_n}")

with tab_odisha_ov:
    oc1, oc2 = st.columns(2)
    oc1.dataframe(all_mines_df.groupby("district").size().reset_index(name="mine_count").sort_values("mine_count", ascending=False), use_container_width=True, hide_index=True)
    oc2.dataframe(all_mines_df.groupby("mineral").size().reset_index(name="mine_count").sort_values("mine_count", ascending=False), use_container_width=True, hide_index=True)
    audits_rows = load_audit_summaries(user_id, user_role)
    if audits_rows:
        st.dataframe(pd.DataFrame(audits_rows), use_container_width=True, hide_index=True)

# ==============================================================================
# SECTION 5: INTERACTIVE 3D MINE VIEW
# ==============================================================================
st.markdown("<div id='sec-3d' class='section-anchor'></div>", unsafe_allow_html=True)
st.header(f"⛰️ 4. Interactive 3D Mine Terrain & Pit Viewer — {mstate['mine_name']}")
dem_b_arr = db.elevation_m
dem_a_arr = da.elevation_m
max_slope_val = float(classified_df["p90_slope_deg"].max())

_render_kpi_cards(
    [
        ("Highest Rim Elev", f"{float(dem_a_arr.max()):.1f} m", "Current DEM peak", "#38bdf8"),
        ("Deepest Pit Floor", f"{float(dem_a_arr.min()):.1f} m", "Active sump bottom", "#f97316"),
        ("Max Excavated Drop", f"{ext_res.max_drop_m:.1f} m", f"Mean {ext_res.mean_drop_m:.1f} m", "#ef4444"),
        ("Steepest Bench (P90)", f"{max_slope_val:.1f}°", f"Limit {max_slope_deg:.0f}°", "#eab308"),
    ]
)
st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

c3d_1, c3d_2, c3d_3, c3d_4 = st.columns([2.1, 1.7, 1.1, 1.1])
surf_mode = c3d_1.selectbox(
    "3D Surface Overlay",
    [
        "Safety Zones (Green / Yellow / Red) + Depth (3D)",
        "Satellite True-Color Draped",
        "Compare Before vs After (3D Ghost Overlay)",
        "Excavation Depth (m)",
        "Slope Stability (°)",
        "Pre-Mining Terrain (DEM Before)",
    ],
    key="surf_mode_3d",
)
cam_preset = c3d_2.selectbox(
    "Camera View",
    ["Pit Amphitheater (Close)", "High Isometric Overview", "Low-Angle Bench Inspection"],
    key="cam_preset_3d",
)
z_exag = c3d_3.slider("Vertical Exag.", 1.0, 5.0, 2.8, 0.2, key="z_exag_3d")
slice_pos = c3d_4.slider("Slice N-S (%)", 10, 90, 50, 5, key="slice_pos_3d") / 100.0
show_3d_depth_pins = st.checkbox(
    "Show 3D Zone Depth Plumb-Lines & Safe / Caution / Unsafe Badges",
    value=True,
    key="show_3d_depth_pins",
)
st.markdown("🟢 **Green = Safe Zone** · 🟡 **Yellow = Caution Zone** · 🔴 **Red = Unsafe / Over-mined Zone** · 📍 **Vertical dotted rods = Excavated Depth (m)**")

st.plotly_chart(
    build_3d_mine_surface(
        dem_before_m=dem_b_arr, dem_after_m=dem_a_arr, sat_after_rgb=sa.rgb_preview,
        pixel_res_m=px_m, surface_mode=surf_mode, z_exag=z_exag,
        mine_name=mstate["mine_name"], camera_preset=cam_preset,
        classified_df=classified_df, show_zone_markers=show_3d_depth_pins,
    ),
    use_container_width=True,
    key=f"plotly_3d_surface_{mine_id}_{grid_n}",
)
st.plotly_chart(
    build_3d_cross_section(dem_b_arr, dem_a_arr, pixel_res_m=px_m, row_frac=slice_pos),
    use_container_width=True,
    key=f"plotly_3d_slice_{mine_id}",
)

# ==============================================================================
# SECTION 6: WORKER SAFETY MAP
# ==============================================================================
st.markdown("<div id='sec-safety' class='section-anchor'></div>", unsafe_allow_html=True)
st.header(f"🦺 5. Worker Safety & Zone Compliance Map — {mstate['mine_name']}")
safe_cnt = int((classified_df["safety_color"] == "green").sum())
caut_cnt = int((classified_df["safety_color"] == "yellow").sum())
unsafe_cnt = int((classified_df["safety_color"] == "red").sum())
over_cnt = int((classified_df["status"] == "Over-mined").sum())
dep_cnt = int((classified_df["status"] == "Depleted").sum())
_render_kpi_cards(
    [
        ("Total Grid Zones", f"{len(classified_df)}", f"{grid_n} × {grid_n} matrix ({px_m} m/px)", "#38bdf8"),
        ("Safe Zones (Green)", f"{safe_cnt}", f"{safe_cnt / max(1, len(classified_df)) * 100:.0f}% of mine", "#22c55e"),
        ("Caution Zones (Yellow)", f"{caut_cnt}", "Approaching thresholds", "#eab308"),
        ("Red Alert Zones", f"{unsafe_cnt}", f"Over-mined: {over_cnt} · Depleted: {dep_cnt}", "#ef4444"),
    ]
)
sf_top1, sf_top2 = st.columns([2.6, 1.4])
sf_top1.markdown("🟢 **Green = Safe** · 🟡 **Yellow = Caution** · 🔴 **Red = Unsafe / Over-mined** · *Each grid badge shows `Zone ID` & `Max Cut Depth (m)`*")
safety_opacity = sf_top2.slider("Safety Map Satellite Tint (%)", 0, 90, 22, 5, key=f"saf_op_{mine_id}") / 100.0
fmap_safety = build_folium_zone_map(
    classified_df,
    overlay_rgb=sa.rgb_preview,
    boundary_geojson=mstate.get("boundary_geojson"),
    show_safety_only=True,
    raster_opacity=safety_opacity,
)
st_folium(fmap_safety, height=460, use_container_width=True, returned_objects=[], key=f"safety_zone_map_{mine_id}_{grid_n}_{int(safety_opacity*100)}")

st.subheader(f"🔍 Zone Grid Detail Inspector & Audit Matrix ({len(classified_df)} zones)")
zf1, zf2 = st.columns([2.0, 1.4])
zone_filter = zf1.radio(
    "Filter grid zones by safety status",
    ["All Zones", "🔴 Red Alerts (Unsafe / Over-mined)", "🟡 Caution Zones", "🟢 Safe Zones"],
    horizontal=True,
    key=f"zfilt_{mine_id}",
)
if zone_filter.startswith("🔴"):
    disp_zones = classified_df[classified_df["safety_color"] == "red"]
elif zone_filter.startswith("🟡"):
    disp_zones = classified_df[classified_df["safety_color"] == "yellow"]
elif zone_filter.startswith("🟢"):
    disp_zones = classified_df[classified_df["safety_color"] == "green"]
else:
    disp_zones = classified_df

inspect_options = classified_df.sort_values("max_drop_m", ascending=False)["zone_id"].tolist()
picked_zone_id = zf2.selectbox("Inspect Specific Grid Cell", inspect_options, index=0, key=f"zpick_{mine_id}_{grid_n}")
z_rec = classified_df[classified_df["zone_id"] == picked_zone_id].iloc[0]
z_badge_col = "#ef4444" if z_rec["safety_color"] == "red" else ("#eab308" if z_rec["safety_color"] == "yellow" else "#22c55e")
st.markdown(
    f"""
    <div style="background:rgba(15,27,33,0.92);border:1px solid {z_badge_col};border-left:5px solid {z_badge_col};border-radius:10px;padding:10px 14px;margin-bottom:10px;font-size:13px;">
      <b style="color:{z_badge_col};">Zone {z_rec['zone_id']} · {str(z_rec['status']).upper()}</b> &nbsp;|&nbsp;
      <b>Max Cut Depth:</b> -{z_rec['max_drop_m']:.1f} m (Mean -{z_rec['mean_drop_m']:.1f} m) &nbsp;|&nbsp;
      <b>Slope (P90):</b> {z_rec['p90_slope_deg']:.1f}° (Mean {z_rec['mean_slope_deg']:.1f}°) &nbsp;|&nbsp;
      <b>Extracted:</b> {z_rec['extracted_tonnes']:,.0f} t ({z_rec['extraction_m3']:,.0f} m³) &nbsp;|&nbsp;
      <b>Limit:</b> {z_rec['zone_limit_t']:,.0f} t &nbsp;|&nbsp;
      <b>Reserve Left:</b> {z_rec['pct_reserve_remaining']:.1f}% &nbsp;|&nbsp;
      <b>Veg Lost:</b> {z_rec['veg_loss_ha']:.2f} ha<br>
      <span style="color:#cbd5e1;">GPS Box: ({z_rec['minlat']:.4f}°N..{z_rec['maxlat']:.4f}°N, {z_rec['minlon']:.4f}°E..{z_rec['maxlon']:.4f}°E) &nbsp;·&nbsp; <i>Rule Verdict: {z_rec['reason']}</i></span>
    </div>
    """,
    unsafe_allow_html=True,
)

table_df = disp_zones[
    ["zone_id", "status", "max_drop_m", "mean_drop_m", "p90_slope_deg", "extracted_tonnes", "zone_limit_t", "pct_reserve_remaining", "veg_loss_ha", "reason"]
].sort_values(["max_drop_m", "extracted_tonnes"], ascending=False)
st.dataframe(
    table_df,
    use_container_width=True,
    hide_index=True,
    column_config={
        "zone_id": st.column_config.TextColumn("Zone", width="small"),
        "status": st.column_config.TextColumn("Status", width="small"),
        "max_drop_m": st.column_config.NumberColumn("Max Depth (m)", format="-%.1f m"),
        "mean_drop_m": st.column_config.NumberColumn("Mean Depth (m)", format="-%.1f m"),
        "p90_slope_deg": st.column_config.NumberColumn("Slope P90", format="%.1f°"),
        "extracted_tonnes": st.column_config.NumberColumn("Extracted (t)", format="%,.0f t"),
        "zone_limit_t": st.column_config.NumberColumn("Zone Limit (t)", format="%,.0f t"),
        "pct_reserve_remaining": st.column_config.ProgressColumn("Reserve Left", min_value=0.0, max_value=100.0, format="%.1f%%"),
        "veg_loss_ha": st.column_config.NumberColumn("Veg Lost (ha)", format="%.2f ha"),
        "reason": st.column_config.TextColumn("Compliance / Safety Reason", width="large"),
    },
)

# ==============================================================================
# SECTION 7: TREE LOSS & NATIVE REPLANTING PLANNER
# ==============================================================================
st.markdown("<div id='sec-trees' class='section-anchor'></div>", unsafe_allow_html=True)
st.header(f"🌳 6. Tree Loss & Native Replanting Planner — {mstate['mine_name']}")

trees_perm = int(mstate["trees_permitted_cut"])
tree_delta = veg_res.trees_lost_est - trees_perm
perm_sub = (
    f"Exceeded permit ({trees_perm:,}) by {tree_delta:,}"
    if tree_delta > 0
    else f"Within permit ({trees_perm:,} allowed)"
)
perm_col = "#ef4444" if tree_delta > 0 else "#10b981"
replant_ha_est = veg_res.replanting_required / 1600.0  # standard 1,600 saplings/ha Odisha plantation density
co2_recovery_t_yr = veg_res.replanting_required * 0.021  # ~21 kg CO2/yr mature tree planning estimate

_render_kpi_cards(
    [
        ("Baseline Canopy", f"{veg_res.veg_area_before_ha:.1f} ha", f"Year {mstate['year_before']} · {veg_res.index_label.split('(')[0].strip()}", "#10b981"),
        ("Remaining Canopy", f"{veg_res.veg_area_after_ha:.1f} ha", f"Year {mstate['year_after']} intact forest", "#38bdf8"),
        ("Forest Cleared", f"{veg_res.area_lost_ha:.1f} ha", f"-{veg_res.pct_lost:.1f}% canopy lost", "#ef4444"),
        ("Trees Lost vs Permit", f"{veg_res.trees_lost_est:,}", perm_sub, perm_col),
        (f"Replanting ({mstate['replanting_ratio']})", f"{veg_res.replanting_required:,}", f"~{replant_ha_est:.1f} ha · ~{co2_recovery_t_yr:,.0f} t CO₂/yr", "#22c55e"),
    ]
)
st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

tab_tree_visuals, tab_tree_ndvi = st.tabs(["🛰️ Satellite Canopy Loss & Ecological Budget", "📉 Interactive NDVI / Greenness Shift Map"])
with tab_tree_visuals:
    tv1, tv2, tv3 = st.columns([1.0, 1.0, 1.6])
    tv1.image(sb.rgb_preview, caption=f"Intact Canopy Before ({mstate['year_before']})", use_container_width=True)
    tv2.image(veg_res.change_map_rgb, caption=f"Graded Canopy Loss Overlay ({mstate['year_after']})", use_container_width=True)
    tv3.plotly_chart(
        chart_tree_compliance_budget(
            veg_res.trees_lost_est, trees_perm, veg_res.replanting_required,
            veg_res.veg_area_before_ha, veg_res.veg_area_after_ha, veg_res.area_lost_ha,
        ),
        use_container_width=True,
        key=f"tree_budget_{mine_id}_{grid_n}",
    )
with tab_tree_ndvi:
    st.plotly_chart(
        chart_ndvi_canopy_shift(veg_res.index_before, veg_res.index_after, px_m, mstate["mine_name"], veg_res.is_true_ndvi),
        use_container_width=True,
        key=f"tree_ndvi_shift_{mine_id}",
    )

st.markdown(f"**Site Ecology & Soil Profile:** `{mstate['soil_rainfall_notes']}` &nbsp;·&nbsp; *{species_note}*")

tr_c1, tr_c2 = st.columns([1.45, 1.15])
with tr_c1:
    fmap_trees = build_folium_zone_map(
        classified_df,
        overlay_rgb=veg_res.change_map_rgb,
        overlay_name="Graded Tree Loss Overlay",
        boundary_geojson=mstate.get("boundary_geojson"),
        replant_df=replant_df,
        raster_opacity=0.28,
    )
    st_folium(fmap_trees, height=430, use_container_width=True, returned_objects=[], key=f"trees_replant_map_{mine_id}_{grid_n}")
with tr_c2:
    st.plotly_chart(chart_replanting_sites(replant_df), use_container_width=True, key=f"tree_replant_bars_{mine_id}_{grid_n}")
    if not replant_df.empty:
        st.dataframe(
            replant_df[["zone_id", "trees_to_plant", "slope_deg", "veg_cover_pct", "recommended_species"]],
            use_container_width=True,
            hide_index=True,
            height=210,
            column_config={
                "zone_id": st.column_config.TextColumn("Zone", width="small"),
                "trees_to_plant": st.column_config.NumberColumn("Saplings", format="%,d"),
                "slope_deg": st.column_config.NumberColumn("Slope", format="%.1f°"),
                "veg_cover_pct": st.column_config.ProgressColumn("Existing Cover", min_value=0.0, max_value=100.0, format="%.1f%%"),
                "recommended_species": st.column_config.TextColumn("Matched Odisha Species", width="medium"),
            },
        )

ref_df = mstate["species_df"] if mstate.get("species_df") is not None else BUILTIN_NATIVE_SPECIES
with st.expander(f"🌿 Matched Native Odisha Species Guide ({len(ref_df)} species)", expanded=False):
    st.caption(SPECIES_NOTICE)
    st.dataframe(ref_df, use_container_width=True, hide_index=True)

# ==============================================================================
# SECTION 8: ALERTS & GOVERNMENT DISPATCH TO MINE OWNER / OPERATOR
# ==============================================================================
st.markdown("<div id='sec-alerts' class='section-anchor'></div>", unsafe_allow_html=True)
st.header(f"🚨 7. Alerts & Government Dispatch — {mstate['mine_name']}")

mine_notices = list_dispatched_notices(mine_id=mine_id)
pending_count = sum(1 for n in mine_notices if n["status"] == "Sent")
if user_role == "Mine Operator" and pending_count > 0:
    st.error(f"📬 **Action Required:** You have **{pending_count}** official Odisha DMG notice(s) awaiting acknowledgment for **{mstate['mine_name']}**.")

if alerts:
    if user_role == "Regulator":
        with st.expander("🏛️ Send Official Government Alert / Notice to Mine Owner or Operator", expanded=True):
            alert_options = [
                f"ALL CRITICAL & HIGH ALERTS ({sum(1 for a in alerts if a['severity'] in ('critical', 'high'))} items)"
            ] + [f"[{a['severity'].upper()}] {a['message']} — {a['detail']}" for a in alerts]

            with st.form(f"dispatch_notice_form_{mine_id}"):
                dc1, dc2 = st.columns(2)
                selected_alert_label = dc1.selectbox("Alert(s) to include", alert_options)
                directive_type = dc2.selectbox(
                    "Official Directive Type",
                    [
                        "Show-Cause Notice (DMG Odisha)",
                        "Immediate Stop-Work Order (Unsafe Slope)",
                        "Over-Extraction Penalty & Ceiling Notice",
                        "Compensatory Tree Replanting Directive",
                    ],
                )
                dc3, dc4, dc5 = st.columns([1.4, 1.5, 1.0])
                op_name = dc3.text_input("Mine Owner / Operator Name", value=str(active_mine_row.get("operator") or "Mine Lessee"))
                recip_email = dc4.text_input("Recipient Operator Email", value="satyajit.mohanty@odishamineaudit.in")
                deadline_dt = dc5.date_input("Compliance Deadline", value=date.today() + timedelta(days=14))
                remarks = st.text_area(
                    "Official Government Remarks / Field Instructions",
                    value=f"Satellite & 3D DEM audit flagged compliance issues at {mstate['mine_name']} ({mstate['district']}, Odisha). Submit corrective action report before deadline.",
                )
                send_btn = st.form_submit_button("📨 Send Official Alert to Mine Owner / Operator", type="primary", use_container_width=True)

            if send_btn:
                if selected_alert_label.startswith("ALL CRITICAL"):
                    crit_msgs = [a["message"] for a in alerts if a["severity"] in ("critical", "high")]
                    summary_txt = "; ".join(crit_msgs[:6]) + (f" (+{len(crit_msgs) - 6} more)" if len(crit_msgs) > 6 else "")
                    sev = "critical"
                else:
                    summary_txt = selected_alert_label
                    sev = "critical" if "[CRITICAL]" in selected_alert_label else "high"
                try:
                    created = dispatch_govt_notice(
                        sender_name=current_user["full_name"], sender_role=user_role,
                        mine_id=mine_id, mine_name=mstate["mine_name"], district=mstate["district"],
                        operator_name=op_name, recipient_email=recip_email, directive_type=directive_type,
                        severity=sev, alert_summary=summary_txt, remarks=remarks, deadline_date=deadline_dt.isoformat(),
                    )
                    st.success(f"✅ Official Notice **{created['notice_ref']}** dispatched to **{created['operator_name']}** ({created['recipient_email']}).")
                    mine_notices = list_dispatched_notices(mine_id=mine_id)
                except (PermissionError, ValueError) as exc:
                    st.error(str(exc))

    with st.expander(f"⚠️ Detected Satellite & Safety Alerts ({len(alerts)})", expanded=True):
        for idx, al in enumerate(alerts[:12]):
            label = f"[{mstate['mine_name']}] {al['message']}"
            a_col, btn_col = st.columns([5.2, 1.1])
            with a_col:
                if al["severity"] == "critical":
                    st.error(f"**{label}** — {al['detail']}")
                elif al["severity"] == "high":
                    st.warning(f"**{label}** — {al['detail']}")
                else:
                    st.info(f"**{label}** — {al['detail']}")
            with btn_col:
                if user_role == "Regulator" and st.button("📨 Send Notice", key=f"qsend_{mine_id}_{idx}", use_container_width=True):
                    created = dispatch_govt_notice(
                        sender_name=current_user["full_name"], sender_role=user_role,
                        mine_id=mine_id, mine_name=mstate["mine_name"], district=mstate["district"],
                        operator_name=str(active_mine_row.get("operator") or "Mine Lessee"),
                        recipient_email="satyajit.mohanty@odishamineaudit.in",
                        directive_type="Show-Cause Notice (DMG Odisha)", severity=al["severity"],
                        alert_summary=f"{al['message']} — {al['detail']}",
                        remarks=f"Immediate field inspection & corrective plan required for {al['zone']}.",
                        deadline_date=(date.today() + timedelta(days=7)).isoformat(),
                    )
                    st.toast(f"Sent {created['notice_ref']} to operator!")
                    st.rerun()
else:
    st.success(f"[{mstate['mine_name']}] All zones within safe & permitted limits.")

st.subheader(f"📋 Dispatched Government Notices & Operator Response Trail ({len(mine_notices)})")
if not mine_notices:
    st.info("No official notices dispatched for this mine yet.")
else:
    for n in mine_notices:
        status_icon = "🔴" if n["status"] == "Sent" else "🟡" if n["status"] in ("Acknowledged", "Action Submitted") else "🟢"
        with st.container(border=True):
            nh1, nh2 = st.columns([4, 1.4])
            nh1.markdown(
                f"**{status_icon} {n['notice_ref']} · {n['directive_type']}** (`{n['status']}`)  \n"
                f"**To:** {n['operator_name']} ({n['recipient_email']}) &nbsp;|&nbsp; **From:** {n['sender_name']} ({n['sender_role']}) &nbsp;|&nbsp; **Deadline:** `{n['deadline_date']}`"
            )
            notice_txt = (
                f"OFFICIAL NOTICE: {n['notice_ref']}\nFROM: {n['sender_name']} ({n['sender_role']})\n"
                f"TO: {n['operator_name']} ({n['recipient_email']})\nMINE: {n['mine_name']} ({n['district']}, Odisha)\n"
                f"DIRECTIVE: {n['directive_type']}\nDEADLINE: {n['deadline_date']}\nALERT: {n['alert_summary']}\n"
                f"REMARKS: {n['remarks']}\nSTATUS: {n['status']}\nOPERATOR RESPONSE: {n['operator_response']}\n"
            )
            nh2.download_button("⬇️ Notice TXT", notice_txt.encode("utf-8"), f"{n['notice_ref']}.txt", "text/plain", key=f"dl_notice_{n['id']}", use_container_width=True)
            st.caption(f"**Alert Trigger:** {n['alert_summary']}")
            st.write(n["remarks"])
            if n["operator_response"]:
                st.success(f"**Operator Reply:** {n['operator_response']}")
            if user_role in ("Mine Operator", "Regulator") and n["status"] != "Resolved":
                rc1, rc2, rc3 = st.columns([3.5, 1.2, 1.2])
                reply_txt = rc1.text_input("Operator compliance response", value=n["operator_response"], key=f"resp_{n['id']}", placeholder="Enter corrective action plan...")
                if rc2.button("Acknowledge / Reply", key=f"ack_{n['id']}", use_container_width=True):
                    update_notice_status(n["id"], "Action Submitted" if reply_txt.strip() else "Acknowledged", reply_txt, user_role)
                    st.rerun()
                if user_role == "Regulator" and rc3.button("Mark Resolved", key=f"res_{n['id']}", use_container_width=True):
                    update_notice_status(n["id"], "Resolved", reply_txt or "Verified and resolved by Regulator.", user_role)
                    st.rerun()

# ==============================================================================
# SECTION 9: EXPORT AUDIT REPORT
# ==============================================================================
st.markdown("<div id='sec-report' class='section-anchor'></div>", unsafe_allow_html=True)
st.header(f"📄 8. Export Audit Summary Report — {mstate['mine_name']}")
if user_role == "Viewer":
    st.error("🔒 Viewer role is read-only. Report preview and export are disabled for Viewer accounts.")
else:
    meta = {
        "mine_name": mstate["mine_name"], "state": "Odisha", "district": mstate["district"],
        "mineral_type": mstate["mineral_type"], "year_before": mstate["year_before"], "year_after": mstate["year_after"],
        "pixel_size_m": mstate["pixel_size_m"], "density_t_m3": mstate["density_t_m3"],
        "replanting_ratio": mstate["replanting_ratio"],
        "coordinates_quality": active_mine_row.get("coordinates_quality", "approximate"),
        "is_demo": False,
    }
    ext_dict = {
        "reserve_start_tonnes": ext_res.reserve_start_tonnes,
        "volume_extracted_m3": ext_res.volume_extracted_m3,
        "extracted_tonnes": ext_res.extracted_tonnes,
        "remaining_tonnes": ext_res.remaining_tonnes,
        "pct_remaining": ext_res.pct_remaining,
    }
    veg_dict = {
        "area_lost_ha": veg_res.area_lost_ha, "pct_lost": veg_res.pct_lost,
        "trees_lost_est": veg_res.trees_lost_est, "replanting_required": veg_res.replanting_required,
        "index_label": veg_res.index_label,
    }
    html_str = generate_html_report(
        meta, ext_dict, veg_dict, classified_df, replant_df, alerts,
        sb.rgb_preview, sa.rgb_preview, veg_res.change_map_rgb, ext_res.drop_map_m,
    )
    if can_export_report(user_role):
        pdf_bytes = generate_pdf_report(
            meta, ext_dict, veg_dict, classified_df, replant_df, alerts,
            sb.rgb_preview, sa.rgb_preview, veg_res.change_map_rgb, ext_res.drop_map_m,
        )
        c1, c2 = st.columns(2)
        c1.download_button("⬇️ Download PDF Report", pdf_bytes, f"MineAudit_{mine_id}.pdf", "application/pdf", use_container_width=True)
        c2.download_button("⬇️ Download HTML Report", html_str.encode("utf-8"), f"MineAudit_{mine_id}.html", "text/html", use_container_width=True)
    else:
        st.info("ℹ️ **Mine Operator role:** Full preview available below. PDF/HTML export download is restricted to **Regulator** accounts.")
    with st.expander("👁️ Inline Report Preview", expanded=False):
        st.components.v1.html(html_str, height=620, scrolling=True)

_render_assumptions_box(veg_res.index_label)
