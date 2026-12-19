import io
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from typing import Any, List, Optional, Tuple
from .models import HourlyPoint


def _require_val(p: Any, *keys: str) -> float:
    for k in keys:
        val = None
        if isinstance(p, dict) and k in p:
            val = p[k]
        elif hasattr(p, k):
            val = getattr(p, k)
        if val is not None:
            fval = float(val)
            if not math.isfinite(fval):
                raise ValueError(f"Non-finite value for '{k}' in hourly_data: {val}")
            return fval
    raise ValueError(f"Missing required field {keys[0]} in hourly_data point.")


def _get_str(p: Any, key: str, default: str = "") -> str:
    if isinstance(p, dict):
        v = p.get(key)
        return str(v) if v is not None else default
    v = getattr(p, key, None)
    return str(v) if v is not None else default


def _format_time_label(p: Any, hour_val: int) -> str:
    raw_label = _get_str(p, "time_label", "").strip()
    if raw_label:
        return raw_label
    return f"{hour_val:02d}:00"


def find_coldest_point(hourly_data: List[Any]) -> Tuple[int, str, float]:
    """
    Returns (index, time_label, min_outdoor_temp_c) for the minimum outdoor
    temperature in the provided hourly series.
    """
    if not hourly_data:
        raise ValueError("hourly_data cannot be empty")
    outdoor = [_require_val(p, "outdoor_temp_c", "outdoor_temp") for p in hourly_data]
    coldest_idx = min(range(len(outdoor)), key=lambda i: outdoor[i])
    hour_val = int(round(_require_val(hourly_data[coldest_idx], "hour")))
    label = _format_time_label(hourly_data[coldest_idx], hour_val)
    return coldest_idx, label, outdoor[coldest_idx]


def _find_hour_index(hourly_data: List[Any], hours: List[int], labels: List[str], target_hour: int) -> Optional[int]:
    target_prefix = f"{target_hour:02d}:00"
    for idx, (h, lbl) in enumerate(zip(hours, labels)):
        if lbl == target_prefix or h == target_hour:
            return idx
    return None


def generate_temperature_chart(hourly_data: List[Any]) -> bytes:
    """
    Generates a 24-hour diurnal temperature graph using Matplotlib from Elmer FEM outputs.
    """
    if not hourly_data:
        raise ValueError("hourly_data cannot be empty")

    plt.rcParams['font.sans-serif'] = ['Segoe UI', 'DejaVu Sans', 'Arial', 'Segoe UI Emoji', 'sans-serif']

    n_pts = len(hourly_data)
    x_positions = list(range(n_pts))
    hours = [int(round(_require_val(p, "hour"))) for p in hourly_data]
    labels = [_format_time_label(p, h) for p, h in zip(hourly_data, hours)]
    indoor = [_require_val(p, "indoor_temp_c", "indoor_temp") for p in hourly_data]
    outdoor = [_require_val(p, "outdoor_temp_c", "outdoor_temp") for p in hourly_data]

    coldest_idx, coldest_label, _ = find_coldest_point(hourly_data)

    fig, ax = plt.subplots(figsize=(11, 3.6), dpi=150)
    try:
        fig.patch.set_facecolor('#FFFFFF')
        ax.set_facecolor('#FFFFFF')

        # Gridlines matching Recharts CartesianGrid strokeDasharray="3 3" stroke="#ECEAE0"
        ax.grid(True, linestyle='--', dashes=(3, 3), color='#ECEAE0', alpha=1.0, zorder=1)

        # Plot curves
        # Solid dark green line for Indoor Temp: stroke="#064C42"
        ax.plot(
            x_positions,
            indoor,
            color='#064C42',
            linewidth=3.2,
            linestyle='-',
            marker='o',
            markersize=4.5,
            markerfacecolor='#064C42',
            markeredgecolor='#064C42',
            label='Indoor (°C)',
            zorder=4
        )

        # Dashed blue line for Outdoor Temp: stroke="#3B82F6"
        ax.plot(
            x_positions,
            outdoor,
            color='#3B82F6',
            linewidth=2.0,
            linestyle='--',
            dashes=(4, 4),
            marker='o',
            markersize=3.5,
            markerfacecolor='#3B82F6',
            markeredgecolor='#3B82F6',
            label='Outdoor (°C)',
            zorder=3
        )

        # Compute Y limits with room for top reference annotations
        y_min = min(min(indoor), min(outdoor))
        y_max = max(max(indoor), max(outdoor))
        span = max(5.0, y_max - y_min)
        ax.set_ylim(y_min - span * 0.08, y_max + span * 0.26)
        y_top_ref = y_max + span * 0.21
        y_alt_ref = y_max + span * 0.11

        # Dynamic coldest outdoor temperature reference line & label (guaranteed same point)
        coldest_x = x_positions[coldest_idx]
        ax.axvline(x=coldest_x, color='#1E40AF', linestyle='--', dashes=(4, 4), linewidth=1.5, zorder=2)
        coldest_on_right = n_pts > 4 and coldest_x >= n_pts - 3
        ax.text(
            coldest_x - 0.15 if coldest_on_right else coldest_x + 0.15,
            y_top_ref,
            f'{coldest_label} (Coldest)',
            color='#1E40AF',
            fontsize=9.5,
            fontweight='bold',
            va='top',
            ha='right' if coldest_on_right else 'left',
            zorder=5,
        )

        # Sunrise (06:00) & Sunset (18:00) reference lines if present in series
        sunrise_idx = _find_hour_index(hourly_data, hours, labels, 6)
        if sunrise_idx is not None:
            sx = x_positions[sunrise_idx]
            ax.axvline(x=sx, color='#F59E0B', linestyle='--', dashes=(4, 4), linewidth=1.5, zorder=2)
            near_coldest = abs(sx - coldest_x) <= 2.5
            ax.text(
                sx + 0.15,
                y_alt_ref if near_coldest else y_top_ref,
                'Sunrise',
                color='#B45309',
                fontsize=9.5,
                fontweight='bold',
                va='top',
                ha='left',
                zorder=5,
            )

        sunset_idx = _find_hour_index(hourly_data, hours, labels, 18)
        if sunset_idx is not None:
            ex = x_positions[sunset_idx]
            ax.axvline(x=ex, color='#EA580C', linestyle='--', dashes=(4, 4), linewidth=1.5, zorder=2)
            near_coldest = abs(ex - coldest_x) <= 2.5
            sunset_on_right = n_pts > 4 and ex >= n_pts - 3
            ax.text(
                ex - 0.15 if sunset_on_right else ex + 0.15,
                y_alt_ref if near_coldest else y_top_ref,
                'Sunset',
                color='#C2410C',
                fontsize=9.5,
                fontweight='bold',
                va='top',
                ha='right' if sunset_on_right else 'left',
                zorder=5,
            )

        # Chart legend placed cleanly above plot area so it never obscures curves or markers
        ax.legend(
            loc='upper right',
            bbox_to_anchor=(1.0, 1.15),
            ncol=2,
            frameon=True,
            facecolor='#FFFFFF',
            edgecolor='#E2DFD2',
            framealpha=0.95,
            fontsize=9.0,
        )

        # X-axis configuration
        ax.set_xlim(-0.5, n_pts - 0.5)
        tick_step = 1 if n_pts <= 26 else max(1, n_pts // 24)
        tick_indices = x_positions[::tick_step]
        tick_labels = [labels[i] for i in tick_indices]
        ax.set_xticks(tick_indices)
        ax.set_xticklabels(tick_labels, fontsize=8.5, color='#8C8A7B', rotation=0)

        # Y-axis configuration
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: f"{int(round(y))}°C"))
        ax.tick_params(axis='y', colors='#8C8A7B', labelsize=9.5)
        ax.tick_params(axis='x', colors='#8C8A7B', length=4)

        # Spine styling
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_color('#D5D3C5')
        ax.spines['bottom'].set_color('#D5D3C5')

        fig.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format='png', bbox_inches='tight', dpi=150)
        buf.seek(0)
        return buf.getvalue()
    finally:
        plt.close(fig)


def _series(hourly_data: List[Any]) -> Tuple[List[str], List[float], List[float]]:
    if not hourly_data:
        raise ValueError("hourly_data cannot be empty")
    hours = [int(round(_require_val(p, "hour"))) for p in hourly_data]
    labels = [_format_time_label(p, h) for p, h in zip(hourly_data, hours)]
    indoor = [_require_val(p, "indoor_temp_c", "indoor_temp") for p in hourly_data]
    outdoor = [_require_val(p, "outdoor_temp_c", "outdoor_temp") for p in hourly_data]
    return labels, indoor, outdoor


def generate_comparison_temperature_chart(initial_hourly: List[Any], optimized_hourly: List[Any]) -> bytes:
    """Plots indoor temperature from two Elmer runs that share timestamps."""
    labels_a, indoor_a, _ = _series(initial_hourly)
    labels_b, indoor_b, outdoor_b = _series(optimized_hourly)
    if labels_a != labels_b:
        raise ValueError(
            "Initial and optimized series do not share the same timestamps. Comparison chart was not drawn."
        )
    if len(indoor_a) != len(indoor_b):
        raise ValueError("Initial and optimized indoor series have different lengths.")

    x = list(range(len(labels_a)))
    fig, ax = plt.subplots(figsize=(11, 3.6), dpi=150)
    try:
        ax.plot(x, indoor_a, color="#9A4E16", linewidth=2.4, label="Initial indoor (°C)")
        ax.plot(x, indoor_b, color="#064C42", linewidth=2.4, label="Optimized indoor (°C)")
        ax.plot(x, outdoor_b, color="#3B82F6", linewidth=1.6, linestyle="--", label="Outdoor boundary (°C)")
        ax.set_xticks(x[:: max(1, len(x) // 12)])
        ax.set_xticklabels([labels_a[i] for i in x[:: max(1, len(x) // 12)]], fontsize=8)
        ax.set_ylabel("Temperature (°C)")
        ax.set_title("Initial vs optimized indoor temperature (same climate timestamps)")
        ax.legend(fontsize=8)
        ax.grid(True, linestyle="--", color="#ECEAE0")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=150)
        buf.seek(0)
        return buf.getvalue()
    finally:
        plt.close(fig)


def generate_nodal_temperature_chart(samples: List[Any]) -> bytes:
    """Scatter of Elmer nodal coordinates colored by the solved temperature."""
    if not samples:
        raise ValueError("No nodal temperature samples were supplied.")
    xs, ys, zs, temps = [], [], [], []
    for s in samples:
        if isinstance(s, dict):
            t = s.get("temperature_c")
            x, y, z = s.get("x_m"), s.get("y_m"), s.get("z_m")
        else:
            t = getattr(s, "temperature_c", None)
            x, y, z = getattr(s, "x_m", None), getattr(s, "y_m", None), getattr(s, "z_m", None)
        if None in (t, x, y, z) or not all(math.isfinite(float(v)) for v in (t, x, y, z)):
            raise ValueError("Nodal sample contains a missing or non-finite coordinate or temperature.")
        xs.append(float(x))
        ys.append(float(y))
        zs.append(float(z))
        temps.append(float(t))

    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=140)
    try:
        sc = ax.scatter(xs, zs, c=temps, cmap="coolwarm", s=22)
        # Color is nodal temperature. Horizontal axis is x and vertical axis is z.
        cbar = fig.colorbar(sc, ax=ax)
        cbar.set_label("Nodal temperature (°C)")
        ax.set_xlabel("x (m)")
        ax.set_ylabel("z (m)")
        ax.set_title("Elmer nodal temperature samples (plan view)")
        ax.set_aspect("equal", adjustable="box")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=140)
        buf.seek(0)
        return buf.getvalue()
    finally:
        plt.close(fig)


# ==============================================================================
# ADDITIONAL ENGINEERING CHARTS & ARCHITECTURAL FIGURES (AASHRAY v3)
# ==============================================================================

AASHRAY_FOREST = "#064C42"
AASHRAY_TEAL = "#0B6257"
AASHRAY_CREAM = "#FAF8F2"
AASHRAY_EARTH = "#9A4E16"


def generate_heat_flux_chart(
    hourly_data: List[Any],
    optimized_hourly_data: Optional[List[Any]] = None,
    title: Optional[str] = None,
) -> bytes:
    """Plots hourly wall and roof area-averaged heat flux (W/m²) from real Elmer output."""
    if not hourly_data:
        raise ValueError("hourly_data cannot be empty for heat flux chart.")

    hours = [int(round(_require_val(p, "hour"))) for p in hourly_data]
    labels = [_format_time_label(p, h) for p, h in zip(hourly_data, hours)]
    wall_q = [_require_val(p, "wall_heat_flux_w_m2") for p in hourly_data]
    roof_q = [_require_val(p, "roof_heat_flux_w_m2") for p in hourly_data]
    x = list(range(len(labels)))

    fig, ax = plt.subplots(figsize=(10.5, 3.4), dpi=150)
    try:
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        ax.axhline(0.0, color="#6B7280", linewidth=1.0, linestyle=":", zorder=2)
        ax.grid(True, linestyle="--", dashes=(3, 3), color="#ECEAE0", zorder=1)

        ax.plot(x, wall_q, color=AASHRAY_EARTH, linewidth=2.3, marker="o", markersize=3.5,
                label="Current Wall Flux (W/m²)", zorder=4)
        ax.plot(x, roof_q, color=AASHRAY_FOREST, linewidth=2.3, marker="s", markersize=3.5,
                label="Current Roof Flux (W/m²)", zorder=4)

        if optimized_hourly_data and len(optimized_hourly_data) == len(hourly_data):
            opt_wall = [_require_val(p, "wall_heat_flux_w_m2") for p in optimized_hourly_data]
            opt_roof = [_require_val(p, "roof_heat_flux_w_m2") for p in optimized_hourly_data]
            ax.plot(x, opt_wall, color="#D97706", linewidth=1.8, linestyle="--",
                    label="Optimized Wall Flux (W/m²)", zorder=3)
            ax.plot(x, opt_roof, color="#10B981", linewidth=1.8, linestyle="--",
                    label="Optimized Roof Flux (W/m²)", zorder=3)

        tick_step = max(1, len(x) // 12)
        ax.set_xticks(x[::tick_step])
        ax.set_xticklabels([labels[i] for i in x[::tick_step]], fontsize=8, color="#5A6660")
        ax.set_ylabel("Heat Flux (W/m²)\n(+ loss / − gain)", fontsize=9, color="#1A2E2B")
        ax.set_xlabel("Simulation Time (HH:MM)", fontsize=9, color="#1A2E2B")
        ax.set_title(title or "Surface-Integrated Wall & Roof Heat Flux (Elmer FluxSolver)",
                     fontsize=10.5, fontweight="bold", color=AASHRAY_FOREST, pad=10)
        ax.legend(loc="upper right", fontsize=8, ncol=2, frameon=True,
                  facecolor="#FFFFFF", edgecolor="#E2DFD2")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#D5D3C5")
        ax.spines["bottom"].set_color("#D5D3C5")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=150)
        buf.seek(0)
        return buf.getvalue()
    finally:
        plt.close(fig)


def generate_thermal_contour_chart(
    samples: List[Any],
    geometry: Optional[dict] = None,
    time_label: Optional[str] = None,
    title: Optional[str] = None,
    plane: str = "plan",
) -> bytes:
    """
    Generates a smooth interpolated 2D thermal contour map (`tricontourf`) from
    actual Elmer VTU nodal coordinates & solved temperatures.
    """
    import matplotlib.tri as mtri
    import numpy as np

    if not samples or len(samples) < 4:
        raise ValueError("At least 4 valid Elmer VTU nodal samples are required for contour rendering.")

    xs, ys, zs, temps = [], [], [], []
    for s in samples:
        if isinstance(s, dict):
            t, x, y, z = s.get("temperature_c"), s.get("x_m"), s.get("y_m"), s.get("z_m")
        else:
            t = getattr(s, "temperature_c", None)
            x, y, z = getattr(s, "x_m", None), getattr(s, "y_m", None), getattr(s, "z_m", None)
        if None in (t, x, y, z) or not all(math.isfinite(float(v)) for v in (t, x, y, z)):
            continue
        xs.append(float(x))
        ys.append(float(y))
        zs.append(float(z))
        temps.append(float(t))

    if len(temps) < 4:
        raise ValueError("Insufficient finite nodal samples for thermal contour plot.")

    u_arr = np.array(xs)
    v_arr = np.array(zs if plane == "plan" else ys)
    t_arr = np.array(temps)

    # Deduplicate (u, v) coordinates by averaging temperatures for clean triangulation
    coord_buckets: dict = {}
    for u, v, t in zip(u_arr, v_arr, t_arr):
        key = (round(float(u), 3), round(float(v), 3))
        coord_buckets.setdefault(key, []).append(float(t))
    du = np.array([k[0] for k in coord_buckets])
    dv = np.array([k[1] for k in coord_buckets])
    dt = np.array([sum(vs) / len(vs) for vs in coord_buckets.values()])

    fig, ax = plt.subplots(figsize=(6.8, 4.4), dpi=150)
    try:
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor(AASHRAY_CREAM)

        if len(dt) >= 6 and (du.max() - du.min() > 1e-4) and (dv.max() - dv.min() > 1e-4):
            tri = mtri.Triangulation(du, dv)
            levels = 16
            cf = ax.tricontourf(tri, dt, levels=levels, cmap="RdYlBu_r")
            ax.tricontour(tri, dt, levels=8, colors="#1A2E2B", linewidths=0.35, alpha=0.45)
        else:
            cf = ax.scatter(du, dv, c=dt, cmap="RdYlBu_r", s=45, edgecolors="k", linewidths=0.25)

        cbar = fig.colorbar(cf, ax=ax, pad=0.03)
        cbar.set_label("Nodal Temperature (°C)", fontsize=8.5, color="#1A2E2B")
        cbar.ax.tick_params(labelsize=7.5)

        # Overlay shelter exterior footprint outline if geometry provided
        if geometry and geometry.get("envelope"):
            env = geometry["envelope"]
            L = float(env.get("length_m", 0))
            W = float(env.get("width_m", 0))
            H = float(env.get("height_m", 0)) + float(env.get("floor_thickness_m", 0.15)) + float(env.get("roof_thickness_m", 0.15))
            if plane == "plan" and L > 0 and W > 0:
                ax.plot([0, L, L, 0, 0], [0, 0, W, W, 0], color=AASHRAY_FOREST, linewidth=1.8)
            elif plane != "plan" and L > 0 and H > 0:
                ax.plot([0, L, L, 0, 0], [0, 0, H, H, 0], color=AASHRAY_FOREST, linewidth=1.8)

        ax.set_xlabel("Length X (m)", fontsize=8.5, color="#1A2E2B")
        ax.set_ylabel("Width Z (m)" if plane == "plan" else "Height Y (m)", fontsize=8.5, color="#1A2E2B")
        subtitle = f" @ {time_label}" if time_label else ""
        default_title = (
            f"VTU Thermal Contour — {'Plan View (X–Z)' if plane == 'plan' else 'Section View (X–Y)'}{subtitle}"
        )
        ax.set_title(title or default_title, fontsize=9.8, fontweight="bold", color=AASHRAY_FOREST, pad=8)
        ax.set_aspect("equal", adjustable="box")
        ax.tick_params(labelsize=8, colors="#4B5563")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=150)
        buf.seek(0)
        return buf.getvalue()
    finally:
        plt.close(fig)


def generate_envelope_transfer_chart(
    current_surfaces: List[Any],
    optimized_surfaces: Optional[List[Any]] = None,
) -> bytes:
    """Grouped bar chart comparing surface-integrated heat transfer (W) across envelope elements."""
    import numpy as np

    if not current_surfaces:
        raise ValueError("current_surfaces cannot be empty.")

    def _get(obj: Any, k: str, default: Any = 0.0) -> Any:
        return obj.get(k, default) if isinstance(obj, dict) else getattr(obj, k, default)

    labels = []
    cur_vals = []
    opt_vals = []
    opt_map = {_get(s, "surface_id", ""): s for s in (optimized_surfaces or [])}

    pretty = {
        "walls_envelope": "Exterior\nWalls",
        "roof_deck": "Roof\nAssembly",
        "windows_glazing": "Windows /\nInfiltration",
        "floor_ground": "Floor /\nGround",
    }
    for s in current_surfaces:
        sid = str(_get(s, "surface_id", ""))
        labels.append(pretty.get(sid, str(_get(s, "name", sid))[:14]))
        cur_vals.append(float(_get(s, "heat_transfer_w", 0.0)))
        if opt_map:
            o = opt_map.get(sid)
            opt_vals.append(float(_get(o, "heat_transfer_w", 0.0)) if o else 0.0)

    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(7.6, 3.3), dpi=150)
    try:
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        ax.grid(True, axis="y", linestyle="--", color="#ECEAE0", zorder=1)
        ax.axhline(0.0, color="#6B7280", linewidth=0.9, zorder=2)

        if opt_vals:
            w = 0.36
            b1 = ax.bar(x - w / 2, cur_vals, width=w, color=AASHRAY_EARTH, label="Current Design (W)", zorder=3)
            b2 = ax.bar(x + w / 2, opt_vals, width=w, color=AASHRAY_FOREST, label="Optimized Design (W)", zorder=3)
            for bars in (b1, b2):
                for bar in bars:
                    val = bar.get_height()
                    ax.text(bar.get_x() + bar.get_width() / 2, val + (6 if val >= 0 else -18),
                            f"{val:.0f}", ha="center", va="bottom" if val >= 0 else "top", fontsize=7.2)
        else:
            b1 = ax.bar(x, cur_vals, width=0.52, color=AASHRAY_FOREST, label="Heat Transfer (W)", zorder=3)
            for bar in b1:
                val = bar.get_height()
                ax.text(bar.get_x() + bar.get_width() / 2, val + (6 if val >= 0 else -18),
                        f"{val:.0f}", ha="center", va="bottom" if val >= 0 else "top", fontsize=7.5)

        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8.5, color="#1A2E2B", fontweight="bold")
        ax.set_ylabel("Heat Transfer (W)\n(+ loss / − gain)", fontsize=8.5, color="#1A2E2B")
        ax.set_title("Envelope Surface Heat Transfer Breakdown (Elmer FluxSolver)",
                     fontsize=10, fontweight="bold", color=AASHRAY_FOREST, pad=8)
        ax.legend(fontsize=8, frameon=True, facecolor="#FFFFFF", edgecolor="#E2DFD2")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#D5D3C5")
        ax.spines["bottom"].set_color("#D5D3C5")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=150)
        buf.seek(0)
        return buf.getvalue()
    finally:
        plt.close(fig)


def generate_climate_profile_chart(climate: dict) -> bytes:
    """Plots 24h outdoor ambient temperature and solar irradiance from verified weather dataset."""
    temps = [float(v) for v in (climate.get("hourly_outdoor_temp") or [])[:24]]
    solar = [float(v) for v in (climate.get("hourly_solar_irradiance") or [0.0] * len(temps))[:24]]
    if len(temps) < 12:
        raise ValueError("Climate series needs at least 12 hourly points.")

    x = list(range(len(temps)))
    fig, ax1 = plt.subplots(figsize=(8.6, 3.0), dpi=150)
    try:
        fig.patch.set_facecolor("#FFFFFF")
        ax1.set_facecolor("#FFFFFF")
        ax1.grid(True, linestyle="--", color="#ECEAE0", zorder=1)
        ax2 = ax1.twinx()

        ax2.fill_between(x, 0, solar, color="#FDE68A", alpha=0.45, label="Solar GHI (W/m²)", zorder=2)
        ax1.plot(x, temps, color=AASHRAY_FOREST, linewidth=2.4, marker="o", markersize=3.2,
                 label="Outdoor Dry-Bulb (°C)", zorder=4)

        ax1.set_xticks(x[::2])
        ax1.set_xticklabels([f"{h:02d}:00" for h in x[::2]], fontsize=7.5, color="#5A6660")
        ax1.set_ylabel("Outdoor Temp (°C)", fontsize=8.5, color=AASHRAY_FOREST, fontweight="bold")
        ax2.set_ylabel("Solar Irradiance (W/m²)", fontsize=8.5, color="#B45309", fontweight="bold")
        ax1.set_title(
            f"24-Hour Verified Climate Profile — {climate.get('name', climate.get('id', 'Location'))}",
            fontsize=9.8, fontweight="bold", color=AASHRAY_FOREST, pad=8,
        )
        h1, l1 = ax1.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=7.5, frameon=True, facecolor="#FFFFFF")
        ax1.spines["top"].set_visible(False)
        ax2.spines["top"].set_visible(False)
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=150)
        buf.seek(0)
        return buf.getvalue()
    finally:
        plt.close(fig)


def generate_floorplan_figure(geometry: dict, title: Optional[str] = None) -> bytes:
    """
    Renders a crisp architectural 2D top-view floor plan from the canonical
    `ArchitecturalGeometry` JSON using Matplotlib patches (used in PDF Pages 2 & 3
    and downloadable as PNG).
    """
    import matplotlib.patches as mpatches

    env = geometry.get("envelope") or {}
    L = float(env.get("length_m") or 4.0)
    W = float(env.get("width_m") or 3.0)
    wall_t = float(env.get("wall_thickness_m") or 0.23)
    ins_t = float(env.get("insulation_thickness_m") or 0.0)
    orient = float(env.get("orientation_deg") or 180.0)
    north_rot = float(env.get("north_arrow_rotation_deg", (orient - 180.0) % 360.0))

    fig, ax = plt.subplots(figsize=(6.4, 4.6), dpi=160)
    try:
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor(AASHRAY_CREAM)

        pad = max(1.0, max(L, W) * 0.28)
        ax.set_xlim(-pad, L + pad)
        ax.set_ylim(W + pad, -pad)  # z=0 back at top, z=W front at bottom

        # Subtle architectural background slab
        ax.add_patch(mpatches.Rectangle((0, 0), L, W, facecolor="#F2EFE4", edgecolor="none", zorder=1))

        # Room fills & labels
        room_colors = {
            "communal": "#EAE6D7",
            "sleeping": "#E6EFE8",
            "circulation": "#F5F2E8",
            "service": "#E8E2D5",
            "storage": "#ECE5D6",
            "vestibule": "#E2ECE9",
            "utility": "#E8E2D5",
            "living": "#E6EFE8",
            "waiting": "#ECEAE0",
            "seating": "#DED6C1",
            "custom": "#EAE6D7",
        }
        for rm in geometry.get("rooms") or []:
            rx, rz = float(rm["x"]), float(rm["z"])
            rw, rd = float(rm["width_m"]), float(rm["depth_m"])
            fc = room_colors.get(rm.get("purpose", "custom"), "#EAE6D7")
            ax.add_patch(mpatches.Rectangle(
                (rx, rz), rw, rd,
                facecolor=fc, edgecolor="#B8B3A2", linewidth=0.6,
                linestyle="--" if rm.get("is_open") else "-", zorder=2,
            ))
            ax.text(
                rx + rw / 2, rz + rd / 2,
                f"{rm.get('label', '')}\n{float(rm.get('area_m2', rw * rd)):.1f} m²",
                ha="center", va="center", fontsize=6.5, fontweight="bold",
                color="#1A2E2B", zorder=5,
            )

        # Walls (structural + optional insulation lining)
        for wl in geometry.get("walls") or []:
            wx, wz = float(wl["x"]), float(wl["z"])
            if wl.get("axis") == "x":
                w_dx, w_dz = float(wl["length_m"]), float(wl["thickness_m"])
            else:
                w_dx, w_dz = float(wl["length_m"]), float(wl["thickness_m"])
            if wl.get("is_open"):
                # Open colonnade for transit shelter
                ax.plot([wx, wx + w_dx], [wz + w_dz / 2, wz + w_dz / 2],
                        color="#6B7280", linestyle=":", linewidth=1.6, zorder=4)
                for c_idx in range(3):
                    cx = wx + 0.35 + c_idx * (w_dx - 0.7) / 2.0
                    ax.add_patch(mpatches.Circle((cx, wz + w_dz / 2), 0.11,
                                                 facecolor=AASHRAY_FOREST, edgecolor="black", linewidth=0.5, zorder=6))
                continue
            fc = "#4A524D" if wl.get("role") == "exterior" else "#7B827E"
            if wl.get("role") == "wing":
                fc = "#5D625E"
            ax.add_patch(mpatches.Rectangle(
                (wx, wz), w_dx, w_dz, facecolor=fc, edgecolor="#1F2925", linewidth=0.8, zorder=4,
            ))
            # Insulation indicator hatch strip on inner side of insulated exterior walls
            if wl.get("has_insulation") and ins_t > 1e-4:
                if wl.get("facade") == "back":
                    ax.add_patch(mpatches.Rectangle((wx, wz + w_dz - ins_t), w_dx, ins_t, facecolor="#F59E0B", edgecolor="none", alpha=0.85, zorder=5))
                elif wl.get("facade") == "front":
                    ax.add_patch(mpatches.Rectangle((wx, wz), w_dx, ins_t, facecolor="#F59E0B", edgecolor="none", alpha=0.85, zorder=5))
                elif wl.get("facade") == "left":
                    ax.add_patch(mpatches.Rectangle((wx + w_dx - ins_t, wz), ins_t, w_dz, facecolor="#F59E0B", edgecolor="none", alpha=0.85, zorder=5))
                elif wl.get("facade") == "right":
                    ax.add_patch(mpatches.Rectangle((wx, wz), ins_t, w_dz, facecolor="#F59E0B", edgecolor="none", alpha=0.85, zorder=5))

        # Windows (cyan/white cutout + glazing lines + label)
        for win in geometry.get("windows") or []:
            fac = win.get("facade", "front")
            wx, wz = float(win["x"]), float(win["z"])
            ww = float(win["width_m"])
            wt = wall_t + ins_t
            if fac in ("front", "back"):
                ax.add_patch(mpatches.Rectangle((wx, wz), ww, wt, facecolor="#E0F2FE", edgecolor="#0284C7", linewidth=1.0, zorder=6))
                ax.plot([wx, wx + ww], [wz + wt / 2, wz + wt / 2], color="#0284C7", linewidth=1.2, zorder=7)
                ly = wz + wt + 0.16 if fac == "front" else wz - 0.14
                ax.text(wx + ww / 2, ly, f"{win.get('label','W')} ({ww:.2f}m)", ha="center", va="center",
                        fontsize=5.5, color="#0369A1", fontweight="bold", zorder=8)
            else:
                ax.add_patch(mpatches.Rectangle((wx, wz), wt, ww, facecolor="#E0F2FE", edgecolor="#0284C7", linewidth=1.0, zorder=6))
                ax.plot([wx + wt / 2, wx + wt / 2], [wz, wz + ww], color="#0284C7", linewidth=1.2, zorder=7)
                lx = wx - 0.24 if fac == "left" else wx + wt + 0.24
                ax.text(lx, wz + ww / 2, f"{win.get('label','W')}", ha="center", va="center",
                        fontsize=5.5, color="#0369A1", fontweight="bold", zorder=8)

        # Doors with swing arc
        for dr in geometry.get("doors") or []:
            fac = dr.get("facade", "front")
            dx, dz = float(dr["x"]), float(dr["z"])
            dw = float(dr["width_m"])
            wt = wall_t + ins_t
            swing = dr.get("swing", "inward")
            if fac == "front":
                ax.add_patch(mpatches.Rectangle((dx, dz), dw, wt, facecolor=AASHRAY_CREAM, edgecolor=AASHRAY_EARTH, linewidth=0.9, zorder=6))
                sy = dz + wt if swing == "outward" else dz
                theta1, theta2 = (0, 90) if swing == "outward" else (270, 360)
                arc = mpatches.Arc((dx, sy), dw * 2, dw * 2, angle=0, theta1=theta1, theta2=theta2,
                                   color=AASHRAY_EARTH, linestyle="--", linewidth=0.85, zorder=7)
                ax.add_patch(arc)
                leaf_y = sy + dw if swing == "outward" else sy - dw
                ax.plot([dx, dx], [sy, leaf_y], color=AASHRAY_EARTH, linewidth=1.4, zorder=7)
                ax.text(dx + dw / 2, dz + wt / 2, dr.get("label", "D1"), ha="center", va="center",
                        fontsize=5.5, fontweight="bold", color=AASHRAY_EARTH, zorder=8)
            elif fac in ("left", "right"):
                ax.add_patch(mpatches.Rectangle((dx, dz), wt, dw, facecolor=AASHRAY_CREAM, edgecolor=AASHRAY_EARTH, linewidth=0.9, zorder=6))
                hx = dx + wt if (fac == "left" and swing == "inward") or (fac == "right" and swing == "outward") else dx
                lx_end = hx + dw if (fac == "left" and swing == "inward") or (fac == "right" and swing == "outward") else hx - dw
                ax.plot([hx, lx_end], [dz, dz], color=AASHRAY_EARTH, linewidth=1.4, zorder=7)
                ax.text(dx + wt / 2, dz + dw / 2, dr.get("label", "D1"), ha="center", va="center",
                        fontsize=5.5, fontweight="bold", color=AASHRAY_EARTH, zorder=8)

        # External dimension lines
        dim_off = max(0.35, min(L, W) * 0.14)
        # Top (Length)
        ax.annotate("", xy=(0, -dim_off), xytext=(L, -dim_off),
                    arrowprops=dict(arrowstyle="<->", color=AASHRAY_FOREST, lw=1.0))
        ax.plot([0, 0], [0, -dim_off - 0.1], color=AASHRAY_FOREST, lw=0.6, linestyle=":")
        ax.plot([L, L], [0, -dim_off - 0.1], color=AASHRAY_FOREST, lw=0.6, linestyle=":")
        ax.text(L / 2, -dim_off - 0.12, f"Length = {L:.2f} m", ha="center", va="bottom",
                fontsize=7.2, fontweight="bold", color=AASHRAY_FOREST)
        # Left (Width)
        ax.annotate("", xy=(-dim_off, 0), xytext=(-dim_off, W),
                    arrowprops=dict(arrowstyle="<->", color=AASHRAY_FOREST, lw=1.0))
        ax.plot([0, -dim_off - 0.1], [0, 0], color=AASHRAY_FOREST, lw=0.6, linestyle=":")
        ax.plot([0, -dim_off - 0.1], [W, W], color=AASHRAY_FOREST, lw=0.6, linestyle=":")
        ax.text(-dim_off - 0.14, W / 2, f"Width = {W:.2f} m", ha="right", va="center",
                rotation=90, fontsize=7.2, fontweight="bold", color=AASHRAY_FOREST)

        # North compass arrow (top-right corner)
        nx, ny = L + pad * 0.56, -pad * 0.48
        rad = math.radians(north_rot)
        ar = min(L, W) * 0.11 + 0.15
        dx_n = math.sin(rad) * ar
        dy_n = -math.cos(rad) * ar
        ax.add_patch(mpatches.Circle((nx, ny), ar * 1.15, facecolor="#FFFFFF", edgecolor=AASHRAY_FOREST, lw=0.8, zorder=9))
        ax.annotate("", xy=(nx + dx_n, ny + dy_n), xytext=(nx - dx_n * 0.5, ny - dy_n * 0.5),
                    arrowprops=dict(arrowstyle="->", color=AASHRAY_EARTH, lw=1.8), zorder=10)
        ax.text(nx, ny + ar * 1.55, "N", ha="center", va="top", fontsize=6.5, fontweight="bold", color=AASHRAY_FOREST, zorder=10)

        # Scale bar (bottom-left)
        sb_m = float((geometry.get("annotations") or {}).get("scale_bar_m") or 1.0)
        sb_y = W + pad * 0.62
        ax.plot([0, sb_m], [sb_y, sb_y], color=AASHRAY_FOREST, lw=2.2)
        ax.plot([0, 0], [sb_y - 0.08, sb_y + 0.08], color=AASHRAY_FOREST, lw=1.2)
        ax.plot([sb_m, sb_m], [sb_y - 0.08, sb_y + 0.08], color=AASHRAY_FOREST, lw=1.2)
        ax.text(sb_m / 2, sb_y + 0.14, f"{sb_m:.0f} m scale", ha="center", va="top", fontsize=6.2, color=AASHRAY_FOREST, fontweight="bold")

        # Bottom summary note (front facade orientation + wall thickness)
        ax.text(
            L, sb_y + 0.06,
            f"Front: {env.get('orientation_label', f'{orient:.0f}°')}  |  Wall: {(wall_t*1000):.0f}mm"
            + (f" + {(ins_t*1000):.0f}mm insul." if ins_t > 1e-4 else ""),
            ha="right", va="top", fontsize=6.1, color="#4B5563", fontweight="bold",
        )

        ax.set_title(
            title or f"2D Architectural Floor Plan — {geometry.get('shelter_type', 'Shelter')} ({geometry.get('design_version', 'current').upper()})",
            fontsize=9.2, fontweight="bold", color=AASHRAY_FOREST, pad=6,
        )
        ax.set_aspect("equal", adjustable="box")
        ax.axis("off")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=160)
        buf.seek(0)
        return buf.getvalue()
    finally:
        plt.close(fig)


def generate_3d_axon_figure(geometry: dict, title: Optional[str] = None) -> bytes:
    """
    Renders a clean architectural 3D axonometric illustration directly from the
    canonical `ArchitecturalGeometry` JSON using Matplotlib mplot3d (for PDF Pages 2 & 3).
    """
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    env = geometry.get("envelope") or {}
    L = float(env.get("length_m") or 4.0)
    W = float(env.get("width_m") or 3.0)
    H = float(env.get("height_m") or 2.8)
    ft = float(env.get("floor_thickness_m") or 0.15)
    rt = float(env.get("roof_thickness_m") or 0.15)
    ridge = float(env.get("roof_ridge_height_m") or 0.0)
    oh = float(env.get("roof_overhang_m") or 0.35)
    rtype = env.get("roof_type", "flat")
    is_open = bool(env.get("is_semi_open", False))

    mat_ids = geometry.get("materials") or {}
    wall_hex_map = {
        "adobe_mud": "#C89D7C",
        "rammed_earth": "#B27A56",
        "cseb_blocks": "#D6B89A",
        "local_stone": "#9E9B93",
        "red_brick": "#B85D43",
        "concrete_block": "#A5ABA9",
    }
    roof_hex_map = {
        "mud_straw_timber": "#8D6E63",
        "thatch_bamboo": "#C5A059",
        "rcc_concrete": "#9CA3AF",
        "cgi_sheet": "#607D8B",
    }
    wall_color = wall_hex_map.get(mat_ids.get("wall_material_id", ""), "#C89D7C")
    roof_color = roof_hex_map.get(mat_ids.get("roof_material_id", ""), "#8D6E63")

    def _box_faces(x0, y0, z0, dx, dy, dz):
        x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
        return [
            [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
            [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
            [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
            [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)],
            [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
        ]

    fig = plt.figure(figsize=(5.6, 4.4), dpi=160)
    try:
        fig.patch.set_facecolor("#FFFFFF")
        ax = fig.add_subplot(111, projection="3d")
        ax.set_facecolor("#FFFFFF")

        # Floor slab (note: mplot3d uses z as vertical; map plan x->X, plan z->Y, vertical y->Z)
        ax.add_collection3d(Poly3DCollection(_box_faces(0, 0, 0, L, W, ft),
                                             facecolors="#6B675E", edgecolors="#3E3B35", linewidths=0.4))

        # Exterior walls from canonical geometry
        for wl in geometry.get("walls") or []:
            if wl.get("role") not in ("exterior", "wing") or wl.get("is_open"):
                continue
            wx, wz = float(wl["x"]), float(wl["z"])
            dx, dy = float(wl["length_m"]), float(wl["thickness_m"])
            ax.add_collection3d(Poly3DCollection(_box_faces(wx, wz, ft, dx, dy, H),
                                                 facecolors=wall_color, edgecolors="#4B3B2E", linewidths=0.45, alpha=0.95))

        # Doors & windows on exterior faces
        for win in geometry.get("windows") or []:
            fac = win.get("facade", "front")
            wx, wz = float(win["x"]), float(win["z"])
            ww, wh, sh = float(win["width_m"]), float(win["height_m"]), float(win["sill_height_m"])
            if fac == "front":
                verts = [(wx, W + 0.02, ft + sh), (wx + ww, W + 0.02, ft + sh),
                         (wx + ww, W + 0.02, ft + sh + wh), (wx, W + 0.02, ft + sh + wh)]
            elif fac == "back":
                verts = [(wx, -0.02, ft + sh), (wx + ww, -0.02, ft + sh),
                         (wx + ww, -0.02, ft + sh + wh), (wx, -0.02, ft + sh + wh)]
            elif fac == "left":
                verts = [(-0.02, wz, ft + sh), (-0.02, wz + ww, ft + sh),
                         (-0.02, wz + ww, ft + sh + wh), (-0.02, wz, ft + sh + wh)]
            else:
                verts = [(L + 0.02, wz, ft + sh), (L + 0.02, wz + ww, ft + sh),
                         (L + 0.02, wz + ww, ft + sh + wh), (L + 0.02, wz, ft + sh + wh)]
            ax.add_collection3d(Poly3DCollection([verts], facecolors="#7DD3FC", edgecolors="#0369A1", linewidths=0.8, alpha=0.9))

        for dr in geometry.get("doors") or []:
            fac = dr.get("facade", "front")
            dx, dz = float(dr["x"]), float(dr["z"])
            dw, dh = float(dr["width_m"]), float(dr["height_m"])
            if fac == "front":
                verts = [(dx, W + 0.025, ft), (dx + dw, W + 0.025, ft),
                         (dx + dw, W + 0.025, ft + dh), (dx, W + 0.025, ft + dh)]
            elif fac == "right":
                verts = [(L + 0.025, dz, ft), (L + 0.025, dz + dw, ft),
                         (L + 0.025, dz + dw, ft + dh), (L + 0.025, dz, ft + dh)]
            else:
                verts = [(-0.025, dz, ft), (-0.025, dz + dw, ft),
                         (-0.025, dz + dw, ft + dh), (-0.025, dz, ft + dh)]
            ax.add_collection3d(Poly3DCollection([verts], facecolors="#6E4327", edgecolors="#3E2723", linewidths=0.8))

        # Roof geometry
        z_top = ft + H
        if rtype == "gable" and ridge > 0.05:
            ym = W / 2.0
            faces = [
                [(-oh, -oh, z_top), (L + oh, -oh, z_top), (L + oh, ym, z_top + ridge), (-oh, ym, z_top + ridge)],
                [(-oh, W + oh, z_top), (L + oh, W + oh, z_top), (L + oh, ym, z_top + ridge), (-oh, ym, z_top + ridge)],
                [(-oh, -oh, z_top), (-oh, W + oh, z_top), (-oh, ym, z_top + ridge)],
                [(L + oh, -oh, z_top), (L + oh, W + oh, z_top), (L + oh, ym, z_top + ridge)],
            ]
            ax.add_collection3d(Poly3DCollection(faces, facecolors=roof_color, edgecolors="#374151", linewidths=0.5, alpha=0.88))
        elif rtype == "shed" and is_open:
            faces = [
                [(-oh, -oh, z_top), (L + oh, -oh, z_top),
                 (L + oh, W + oh, z_top + max(0.25, ridge)), (-oh, W + oh, z_top + max(0.25, ridge))],
            ]
            ax.add_collection3d(Poly3DCollection(faces, facecolors=roof_color, edgecolors="#374151", linewidths=0.5, alpha=0.88))
        else:
            ax.add_collection3d(Poly3DCollection(_box_faces(-oh, -oh, z_top, L + 2 * oh, W + 2 * oh, rt),
                                                 facecolors=roof_color, edgecolors="#374151", linewidths=0.5, alpha=0.88))

        max_dim = max(L, W, z_top + ridge + rt) + 1.0
        ax.set_xlim(-oh, max_dim - oh)
        ax.set_ylim(-oh, max_dim - oh)
        ax.set_zlim(0, max(H + ridge + rt + 1.0, max_dim * 0.72))
        ax.view_init(elev=26, azim=-52)
        ax.set_xlabel("L (m)", fontsize=7, labelpad=-6)
        ax.set_ylabel("W (m)", fontsize=7, labelpad=-6)
        ax.set_zlabel("H (m)", fontsize=7, labelpad=-6)
        ax.tick_params(labelsize=6, pad=-2)
        ax.set_title(
            title or f"3D Architectural Model ({geometry.get('design_version', 'current').upper()})",
            fontsize=9.2, fontweight="bold", color=AASHRAY_FOREST, pad=2,
        )
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=160)
        buf.seek(0)
        return buf.getvalue()
    finally:
        plt.close(fig)
