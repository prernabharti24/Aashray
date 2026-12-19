"""
Climate-specific rule-based shelter optimization engine.

Not a trained ML model. Uses transparent building-physics rules driven by:
  - Location-specific climate dataset (cold/high-altitude, hot-dry, warm-humid, composite)
  - Current architectural geometry & materials
  - Current Elmer FEM simulation results

After the second Elmer FEM solve completes, `evaluate_optimization_outcome`
scores both designs using the documented climate-specific comfort objective
and refuses to label an inferior design as "Recommended".
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


HIGH_K_WALLS = {"red_brick", "concrete_block", "local_stone", "rcc_wall_m25"}
HIGH_K_ROOFS = {"rcc_concrete", "rcc_m30_dense", "cgi_sheet"}


def classify_climate_regime(climate: Dict[str, Any]) -> Tuple[str, str]:
    """
    Returns (regime_key, human_label) from the verified 24h climate series.
    """
    temps = [float(v) for v in (climate.get("hourly_outdoor_temp") or [])[:24]]
    if len(temps) < 24:
        raise ValueError("Climate dataset must contain at least 24 hourly outdoor temperatures.")
    mean_t = sum(temps) / 24.0
    min_t = min(temps)
    max_t = max(temps)
    rh_raw = climate.get("hourly_relative_humidity") or []
    mean_rh = (sum(float(v) for v in rh_raw[:24] if v is not None) / max(1, len(rh_raw[:24]))) if rh_raw else 50.0
    name_l = str(climate.get("name") or climate.get("id") or "").lower()

    if "dras" in name_l or "ladakh" in name_l or mean_t < 10.0 or min_t < 2.0:
        return "cold_high_altitude", "Cold / High-Altitude (Heat Retention Priority)"
    if ("jaisalmer" in name_l or max_t >= 34.0 or mean_t >= 27.0) and mean_rh < 60.0:
        return "hot_dry", "Hot & Dry Desert (Overheating Reduction Priority)"
    if "shillong" in name_l or (mean_rh >= 72.0 and max_t < 33.0):
        return "warm_humid", "Cool/Warm Humid (Moisture & Ventilation Priority)"
    if mean_t < 17.0 or min_t < 9.0:
        return "cool_composite", "Cool-Composite (Balanced Retention & Solar Gain)"
    return "composite", "Composite (Balanced Mass, Insulation & Shading)"


def _layer_thickness(materials: List[Any], prefix: str, index: int) -> float:
    matches = [m for m in materials if str(getattr(m, "component", "")).startswith(prefix)]
    if index < len(matches):
        return float(matches[index].thickness_m)
    return 0.0


def _available_id(materials_db: Optional[Dict[str, Any]], group: str, candidates: List[str], fallback: str) -> str:
    if not materials_db:
        return candidates[0] if candidates else fallback
    ids = {str(m.get("id")) for m in (materials_db.get(group) or [])}
    for c in candidates:
        if c in ids:
            return c
    return fallback


def compute_climate_comfort_objective(
    regime: str,
    sim_result: Any,
) -> Tuple[float, str]:
    """
    Documented climate-specific thermal comfort objective (higher is better, 0..100+):

      Cold / High-Altitude / Cool-Composite:
        Score = 100 - 2.2 * max(0, 18 - mean_in) - 1.8 * max(0, 14 - min_in)
                - 0.8 * total_heat_loss_kwh + 6.0 * damping_ratio

      Hot & Dry Desert:
        Score = 100 - 2.8 * max(0, max_in - 28) - 2.0 * max(0, mean_in - 26)
                - 0.5 * total_heat_loss_kwh + 10.0 * damping_ratio

      Humid / Composite:
        Score = 100 - 1.8 * abs(mean_in - 23) - 1.0 * max(0, max_in - 29)
                - 1.0 * max(0, 16 - min_in) - 0.5 * total_heat_loss_kwh + 6.0 * damping_ratio
    """
    def _metric(*keys: str) -> float:
        for k in keys:
            val = sim_result.get(k) if isinstance(sim_result, dict) else getattr(sim_result, k, None)
            if val is not None:
                return float(val)
        return 0.0

    mean_in = _metric("mean_indoor_temp", "mean_indoor_temp_c")
    min_in = _metric("min_indoor_temp", "min_indoor_temp_c")
    max_in = _metric("max_indoor_temp", "max_indoor_temp_c")
    loss_kwh = _metric("total_heat_loss_kwh")
    damping = _metric("thermal_damping_ratio")

    if regime in ("cold_high_altitude", "cool_composite"):
        name = "Cold-Climate Thermal Retention & Comfort Index"
        score = (
            100.0
            - 2.2 * max(0.0, 18.0 - mean_in)
            - 1.8 * max(0.0, 14.0 - min_in)
            - 0.8 * max(0.0, loss_kwh)
            + 6.0 * damping
        )
    elif regime == "hot_dry":
        name = "Hot-Dry Overheating Reduction & Mass Index"
        score = (
            100.0
            - 2.8 * max(0.0, max_in - 28.0)
            - 2.0 * max(0.0, mean_in - 26.0)
            - 0.5 * max(0.0, loss_kwh)
            + 10.0 * damping
        )
    else:
        name = "Balanced Diurnal Comfort & Envelope Index"
        score = (
            100.0
            - 1.8 * abs(mean_in - 23.0)
            - 1.0 * max(0.0, max_in - 29.0)
            - 1.0 * max(0.0, 16.0 - min_in)
            - 0.5 * max(0.0, loss_kwh)
            + 6.0 * damping
        )
    return round(score, 2), name


def plan_shelter_optimization(
    design: Any,
    climate: Dict[str, Any],
    material_performance: List[Any],
    materials_db: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Dict[str, float], List[str], bool]:
    """
    Backward-compatible tuple interface returning:
      (design_dict, thickness_overrides, reasons, is_cold_climate)
    """
    plan = build_optimization_plan(
        design=design,
        climate=climate,
        material_performance=material_performance,
        materials_db=materials_db,
    )
    return (
        plan["optimized_design"],
        plan["thickness_overrides"],
        plan["reasons"],
        plan["is_cold"],
    )


def build_optimization_plan(
    design: Any,
    climate: Dict[str, Any],
    material_performance: List[Any],
    materials_db: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Produces a structured, physics-based optimization plan with itemized change records.
    Never modifies the input `design` object in place.
    """
    regime, regime_label = classify_climate_regime(climate)
    is_cold = regime in ("cold_high_altitude", "cool_composite")

    base_wall = _layer_thickness(material_performance, "Wall Layer", 0) or 0.23
    base_ins = _layer_thickness(material_performance, "Wall Layer", 1)
    base_roof = _layer_thickness(material_performance, "Roof Layer", 0) or 0.15

    rec = design.model_dump()
    rec["id"] = f"{design.id}_optimized"
    rec["name"] = f"{design.name} — Optimized"
    rec["parent_shelter_id"] = design.id

    reasons: List[str] = [
        f"Climate regime detected: {regime_label}.",
        "Optimization method: transparent physics-informed weighted rules using verified material thermophysical properties (no trained ML model is used).",
    ]
    change_records: List[Dict[str, str]] = []
    overrides: Dict[str, float] = {}

    def _record(param: str, category: str, cur_val: str, new_val: str, reason: str, effect: str) -> None:
        if cur_val != new_val:
            change_records.append({
                "parameter": param,
                "category": category,
                "current_value": cur_val,
                "recommended_value": new_val,
                "reason": reason,
                "expected_effect": effect,
            })
            reasons.append(f"{param}: {cur_val} → {new_val}. {reason}")

    if is_cold:
        target_wall = _available_id(
            materials_db, "wall_materials",
            ["adobe_mud", "rammed_earth", "cseb_blocks"],
            rec["wall_material_id"],
        )
        if rec["wall_material_id"] in HIGH_K_WALLS and target_wall != rec["wall_material_id"]:
            old_w = rec["wall_material_id"]
            rec["wall_material_id"] = target_wall
            _record(
                "Wall Material", "material", old_w, target_wall,
                "Replaced higher-conductivity masonry with lower-conductivity high-thermal-mass earth block.",
                "Reduces conductive wall heat loss and slows overnight cooling.",
            )

        target_roof = _available_id(
            materials_db, "roof_materials",
            ["mud_straw_timber", "thatch_bamboo"],
            rec["roof_material_id"],
        )
        if rec["roof_material_id"] in HIGH_K_ROOFS and target_roof != rec["roof_material_id"]:
            old_r = rec["roof_material_id"]
            rec["roof_material_id"] = target_roof
            _record(
                "Roof Material", "material", old_r, target_roof,
                "Replaced high-conductance roof assembly with low-k insulated timber/earth deck.",
                "Substantially cuts upward night sky radiation & conductive roof heat loss.",
            )

        if rec["insulation_id"] in (None, "", "none"):
            target_ins = _available_id(
                materials_db, "insulation_materials",
                ["xps_100", "eps_50", "straw_woodwool"] if regime == "cold_high_altitude" else ["straw_woodwool", "eps_50"],
                "straw_woodwool",
            )
            ins_t = 0.08 if target_ins != "xps_100" else 0.10
            rec["insulation_id"] = target_ins
            overrides["insulation_thickness_m"] = ins_t
            _record(
                "Thermal Insulation", "insulation", "none (0 mm)", f"{target_ins} ({int(ins_t*1000)} mm)",
                "Uninsulated envelope suffers severe nighttime loss in cold climate.",
                "Raises envelope R-value and stabilizes indoor air temperature overnight.",
            )
        else:
            thicker = round(min(0.20, base_ins + 0.03), 3)
            overrides["insulation_thickness_m"] = thicker
            _record(
                "Insulation Thickness", "insulation", f"{base_ins:.3f} m", f"{thicker:.3f} m",
                "Additional resistance further restricts steady-state and diurnal heat escape.",
                "Lower envelope heat flux (W/m²) and improved 2 AM retention.",
            )

        if rec.get("glazing_id") in ("single_clear", "double_clear"):
            old_g = rec["glazing_id"]
            target_g = _available_id(materials_db, "glazing_types", ["double_low_e", "double_clear"], old_g)
            rec["glazing_id"] = target_g
            _record(
                "Glazing Specification", "opening", old_g, target_g,
                "Single/air glazing creates a severe thermal weak point compared to insulated walls.",
                "Cuts window U-value sharply while preserving winter daytime solar gain.",
            )

        if abs(float(rec["orientation_deg"]) - 180.0) > 1.0:
            old_o = float(rec["orientation_deg"])
            rec["orientation_deg"] = 180.0
            _record(
                "Orientation (Solar Axis)", "orientation", f"{old_o:.0f}°", "180° (South)",
                "In Northern-Hemisphere cold regions, south-facing glazing captures peak low-angle winter sun.",
                "Increases useful daytime passive solar heat gain stored in thermal mass.",
            )

        new_wall = round(min(0.45, max(base_wall + 0.06, 0.30)), 3)
        overrides["wall_thickness_m"] = new_wall
        _record(
            "Wall Thickness", "geometry", f"{base_wall:.3f} m", f"{new_wall:.3f} m",
            "Greater structural thickness increases both thermal resistance (R = d/k) and heat capacity.",
            "Higher thermal damping ratio and longer phase lag into cold night hours.",
        )

        if base_roof < 0.18:
            new_roof = round(min(0.25, base_roof + 0.04), 3)
            overrides["roof_thickness_m"] = new_roof
            _record(
                "Roof Thickness", "geometry", f"{base_roof:.3f} m", f"{new_roof:.3f} m",
                "Thickening the roof deck reduces the dominant overhead conductive path.",
                "Reduces peak roof heat flux and stabilizes ceiling temperature.",
            )

        glazed = float(rec["window_count"]) * float(rec["window_width_m"]) * float(rec["window_height_m"])
        floor_area = float(design.length_m) * float(design.width_m)
        if glazed > 0.18 * floor_area and rec["window_count"] > 0:
            old_ww = float(rec["window_width_m"])
            new_ww = round(max(0.45, old_ww * 0.80), 3)
            rec["window_width_m"] = new_ww
            _record(
                "Window Width (WWR Control)", "opening", f"{old_ww:.2f} m", f"{new_ww:.2f} m",
                "Glazed area exceeded 18% of floor area, increasing night conductive loss.",
                "Reduces peak nighttime loss while retaining daylight and winter sun.",
            )

        adv = dict(rec.get("advanced_settings") or {})
        old_ach = float(adv.get("infiltration_rate_ach", 1.0))
        if old_ach > 0.6:
            adv["infiltration_rate_ach"] = 0.6
            rec["advanced_settings"] = adv
            _record(
                "Air Infiltration Rate", "ventilation", f"{old_ach:.2f} ACH", "0.60 ACH",
                "Sealing gaps reduces cold exterior draft infiltration losses.",
                "Lowers convective heat loss penalty on critical coldest hour.",
            )

    elif regime == "hot_dry":
        # Hot & dry desert (e.g., Jaisalmer): prioritize overheating reduction, high thermal mass, shading & low WWR
        target_wall = _available_id(
            materials_db, "wall_materials",
            ["rammed_earth", "adobe_mud", "local_stone"],
            rec["wall_material_id"],
        )
        if target_wall != rec["wall_material_id"]:
            old_w = rec["wall_material_id"]
            rec["wall_material_id"] = target_wall
            _record(
                "Wall Material", "material", old_w, target_wall,
                "High-thermal-mass rammed earth/adobe delays peak afternoon desert heat into cooler night hours.",
                "Dampens peak indoor daytime temperature and increases thermal time lag.",
            )

        target_roof = _available_id(
            materials_db, "roof_materials",
            ["mud_straw_timber", "thatch_bamboo"],
            rec["roof_material_id"],
        )
        if target_roof != rec["roof_material_id"]:
            old_r = rec["roof_material_id"]
            rec["roof_material_id"] = target_roof
            _record(
                "Roof Material", "material", old_r, target_roof,
                "High solar load on horizontal roofs causes intense overheating under bare concrete/metal.",
                "Substantially reduces downward sol-air heat gain through the roof deck.",
            )

        if rec["insulation_id"] in (None, "", "none"):
            target_ins = _available_id(materials_db, "insulation_materials", ["straw_woodwool", "eps_50"], "straw_woodwool")
            rec["insulation_id"] = target_ins
            overrides["insulation_thickness_m"] = 0.06
            _record(
                "Thermal Insulation", "insulation", "none (0 mm)", f"{target_ins} (60 mm)",
                "Insulation layer interrupts conductive daytime heat flow through the hot envelope.",
                "Lowers peak daytime indoor temperature and roof heat transfer.",
            )
        else:
            thicker = round(min(0.16, max(0.05, base_ins + 0.02)), 3)
            overrides["insulation_thickness_m"] = thicker
            _record(
                "Insulation Thickness", "insulation", f"{base_ins:.3f} m", f"{thicker:.3f} m",
                "Modest added resistance reduces daytime solar-driven inward flux.",
                "Flattens afternoon indoor temperature spike.",
            )

        if rec.get("glazing_id") != "double_low_e":
            old_g = rec.get("glazing_id", "single_clear")
            rec["glazing_id"] = _available_id(materials_db, "glazing_types", ["double_low_e", "double_clear"], old_g)
            _record(
                "Glazing Specification", "opening", old_g, rec["glazing_id"],
                "Low-E glazing lowers SHGC and blocks unwanted solar radiation in desert heat.",
                "Reduces direct solar heat gain entering the indoor zone.",
            )

        if abs(float(rec["orientation_deg"]) - 0.0) > 1.0:
            old_o = float(rec["orientation_deg"])
            rec["orientation_deg"] = 0.0
            _record(
                "Orientation (Solar Axis)", "orientation", f"{old_o:.0f}°", "0° (North)",
                "Orienting primary glazing north minimizes direct intense desert solar gain.",
                "Cuts afternoon overheating while preserving indirect daylight.",
            )

        new_wall = round(min(0.45, max(base_wall + 0.05, 0.35)), 3)
        overrides["wall_thickness_m"] = new_wall
        _record(
            "Wall Thickness", "geometry", f"{base_wall:.3f} m", f"{new_wall:.3f} m",
            "Thicker earthen walls increase thermal time lag (capacitance) for desert diurnal swings.",
            "Delays and attenuates afternoon heat wave penetration.",
        )

        new_ww = round(max(0.45, float(design.window_width_m) * 0.72), 3)
        new_wh = round(max(0.45, float(design.window_height_m) * 0.85), 3)
        if design.window_count > 0:
            rec["window_width_m"] = new_ww
            rec["window_height_m"] = new_wh
            _record(
                "Window Aperture", "opening",
                f"{design.window_width_m:.2f}×{design.window_height_m:.2f} m",
                f"{new_ww:.2f}×{new_wh:.2f} m",
                "Smaller window-to-wall ratio limits unwanted solar radiation entry.",
                "Reduces peak indoor overheating risk.",
            )

    else:
        # Warm/Cool Humid (Shillong) or Composite (Delhi, Bhopal)
        target_wall = _available_id(
            materials_db, "wall_materials",
            ["cseb_blocks", "adobe_mud", "rammed_earth"],
            rec["wall_material_id"],
        )
        if rec["wall_material_id"] in HIGH_K_WALLS and target_wall != rec["wall_material_id"]:
            old_w = rec["wall_material_id"]
            rec["wall_material_id"] = target_wall
            _record(
                "Wall Material", "material", old_w, target_wall,
                "Balanced breathable earth masonry moderates humidity swings and thermal gain/loss.",
                "Improves diurnal stability across composite/humid conditions.",
            )
        target_roof = _available_id(
            materials_db, "roof_materials",
            ["thatch_bamboo", "mud_straw_timber"] if regime == "warm_humid" else ["mud_straw_timber", "thatch_bamboo"],
            rec["roof_material_id"],
        )
        if rec["roof_material_id"] in HIGH_K_ROOFS and target_roof != rec["roof_material_id"]:
            old_r = rec["roof_material_id"]
            rec["roof_material_id"] = target_roof
            _record(
                "Roof Material", "material", old_r, target_roof,
                "Lightweight bio-insulated roof sheds rain/solar load without storing excessive night heat.",
                "Cuts solar roof gain and stabilizes ceiling comfort.",
            )
        if rec["insulation_id"] in (None, "", "none"):
            target_ins = _available_id(materials_db, "insulation_materials", ["straw_woodwool", "eps_50"], "straw_woodwool")
            rec["insulation_id"] = target_ins
            overrides["insulation_thickness_m"] = 0.05
            _record(
                "Thermal Insulation", "insulation", "none (0 mm)", f"{target_ins} (50 mm)",
                "Moderate insulation balances seasonal winter nights and summer solar peaks.",
                "Reduces heat transfer across the envelope year-round.",
            )
        if rec.get("glazing_id") == "single_clear":
            rec["glazing_id"] = _available_id(materials_db, "glazing_types", ["double_low_e", "double_clear"], "single_clear")
            _record(
                "Glazing Specification", "opening", "single_clear", rec["glazing_id"],
                "Double low-E glazing cuts unwanted heat flow in both hot and cool seasons.",
                "Improves indoor comfort stability across diurnal swings.",
            )
        new_wall = round(min(0.42, base_wall + 0.04), 3)
        overrides["wall_thickness_m"] = new_wall
        _record(
            "Wall Thickness", "geometry", f"{base_wall:.3f} m", f"{new_wall:.3f} m",
            "Slightly increased wall mass smooths diurnal swings while keeping compact footprint.",
            "Improves thermal damping ratio.",
        )
        if regime == "warm_humid":
            adv = dict(rec.get("advanced_settings") or {})
            old_ach = float(adv.get("infiltration_rate_ach", 1.0))
            if old_ach < 1.5:
                adv["infiltration_rate_ach"] = 1.5
                rec["advanced_settings"] = adv
                _record(
                    "Ventilation / Air Exchange", "ventilation", f"{old_ach:.2f} ACH", "1.50 ACH",
                    "High-humidity regions benefit from increased controlled cross-ventilation to prevent dampness.",
                    "Improves perceived moisture comfort and indoor air freshness.",
                )

    # Guarantee an actual geometric change so the second Elmer mesh is strictly distinct
    wall_changed = abs(overrides.get("wall_thickness_m", base_wall) - base_wall) > 1e-4
    win_changed = (
        abs(float(rec["window_width_m"]) - float(design.window_width_m)) > 1e-4
        or abs(float(rec["window_height_m"]) - float(design.window_height_m)) > 1e-4
        or int(rec["window_count"]) != int(design.window_count)
    )
    orient_changed = abs(float(rec["orientation_deg"]) - float(design.orientation_deg)) > 1e-3
    ins_changed = abs(overrides.get("insulation_thickness_m", base_ins) - base_ins) > 1e-4
    if not (wall_changed or win_changed or orient_changed or ins_changed):
        new_w = round(min(0.50, base_wall + 0.05), 3)
        overrides["wall_thickness_m"] = new_w
        _record(
            "Wall Thickness", "geometry", f"{base_wall:.3f} m", f"{new_w:.3f} m",
            "Tested an incremental thickness upgrade to verify whether added mass/resistance improves the objective.",
            "Modest reduction in conductive heat flux and increased phase lag.",
        )

    return {
        "climate_regime": regime,
        "climate_regime_label": regime_label,
        "is_cold": is_cold,
        "optimized_design": rec,
        "thickness_overrides": overrides,
        "change_records": change_records,
        "reasons": reasons,
    }


def evaluate_optimization_outcome(
    regime: str,
    current_result: Any,
    optimized_result: Any,
) -> Dict[str, Any]:
    """
    Compares actual Elmer FEM results on the documented climate-specific comfort objective.
    Never labels a worse design as 'recommended' / 'improved'.
    """
    cur_score, obj_name = compute_climate_comfort_objective(regime, current_result)
    opt_score, _ = compute_climate_comfort_objective(regime, optimized_result)
    delta = round(opt_score - cur_score, 2)
    if delta > 0.15:
        status = "improved"
    elif delta < -0.15:
        status = "not_recommended"
    else:
        status = "neutral"
    return {
        "objective_name": obj_name,
        "current_score": cur_score,
        "optimized_score": opt_score,
        "score_delta": delta,
        "recommendation_status": status,
    }
