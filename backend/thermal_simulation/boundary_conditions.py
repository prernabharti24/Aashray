import math
from dataclasses import dataclass
from typing import Any, Dict, List

from ..weather_service import validate_climate_for_simulation
from .material_properties import ResolvedShelterMaterials


@dataclass
class HourlyBoundarySeries:
    times_sec: List[float]
    outdoor_temp_c: List[float]
    relative_humidity_pct: List[float]
    solar_irradiance_w_m2: List[float]
    wind_speed_m_s: List[float]
    wind_direction_deg: List[float]
    h_out_w_m2k: List[float]
    sol_air_roof_c: List[float]
    sol_air_north_c: List[float]
    sol_air_south_c: List[float]
    sol_air_west_c: List[float]
    sol_air_east_c: List[float]
    ground_temp_c: float
    internal_and_solar_heat_source_w_kg: List[float]
    window_infil_h_eff_w_m2k: List[float]


def compute_external_convection_coeff(wind_speed_m_s: float, base_h_out: float = 22.0) -> float:
    """
    McAdams / ASHRAE external forced-convection correlation:
      h_c = 5.7 + 3.8 * V_wind  (for V <= 5 m/s)
    Blended smoothly with user/design exterior coefficient and bounded physically [8.0, 45.0] W/m2K.
    """
    v = max(0.0, min(20.0, float(wind_speed_m_s)))
    h_mcadams = 5.7 + 3.8 * v if v <= 5.0 else 7.6 * (v ** 0.78)
    h_eff = 0.5 * base_h_out + 0.5 * h_mcadams
    return round(max(8.0, min(45.0, h_eff)), 3)


def _directional_wall_solar(
    i_global: float,
    wall_azimuth_deg: float,
    latitude_deg: float,
    hour: int,
) -> float:
    """
    Approximates incident solar irradiance on a vertical wall facing `wall_azimuth_deg`
    (0=North, 90=East, 180=South, 270=West) from horizontal Global Irradiance I_global.
    """
    if i_global <= 0:
        return 0.0
    # Diffuse sky + ground-reflected component (~25% of GHI)
    diffuse = 0.22 * i_global
    # Sun azimuth travels roughly East (90° at 6h) -> South (180° at 12h) -> West (270° at 18h)
    # in Northern Hemisphere (or North=0° in Southern Hemisphere)
    if latitude_deg >= 0:
        sun_az = 90.0 + ((hour - 6.0) / 12.0) * 180.0
    else:
        sun_az = (90.0 - ((hour - 6.0) / 12.0) * 180.0) % 360.0

    angle_diff_rad = math.radians(wall_azimuth_deg - sun_az)
    beam_factor = max(0.0, math.cos(angle_diff_rad)) * 0.68
    return diffuse + i_global * beam_factor


def build_boundary_conditions(
    design: Any,
    climate: Dict[str, Any],
    resolved_mats: ResolvedShelterMaterials,
    window_mesh_area_m2: float,
    indoor_air_volume_m3: float,
    duration_hours: int = 24,
) -> HourlyBoundarySeries:
    """
    Transforms verified Open-Meteo / EPW weather parameters into physically consistent
    time-dependent thermal boundary conditions for ElmerSolver Heat Equation.
    """
    validate_climate_for_simulation(climate, design.location_id)

    t_out_24 = [float(v) for v in climate["hourly_outdoor_temp"][:24]]
    solar_24 = [float(v) for v in climate["hourly_solar_irradiance"][:24]]
    wind_24 = [float(v) for v in climate["hourly_wind_speed"][:24]]
    rh_raw = climate.get("hourly_relative_humidity") or [50.0] * 24
    rh_24 = [float(v) if v is not None else 50.0 for v in rh_raw[:24]]
    wdir_raw = climate.get("hourly_wind_direction") or [240.0] * 24
    wdir_24 = [float(v) if v is not None else 240.0 for v in wdir_raw[:24]]
    t_ground = float(climate.get("ground_temp", sum(t_out_24) / 24.0))
    lat = float(climate.get("latitude", 28.6))

    adv = design.advanced_settings
    h_out_base = float(adv.external_convection_coeff)
    ach = float(adv.infiltration_rate_ach)
    q_internal = float(adv.internal_heat_gain_w)

    alpha_wall = float(adv.solar_absorptance_override) if adv.solar_absorptance_override is not None else resolved_mats.wall_layers[0].solar_absorptance
    alpha_roof = float(adv.solar_absorptance_override) if adv.solar_absorptance_override is not None else resolved_mats.roof_layers[0].solar_absorptance
    eps_wall = resolved_mats.wall_layers[0].thermal_absorptance
    eps_roof = resolved_mats.roof_layers[0].thermal_absorptance

    # Shelter orientation: 0=North, 90=East, 180=South, 270=West
    # In our 3D mesh: +Z face (Boundary 2) is the Front wall oriented at `orientation_deg`
    front_az = float(design.orientation_deg) % 360.0
    back_az = (front_az + 180.0) % 360.0
    left_az = (front_az - 90.0) % 360.0
    right_az = (front_az + 90.0) % 360.0

    # Window & infiltration combined conductance mapped onto window mesh patch
    actual_win_area = float(design.window_count) * float(design.window_width_m) * float(design.window_height_m)
    m_dot_infil = (ach * (design.length_m * design.width_m * design.height_m) * 1.204) / 3600.0
    cp_air = 1005.0
    ua_win_infil = resolved_mats.glazing_u_value * actual_win_area + m_dot_infil * cp_air
    h_win_patch = ua_win_infil / max(0.05, window_mesh_area_m2)

    air_mass_kg = max(1.0, 1.204 * indoor_air_volume_m3)

    times_sec: List[float] = []
    out_t: List[float] = []
    rh_series: List[float] = []
    sol_series: List[float] = []
    ws_series: List[float] = []
    wd_series: List[float] = []
    h_out_series: List[float] = []
    t_sol_roof: List[float] = []
    t_sol_north: List[float] = []
    t_sol_south: List[float] = []
    t_sol_west: List[float] = []
    t_sol_east: List[float] = []
    heat_src_w_kg: List[float] = []
    h_win_series: List[float] = []

    for step in range(duration_hours + 1):
        h = step % 24
        times_sec.append(float(step * 3600))
        t_amb = t_out_24[h]
        i_glo = solar_24[h]
        w_spd = wind_24[h]
        h_out = compute_external_convection_coeff(w_spd, h_out_base)

        # Sol-Air temperature: T_sol = T_out + (alpha * I / h_out) - (eps * delta_R / h_out)
        # Horizontal roof longwave sky radiation ~ 63 W/m2; vertical walls ~ 32 W/m2 (ASHRAE)
        t_sr = t_amb + (alpha_roof * i_glo / h_out) - (eps_roof * 63.0 / h_out)
        t_sn = t_amb + (alpha_wall * _directional_wall_solar(i_glo, back_az, lat, h) / h_out) - (eps_wall * 32.0 / h_out)
        t_ss = t_amb + (alpha_wall * _directional_wall_solar(i_glo, front_az, lat, h) / h_out) - (eps_wall * 32.0 / h_out)
        t_sw = t_amb + (alpha_wall * _directional_wall_solar(i_glo, left_az, lat, h) / h_out) - (eps_wall * 32.0 / h_out)
        t_se = t_amb + (alpha_wall * _directional_wall_solar(i_glo, right_az, lat, h) / h_out) - (eps_wall * 32.0 / h_out)

        # Transmitted solar gain through windows on front facade
        i_front = _directional_wall_solar(i_glo, front_az, lat, h)
        q_solar_win = actual_win_area * resolved_mats.glazing_shgc * i_front
        q_total_w = q_internal + q_solar_win

        out_t.append(round(t_amb, 2))
        rh_series.append(round(rh_24[h], 1))
        sol_series.append(round(i_glo, 1))
        ws_series.append(round(w_spd, 2))
        wd_series.append(round(wdir_24[h], 1))
        h_out_series.append(h_out)
        t_sol_roof.append(round(t_sr, 2))
        t_sol_north.append(round(t_sn, 2))
        t_sol_south.append(round(t_ss, 2))
        t_sol_west.append(round(t_sw, 2))
        t_sol_east.append(round(t_se, 2))
        heat_src_w_kg.append(round(q_total_w / air_mass_kg, 4))
        h_win_series.append(round(h_win_patch, 4))

    return HourlyBoundarySeries(
        times_sec=times_sec,
        outdoor_temp_c=out_t,
        relative_humidity_pct=rh_series,
        solar_irradiance_w_m2=sol_series,
        wind_speed_m_s=ws_series,
        wind_direction_deg=wd_series,
        h_out_w_m2k=h_out_series,
        sol_air_roof_c=t_sol_roof,
        sol_air_north_c=t_sol_north,
        sol_air_south_c=t_sol_south,
        sol_air_west_c=t_sol_west,
        sol_air_east_c=t_sol_east,
        ground_temp_c=round(t_ground, 2),
        internal_and_solar_heat_source_w_kg=heat_src_w_kg,
        window_infil_h_eff_w_m2k=h_win_series,
    )
