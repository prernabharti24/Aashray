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
