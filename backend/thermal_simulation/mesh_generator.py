import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .elmer_config import ElmerConfig
from .elmer_service import run_elmer_grid
from .material_properties import ResolvedThermalLayer


@dataclass
class GeneratedMeshInfo:
    mesh_dir: str
    grd_path: str
    nodes: int
    elements: int
    boundary_elements: int
    body_map: Dict[int, str]
    boundary_map: Dict[int, str]
    window_mesh_area_m2: float
    indoor_air_volume_m3: float
    wall_inner_probe: Tuple[float, float, float]
    wall_outer_probe: Tuple[float, float, float]
    roof_inner_probe: Tuple[float, float, float]
    roof_outer_probe: Tuple[float, float, float]
    indoor_probe: Tuple[float, float, float]


def _read_mesh_header(mesh_dir: str) -> Tuple[int, int, int]:
    header_path = os.path.join(mesh_dir, "mesh.header")
    with open(header_path, "r", encoding="utf-8") as f:
        first_line = f.readline().strip().split()
    return int(first_line[0]), int(first_line[1]), int(first_line[2])


def generate_multilayer_wall_mesh(
    work_dir: str,
    layers: List[ResolvedThermalLayer],
    height_m: float = 1.0,
    elems_per_layer_x: int = 10,
    elems_y: int = 4,
    mesh_name: str = "wall_mesh",
    config: Optional[ElmerConfig] = None,
) -> GeneratedMeshInfo:
    """
    Generates a conforming 2D multilayer wall/roof finite element mesh using ElmerGrid.
    Boundary IDs:
      1 = Exterior surface (x = 0)
      2 = Interior surface (x = sum(thicknesses))
      3 = Top adiabatic edge (y = height_m)
      4 = Bottom adiabatic edge (y = 0)
    """
    if not layers:
        raise ValueError("At least one material layer is required for multilayer mesh generation.")

    n_layers = len(layers)
    x_limits = [-0.1, 0.0]
    cum_x = 0.0
    for layer in layers:
        cum_x += float(layer.thickness_m)
        x_limits.append(round(cum_x, 6))
    x_limits.append(round(cum_x + 0.1, 6))

    y_limits = [-0.1, 0.0, round(height_m, 4), round(height_m + 0.1, 4)]

    # Build 2D Material Structure matrix (3 rows in Y: top void, active layers, bottom void)
    top_row = ["0"] + ["12"] * n_layers + ["0"]
    mid_row = ["10"] + [str(i + 1) for i in range(n_layers)] + ["11"]
    bot_row = ["0"] + ["13"] * n_layers + ["0"]

    x_divs = ["1"] + [str(elems_per_layer_x)] * n_layers + ["1"]
    y_divs = ["1", str(elems_y), "1"]

    bc_lines = [
        "  1   10   1   1",
        f"  2   11   {n_layers}   1",
    ]
    for i in range(1, n_layers + 1):
        bc_lines.append(f"  3   12   {i}   1")
        bc_lines.append(f"  4   13   {i}   1")

    grd_content = "\n".join([
        "##### AASHRAY Multilayer 2D Conforming Wall/Roof Mesh #####",
        "Version = 210903",
        "Coordinate System = Cartesian 2D",
        f"Subcell Divisions in 2D = {n_layers + 2} 3",
        "Subcell Limits 1 = " + " ".join(str(v) for v in x_limits),
        "Subcell Limits 2 = " + " ".join(str(v) for v in y_limits),
        "Material Structure in 2D",
        "  " + "  ".join(top_row),
        "  " + "  ".join(mid_row),
        "  " + "  ".join(bot_row),
        "End",
        f"Materials Interval = 1 {n_layers}",
        "Boundary Definitions",
        "! type out int",
        *bc_lines,
        "End",
        "Numbering = Horizontal",
        "Element Degree = 1",
        "Element Innernodes = False",
        "Triangles = False",
        "Element Divisions 1 = " + " ".join(x_divs),
        "Element Divisions 2 = " + " ".join(y_divs),
        "",
    ])

    grd_filename = f"{mesh_name}.grd"
    grd_path = os.path.join(work_dir, grd_filename)
    with open(grd_path, "w", encoding="utf-8") as f:
        f.write(grd_content)

    run_elmer_grid(grd_filename, mesh_name, work_dir=work_dir, config=config)
    mesh_dir = os.path.join(work_dir, mesh_name)
    nodes, elems, b_elems = _read_mesh_header(mesh_dir)

    body_map = {i + 1: layers[i].name for i in range(n_layers)}
    boundary_map = {1: "Exterior", 2: "Interior", 3: "Adiabatic_Top", 4: "Adiabatic_Bottom"}

    return GeneratedMeshInfo(
        mesh_dir=mesh_dir,
        grd_path=grd_path,
        nodes=nodes,
        elements=elems,
        boundary_elements=b_elems,
        body_map=body_map,
        boundary_map=boundary_map,
        window_mesh_area_m2=0.0,
        indoor_air_volume_m3=0.0,
        wall_outer_probe=(0.0, height_m / 2.0, 0.0),
        wall_inner_probe=(round(cum_x, 6), height_m / 2.0, 0.0),
        roof_outer_probe=(0.0, height_m / 2.0, 0.0),
        roof_inner_probe=(round(cum_x, 6), height_m / 2.0, 0.0),
        indoor_probe=(round(cum_x, 6), height_m / 2.0, 0.0),
    )


def _front_window_bounds(
    length_m: float,
    floor_top_m: float,
    air_top_m: float,
    window_width_m: float,
    window_height_m: float,
    window_count: int,
    has_windows: bool,
) -> Tuple[float, float, float, float]:
    """Places the front glazing patch from the requested window schedule."""
    cavity_h = max(0.4, air_top_m - floor_top_m)
    if not has_windows:
        return (
            length_m * 0.40,
            length_m * 0.60,
            floor_top_m + cavity_h * 0.30,
            floor_top_m + cavity_h * 0.70,
        )
    count = max(1, int(window_count))
    total_w = min(max(0.35, float(window_width_m) * count), length_m * 0.72)
    win_h = min(max(0.35, float(window_height_m)), cavity_h * 0.72)
    x0 = max(0.0, (length_m - total_w) / 2.0)
    y0 = floor_top_m + min(0.90, max(0.15, (cavity_h - win_h) * 0.45))
    if y0 + win_h > air_top_m - 0.05:
        y0 = max(floor_top_m, air_top_m - 0.05 - win_h)
    return (x0, x0 + total_w, y0, y0 + win_h)


def generate_shelter_3d_mesh(
    work_dir: str,
    length_m: float,
    width_m: float,
    height_m: float,
    wall_thickness_m: float,
    roof_thickness_m: float,
    insulation_thickness_m: float = 0.0,
    floor_thickness_m: float = 0.15,
    has_windows: bool = True,
    window_width_m: float = 1.2,
    window_height_m: float = 1.0,
    window_count: int = 1,
    mesh_name: str = "shelter_3d_mesh",
    config: Optional[ElmerConfig] = None,
) -> GeneratedMeshInfo:
    """
    Generates a conforming 3D hexahedral Finite Element mesh of the complete shelter
    envelope using ElmerGrid (Cartesian 3D), with distinct bodies for:
      Body 1 = Exterior Walls
      Body 2 = Roof Deck
      Body 3 = Thermal Insulation Lining (when insulation_thickness_m > 0)
      Body 4 = Floor Plinth Slab
      Body 5 = Window / Glazing Patch (on front +Z facade)
      Body 6 = Indoor Air Domain

    And exact separated exterior Boundary Conditions in mesh.boundary:
      1 = Back Wall Exterior (z = 0)
      2 = Front Wall Exterior (z = W)
      3 = Left Wall Exterior (x = 0)
      4 = Right Wall Exterior (x = L)
      5 = Roof Top Exterior (y = H_total)
      6 = Floor Ground Interface (y = 0)
      7 = Window / Infiltration Patch (on Front Wall z = W)
    """
    L = float(length_m)
    W = float(width_m)
    H = float(height_m)
    d_w = min(float(wall_thickness_m), L * 0.2, W * 0.2)
    d_r = min(float(roof_thickness_m), H * 0.25)
    d_f = float(floor_thickness_m)
    d_i = min(float(insulation_thickness_m), L * 0.1, W * 0.1, H * 0.15) if insulation_thickness_m > 0 else 0.0
    has_insul = d_i > 1e-4

    # Ensure interior air cavity stays positive
    y_air_top = d_f + H
    y_roof_top = y_air_top + d_i + d_r

    if has_insul:
        nx, ny, nz = 5, 4, 5
        x_lim = [0.0, d_w, d_w + d_i, L - d_w - d_i, L - d_w, L]
        y_lim = [0.0, d_f, y_air_top, y_air_top + d_i, y_roof_top]
        z_lim = [0.0, d_w, d_w + d_i, W - d_w - d_i, W - d_w, W]
        x_div = [2, 1, 5, 1, 2]
        y_div = [1, 4, 1, 2]
        z_div = [2, 1, 5, 1, 2]
    else:
        nx, ny, nz = 3, 3, 3
        x_lim = [0.0, d_w, L - d_w, L]
        y_lim = [0.0, d_f, y_air_top, y_roof_top]
        z_lim = [0.0, d_w, W - d_w, W]
        x_div = [2, 5, 2]
        y_div = [1, 4, 2]
        z_div = [2, 5, 2]

    # Build uniform active 2D grid (all body 1) so ElmerGrid extrudes the complete
    # 3D Cartesian bounding box [0, L] x [0, y_roof_top] x [0, W] with exact subcell planes
    # and extracts every outer surface quad cleanly.
    row_2d = "    " + "  ".join(["1"] * nx)
    rows_2d = [row_2d] * ny
    extruded_rows = [f"  1  1  1" for _ in range(nz)]

    grd_content = "\n".join([
        "##### AASHRAY 3D Shelter Envelope Mesh #####",
        "Version = 210903",
        "Coordinate System = Cartesian 3D",
        f"Subcell Divisions in 3D = {nx} {ny} {nz}",
        "Subcell Limits 1 = " + " ".join(f"{v:.5f}" for v in x_lim),
        "Subcell Limits 2 = " + " ".join(f"{v:.5f}" for v in y_lim),
        "Subcell Limits 3 = " + " ".join(f"{v:.5f}" for v in z_lim),
        "Material Structure in 2D",
        *rows_2d,
        "End",
        "Materials Interval = 1 1",
        "Extruded Structure",
        *extruded_rows,
        "End",
        "Boundary Definitions",
        "! type out int",
        "  1   0   1   1",
        "End",
        "Numbering = Horizontal",
        "Element Degree = 1",
        "Element Innernodes = False",
        "Triangles = False",
        "Element Divisions 1 = " + " ".join(str(v) for v in x_div),
        "Element Divisions 2 = " + " ".join(str(v) for v in y_div),
        "Element Divisions 3 = " + " ".join(str(v) for v in z_div),
        "",
    ])

    grd_filename = f"{mesh_name}.grd"
    grd_path = os.path.join(work_dir, grd_filename)
    with open(grd_path, "w", encoding="utf-8") as f:
        f.write(grd_content)

    run_elmer_grid(grd_filename, mesh_name, work_dir=work_dir, config=config)
    mesh_dir = os.path.join(work_dir, mesh_name)

    # Assign exact 3D bodies (Walls, Roof, Insulation, Floor, Window, Indoor Air)
    # and tag exterior boundary faces 1..7 deterministically by coordinates
    win_x0, win_x1, win_y0, win_y1 = _front_window_bounds(
        L, d_f, y_air_top, window_width_m, window_height_m, window_count, has_windows
    )
    window_mesh_area = _tag_shelter_3d_boundaries_and_windows(
        mesh_dir=mesh_dir,
        L=L,
        W=W,
        d_w=d_w,
        d_i=d_i,
        d_f=d_f,
        y_air_top=y_air_top,
        y_roof_top=y_roof_top,
        has_insul=has_insul,
        has_windows=has_windows,
        win_x_min=win_x0,
        win_x_max=win_x1,
        win_y_min=win_y0,
        win_y_max=win_y1,
    )

    nodes, elems, b_elems = _read_mesh_header(mesh_dir)
    inner_x = L / 2.0
    inner_y = d_f + H / 2.0
    inner_z = W / 2.0
    air_vol = max(0.5, (L - 2 * (d_w + d_i)) * (W - 2 * (d_w + d_i)) * H)

    body_map = {
        1: "Exterior Walls",
        2: "Roof Deck",
        3: "Thermal Insulation",
        4: "Floor Plinth Slab",
        5: "Window Glazing",
        6: "Indoor Air Cavity",
    }
    boundary_map = {
        1: "Back_Wall_Exterior",
        2: "Front_Wall_Exterior",
        3: "Left_Wall_Exterior",
        4: "Right_Wall_Exterior",
        5: "Roof_Top_Exterior",
        6: "Floor_Ground",
        7: "Window_Infiltration_Exterior",
    }

    return GeneratedMeshInfo(
        mesh_dir=mesh_dir,
        grd_path=grd_path,
        nodes=nodes,
        elements=elems,
        boundary_elements=b_elems,
        body_map=body_map,
        boundary_map=boundary_map,
        window_mesh_area_m2=window_mesh_area,
        indoor_air_volume_m3=air_vol,
        wall_outer_probe=(round(L / 2.0, 4), round(inner_y, 4), 0.0),
        wall_inner_probe=(round(L / 2.0, 4), round(inner_y, 4), round(d_w + d_i, 4)),
        roof_outer_probe=(round(L / 2.0, 4), round(y_roof_top, 4), round(W / 2.0, 4)),
        roof_inner_probe=(round(L / 2.0, 4), round(y_air_top, 4), round(W / 2.0, 4)),
        indoor_probe=(round(inner_x, 4), round(inner_y, 4), round(inner_z, 4)),
    )


def _tag_shelter_3d_boundaries_and_windows(
    mesh_dir: str,
    L: float,
    W: float,
    d_w: float,
    d_i: float,
    d_f: float,
    y_air_top: float,
    y_roof_top: float,
    has_insul: bool,
    has_windows: bool,
    win_x_min: float,
    win_x_max: float,
    win_y_min: float,
    win_y_max: float,
) -> float:
    """
    Reads mesh.nodes, mesh.elements, and mesh.boundary produced by ElmerGrid,
    assigns exact 3D body IDs (1=Wall, 2=Roof, 3=Insulation, 4=Floor, 5=Window,
    6=Indoor Air) and assigns boundary IDs 1..7 by surface plane normal/location.
    Returns the meshed window exterior patch area (m^2).
    """
    nodes_path = os.path.join(mesh_dir, "mesh.nodes")
    elems_path = os.path.join(mesh_dir, "mesh.elements")
    bnd_path = os.path.join(mesh_dir, "mesh.boundary")

    coords: Dict[int, Tuple[float, float, float]] = {}
    with open(nodes_path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 5:
                nid = int(parts[0])
                coords[nid] = (float(parts[2]), float(parts[3]), float(parts[4]))

    d_wall_total = d_w + d_i

    updated_elems: List[str] = []
    with open(elems_path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 11:
                eid = parts[0]
                el_type = parts[2]
                nids = [int(x) for x in parts[3:]]
                cx = sum(coords[n][0] for n in nids) / len(nids)
                cy = sum(coords[n][1] for n in nids) / len(nids)
                cz = sum(coords[n][2] for n in nids) / len(nids)

                if cy >= y_air_top + d_i:
                    body_id = 2  # Roof Deck
                elif cy <= d_f:
                    body_id = 4  # Floor Plinth Slab
                elif cx < d_w or cx > L - d_w or cz < d_w or cz > W - d_w:
                    if has_windows and cz > W - d_w and win_x_min <= cx <= win_x_max and win_y_min <= cy <= win_y_max:
                        body_id = 5  # Window Glazing
                    else:
                        body_id = 1  # Exterior Wall
                elif has_insul and (
                    cx < d_wall_total
                    or cx > L - d_wall_total
                    or cz < d_wall_total
                    or cz > W - d_wall_total
                    or cy > y_air_top
                ):
                    if has_windows and cz > W - d_wall_total and win_x_min <= cx <= win_x_max and win_y_min <= cy <= win_y_max:
                        body_id = 5  # Window Glazing spans insulation opening too
                    else:
                        body_id = 3  # Thermal Insulation
                else:
                    body_id = 6      # Indoor Air Cavity

                updated_elems.append(f"{eid} {body_id} {el_type} " + " ".join(str(n) for n in nids))
            elif line.strip():
                updated_elems.append(line.strip())

    with open(elems_path, "w", encoding="utf-8") as f:
        f.write("\n".join(updated_elems) + "\n")

    tol = 1e-3
    new_bnd_lines: List[str] = []
    window_area_m2 = 0.0

    with open(bnd_path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 8:
                continue
            bid = parts[0]
            p1, p2 = parts[2], parts[3]
            el_type = parts[4]
            nids = [int(x) for x in parts[5:]]
            pts = [coords[n] for n in nids]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            zs = [p[2] for p in pts]
            cx = sum(xs) / len(xs)
            cy = sum(ys) / len(ys)

            if all(abs(y - y_roof_top) < tol for y in ys):
                btype = 5  # Roof Top Exterior
            elif all(abs(y - 0.0) < tol for y in ys):
                btype = 6  # Floor Ground Bottom
            elif all(abs(z - 0.0) < tol for z in zs):
                btype = 1  # Back Wall Exterior
            elif all(abs(z - W) < tol for z in zs):
                if win_x_min <= cx <= win_x_max and win_y_min <= cy <= win_y_max:
                    btype = 7  # Window / Door Infiltration Patch
                    dx = max(xs) - min(xs)
                    dy = max(ys) - min(ys)
                    window_area_m2 += dx * dy
                else:
                    btype = 2  # Front Wall Exterior
            elif all(abs(x - 0.0) < tol for x in xs):
                btype = 3  # Left Wall Exterior
            elif all(abs(x - L) < tol for x in xs):
                btype = 4  # Right Wall Exterior
            else:
                btype = 2

            new_bnd_lines.append(f"{bid} {btype} {p1} {p2} {el_type} " + " ".join(str(n) for n in nids))

    # Fallback if patch box missed grid centers due to coarse mesh: pick closest front face quad
    if window_area_m2 <= 1e-6:
        for idx, b_line in enumerate(new_bnd_lines):
            parts = b_line.split()
            if parts[1] == "2":
                nids = [int(x) for x in parts[5:]]
                pts = [coords[n] for n in nids]
                ys = [p[1] for p in pts]
                if min(ys) >= d_f - 1e-3:
                    parts[1] = "7"
                    new_bnd_lines[idx] = " ".join(parts)
                    xs = [p[0] for p in pts]
                    window_area_m2 += (max(xs) - min(xs)) * (max(ys) - min(ys))
                    break

    with open(bnd_path, "w", encoding="utf-8") as f:
        f.write("\n".join(new_bnd_lines) + "\n")

    return round(max(0.1, window_area_m2), 4)
