"""
Canonical parametric architectural geometry shared by:
  1. Current & Modified 2D Floor Plans (SVG + Matplotlib PDF)
  2. Synchronized Current & Modified 3D Models (Three.js + Matplotlib axonometric)
  3. Elmer FEM 3D Finite Element Mesh generation (ElmerGrid)

Coordinate System (meters):
  Origin (0, 0, 0) = exterior back-left-bottom corner
  X : 0 .. length_m  (left -> right)
  Y : 0 .. total_h   (vertical up)
  Z : 0 .. width_m   (back -> front; front +Z facade faces `orientation_deg`)

Compass Convention:
  orientation_deg: 0=North, 90=East, 180=South, 270=West (clockwise from North)
  On a 2D plan where Front (+Z) is drawn at the bottom:
    North arrow clockwise rotation from UP = (orientation_deg - 180) % 360
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, List, Optional


def classify_shelter_typology(shelter_type: str) -> str:
    t = (shelter_type or "").lower()
    if "transit" in t or "bus" in t or "waiting" in t:
        return "transit"
    if "barrack" in t or "worker" in t or "army" in t or "dorm" in t:
        return "barrack"
    if "residence" in t or "residential" in t or "house" in t or "home" in t:
        return "residence"
    if "custom" in t:
        return "custom"
    return "community"


def compass_label(deg: float) -> str:
    d = float(deg) % 360.0
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    full = [
        "North", "North-East", "East", "South-East",
        "South", "South-West", "West", "North-West",
    ]
    idx = int(((d + 22.5) % 360.0) // 45.0)
    return f"{full[idx]} ({dirs[idx]})"


def _facade_azimuth(orientation_deg: float, facade: str) -> float:
    base = float(orientation_deg) % 360.0
    if facade == "front":
        return base
    if facade == "back":
        return (base + 180.0) % 360.0
    if facade == "left":
        return (base - 90.0) % 360.0
    if facade == "right":
        return (base + 90.0) % 360.0
    return base


def _component(
    component_id: str,
    kind: str,
    material_id: str,
    length_m: float,
    width_m: float,
    height_m: float,
    position_m: Dict[str, float],
    thickness_m: Optional[float] = None,
    simulated_in_fem: bool = True,
    note: str = "",
) -> Dict[str, Any]:
    return {
        "id": component_id,
        "kind": kind,
        "material_id": material_id,
        "length_m": round(float(length_m), 4),
        "width_m": round(float(width_m), 4),
        "height_m": round(float(height_m), 4),
        "thickness_m": None if thickness_m is None else round(float(thickness_m), 4),
        "position_m": {k: round(float(v), 4) for k, v in position_m.items()},
        "simulated_in_fem": simulated_in_fem,
        "note": note,
    }


def _roof_spec(
    typology: str,
    roof_material_id: str,
    length_m: float,
    width_m: float,
    roof_type_override: Optional[str] = None,
) -> Dict[str, Any]:
    if roof_type_override in ("gable", "flat", "shed"):
        if roof_type_override == "flat":
            return {"roof_type": "flat", "pitch_deg": 2.0, "ridge_height_m": 0.0, "overhang_m": 0.40}
        if roof_type_override == "shed":
            return {
                "roof_type": "shed",
                "pitch_deg": 6.0,
                "ridge_height_m": round(width_m * math.tan(math.radians(6.0)), 3),
                "overhang_m": 0.50,
            }
        pitch = 22.0
        return {
            "roof_type": "gable",
            "pitch_deg": pitch,
            "ridge_height_m": min(1.6, round((width_m / 2.0) * math.tan(math.radians(pitch)), 3)),
            "overhang_m": 0.45,
        }
    rm = (roof_material_id or "").lower()
    if typology == "transit":
        return {
            "roof_type": "shed",
            "pitch_deg": 6.0,
            "ridge_height_m": round(width_m * math.tan(math.radians(6.0)), 3),
            "overhang_m": 0.55,
        }
    if typology == "residence":
        pitch = 28.0 if "rcc" not in rm else 18.0
        ridge = min(1.8, round((width_m / 2.0) * math.tan(math.radians(pitch)), 3))
        return {
            "roof_type": "gable",
            "pitch_deg": round(pitch, 1),
            "ridge_height_m": ridge,
            "overhang_m": 0.45,
        }
    if typology == "barrack":
        pitch = 16.0 if "rcc" not in rm else 6.0
        ridge = min(1.2, round((width_m / 2.0) * math.tan(math.radians(pitch)), 3))
        return {
            "roof_type": "gable" if "rcc" not in rm else "flat",
            "pitch_deg": round(pitch, 1),
            "ridge_height_m": ridge if "rcc" not in rm else 0.0,
            "overhang_m": 0.40,
        }
    if typology == "custom":
        if "thatch" in rm or "cgi" in rm:
            pitch = 18.0
            return {
                "roof_type": "gable",
                "pitch_deg": pitch,
                "ridge_height_m": min(1.3, round((width_m / 2.0) * math.tan(math.radians(pitch)), 3)),
                "overhang_m": 0.40,
            }
        return {
            "roof_type": "flat",
            "pitch_deg": 2.0,
            "ridge_height_m": 0.0,
            "overhang_m": 0.35,
        }
    # community
    if "rcc" in rm or "mud_straw" in rm:
        return {
            "roof_type": "flat",
            "pitch_deg": 2.0,
            "ridge_height_m": 0.0,
            "overhang_m": 0.40,
        }
    pitch = 18.0
    return {
        "roof_type": "gable",
        "pitch_deg": pitch,
        "ridge_height_m": min(1.35, round((width_m / 2.0) * math.tan(math.radians(pitch)), 3)),
        "overhang_m": 0.45,
    }


def _place_doors(
    typology: str,
    length_m: float,
    width_m: float,
    height_m: float,
    wall_t_tot: float,
    floor_t: float,
    custom_doors: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    if custom_doors:
        out = []
        for idx, d in enumerate(custom_doors):
            out.append({
                "id": str(d.get("id") or f"door_{idx + 1}"),
                "facade": str(d.get("facade") or "front"),
                "x": round(float(d.get("x", length_m * 0.2)), 4),
                "z": round(float(d.get("z", width_m - wall_t_tot)), 4),
                "y_bottom_m": round(floor_t, 4),
                "width_m": round(min(1.8, max(0.7, float(d.get("width_m", 0.9)))), 4),
                "height_m": round(min(height_m - 0.15, max(1.8, float(d.get("height_m", 2.05)))), 4),
                "swing": str(d.get("swing") or "inward"),
                "hinge": str(d.get("hinge") or "left"),
                "label": str(d.get("label") or f"D{idx + 1}"),
                "simulated_in_fem": False,
            })
        return out

    if typology == "transit":
        # Semi-open front waiting bay — no solid hinged entry door
        return []

    door_h = round(min(2.10, max(1.85, height_m - 0.25)), 3)
    if typology == "barrack":
        # Main double-clearance entry door centered on right end facade (+X)
        dw = round(min(1.10, max(0.90, (width_m - 2 * wall_t_tot) * 0.35)), 3)
        doors = [{
            "id": "door_main",
            "facade": "right",
            "x": round(length_m - wall_t_tot, 4),
            "z": round((width_m - dw) / 2.0, 4),
            "y_bottom_m": round(floor_t, 4),
            "width_m": dw,
            "height_m": door_h,
            "swing": "inward",
            "hinge": "left",
            "label": "D1",
            "simulated_in_fem": False,
        }]
        if length_m >= 8.0:
            doors.append({
                "id": "door_rear_exit",
                "facade": "left",
                "x": 0.0,
                "z": round((width_m - 0.90) / 2.0, 4),
                "y_bottom_m": round(floor_t, 4),
                "width_m": 0.90,
                "height_m": door_h,
                "swing": "outward",
                "hinge": "right",
                "label": "D2",
                "simulated_in_fem": False,
            })
        return doors

    if typology == "community":
        dw = round(min(1.20, max(0.95, length_m * 0.16)), 3)
        dx = round(max(wall_t_tot + 0.20, min(length_m - wall_t_tot - dw - 0.20, length_m * 0.18)), 3)
        return [{
            "id": "door_main",
            "facade": "front",
            "x": dx,
            "z": round(width_m - wall_t_tot, 4),
            "y_bottom_m": round(floor_t, 4),
            "width_m": dw,
            "height_m": door_h,
            "swing": "outward",
            "hinge": "left",
            "label": "D1",
            "simulated_in_fem": False,
        }]

    if typology == "residence":
        dw = 0.95
        dx = round(max(wall_t_tot + 0.20, min(length_m - wall_t_tot - dw - 0.20, 0.45 + wall_t_tot)), 3)
        return [{
            "id": "door_main",
            "facade": "front",
            "x": dx,
            "z": round(width_m - wall_t_tot, 4),
            "y_bottom_m": round(floor_t, 4),
            "width_m": dw,
            "height_m": door_h,
            "swing": "inward",
            "hinge": "left",
            "label": "D1",
            "simulated_in_fem": False,
        }]

    # custom
    dw = 0.95
    dx = round(max(wall_t_tot + 0.20, min(length_m - wall_t_tot - dw - 0.20, 0.35 + wall_t_tot)), 3)
    return [{
        "id": "door_main",
        "facade": "front",
        "x": dx,
        "z": round(width_m - wall_t_tot, 4),
        "y_bottom_m": round(floor_t, 4),
        "width_m": dw,
        "height_m": door_h,
        "swing": "inward",
        "hinge": "left",
        "label": "D1",
        "simulated_in_fem": False,
    }]


def _place_windows(
    typology: str,
    length_m: float,
    width_m: float,
    height_m: float,
    wall_t_tot: float,
    floor_t: float,
    window_count: int,
    window_width_m: float,
    window_height_m: float,
    glazing_id: str,
    orientation_deg: float,
    doors: List[Dict[str, Any]],
    custom_windows: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    if custom_windows is not None and len(custom_windows) > 0:
        out = []
        for idx, w in enumerate(custom_windows):
            fac = str(w.get("facade") or "front")
            out.append({
                "id": str(w.get("id") or f"win_{idx + 1}"),
                "facade": fac,
                "x": round(float(w.get("x", length_m * 0.5)), 4),
                "z": round(float(w.get("z", width_m)), 4),
                "sill_height_m": round(max(0.4, float(w.get("sill_height_m", 0.9))), 4),
                "width_m": round(max(0.35, float(w.get("width_m", window_width_m))), 4),
                "height_m": round(min(height_m - 0.5, max(0.35, float(w.get("height_m", window_height_m)))), 4),
                "glazing_id": str(w.get("glazing_id") or glazing_id),
                "label": str(w.get("label") or f"W{idx + 1}"),
                "orientation_deg": round(_facade_azimuth(orientation_deg, fac), 1),
            })
        return out

    count = max(0, int(window_count))
    if count == 0:
        return []

    win_h = round(min(max(0.35, float(window_height_m)), max(0.45, height_m - 0.95)), 3)
    sill_h = round(min(1.05, max(0.75, (height_m - win_h) * 0.45)), 3)
    win_w_req = max(0.35, float(window_width_m))

    # Build usable facade spans avoiding doors and corner wall thicknesses
    corner_pad = wall_t_tot + 0.20

    def _free_intervals(facade: str, total_span: float) -> List[tuple]:
        lo = corner_pad
        hi = max(lo, total_span - corner_pad)
        if hi - lo < 0.4:
            return []
        blocked = []
        for d in doors:
            if d["facade"] != facade:
                continue
            if facade in ("front", "back"):
                blocked.append((d["x"] - 0.18, d["x"] + d["width_m"] + 0.18))
            else:
                blocked.append((d["z"] - 0.18, d["z"] + d["width_m"] + 0.18))
        blocked.sort()
        segs = []
        cur = lo
        for b0, b1 in blocked:
            if b0 > cur:
                segs.append((cur, min(b0, hi)))
            cur = max(cur, b1)
        if cur < hi:
            segs.append((cur, hi))
        return [(a, b) for a, b in segs if (b - a) >= 0.45]

    if typology == "transit":
        # Transit shelters only have upper viewing strip / clerestory on the rear windbreak wall
        fac_order = ["back", "left", "right"]
    elif typology == "barrack":
        fac_order = ["front", "back"]
    else:
        # Front (primary solar facade) first, then sides, then back
        fac_order = ["front", "right", "left", "back"]

    fac_spans = {
        "front": _free_intervals("front", length_m),
        "back": _free_intervals("back", length_m),
        "left": _free_intervals("left", width_m),
        "right": _free_intervals("right", width_m),
    }

    # Pack windows cleanly into available intervals
    # Capacity estimation per interval
    windows: List[Dict[str, Any]] = []
    remaining = count

    # Allocate slots across facades in order
    assignments: List[tuple] = []
    for fac in fac_order:
        if remaining <= 0:
            break
        for a, b in fac_spans[fac]:
            if remaining <= 0:
                break
            seg_len = b - a
            eff_w = min(win_w_req, seg_len - 0.08)
            if eff_w < 0.35:
                continue
            max_fit = max(1, int(seg_len // (eff_w + 0.18)))
            take = min(remaining, max_fit)
            # Re-clamp width if evenly dividing
            gap_total = (take + 1) * 0.15
            fit_w = min(win_w_req, max(0.35, (seg_len - gap_total) / take))
            step = (seg_len - take * fit_w) / (take + 1)
            for k in range(take):
                pos = a + step * (k + 1) + fit_w * k
                assignments.append((fac, pos, fit_w))
            remaining -= take

    # If still remaining (tiny building, huge count), pack onto largest front/back interval shrunk proportionally
    if remaining > 0 and assignments:
        # Already placed maximum physically non-overlapping windows
        pass

    for idx, (fac, pos, w_m) in enumerate(assignments):
        if fac == "front":
            x, z = pos, width_m - wall_t_tot
        elif fac == "back":
            x, z = pos, 0.0
        elif fac == "left":
            x, z = 0.0, pos
        else:
            x, z = length_m - wall_t_tot, pos
        windows.append({
            "id": f"win_{idx + 1}",
            "facade": fac,
            "x": round(x, 4),
            "z": round(z, 4),
            "sill_height_m": round(sill_h, 4),
            "width_m": round(w_m, 4),
            "height_m": round(win_h, 4),
            "glazing_id": glazing_id,
            "label": f"W{idx + 1}",
            "orientation_deg": round(_facade_azimuth(orientation_deg, fac), 1),
        })

    return windows


def _build_layout_rooms_and_partitions(
    typology: str,
    length_m: float,
    width_m: float,
    height_m: float,
    wall_t_tot: float,
    floor_t: float,
    wall_material_id: str,
    doors: List[Dict[str, Any]],
    custom_rooms: Optional[List[Dict[str, Any]]] = None,
    custom_partitions: Optional[List[Dict[str, Any]]] = None,
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Generates typology-authentic interior spaces and partition walls.
    When custom_rooms (e.g. extracted from an uploaded floor plan) are provided,
    renders those rooms and partitions instead of the default typology template.
    """
    x0 = wall_t_tot
    z0 = wall_t_tot
    in_l = max(0.8, length_m - 2 * wall_t_tot)
    in_w = max(0.8, width_m - 2 * wall_t_tot)
    pt = 0.12  # partition wall thickness (m)

    rooms: List[Dict[str, Any]] = []
    partitions: List[Dict[str, Any]] = []

    if custom_rooms:
        # Compute bounding extent of custom rooms so proportional scaling works if dimensions change
        max_rx = max((float(r.get("x", x0)) + float(r.get("width_m", 0.0))) for r in custom_rooms)
        max_rz = max((float(r.get("z", z0)) + float(r.get("depth_m", 0.0))) for r in custom_rooms)
        sx = (in_l / max(0.5, max_rx - x0)) if max_rx > length_m - wall_t_tot + 0.05 else 1.0
        sz = (in_w / max(0.5, max_rz - z0)) if max_rz > width_m - wall_t_tot + 0.05 else 1.0

        for idx, r in enumerate(custom_rooms):
            rx = x0 + max(0.0, (float(r.get("x", x0)) - x0) * sx)
            rz = z0 + max(0.0, (float(r.get("z", z0)) - z0) * sz)
            rw = max(0.5, min(length_m - wall_t_tot - rx, float(r.get("width_m", in_l)) * sx))
            rd = max(0.5, min(width_m - wall_t_tot - rz, float(r.get("depth_m", in_w)) * sz))
            rooms.append({
                "id": str(r.get("id") or f"room_{idx + 1}"),
                "label": str(r.get("label") or f"Space {idx + 1}"),
                "purpose": str(r.get("purpose") or "custom"),
                "x": round(rx, 4),
                "z": round(rz, 4),
                "width_m": round(rw, 4),
                "depth_m": round(rd, 4),
                "area_m2": round(rw * rd, 2),
                "is_open": bool(r.get("is_open", False)),
            })

        if custom_partitions:
            for idx, p in enumerate(custom_partitions):
                axis = str(p.get("axis", "x"))
                px_m = x0 + max(0.0, (float(p.get("x", x0)) - x0) * sx)
                pz_m = z0 + max(0.0, (float(p.get("z", z0)) - z0) * sz)
                if axis == "x":
                    plen = max(0.4, min(length_m - wall_t_tot - px_m, float(p.get("length_m", 1.0)) * sx))
                    pthick = float(p.get("thickness_m", pt))
                else:
                    plen = float(p.get("length_m", pt))
                    pthick = max(0.4, min(width_m - wall_t_tot - pz_m, float(p.get("thickness_m", 1.0)) * sz))
                partitions.append({
                    "id": str(p.get("id") or f"part_custom_{idx + 1}"),
                    "role": "partition",
                    "axis": axis,
                    "x": round(px_m, 4),
                    "z": round(pz_m, 4),
                    "length_m": round(plen, 4),
                    "thickness_m": round(pthick, 4),
                    "height_m": round(height_m, 4),
                    "y_bottom_m": round(floor_t, 4),
                    "facade": "interior",
                    "material_id": wall_material_id,
                    "has_insulation": False,
                    "insulation_thickness_m": 0.0,
                    "is_open": False,
                })
        return rooms, partitions

    if typology == "transit":
        # Semi-open waiting structure with integrated rear bench zone
        bench_d = min(0.55, in_w * 0.28)
        rooms.append({
            "id": "bench_zone",
            "label": "Seating Bench",
            "purpose": "seating",
            "x": round(x0, 4),
            "z": round(z0, 4),
            "width_m": round(in_l, 4),
            "depth_m": round(bench_d, 4),
            "area_m2": round(in_l * bench_d, 2),
            "is_open": True,
        })
        wait_d = max(0.6, width_m - wall_t_tot - bench_d)
        rooms.append({
            "id": "waiting_bay",
            "label": "Waiting Bay (Open Front)",
            "purpose": "waiting",
            "x": round(x0, 4),
            "z": round(z0 + bench_d, 4),
            "width_m": round(in_l, 4),
            "depth_m": round(wait_d, 4),
            "area_m2": round(in_l * wait_d, 2),
            "is_open": True,
        })
        return rooms, partitions

    if typology == "community":
        # Open communal hall — NO bedrooms! Add small entry vestibule or storage alcove if large enough
        if in_l >= 5.2 and in_w >= 3.6:
            vest_w = round(min(1.8, in_l * 0.28), 3)
            vest_d = round(min(1.4, in_w * 0.36), 3)
            stor_w = vest_w
            stor_d = round(in_w - vest_d - pt, 3)
            hall_w = round(in_l - vest_w - pt, 3)

            # Vertical partition separating hall from utility/entry bay (leave doorway gap)
            px = x0 + stor_w
            gap_z0 = z0 + stor_d + 0.15
            gap_z1 = min(z0 + in_w - 0.10, gap_z0 + 0.95)
            partitions.append({
                "id": "part_comm_store",
                "role": "partition",
                "axis": "z",
                "x": round(px, 4),
                "z": round(z0, 4),
                "length_m": round(pt, 4),
                "thickness_m": round(max(0.4, gap_z0 - z0), 4),
                "height_m": round(height_m, 4),
                "y_bottom_m": round(floor_t, 4),
                "facade": "interior",
                "material_id": wall_material_id,
                "has_insulation": False,
                "insulation_thickness_m": 0.0,
                "is_open": False,
            })
            # Horizontal partition separating storage alcove from entry vestibule
            partitions.append({
                "id": "part_comm_vest",
                "role": "partition",
                "axis": "x",
                "x": round(x0, 4),
                "z": round(z0 + stor_d, 4),
                "length_m": round(stor_w, 4),
                "thickness_m": round(pt, 4),
                "height_m": round(height_m, 4),
                "y_bottom_m": round(floor_t, 4),
                "facade": "interior",
                "material_id": wall_material_id,
                "has_insulation": False,
                "insulation_thickness_m": 0.0,
                "is_open": False,
            })
            rooms.extend([
                {
                    "id": "storage_alcove",
                    "label": "Utility / Storage",
                    "purpose": "storage",
                    "x": round(x0, 4),
                    "z": round(z0, 4),
                    "width_m": round(stor_w, 4),
                    "depth_m": round(stor_d, 4),
                    "area_m2": round(stor_w * stor_d, 2),
                    "is_open": False,
                },
                {
                    "id": "entry_vestibule",
                    "label": "Entry Buffer",
                    "purpose": "vestibule",
                    "x": round(x0, 4),
                    "z": round(z0 + stor_d + pt, 4),
                    "width_m": round(vest_w, 4),
                    "depth_m": round(max(0.6, in_w - stor_d - pt), 4),
                    "area_m2": round(vest_w * max(0.6, in_w - stor_d - pt), 2),
                    "is_open": False,
                },
                {
                    "id": "communal_hall",
                    "label": "Communal Gathering Hall",
                    "purpose": "communal",
                    "x": round(px + pt, 4),
                    "z": round(z0, 4),
                    "width_m": round(hall_w, 4),
                    "depth_m": round(in_w, 4),
                    "area_m2": round(hall_w * in_w, 2),
                    "is_open": False,
                },
            ])
            # Unused lintel marker handled cleanly
            _ = gap_z1
        else:
            rooms.append({
                "id": "communal_hall",
                "label": "Communal Hall",
                "purpose": "communal",
                "x": round(x0, 4),
                "z": round(z0, 4),
                "width_m": round(in_l, 4),
                "depth_m": round(in_w, 4),
                "area_m2": round(in_l * in_w, 2),
                "is_open": False,
            })
        return rooms, partitions

    if typology == "barrack":
        # Worker / Army Barrack: Sleeping bays + central aisle + rear service/utility zone
        if in_l >= 5.0:
            service_w = round(min(1.8, in_l * 0.24), 3)
            sleep_l = round(in_l - service_w - pt, 3)
            # Partial divider between sleeping zone and service/gear bay
            px = x0 + service_w
            gap_h = min(1.0, in_w * 0.35)
            seg_len = max(0.4, (in_w - gap_h) / 2.0)
            partitions.append({
                "id": "part_barrack_top",
                "role": "partition",
                "axis": "z",
                "x": round(px, 4),
                "z": round(z0, 4),
                "length_m": round(pt, 4),
                "thickness_m": round(seg_len, 4),
                "height_m": round(height_m, 4),
                "y_bottom_m": round(floor_t, 4),
                "facade": "interior",
                "material_id": wall_material_id,
                "has_insulation": False,
                "insulation_thickness_m": 0.0,
                "is_open": False,
            })
            partitions.append({
                "id": "part_barrack_bot",
                "role": "partition",
                "axis": "z",
                "x": round(px, 4),
                "z": round(z0 + seg_len + gap_h, 4),
                "length_m": round(pt, 4),
                "thickness_m": round(seg_len, 4),
                "height_m": round(height_m, 4),
                "y_bottom_m": round(floor_t, 4),
                "facade": "interior",
                "material_id": wall_material_id,
                "has_insulation": False,
                "insulation_thickness_m": 0.0,
                "is_open": False,
            })
            aisle_d = round(min(1.1, in_w * 0.30), 3)
            bay_d = round((in_w - aisle_d) / 2.0, 3)
            rooms.extend([
                {
                    "id": "service_bay",
                    "label": "Gear & Service Bay",
                    "purpose": "service",
                    "x": round(x0, 4),
                    "z": round(z0, 4),
                    "width_m": round(service_w, 4),
                    "depth_m": round(in_w, 4),
                    "area_m2": round(service_w * in_w, 2),
                    "is_open": False,
                },
                {
                    "id": "bunk_bay_north",
                    "label": "Sleeping Bay (Bunks)",
                    "purpose": "sleeping",
                    "x": round(px + pt, 4),
                    "z": round(z0, 4),
                    "width_m": round(sleep_l, 4),
                    "depth_m": round(bay_d, 4),
                    "area_m2": round(sleep_l * bay_d, 2),
                    "is_open": False,
                },
                {
                    "id": "central_aisle",
                    "label": "Central Aisle",
                    "purpose": "circulation",
                    "x": round(px + pt, 4),
                    "z": round(z0 + bay_d, 4),
                    "width_m": round(sleep_l, 4),
                    "depth_m": round(aisle_d, 4),
                    "area_m2": round(sleep_l * aisle_d, 2),
                    "is_open": False,
                },
                {
                    "id": "bunk_bay_south",
                    "label": "Sleeping Bay (Bunks)",
                    "purpose": "sleeping",
                    "x": round(px + pt, 4),
                    "z": round(z0 + bay_d + aisle_d, 4),
                    "width_m": round(sleep_l, 4),
                    "depth_m": round(bay_d, 4),
                    "area_m2": round(sleep_l * bay_d, 2),
                    "is_open": False,
                },
            ])
        else:
            rooms.append({
                "id": "bunk_room",
                "label": "Sleeping & Bunk Zone",
                "purpose": "sleeping",
                "x": round(x0, 4),
                "z": round(z0, 4),
                "width_m": round(in_l, 4),
                "depth_m": round(in_w, 4),
                "area_m2": round(in_l * in_w, 2),
                "is_open": False,
            })
        return rooms, partitions

    if typology == "residence":
        # High-Altitude Residence: enclosed insulated living + airlock entry + utility nook
        if in_l >= 4.5 and in_w >= 3.2:
            util_w = round(min(1.85, in_l * 0.34), 3)
            living_w = round(in_l - util_w - pt, 3)
            px = x0 + util_w
            # Partition leaves doorway gap on south/front half
            p_len = round(max(0.5, in_w * 0.58), 3)
            partitions.append({
                "id": "part_res_core",
                "role": "partition",
                "axis": "z",
                "x": round(px, 4),
                "z": round(z0, 4),
                "length_m": round(pt, 4),
                "thickness_m": round(p_len, 4),
                "height_m": round(height_m, 4),
                "y_bottom_m": round(floor_t, 4),
                "facade": "interior",
                "material_id": wall_material_id,
                "has_insulation": False,
                "insulation_thickness_m": 0.0,
                "is_open": False,
            })
            airlock_d = round(min(1.25, in_w * 0.35), 3)
            rooms.extend([
                {
                    "id": "utility_nook",
                    "label": "Kitchen / Utility",
                    "purpose": "utility",
                    "x": round(x0, 4),
                    "z": round(z0, 4),
                    "width_m": round(util_w, 4),
                    "depth_m": round(max(0.8, in_w - airlock_d), 4),
                    "area_m2": round(util_w * max(0.8, in_w - airlock_d), 2),
                    "is_open": False,
                },
                {
                    "id": "airlock_entry",
                    "label": "Airlock Entry",
                    "purpose": "vestibule",
                    "x": round(x0, 4),
                    "z": round(z0 + in_w - airlock_d, 4),
                    "width_m": round(util_w, 4),
                    "depth_m": round(airlock_d, 4),
                    "area_m2": round(util_w * airlock_d, 2),
                    "is_open": False,
                },
                {
                    "id": "living_sleep_zone",
                    "label": "Insulated Living / Sleeping",
                    "purpose": "living",
                    "x": round(px + pt, 4),
                    "z": round(z0, 4),
                    "width_m": round(living_w, 4),
                    "depth_m": round(in_w, 4),
                    "area_m2": round(living_w * in_w, 2),
                    "is_open": False,
                },
            ])
        else:
            rooms.append({
                "id": "insulated_studio",
                "label": "Enclosed Insulated Zone",
                "purpose": "living",
                "x": round(x0, 4),
                "z": round(z0, 4),
                "width_m": round(in_l, 4),
                "depth_m": round(in_w, 4),
                "area_m2": round(in_l * in_w, 2),
                "is_open": False,
            })
        return rooms, partitions

    # custom: clean single user-defined space unless custom_rooms provided
    rooms.append({
        "id": "custom_main_space",
        "label": "Primary Shelter Space",
        "purpose": "custom",
        "x": round(x0, 4),
        "z": round(z0, 4),
        "width_m": round(in_l, 4),
        "depth_m": round(in_w, 4),
        "area_m2": round(in_l * in_w, 2),
        "is_open": False,
    })
    _ = doors
    return rooms, partitions


def build_shelter_geometry(
    design: Any,
    wall_thickness_m: float,
    roof_thickness_m: float,
    floor_thickness_m: float,
    insulation_thickness_m: float = 0.0,
    design_version: str = "current",
    custom_doors: Optional[List[Dict[str, Any]]] = None,
    custom_windows: Optional[List[Dict[str, Any]]] = None,
    custom_rooms: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Builds the canonical architectural geometry structure from user shelter inputs.
    Consumed identically by:
      - Current / Modified 2D Floor Plans
      - Current / Modified 3D Models
      - Elmer FEM meshing metadata
    """
    length = float(design.length_m)
    width = float(design.width_m)
    height = float(design.height_m)
    wall_t = max(0.05, float(wall_thickness_m))
    roof_t = max(0.01, float(roof_thickness_m))
    floor_t = max(0.05, float(floor_thickness_m))
    ins_id = str(getattr(design, "insulation_id", "none") or "none")
    ins_t = max(0.0, float(insulation_thickness_m)) if ins_id != "none" else 0.0
    wall_t_tot = wall_t + ins_t
    orientation_deg = float(getattr(design, "orientation_deg", 180.0)) % 360.0
    shelter_type = str(getattr(design, "shelter_type", "Community Shelter") or "Community Shelter")
    typology = classify_shelter_typology(shelter_type)
    win_w = float(design.window_width_m)
    win_h = float(design.window_height_m)
    win_n = int(design.window_count)

    # Allow optional advanced_settings layout overrides (including extracted floorplan rooms/partitions)
    adv = getattr(design, "advanced_settings", None)
    adv_dict = adv.model_dump() if hasattr(adv, "model_dump") else (adv if isinstance(adv, dict) else {})
    ext_layout = adv_dict.get("extracted_layout") if isinstance(adv_dict.get("extracted_layout"), dict) else {}
    c_doors = custom_doors if custom_doors is not None else adv_dict.get("custom_doors") or ext_layout.get("doors")
    c_windows = custom_windows if custom_windows is not None else adv_dict.get("custom_windows") or ext_layout.get("windows")
    c_rooms = custom_rooms if custom_rooms is not None else adv_dict.get("custom_rooms") or ext_layout.get("rooms")
    c_partitions = adv_dict.get("custom_partitions") or ext_layout.get("partitions")
    if adv_dict.get("wall_thickness_override_m") is not None:
        try:
            wall_t = max(0.08, min(0.80, float(adv_dict["wall_thickness_override_m"])))
            wall_t_tot = wall_t + ins_t
        except (TypeError, ValueError):
            pass

    roof_info = _roof_spec(
        typology,
        design.roof_material_id,
        length,
        width,
        roof_type_override=adv_dict.get("roof_type_override"),
    )
    is_semi_open = typology == "transit"

    doors = _place_doors(
        typology=typology,
        length_m=length,
        width_m=width,
        height_m=height,
        wall_t_tot=wall_t_tot,
        floor_t=floor_t,
        custom_doors=c_doors,
    )
    windows = _place_windows(
        typology=typology,
        length_m=length,
        width_m=width,
        height_m=height,
        wall_t_tot=wall_t_tot,
        floor_t=floor_t,
        window_count=win_n,
        window_width_m=win_w,
        window_height_m=win_h,
        glazing_id=design.glazing_id,
        orientation_deg=orientation_deg,
        doors=doors,
        custom_windows=c_windows,
    )
    rooms, partitions = _build_layout_rooms_and_partitions(
        typology=typology,
        length_m=length,
        width_m=width,
        height_m=height,
        wall_t_tot=wall_t_tot,
        floor_t=floor_t,
        wall_material_id=design.wall_material_id,
        doors=doors,
        custom_rooms=c_rooms,
        custom_partitions=c_partitions,
    )

    # Canonical exterior wall segments
    walls: List[Dict[str, Any]] = [
        {
            "id": "wall_back",
            "role": "exterior",
            "axis": "x",
            "x": 0.0,
            "z": 0.0,
            "length_m": round(length, 4),
            "thickness_m": round(wall_t_tot, 4),
            "structural_thickness_m": round(wall_t, 4),
            "height_m": round(height, 4),
            "y_bottom_m": round(floor_t, 4),
            "facade": "back",
            "material_id": design.wall_material_id,
            "has_insulation": ins_t > 1e-4,
            "insulation_thickness_m": round(ins_t, 4),
            "is_open": False,
        },
        {
            "id": "wall_left",
            "role": "wing" if is_semi_open else "exterior",
            "axis": "z",
            "x": 0.0,
            "z": round(wall_t_tot, 4),
            "length_m": round(wall_t_tot, 4),
            "structural_thickness_m": round(wall_t, 4),
            "thickness_m": round(
                (width * 0.65 - wall_t_tot) if is_semi_open else (width - 2 * wall_t_tot),
                4,
            ),
            "height_m": round(height, 4),
            "y_bottom_m": round(floor_t, 4),
            "facade": "left",
            "material_id": design.wall_material_id,
            "has_insulation": ins_t > 1e-4,
            "insulation_thickness_m": round(ins_t, 4),
            "is_open": False,
        },
        {
            "id": "wall_right",
            "role": "wing" if is_semi_open else "exterior",
            "axis": "z",
            "x": round(length - wall_t_tot, 4),
            "z": round(wall_t_tot, 4),
            "length_m": round(wall_t_tot, 4),
            "structural_thickness_m": round(wall_t, 4),
            "thickness_m": round(
                (width * 0.65 - wall_t_tot) if is_semi_open else (width - 2 * wall_t_tot),
                4,
            ),
            "height_m": round(height, 4),
            "y_bottom_m": round(floor_t, 4),
            "facade": "right",
            "material_id": design.wall_material_id,
            "has_insulation": ins_t > 1e-4,
            "insulation_thickness_m": round(ins_t, 4),
            "is_open": False,
        },
    ]
    if not is_semi_open:
        walls.append({
            "id": "wall_front",
            "role": "exterior",
            "axis": "x",
            "x": 0.0,
            "z": round(width - wall_t_tot, 4),
            "length_m": round(length, 4),
            "thickness_m": round(wall_t_tot, 4),
            "structural_thickness_m": round(wall_t, 4),
            "height_m": round(height, 4),
            "y_bottom_m": round(floor_t, 4),
            "facade": "front",
            "material_id": design.wall_material_id,
            "has_insulation": ins_t > 1e-4,
            "insulation_thickness_m": round(ins_t, 4),
            "is_open": False,
        })
    else:
        walls.append({
            "id": "wall_front_open",
            "role": "exterior",
            "axis": "x",
            "x": 0.0,
            "z": round(width - 0.12, 4),
            "length_m": round(length, 4),
            "thickness_m": 0.12,
            "structural_thickness_m": 0.12,
            "height_m": round(height, 4),
            "y_bottom_m": round(floor_t, 4),
            "facade": "front",
            "material_id": "open_colonnade",
            "has_insulation": False,
            "insulation_thickness_m": 0.0,
            "is_open": True,
        })
    walls.extend(partitions)

    # Legacy component list (kept for Elmer tests & existing UI consumers)
    components: List[Dict[str, Any]] = [
        _component(
            "floor_slab", "floor", "floor_slab",
            length, width, floor_t,
            {"x": 0.0, "y": 0.0, "z": 0.0},
            thickness_m=floor_t,
        ),
        _component(
            "wall_back", "wall", design.wall_material_id,
            length, wall_t, height,
            {"x": 0.0, "y": floor_t, "z": 0.0},
            thickness_m=wall_t,
        ),
        _component(
            "wall_front", "wall", design.wall_material_id,
            length, wall_t, height,
            {"x": 0.0, "y": floor_t, "z": width - wall_t},
            thickness_m=wall_t,
            simulated_in_fem=not is_semi_open,
            note="Open waiting bay represented via high-exchange boundary in Transit Shelter." if is_semi_open else "",
        ),
        _component(
            "wall_left", "wall", design.wall_material_id,
            wall_t, width, height,
            {"x": 0.0, "y": floor_t, "z": 0.0},
            thickness_m=wall_t,
        ),
        _component(
            "wall_right", "wall", design.wall_material_id,
            wall_t, width, height,
            {"x": length - wall_t, "y": floor_t, "z": 0.0},
            thickness_m=wall_t,
        ),
        _component(
            "roof_deck", "roof", design.roof_material_id,
            length, width, roof_t,
            {"x": 0.0, "y": floor_t + height, "z": 0.0},
            thickness_m=roof_t,
        ),
        _component(
            "room_cavity", "room", "indoor_air",
            max(0.2, length - 2 * wall_t_tot),
            max(0.2, width - 2 * wall_t_tot),
            height,
            {"x": wall_t_tot, "y": floor_t, "z": wall_t_tot},
        ),
    ]
    if ins_t > 1e-4 and ins_id != "none":
        components.append(
            _component(
                "insulation_lining", "insulation", ins_id,
                length, width, ins_t,
                {"x": wall_t, "y": floor_t, "z": wall_t},
                thickness_m=ins_t,
                note="Continuous lining on interior face of walls and underside of roof in the FEM mesh.",
            )
        )
    if windows:
        total_w = sum(w["width_m"] for w in windows)
        components.append(
            _component(
                "windows_front", "window", design.glazing_id,
                round(total_w, 4), 0.02, round(win_h, 4),
                {
                    "x": round(max(0.0, (length - min(total_w, length * 0.72)) / 2.0), 4),
                    "y": round(floor_t + windows[0]["sill_height_m"], 4),
                    "z": round(width, 4),
                },
                thickness_m=0.02,
                note="Glazed openings aggregated onto front facade Boundary 7 for the structured hexahedral Elmer mesh.",
            )
        )
    for d in doors:
        components.append(
            _component(
                d["id"], "door", design.wall_material_id,
                d["width_m"], wall_t, d["height_m"],
                {"x": d["x"], "y": d["y_bottom_m"], "z": d["z"]},
                thickness_m=wall_t,
                simulated_in_fem=False,
                note=(
                    "Door opening is stored on the architectural geometry model. Elmer models its air exchange "
                    "through the facade infiltration patch rather than a separate conducting door-leaf body."
                ),
            )
        )

    total_win_area = sum(w["width_m"] * w["height_m"] for w in windows)
    gross_wall_area = (
        (length * height + 2 * width * 0.65 * height)
        if is_semi_open
        else (2.0 * (length + width) * height)
    )
    in_l = max(0.2, length - 2 * wall_t_tot)
    in_w = max(0.2, width - (wall_t_tot if is_semi_open else 2 * wall_t_tot))
    wwr = (total_win_area / max(1.0, gross_wall_area)) * 100.0

    # North arrow clockwise rotation from UP on 2D plan (front=+Z drawn at bottom)
    north_arrow_deg = (orientation_deg - 180.0) % 360.0

    fingerprint_src = {
        "shelter_type": shelter_type,
        "length_m": round(length, 4),
        "width_m": round(width, 4),
        "height_m": round(height, 4),
        "orientation_deg": round(orientation_deg, 2),
        "wall_thickness_m": round(wall_t, 4),
        "roof_thickness_m": round(roof_t, 4),
        "floor_thickness_m": round(floor_t, 4),
        "insulation_thickness_m": round(ins_t, 4),
        "window_count": len(windows),
        "window_width_m": round(win_w, 4),
        "window_height_m": round(win_h, 4),
        "wall_material_id": design.wall_material_id,
        "roof_material_id": design.roof_material_id,
        "insulation_id": ins_id,
        "glazing_id": design.glazing_id,
    }
    digest = hashlib.sha256(
        json.dumps(fingerprint_src, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]

    limitations = [
        "Elmer 3D FEM mesh uses a conforming Cartesian hexahedral envelope sized from the exact shelter length, width, height, wall, roof, floor, and insulation thicknesses.",
        "Windows are aggregated onto the front glazing patch (Boundary 7) with equivalent U-value and SHGC area matching the architectural window schedule.",
        "Door leaves are drawn on the 2D floor plan and 3D model; in Elmer they are represented via the facade infiltration boundary condition rather than a separate conducting solid.",
    ]
    if partitions:
        limitations.append(
            "Internal non-structural partitions are shown on the 2D floor plan and 3D model; the single-zone Elmer thermal mesh models the enclosed air cavity with effective thermal mixing."
        )
    if is_semi_open:
        limitations.append(
            "Transit shelter front opening is semi-open in architecture; Elmer applies an elevated ventilation/infiltration exchange boundary condition."
        )

    return {
        "shelter_id": design.id,
        "shelter_name": getattr(design, "name", design.id),
        "shelter_type": shelter_type,
        "typology": typology,
        "design_version": design_version,
        "fingerprint": digest,
        "parameters": fingerprint_src,
        "envelope": {
            "length_m": round(length, 4),
            "width_m": round(width, 4),
            "height_m": round(height, 4),
            "wall_thickness_m": round(wall_t, 4),
            "roof_thickness_m": round(roof_t, 4),
            "floor_thickness_m": round(floor_t, 4),
            "insulation_thickness_m": round(ins_t, 4),
            "total_wall_thickness_m": round(wall_t_tot, 4),
            "roof_type": roof_info["roof_type"],
            "roof_pitch_deg": roof_info["pitch_deg"],
            "roof_ridge_height_m": roof_info["ridge_height_m"],
            "roof_overhang_m": roof_info["overhang_m"],
            "floor_area_m2": round(length * width, 2),
            "net_indoor_area_m2": round(in_l * in_w, 2),
            "volume_m3": round(in_l * in_w * height, 2),
            "orientation_deg": round(orientation_deg, 1),
            "orientation_label": compass_label(orientation_deg),
            "north_arrow_rotation_deg": round(north_arrow_deg, 1),
            "gross_wall_area_m2": round(gross_wall_area, 2),
            "total_window_area_m2": round(total_win_area, 2),
            "wwr_percent": round(wwr, 1),
            "is_semi_open": is_semi_open,
        },
        "walls": walls,
        "doors": doors,
        "windows": windows,
        "rooms": rooms,
        "materials": {
            "wall_material_id": design.wall_material_id,
            "roof_material_id": design.roof_material_id,
            "insulation_id": ins_id,
            "glazing_id": design.glazing_id,
        },
        "components": components,
        "annotations": {
            "north_arrow_rotation_deg": round(north_arrow_deg, 1),
            "front_facade_direction": compass_label(orientation_deg),
            "back_facade_direction": compass_label((orientation_deg + 180.0) % 360.0),
            "left_facade_direction": compass_label((orientation_deg - 90.0) % 360.0),
            "right_facade_direction": compass_label((orientation_deg + 90.0) % 360.0),
            "unit": "m",
            "scale_bar_m": 1.0 if max(length, width) <= 6.0 else (2.0 if max(length, width) <= 14.0 else 5.0),
        },
        "limitations": limitations,
    }


def geometry_fingerprint(geometry: Dict[str, Any]) -> str:
    return str(geometry.get("fingerprint") or "")
