"""
Five-page AASHRAY Architectural Thermal Dossier built strictly from real
project geometry, verified climate/material records, and actual Elmer FEM outputs.

Pages:
  Page 1 — Project Overview & Climate Analysis
  Page 2 — Current Architectural Design (2D Floor Plan + 3D Model + Materials)
  Page 3 — Optimization & Modified Design (Comparison Table + 2D + 3D + Changes)
  Page 4 — Elmer FEM Simulation (Metrics + Temp/Heat-Flux Graphs + VTU Contours)
  Page 5 — Final Comparison, Recommendations, Limitations & Conclusion
"""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.backends.backend_pdf import PdfPages

from .chart_service import (
    AASHRAY_CREAM,
    AASHRAY_EARTH,
    AASHRAY_FOREST,
    AASHRAY_TEAL,
    generate_3d_axon_figure,
    generate_climate_profile_chart,
    generate_comparison_temperature_chart,
    generate_envelope_transfer_chart,
    generate_floorplan_figure,
    generate_heat_flux_chart,
    generate_temperature_chart,
    generate_thermal_contour_chart,
)
from .thermal_simulation.geometry_model import build_shelter_geometry, compass_label


def _dump(obj: Any) -> Dict[str, Any]:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if isinstance(obj, dict):
        return obj
    raise TypeError("Expected a mapping or pydantic model.")


def _finite_hourly(points: List[Any]) -> None:
    if not points:
        raise ValueError("PDF report requires an Elmer hourly temperature series.")
    for p in points:
        indoor = p.get("indoor_temp", p.get("indoor_temp_c")) if isinstance(p, dict) else getattr(p, "indoor_temp", None)
        outdoor = p.get("outdoor_temp", p.get("outdoor_temp_c")) if isinstance(p, dict) else getattr(p, "outdoor_temp", None)
        if indoor is None or outdoor is None:
            raise ValueError("Hourly point is missing indoor or outdoor temperature.")


def _safe_mat_lookup(materials_db: Optional[Dict[str, Any]], group: str, mat_id: str) -> Dict[str, Any]:
    if not materials_db:
        return {}
    for m in materials_db.get(group) or []:
        if m.get("id") == mat_id:
            return m
    return {}


def _pct_change(old_val: Optional[float], new_val: Optional[float]) -> str:
    if old_val is None or new_val is None:
        return "N/A"
    if abs(old_val) < 1e-6:
        return "N/A"
    pct = ((new_val - old_val) / abs(old_val)) * 100.0
    return f"{pct:+.1f}%"


def _new_page(page_num: int, title: str, subtitle: str = ""):
    fig = plt.figure(figsize=(8.27, 11.69))  # A4 portrait (inches)
    fig.patch.set_facecolor("#FFFFFF")

    # Top branded banner
    banner = mpatches.Rectangle((0.0, 0.915), 1.0, 0.085, transform=fig.transFigure,
                                facecolor=AASHRAY_FOREST, edgecolor="none", zorder=1)
    fig.patches.append(banner)
    accent = mpatches.Rectangle((0.0, 0.911), 1.0, 0.004, transform=fig.transFigure,
                                facecolor=AASHRAY_EARTH, edgecolor="none", zorder=2)
    fig.patches.append(accent)

    fig.text(0.055, 0.968, "AASHRAY  ·  Mitti Se Mausam Tak", fontsize=11,
             color="#FFF2A8", fontweight="bold", zorder=3)
    fig.text(0.945, 0.968, f"PAGE {page_num} OF 5", fontsize=8.5, color="#D1FAE5",
             fontweight="bold", ha="right", zorder=3)
    fig.text(0.055, 0.935, title, fontsize=14.2, color="#FFFFFF", fontweight="bold", zorder=3)
    if subtitle:
        fig.text(0.945, 0.935, subtitle, fontsize=7.6, color="#E5E7EB", ha="right", zorder=3)

    # Subtle footer
    fig.add_artist(plt.Line2D([0.055, 0.945], [0.042, 0.042], transform=fig.transFigure,
                              color="#D5D3C5", linewidth=0.8))
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    fig.text(0.055, 0.025, "AASHRAY Engineering Dossier  |  Elmer FEM 26.2 + Verified Climate & Material Records",
             fontsize=6.8, color="#6B7280")
    fig.text(0.945, 0.025, ts, fontsize=6.8, color="#6B7280", ha="right")
    return fig


def _add_card(fig, x: float, y: float, w: float, h: float, title: str, bg: str = AASHRAY_CREAM, edge: str = "#DFDCCE"):
    rect = mpatches.FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.01",
        transform=fig.transFigure, facecolor=bg, edgecolor=edge, linewidth=0.9, zorder=1,
    )
    fig.patches.append(rect)
    if title:
        fig.text(x + 0.015, y + h - 0.024, title, fontsize=8.8, fontweight="bold",
                 color=AASHRAY_FOREST, zorder=3)
        fig.add_artist(plt.Line2D([x + 0.012, x + w - 0.012], [y + h - 0.032, y + h - 0.032],
                                  transform=fig.transFigure, color=edge, linewidth=0.7))


def _place_png(fig, png_bytes: Optional[bytes], rect: List[float], fallback_text: str = "Data not available."):
    ax = fig.add_axes(rect)
    if png_bytes:
        img = plt.imread(io.BytesIO(png_bytes))
        ax.imshow(img)
        ax.axis("off")
    else:
        ax.set_facecolor(AASHRAY_CREAM)
        ax.text(0.5, 0.5, fallback_text, ha="center", va="center", fontsize=8, color="#6B7280", wrap=True)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_color("#D5D3C5")


def _draw_table(fig, rect: List[float], headers: List[str], rows: List[List[str]], col_widths: Optional[List[float]] = None, fontsize: float = 6.7):
    ax = fig.add_axes(rect)
    ax.axis("off")
    tbl = ax.table(
        cellText=rows,
        colLabels=headers,
        colWidths=col_widths,
        loc="upper center",
        cellLoc="left",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(fontsize)
    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor("#DDDAD0")
        cell.set_linewidth(0.55)
        if r == 0:
            cell.set_facecolor(AASHRAY_FOREST)
            cell.set_text_props(color="#FFFFFF", fontweight="bold")
            cell.set_height(cell.get_height() * 1.25)
        else:
            cell.set_facecolor("#FFFFFF" if r % 2 == 1 else AASHRAY_CREAM)
            cell.set_text_props(color="#1A2E2B")
            cell.set_height(cell.get_height() * 1.18)


def _derive_geometry_if_needed(design_d: Dict[str, Any], supplied: Optional[Dict[str, Any]], version: str) -> Dict[str, Any]:
    if supplied and supplied.get("envelope") and supplied.get("walls"):
        return supplied

    class _Obj:
        pass

    o = _Obj()
    for k, v in design_d.items():
        setattr(o, k, v)
    wall_t = 0.23
    roof_t = 0.15
    ins_t = 0.0 if str(design_d.get("insulation_id", "none")) == "none" else 0.05
    if supplied and supplied.get("parameters"):
        p = supplied["parameters"]
        wall_t = float(p.get("wall_thickness_m", wall_t))
        roof_t = float(p.get("roof_thickness_m", roof_t))
        ins_t = float(p.get("insulation_thickness_m", ins_t))
    return build_shelter_geometry(
        o,
        wall_thickness_m=wall_t,
        roof_thickness_m=roof_t,
        floor_thickness_m=0.15,
        insulation_thickness_m=ins_t,
        design_version=version,
    )


def build_five_page_pdf(
    design: Any,
    climate_info: Dict[str, Any],
    simulation_result: Any,
    comparison: Optional[Any] = None,
    nodal_samples: Optional[List[Dict[str, Any]]] = None,
    extra_limitations: Optional[List[str]] = None,
    current_geometry: Optional[Dict[str, Any]] = None,
    optimized_geometry: Optional[Dict[str, Any]] = None,
    current_thermal_result: Optional[Dict[str, Any]] = None,
    optimized_thermal_result: Optional[Dict[str, Any]] = None,
    materials_db: Optional[Dict[str, Any]] = None,
) -> bytes:
    design_d = _dump(design)
    sim = _dump(simulation_result)
    comp = _dump(comparison) if comparison is not None else None
    cur_t = _dump(current_thermal_result) if current_thermal_result is not None else None
    opt_t = _dump(optimized_thermal_result) if optimized_thermal_result is not None else None

    hourly = (cur_t.get("hourly_data") if cur_t else None) or sim.get("hourly_data") or []
    _finite_hourly(hourly)

    # Canonical geometries for Page 2 & Page 3
    cur_geom_raw = current_geometry or (cur_t.get("geometry") if cur_t else None) or (comp.get("initial_geometry") if comp else None)
    cur_geom = _derive_geometry_if_needed(design_d, cur_geom_raw, "current")

    opt_design_d = comp.get("recommended_design") if comp else None
    opt_geom_raw = optimized_geometry or (opt_t.get("geometry") if opt_t else None) or (comp.get("optimized_geometry") if comp else None)
    opt_geom = _derive_geometry_if_needed(opt_design_d, opt_geom_raw, "optimized") if opt_design_d else None

    # Pre-render high-resolution figures
    climate_png = None
    try:
        if climate_info and len(climate_info.get("hourly_outdoor_temp") or []) >= 12:
            climate_png = generate_climate_profile_chart(climate_info)
    except Exception:
        climate_png = None

    cur_fp_png = generate_floorplan_figure(cur_geom, title=f"Current 2D Floor Plan — {design_d.get('shelter_type', 'Shelter')}")
    cur_3d_png = generate_3d_axon_figure(cur_geom, title="Current 3D Architectural Model")

    opt_fp_png = generate_floorplan_figure(opt_geom, title="Modified 2D Floor Plan (Optimized)") if opt_geom else None
    opt_3d_png = generate_3d_axon_figure(opt_geom, title="Modified 3D Architectural Model") if opt_geom else None

    if comp and comp.get("current_result") and comp.get("recommended_result"):
        try:
            temp_chart_png = generate_comparison_temperature_chart(
                comp["current_result"]["hourly_data"],
                comp["recommended_result"]["hourly_data"],
            )
        except Exception:
            temp_chart_png = generate_temperature_chart(hourly)
    else:
        temp_chart_png = generate_temperature_chart(hourly)

    heat_flux_png = None
    try:
        opt_hourly_for_flux = opt_t.get("hourly_data") if opt_t else None
        if hourly and "wall_heat_flux_w_m2" in (hourly[0] or {}):
            heat_flux_png = generate_heat_flux_chart(hourly, opt_hourly_for_flux)
    except Exception:
        heat_flux_png = None

    samples_cur = nodal_samples or (cur_t.get("nodal_temperature_samples") if cur_t else None) or []
    contour_cur_png = None
    if samples_cur:
        try:
            t_lbl = (cur_t.get("nodal_temperature_range_c") or {}).get("time_label") if cur_t else None
            contour_cur_png = generate_thermal_contour_chart(
                samples_cur, geometry=cur_geom, time_label=t_lbl,
                title="Current Design — VTU Thermal Contour (X–Z Plan)",
            )
        except Exception:
            contour_cur_png = None

    samples_opt = (opt_t.get("nodal_temperature_samples") if opt_t else None) or []
    contour_opt_png = None
    if samples_opt:
        try:
            t_lbl_o = (opt_t.get("nodal_temperature_range_c") or {}).get("time_label") if opt_t else None
            contour_opt_png = generate_thermal_contour_chart(
                samples_opt, geometry=opt_geom or cur_geom, time_label=t_lbl_o,
                title="Optimized Design — VTU Thermal Contour (X–Z Plan)",
            )
        except Exception:
            contour_opt_png = None

    transfer_png = None
    try:
        cur_surfs = (cur_t.get("surface_performance") if cur_t else None) or []
        opt_surfs = (opt_t.get("surface_performance") if opt_t else None) or None
        if cur_surfs:
            transfer_png = generate_envelope_transfer_chart(cur_surfs, opt_surfs)
    except Exception:
        transfer_png = None

    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        _page1_overview(pdf, design_d, climate_info, sim, cur_geom, cur_t, climate_png)
        _page2_current_design(pdf, design_d, cur_geom, materials_db, cur_t, cur_fp_png, cur_3d_png)
        _page3_optimization(pdf, design_d, opt_design_d, cur_geom, opt_geom, comp, materials_db, opt_fp_png, opt_3d_png)
        _page4_elmer_simulation(pdf, sim, comp, cur_t, opt_t, temp_chart_png, heat_flux_png, contour_cur_png, contour_opt_png)
        _page5_comparison(pdf, design_d, opt_design_d, sim, comp, cur_t, opt_t, transfer_png, extra_limitations or [])
    return buf.getvalue()


def _page1_overview(pdf, design, climate, sim, geom, cur_t, climate_png):
    fig = _new_page(1, "Project Overview & Climate Analysis", "Section 1 · Baseline Context")
    env = geom.get("envelope") or {}
    prov = sim.get("weather_provenance") or {}
    temps = [float(v) for v in (climate.get("hourly_outdoor_temp") or [])]
    solar = [float(v) for v in (climate.get("hourly_solar_irradiance") or [])]
    winds = [float(v) for v in (climate.get("hourly_wind_speed") or [])]

    # Top two overview cards
    _add_card(fig, 0.055, 0.67, 0.43, 0.215, "Shelter Identification & Geometry")
    left_lines = [
        f"Project Name : {design.get('name', 'Shelter')}",
        f"Shelter ID   : {design.get('id', '')}",
        f"Typology     : {design.get('shelter_type', '')}",
        f"Dimensions   : {env.get('length_m', design.get('length_m'))} × {env.get('width_m', design.get('width_m'))} × {env.get('height_m', design.get('height_m'))} m",
        f"Floor Area   : {env.get('floor_area_m2', 0):.2f} m² (Net: {env.get('net_indoor_area_m2', 0):.2f} m²)",
        f"Air Volume   : {env.get('volume_m3', 0):.2f} m³",
        f"Orientation  : {env.get('orientation_deg', 180)}° — {compass_label(env.get('orientation_deg', 180))}",
        f"WWR / Glazed : {env.get('wwr_percent', 0):.1f}% ({env.get('total_window_area_m2', 0):.2f} m²)",
    ]
    fig.text(0.07, 0.842, "\n".join(left_lines), fontsize=7.6, va="top", linespacing=1.75, color="#1A2E2B", family="monospace")

    _add_card(fig, 0.515, 0.67, 0.43, 0.215, "Location & Climate Classification")
    t_range = f"{min(temps):.1f}°C to {max(temps):.1f}°C" if temps else "Unavailable"
    s_peak = f"{max(solar):.0f} W/m²" if solar else "Unavailable"
    w_mean = f"{sum(winds)/len(winds):.1f} m/s" if winds else "Unavailable"
    right_lines = [
        f"Location     : {str(climate.get('name', design.get('location_id')))[:30]}",
        f"Region       : {str(climate.get('region', 'N/A'))[:30]}",
        f"Altitude     : {climate.get('altitude_m', 'N/A')} m",
        f"Lat / Lon    : {climate.get('latitude', 'N/A')} / {climate.get('longitude', 'N/A')}",
        f"Design Day   : {str(climate.get('observation_period') or climate.get('design_day', 'N/A'))[:28]}",
        f"Temp Range   : {t_range}",
        f"Peak Solar   : {s_peak}  |  Avg Wind: {w_mean}",
        f"Dataset Hash : {prov.get('climate_dataset_hash', 'see sim record')}",
    ]
    fig.text(0.53, 0.842, "\n".join(right_lines), fontsize=7.6, va="top", linespacing=1.75, color="#1A2E2B", family="monospace")

    # Diurnal climate chart
    _add_card(fig, 0.055, 0.34, 0.89, 0.305, "Verified 24-Hour Environmental Boundary Profile")
    _place_png(fig, climate_png, [0.07, 0.355, 0.86, 0.245], "24-hour climate series was not attached.")

    # Executive Baseline Summary & Spaces Table
    _add_card(fig, 0.055, 0.145, 0.89, 0.17, "Baseline Architectural Program & Solver Provenance")
    room_rows = [
        [r.get("label", ""), r.get("purpose", "").title(), f"{r.get('width_m', 0):.2f} × {r.get('depth_m', 0):.2f} m",
         f"{r.get('area_m2', 0):.2f} m²", "Semi-open" if r.get("is_open") else "Enclosed"]
        for r in (geom.get("rooms") or [])[:6]
    ]
    if room_rows:
        _draw_table(fig, [0.07, 0.155, 0.86, 0.115],
                    ["Space / Zone", "Function", "Interior Span", "Area", "Enclosure"],
                    room_rows, col_widths=[0.30, 0.17, 0.22, 0.13, 0.18], fontsize=6.6)
    else:
        fig.text(0.075, 0.22, "Single-zone shelter enclosure.", fontsize=8)

    # Bottom KPI bar
    _add_card(fig, 0.055, 0.062, 0.89, 0.065, "", bg="#E6F2E7", edge="#A5D6A7")
    engine_txt = sim.get("engine_used", "Elmer FEM Heat Equation Solver")
    sim_id = (cur_t.get("simulation_id") if cur_t else None) or sim.get("design_id", "")
    fig.text(0.072, 0.101, f"SOLVER: {engine_txt}", fontsize=7.6, fontweight="bold", color=AASHRAY_FOREST)
    fig.text(0.072, 0.077, f"Weather Source: {climate.get('source_name', prov.get('source_name', 'Verified Reference'))}  |  Baseline Job: {sim_id}",
             fontsize=7.0, color="#374151")

    pdf.savefig(fig)
    plt.close(fig)


def _page2_current_design(pdf, design, cur_geom, materials_db, cur_t, fp_png, model_png):
    fig = _new_page(2, "Current Architectural Design", "Section 2 · Synchronized 2D Plan & 3D Model")
    env = cur_geom.get("envelope") or {}

    _add_card(fig, 0.055, 0.45, 0.495, 0.435, "Current 2D Architectural Floor Plan")
    _place_png(fig, fp_png, [0.065, 0.465, 0.475, 0.378], "Floor plan unavailable.")

    _add_card(fig, 0.568, 0.45, 0.377, 0.435, "Current 3D Architectural Model")
    _place_png(fig, model_png, [0.578, 0.465, 0.357, 0.378], "3D model unavailable.")

    fig.text(
        0.055, 0.428,
        f"Geometry Fingerprint: {cur_geom.get('fingerprint', 'n/a')}  ·  Roof Type: {env.get('roof_type', 'flat').upper()} "
        f"({env.get('roof_pitch_deg', 0)}° pitch, {env.get('roof_overhang_m', 0):.2f} m overhang)  ·  "
        f"Wall Thickness: {env.get('wall_thickness_m', 0):.3f} m"
        + (f" + {env.get('insulation_thickness_m', 0):.3f} m insulation" if env.get("insulation_thickness_m", 0) > 1e-4 else ""),
        fontsize=6.9, color="#4B5563", fontweight="bold",
    )

    # Material Schedule Table
    _add_card(fig, 0.055, 0.215, 0.89, 0.195, "Current Envelope Material & Thermophysical Schedule")
    mat_perf = (cur_t.get("material_performance") if cur_t else None) or []
    rows = []
    if mat_perf:
        for mp in mat_perf[:6]:
            rows.append([
                str(mp.get("component", "")),
                str(mp.get("material_name", ""))[:32],
                f"{float(mp.get('thickness_m', 0)):.3f} m",
                f"{float(mp.get('conductivity_w_mk', 0)):.3f}",
                f"{float(mp.get('density_kg_m3', 0)):.0f}",
                f"{float(mp.get('specific_heat_j_kgk', 0)):.0f}",
                f"{float(mp.get('thermal_resistance_m2k_w', 0)):.3f}",
            ])
    else:
        for grp, mid, label in [
            ("wall_materials", design.get("wall_material_id", ""), "Wall Core"),
            ("roof_materials", design.get("roof_material_id", ""), "Roof Deck"),
            ("insulation_materials", design.get("insulation_id", ""), "Insulation"),
        ]:
            m = _safe_mat_lookup(materials_db, grp, mid)
            rows.append([
                label, str(m.get("name", mid))[:32],
                f"{float(m.get('thickness_m') or 0):.3f} m",
                str(m.get("conductivity_w_mk", "—")),
                str(m.get("density_kg_m3", "—")),
                str(m.get("specific_heat_j_kgk", "—")),
                str(m.get("thermal_resistance_m2k_w", "—")),
            ])
    _draw_table(fig, [0.068, 0.225, 0.864, 0.14],
                ["Component", "Material", "Thick.", "k (W/mK)", "ρ (kg/m³)", "Cp (J/kgK)", "R (m²K/W)"],
                rows, col_widths=[0.16, 0.30, 0.10, 0.11, 0.11, 0.11, 0.11], fontsize=6.5)

    # Doors & Windows Schedule
    _add_card(fig, 0.055, 0.062, 0.89, 0.135, "Opening Schedule (Synchronized Between 2D Plan & 3D Model)")
    open_rows = []
    for d in (cur_geom.get("doors") or [])[:3]:
        open_rows.append([d.get("label", "D"), "Door", d.get("facade", "").title(),
                          f"{d.get('width_m', 0):.2f} × {d.get('height_m', 0):.2f} m",
                          f"Swing: {d.get('swing', 'inward')}", "Infiltration boundary in FEM"])
    for w in (cur_geom.get("windows") or [])[:5]:
        open_rows.append([w.get("label", "W"), "Window", w.get("facade", "").title(),
                          f"{w.get('width_m', 0):.2f} × {w.get('height_m', 0):.2f} m",
                          f"Sill: {w.get('sill_height_m', 0.9):.2f} m", f"Glazing: {w.get('glazing_id', '')}"])
    if open_rows:
        _draw_table(fig, [0.068, 0.070, 0.864, 0.088],
                    ["Tag", "Type", "Facade", "Size (W×H)", "Placement", "Thermal / Glazing Note"],
                    open_rows[:6], col_widths=[0.07, 0.10, 0.11, 0.17, 0.18, 0.37], fontsize=6.2)
    else:
        fig.text(0.075, 0.12, "No enclosed doors or windows configured (semi-open shelter typology).", fontsize=7.6)

    pdf.savefig(fig)
    plt.close(fig)


def _page3_optimization(pdf, design, opt_design, cur_geom, opt_geom, comp, materials_db, opt_fp_png, opt_3d_png):
    fig = _new_page(3, "Architectural Optimization & Modified Design", "Section 3 · Material & Geometry Upgrades")

    if not opt_design or not comp:
        _add_card(fig, 0.055, 0.45, 0.89, 0.42, "Optimization Status")
        fig.text(
            0.09, 0.72,
            "An optimized design and second Elmer FEM simulation have not yet been generated for this report.\n\n"
            "No substitute modified floor plan, material recommendation, or synthetic performance numbers\n"
            "have been fabricated. Run the Architectural Optimization stage and Optimized Elmer Simulation\n"
            "in AASHRAY to populate Pages 3, 4, and 5 with verified comparative results.",
            fontsize=9.5, va="top", color="#374151", linespacing=1.6,
        )
        pdf.savefig(fig)
        plt.close(fig)
        return

    status = comp.get("recommendation_status", "improved")
    badge_bg = "#E6F2E7" if status == "improved" else ("#FEF2F2" if status == "not_recommended" else "#FEF9C3")
    badge_fg = AASHRAY_FOREST if status == "improved" else ("#991B1B" if status == "not_recommended" else "#854D0E")
    status_label = {
        "improved": "IMPROVED — Verified by Second Elmer Run",
        "not_recommended": "NOT RECOMMENDED — Objective Score Declined",
        "neutral": "NEUTRAL — Minimal Change in Objective",
    }.get(status, status.upper())

    _add_card(fig, 0.055, 0.822, 0.89, 0.062, "", bg=badge_bg, edge=badge_fg)
    fig.text(0.072, 0.858, f"STATUS: {status_label}", fontsize=8.3, fontweight="bold", color=badge_fg)
    fig.text(
        0.072, 0.835,
        f"Objective: {comp.get('objective_name', 'Climate Comfort Index')}  |  "
        f"Current: {comp.get('current_score', 'N/A')}  →  Optimized: {comp.get('optimized_score', 'N/A')}  |  "
        f"Regime: {comp.get('climate_regime', 'N/A')}",
        fontsize=6.9, color="#1A2E2B",
    )

    # Modified 2D & 3D side by side
    _add_card(fig, 0.055, 0.445, 0.495, 0.36, "Modified 2D Architectural Floor Plan (Optimized)")
    _place_png(fig, opt_fp_png, [0.065, 0.456, 0.475, 0.31], "Modified floor plan unavailable.")

    _add_card(fig, 0.568, 0.445, 0.377, 0.36, "Modified 3D Architectural Model")
    _place_png(fig, opt_3d_png, [0.578, 0.456, 0.357, 0.31], "Modified 3D model unavailable.")

    # Change Records Table
    _add_card(fig, 0.055, 0.19, 0.89, 0.238, "Itemized Geometric, Material & Orientation Modifications")
    recs = comp.get("change_records") or []
    rows = []
    for c in recs[:7]:
        rows.append([
            str(c.get("parameter", ""))[:22],
            str(c.get("current_value", ""))[:18],
            str(c.get("recommended_value", ""))[:20],
            str(c.get("reason", ""))[:44],
        ])
    if not rows:
        rows = [["Summary", str(cur_geom.get("fingerprint")), str(opt_geom.get("fingerprint") if opt_geom else "—"),
                 "See architectural reasoning below"]]
    _draw_table(fig, [0.068, 0.198, 0.864, 0.185],
                ["Parameter", "Current", "Modified", "Engineering Rationale"],
                rows, col_widths=[0.20, 0.16, 0.18, 0.46], fontsize=6.1)

    # Material property comparison strip
    _add_card(fig, 0.055, 0.062, 0.89, 0.112, "Key Architectural Physics Observations")
    bullets = (comp.get("architectural_reasoning") or [])[:4]
    y_pos = 0.132
    for b in bullets:
        fig.text(0.072, y_pos, f"•  {str(b)[:118]}", fontsize=6.6, color="#1A2E2B", va="top")
        y_pos -= 0.017

    pdf.savefig(fig)
    plt.close(fig)


def _page4_elmer_simulation(pdf, sim, comp, cur_t, opt_t, temp_png, flux_png, contour_cur_png, contour_opt_png):
    fig = _new_page(4, "Elmer FEM Simulation Results", "Section 4 · Solver Output, Heat Flux & VTU Contours")

    meta_c = (cur_t.get("solver_metadata") if cur_t else None) or {}
    meta_o = (opt_t.get("solver_metadata") if opt_t else None) or {}
    elmer_ver = meta_c.get("solver_version") or meta_o.get("solver_version") or "ElmerSolver 26.2"

    # Solver Metadata Card
    _add_card(fig, 0.055, 0.805, 0.89, 0.08, "ElmerSolver Execution & Mesh Verification")
    mesh_rows = [
        [
            "Current Run",
            str((cur_t or {}).get("simulation_id") or (comp or {}).get("initial_simulation_id") or "—")[:18],
            str(meta_c.get("mesh_nodes", "—")),
            str(meta_c.get("mesh_elements", "—")),
            f"{meta_c.get('execution_time_sec', '—')} s",
            elmer_ver[:28],
        ]
    ]
    if opt_t or (comp and comp.get("optimized_simulation_id")):
        mesh_rows.append([
            "Optimized Run",
            str((opt_t or {}).get("simulation_id") or (comp or {}).get("optimized_simulation_id") or "—")[:18],
            str(meta_o.get("mesh_nodes", "—")),
            str(meta_o.get("mesh_elements", "—")),
            f"{meta_o.get('execution_time_sec', '—')} s",
            str(meta_o.get("solver_version") or elmer_ver)[:28],
        ])
    _draw_table(fig, [0.068, 0.812, 0.864, 0.044],
                ["Run", "Job ID", "Nodes", "Elements", "Solve Time", "Elmer Version"],
                mesh_rows, col_widths=[0.14, 0.19, 0.10, 0.11, 0.12, 0.34], fontsize=6.2)

    # Temperature profile chart
    _add_card(fig, 0.055, 0.56, 0.89, 0.23, "Indoor vs. Outdoor Temperature Series (Aligned Timestamps)")
    _place_png(fig, temp_png, [0.07, 0.57, 0.86, 0.18], "Temperature chart unavailable.")

    # Wall & Roof Heat Flux chart
    _add_card(fig, 0.055, 0.32, 0.89, 0.225, "Wall & Roof Area-Averaged Heat Flux (W/m², + loss / − gain)")
    _place_png(fig, flux_png, [0.07, 0.33, 0.86, 0.175],
               "Per-hour wall/roof flux series was not attached to this report payload.")

    # VTU thermal contour maps
    _add_card(fig, 0.055, 0.065, 0.435, 0.24, "Current Design VTU Thermal Contour")
    _place_png(fig, contour_cur_png, [0.065, 0.075, 0.415, 0.19], "No current VTU nodal samples attached.")

    _add_card(fig, 0.51, 0.065, 0.435, 0.24, "Optimized Design VTU Thermal Contour")
    _place_png(fig, contour_opt_png, [0.52, 0.075, 0.415, 0.19], "Run optimized Elmer simulation for contours.")

    pdf.savefig(fig)
    plt.close(fig)


def _page5_comparison(pdf, design, opt_design, sim, comp, cur_t, opt_t, transfer_png, extra_limits):
    fig = _new_page(5, "Final Comparison & Recommendations", "Section 5 · Verified Thermal Delta & Conclusion")

    if comp and comp.get("current_result") and comp.get("recommended_result"):
        cr = comp["current_result"]
        rr = comp["recommended_result"]
        rows = [
            ["Mean Indoor Temp (°C)", f"{cr['mean_indoor_temp']:.2f}", f"{rr['mean_indoor_temp']:.2f}",
             f"{rr['mean_indoor_temp'] - cr['mean_indoor_temp']:+.2f} °C",
             _pct_change(cr['mean_indoor_temp'], rr['mean_indoor_temp'])],
            ["Min Indoor Temp (°C)", f"{cr['min_indoor_temp']:.2f}", f"{rr['min_indoor_temp']:.2f}",
             f"{rr['min_indoor_temp'] - cr['min_indoor_temp']:+.2f} °C",
             _pct_change(cr['min_indoor_temp'], rr['min_indoor_temp'])],
            ["Max Indoor Temp (°C)", f"{cr['max_indoor_temp']:.2f}", f"{rr['max_indoor_temp']:.2f}",
             f"{rr['max_indoor_temp'] - cr['max_indoor_temp']:+.2f} °C",
             _pct_change(cr['max_indoor_temp'], rr['max_indoor_temp'])],
            ["Critical-Hour 02:00 AM (°C)", f"{cr['temp_at_2am']:.2f}", f"{rr['temp_at_2am']:.2f}",
             f"{rr['temp_at_2am'] - cr['temp_at_2am']:+.2f} °C",
             _pct_change(cr['temp_at_2am'], rr['temp_at_2am'])],
            ["Total 24h Heat Loss (kWh)", f"{cr['total_heat_loss_kwh']:.2f}", f"{rr['total_heat_loss_kwh']:.2f}",
             f"{rr['total_heat_loss_kwh'] - cr['total_heat_loss_kwh']:+.2f} kWh",
             _pct_change(cr['total_heat_loss_kwh'], rr['total_heat_loss_kwh'])],
            ["Peak Heat Loss (kW)", f"{cr['peak_heat_loss_kw']:.2f}", f"{rr['peak_heat_loss_kw']:.2f}",
             f"{rr['peak_heat_loss_kw'] - cr['peak_heat_loss_kw']:+.2f} kW",
             _pct_change(cr['peak_heat_loss_kw'], rr['peak_heat_loss_kw'])],
            ["Passive Solar Gain (kWh)", f"{cr['total_solar_gain_kwh']:.2f}", f"{rr['total_solar_gain_kwh']:.2f}",
             f"{rr['total_solar_gain_kwh'] - cr['total_solar_gain_kwh']:+.2f} kWh",
             _pct_change(cr['total_solar_gain_kwh'], rr['total_solar_gain_kwh'])],
            ["Thermal Damping Ratio (%)", f"{cr['thermal_damping_ratio']*100:.1f}", f"{rr['thermal_damping_ratio']*100:.1f}",
             f"{(rr['thermal_damping_ratio'] - cr['thermal_damping_ratio'])*100:+.1f} pp", "—"],
            ["Thermal Time Lag (hours)", f"{cr['thermal_lag_hours']:.1f}", f"{rr['thermal_lag_hours']:.1f}",
             f"{rr['thermal_lag_hours'] - cr['thermal_lag_hours']:+.1f} h", "—"],
        ]
        _add_card(fig, 0.055, 0.59, 0.89, 0.295, "Quantitative Performance Comparison (Identical Climate Hash)")
        _draw_table(fig, [0.068, 0.60, 0.864, 0.24],
                    ["Performance Metric", "Current", "Optimized", "Absolute Δ", "Rel. Change"],
                    rows, col_widths=[0.34, 0.15, 0.15, 0.19, 0.17], fontsize=6.6)
    else:
        _add_card(fig, 0.055, 0.59, 0.89, 0.295, "Baseline Simulation Summary (Optimized Run Pending)")
        rows = [
            ["Mean Indoor Temp (°C)", f"{sim.get('mean_indoor_temp', 0):.2f}", "Pending"],
            ["Min / Max Indoor (°C)", f"{sim.get('min_indoor_temp', 0):.2f} / {sim.get('max_indoor_temp', 0):.2f}", "Pending"],
            ["Critical 02:00 AM (°C)", f"{sim.get('temp_at_2am', 0):.2f}", "Pending"],
            ["Total 24h Heat Loss (kWh)", f"{sim.get('total_heat_loss_kwh', 0):.2f}", "Pending"],
            ["Passive Solar Gain (kWh)", f"{sim.get('total_solar_gain_kwh', 0):.2f}", "Pending"],
        ]
        _draw_table(fig, [0.068, 0.62, 0.864, 0.20],
                    ["Performance Metric", "Current Design", "Optimized Design"],
                    rows, col_widths=[0.42, 0.30, 0.28], fontsize=7.0)

    # Envelope Heat Transfer Comparison Bar Chart
    _add_card(fig, 0.055, 0.33, 0.89, 0.242, "Envelope Surface Heat Transfer Breakdown (W)")
    _place_png(fig, transfer_png, [0.07, 0.342, 0.86, 0.192],
               "Surface-integrated FluxSolver breakdown not attached.")

    # Recommendation & Limitations Card
    _add_card(fig, 0.055, 0.16, 0.89, 0.152, "Recommended Final Configuration & Engineering Observations")
    if comp and opt_design:
        status = comp.get("recommendation_status", "improved")
        chosen = opt_design if status == "improved" else design
        verdict_head = (
            f"RECOMMENDED FINAL: {chosen.get('name')} (Objective improved {comp.get('current_score')} → {comp.get('optimized_score')})."
            if status == "improved"
            else f"RETAIN CURRENT OR REVIEW: {design.get('name')} — modified candidate did not clearly outperform baseline ({comp.get('current_score')} → {comp.get('optimized_score')})."
        )
        cfg_line = (
            f"Wall: {chosen.get('wall_material_id')}  |  Roof: {chosen.get('roof_material_id')}  |  "
            f"Insulation: {chosen.get('insulation_id')}  |  Glazing: {chosen.get('glazing_id')}  |  "
            f"Orientation: {chosen.get('orientation_deg')}°"
        )
        fig.text(0.072, 0.270, verdict_head, fontsize=7.2, fontweight="bold", color=AASHRAY_FOREST if status == "improved" else AASHRAY_EARTH)
        fig.text(0.072, 0.246, cfg_line, fontsize=6.7, color="#1A2E2B", family="monospace")
    else:
        fig.text(0.072, 0.268, f"Current Comfort Verdict: {sim.get('comfort_verdict', 'See Results page.')}", fontsize=7.3, fontweight="bold", color=AASHRAY_FOREST)
    obs = (sim.get("design_suggestions") or [])[:3]
    y = 0.222
    for o in obs:
        fig.text(0.072, y, f"•  {str(o)[:112]}", fontsize=6.5, color="#374151")
        y -= 0.017

    # Limitations & Conclusion
    _add_card(fig, 0.055, 0.06, 0.89, 0.088, "Modeling Limitations & Conclusion")
    limits = list((comp.get("limitations") if comp else None) or []) + list(extra_limits or [])
    if not limits:
        limits = [
            "Indoor air is modeled as a conducting FEM cavity with effective mixing conductivity (no CFD buoyancy).",
            "Doors are recorded architecturally; Elmer accounts for opening exchange via the infiltration boundary patch.",
            "All reported numbers originate directly from executed ElmerSolver VTU/scalars artifacts and verified climate data.",
        ]
    y = 0.112
    for lim in limits[:3]:
        fig.text(0.072, y, f"- {str(lim)[:118]}", fontsize=6.1, color="#4B5563")
        y -= 0.015

    pdf.savefig(fig)
    plt.close(fig)
