import os
from typing import List, Optional, Tuple

from .boundary_conditions import HourlyBoundarySeries
from .material_properties import ResolvedShelterMaterials, ResolvedThermalLayer
from .mesh_generator import GeneratedMeshInfo

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")


def _load_template(filename: str) -> str:
    path = os.path.join(TEMPLATES_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _format_time_table(times_sec: List[float], values: List[float], indent: str = "    ") -> str:
    lines = ["Variable time", f"{indent}Real"]
    for t, v in zip(times_sec, values):
        lines.append(f"{indent}  {t:.1f}   {v:.4f}")
    lines.append(f"{indent}End")
    return "\n".join(lines)


def _composite_props(layers: List[ResolvedThermalLayer]) -> Tuple[float, float, float, float]:
    """Series-equivalent k, volume-averaged density, and mass-weighted Cp for multiple structural layers."""
    total_d = sum(l.thickness_m for l in layers)
    total_r = sum(l.r_value for l in layers)
    k_eff = total_d / max(1e-6, total_r)
    rho_eff = sum(l.density_kg_m3 * l.thickness_m for l in layers) / max(1e-6, total_d)
    mass_total = sum(l.density_kg_m3 * l.thickness_m for l in layers)
    cp_eff = sum(l.density_kg_m3 * l.thickness_m * l.specific_heat_j_kgk for l in layers) / max(1e-6, mass_total)
    return round(total_d, 5), round(k_eff, 5), round(rho_eff, 3), round(cp_eff, 3)


def generate_multilayer_wall_sif(
    work_dir: str,
    mesh_info: GeneratedMeshInfo,
    layers: List[ResolvedThermalLayer],
    t_exterior_c: float,
    t_interior_c: float,
    h_exterior_w_m2k: Optional[float] = None,
    h_interior_w_m2k: Optional[float] = None,
    simulation_type: str = "steady_state",
    timestep_size_sec: int = 3600,
    timestep_intervals: int = 24,
    initial_temp_c: float = 20.0,
    sif_filename: str = "validation.sif",
    results_dir: str = "results",
) -> str:
    """
    Generates an Elmer .sif file for a 2D multilayer wall/roof model (steady-state or transient).
    Supports Dirichlet fixed surface temperatures (when h_exterior/h_interior are None)
    or Robin convective boundary conditions (when h_exterior/h_interior are specified).
    """
    is_transient = simulation_type == "transient"
    tpl = _load_template("transient.sif" if is_transient else "steady_state.sif")

    bodies = []
    materials = []
    for idx, layer in enumerate(layers, start=1):
        ic_line = "  Initial Condition = 1\n" if is_transient else ""
        bodies.append(
            f"Body {idx}\n"
            f'  Name = "Layer_{idx}_{layer.material_id}"\n'
            f"  Equation = 1\n"
            f"  Material = {idx}\n"
            f"{ic_line}End"
        )
        materials.append(
            f"Material {idx}\n"
            f'  Name = "{layer.name}"\n'
            f"  Heat Conductivity = {layer.conductivity_w_mk}\n"
            f"  Density = {layer.density_kg_m3}\n"
            f"  Heat Capacity = {layer.specific_heat_j_kgk}\n"
            f"End"
        )

    ic_block = (
        f"Initial Condition 1\n  Temperature = {initial_temp_c:.2f}\nEnd"
        if is_transient
        else ""
    )

    if h_exterior_w_m2k is not None:
        bc_ext = (
            "Boundary Condition 1\n"
            '  Name = "Exterior_Convection"\n'
            "  Target Boundaries(1) = 1\n"
            f"  Heat Transfer Coefficient = {h_exterior_w_m2k:.4f}\n"
            f"  External Temperature = {t_exterior_c:.4f}\n"
            "End"
        )
    else:
        bc_ext = (
            "Boundary Condition 1\n"
            '  Name = "Exterior_Fixed"\n'
            "  Target Boundaries(1) = 1\n"
            f"  Temperature = {t_exterior_c:.4f}\n"
            "End"
        )

    if h_interior_w_m2k is not None:
        bc_int = (
            "Boundary Condition 2\n"
            '  Name = "Interior_Convection"\n'
            "  Target Boundaries(1) = 2\n"
            f"  Heat Transfer Coefficient = {h_interior_w_m2k:.4f}\n"
            f"  External Temperature = {t_interior_c:.4f}\n"
            "End"
        )
    else:
        bc_int = (
            "Boundary Condition 2\n"
            '  Name = "Interior_Fixed"\n'
            "  Target Boundaries(1) = 2\n"
            f"  Temperature = {t_interior_c:.4f}\n"
            "End"
        )

    bc_top = "Boundary Condition 3\n  Target Boundaries(1) = 3\n  Heat Flux = 0.0\nEnd"
    bc_bot = "Boundary Condition 4\n  Target Boundaries(1) = 4\n  Heat Flux = 0.0\nEnd"

    p_out = mesh_info.wall_outer_probe
    p_in = mesh_info.wall_inner_probe
    probe_block = f"  Save Coordinates(2,2) = {p_out[0]} {p_out[1]} {p_in[0]} {p_in[1]}"

    rendered = (
        tpl.replace("{MESH_DIR}", os.path.basename(mesh_info.mesh_dir))
        .replace("{RESULTS_DIR}", results_dir)
        .replace("{COORDINATE_SYSTEM}", "Cartesian 2D")
        .replace("{TIMESTEP_SIZE_SEC}", str(float(timestep_size_sec)))
        .replace("{TIMESTEP_INTERVALS}", str(int(timestep_intervals)))
        .replace("{BODIES_BLOCK}", "\n\n".join(bodies))
        .replace("{INITIAL_CONDITIONS_BLOCK}", ic_block)
        .replace("{PROBE_COORDS_BLOCK}", probe_block)
        .replace("{MATERIALS_BLOCK}", "\n\n".join(materials))
        .replace("{BODY_FORCES_BLOCK}", "")
        .replace("{BOUNDARY_CONDITIONS_BLOCK}", "\n\n".join([bc_ext, bc_int, bc_top, bc_bot]))
    )

    sif_path = os.path.join(work_dir, sif_filename)
    with open(sif_path, "w", encoding="utf-8") as f:
        f.write(rendered)
    return sif_path


def generate_shelter_3d_sif(
    work_dir: str,
    mesh_info: GeneratedMeshInfo,
    resolved_mats: ResolvedShelterMaterials,
    bc_series: HourlyBoundarySeries,
    simulation_type: str = "transient",
    steady_state_hour: int = 2,
    timestep_size_sec: int = 3600,
    timestep_intervals: int = 24,
    initial_temp_c: float = 14.0,
    ground_coupling_factor: float = 0.7,
    has_windows: bool = True,
    sif_filename: str = "shelter.sif",
    results_dir: str = "results",
) -> str:
    """
    Generates an Elmer .sif file for the full 3D shelter finite element mesh.
    Supports both Steady-State (evaluating design hour environmental boundary conditions)
    and Transient (24h+ time-dependent Sol-Air, convective wind, solar, and internal gains).
    """
    is_transient = simulation_type == "transient"
    tpl = _load_template("transient.sif" if is_transient else "steady_state.sif")

    # Separate structural wall/roof layers from insulation (insulation is Body 3 if meshed)
    has_insul = resolved_mats.insulation_id != "none" and len(resolved_mats.wall_layers) > 1
    wall_struct_layers = [resolved_mats.wall_layers[0]] if has_insul else resolved_mats.wall_layers
    roof_struct_layers = [resolved_mats.roof_layers[0]] if has_insul else resolved_mats.roof_layers

    _, k_w, rho_w, cp_w = _composite_props(wall_struct_layers)
    _, k_r, rho_r, cp_r = _composite_props(roof_struct_layers)
    floor_l = resolved_mats.floor_layer

    ic_line = "  Initial Condition = 1\n" if is_transient else ""
    bodies = [
        f'Body 1\n  Name = "Exterior_Walls"\n  Equation = 1\n  Material = 1\n{ic_line}End',
        f'Body 2\n  Name = "Roof_Deck"\n  Equation = 1\n  Material = 2\n{ic_line}End',
        f'Body 3\n  Name = "Thermal_Insulation"\n  Equation = 1\n  Material = 3\n{ic_line}End',
        f'Body 4\n  Name = "Floor_Slab"\n  Equation = 1\n  Material = 4\n{ic_line}End',
        f'Body 5\n  Name = "Window_Glazing"\n  Equation = 1\n  Material = 5\n{ic_line}End',
        f'Body 6\n  Name = "Indoor_Air_Cavity"\n  Equation = 1\n  Material = 6\n  Body Force = 1\n{ic_line}End',
    ]

    ins_l = resolved_mats.wall_layers[1] if has_insul else wall_struct_layers[0]
    materials = [
        (
            f'Material 1\n  Name = "{wall_struct_layers[0].name}"\n'
            f"  Heat Conductivity = {k_w}\n  Density = {rho_w}\n  Heat Capacity = {cp_w}\nEnd"
        ),
        (
            f'Material 2\n  Name = "{roof_struct_layers[0].name}"\n'
            f"  Heat Conductivity = {k_r}\n  Density = {rho_r}\n  Heat Capacity = {cp_r}\nEnd"
        ),
        (
            f'Material 3\n  Name = "{ins_l.name}"\n'
            f"  Heat Conductivity = {ins_l.conductivity_w_mk}\n  Density = {ins_l.density_kg_m3}\n  Heat Capacity = {ins_l.specific_heat_j_kgk}\nEnd"
        ),
        (
            f'Material 4\n  Name = "{floor_l.name}"\n'
            f"  Heat Conductivity = {floor_l.conductivity_w_mk}\n  Density = {floor_l.density_kg_m3}\n  Heat Capacity = {floor_l.specific_heat_j_kgk}\nEnd"
        ),
        (
            f'Material 5\n  Name = "{resolved_mats.glazing_name}"\n'
            "  Heat Conductivity = 50.0\n  Density = 2500.0\n  Heat Capacity = 840.0\nEnd"
            if has_windows
            else f'Material 5\n  Name = "{wall_struct_layers[0].name}"\n  Heat Conductivity = {k_w}\n  Density = {rho_w}\n  Heat Capacity = {cp_w}\nEnd'
        ),
        (
            'Material 6\n  Name = "Indoor Air"\n'
            "  Heat Conductivity = 25.0\n  Density = 1.204\n  Heat Capacity = 1005.0\nEnd"
        ),
    ]

    ic_block = (
        f"Initial Condition 1\n  Temperature = {initial_temp_c:.2f}\nEnd"
        if is_transient
        else ""
    )

    h_idx = steady_state_hour % 24
    if is_transient:
        body_force_block = (
            "Body Force 1\n"
            f"  Heat Source = {_format_time_table(bc_series.times_sec, bc_series.internal_and_solar_heat_source_w_kg)}\n"
            "End"
        )
        bc_defs = [
            f"Boundary Condition 1\n  Name = \"Back_Wall_Ext\"\n  Target Boundaries(1) = 1\n"
            f"  Heat Transfer Coefficient = {_format_time_table(bc_series.times_sec, bc_series.h_out_w_m2k)}\n"
            f"  External Temperature = {_format_time_table(bc_series.times_sec, bc_series.sol_air_north_c)}\nEnd",
            f"Boundary Condition 2\n  Name = \"Front_Wall_Ext\"\n  Target Boundaries(1) = 2\n"
            f"  Heat Transfer Coefficient = {_format_time_table(bc_series.times_sec, bc_series.h_out_w_m2k)}\n"
            f"  External Temperature = {_format_time_table(bc_series.times_sec, bc_series.sol_air_south_c)}\nEnd",
            f"Boundary Condition 3\n  Name = \"Left_Wall_Ext\"\n  Target Boundaries(1) = 3\n"
            f"  Heat Transfer Coefficient = {_format_time_table(bc_series.times_sec, bc_series.h_out_w_m2k)}\n"
            f"  External Temperature = {_format_time_table(bc_series.times_sec, bc_series.sol_air_west_c)}\nEnd",
            f"Boundary Condition 4\n  Name = \"Right_Wall_Ext\"\n  Target Boundaries(1) = 4\n"
            f"  Heat Transfer Coefficient = {_format_time_table(bc_series.times_sec, bc_series.h_out_w_m2k)}\n"
            f"  External Temperature = {_format_time_table(bc_series.times_sec, bc_series.sol_air_east_c)}\nEnd",
            f"Boundary Condition 5\n  Name = \"Roof_Top_Ext\"\n  Target Boundaries(1) = 5\n"
            f"  Heat Transfer Coefficient = {_format_time_table(bc_series.times_sec, bc_series.h_out_w_m2k)}\n"
            f"  External Temperature = {_format_time_table(bc_series.times_sec, bc_series.sol_air_roof_c)}\nEnd",
            f"Boundary Condition 6\n  Name = \"Floor_Ground\"\n  Target Boundaries(1) = 6\n"
            f"  Heat Transfer Coefficient = {0.8 * ground_coupling_factor:.4f}\n"
            f"  External Temperature = {bc_series.ground_temp_c:.2f}\nEnd",
            f"Boundary Condition 7\n  Name = \"Window_Infiltration_Ext\"\n  Target Boundaries(1) = 7\n"
            f"  Heat Transfer Coefficient = {_format_time_table(bc_series.times_sec, bc_series.window_infil_h_eff_w_m2k)}\n"
            f"  External Temperature = {_format_time_table(bc_series.times_sec, bc_series.outdoor_temp_c)}\nEnd",
        ]
    else:
        body_force_block = (
            "Body Force 1\n"
            f"  Heat Source = {bc_series.internal_and_solar_heat_source_w_kg[h_idx]:.4f}\n"
            "End"
        )
        h_out_ss = bc_series.h_out_w_m2k[h_idx]
        bc_defs = [
            f"Boundary Condition 1\n  Name = \"Back_Wall_Ext\"\n  Target Boundaries(1) = 1\n"
            f"  Heat Transfer Coefficient = {h_out_ss:.4f}\n"
            f"  External Temperature = {bc_series.sol_air_north_c[h_idx]:.2f}\nEnd",
            f"Boundary Condition 2\n  Name = \"Front_Wall_Ext\"\n  Target Boundaries(1) = 2\n"
            f"  Heat Transfer Coefficient = {h_out_ss:.4f}\n"
            f"  External Temperature = {bc_series.sol_air_south_c[h_idx]:.2f}\nEnd",
            f"Boundary Condition 3\n  Name = \"Left_Wall_Ext\"\n  Target Boundaries(1) = 3\n"
            f"  Heat Transfer Coefficient = {h_out_ss:.4f}\n"
            f"  External Temperature = {bc_series.sol_air_west_c[h_idx]:.2f}\nEnd",
            f"Boundary Condition 4\n  Name = \"Right_Wall_Ext\"\n  Target Boundaries(1) = 4\n"
            f"  Heat Transfer Coefficient = {h_out_ss:.4f}\n"
            f"  External Temperature = {bc_series.sol_air_east_c[h_idx]:.2f}\nEnd",
            f"Boundary Condition 5\n  Name = \"Roof_Top_Ext\"\n  Target Boundaries(1) = 5\n"
            f"  Heat Transfer Coefficient = {h_out_ss:.4f}\n"
            f"  External Temperature = {bc_series.sol_air_roof_c[h_idx]:.2f}\nEnd",
            f"Boundary Condition 6\n  Name = \"Floor_Ground\"\n  Target Boundaries(1) = 6\n"
            f"  Heat Transfer Coefficient = {0.8 * ground_coupling_factor:.4f}\n"
            f"  External Temperature = {bc_series.ground_temp_c:.2f}\nEnd",
            f"Boundary Condition 7\n  Name = \"Window_Infiltration_Ext\"\n  Target Boundaries(1) = 7\n"
            f"  Heat Transfer Coefficient = {bc_series.window_infil_h_eff_w_m2k[h_idx]:.4f}\n"
            f"  External Temperature = {bc_series.outdoor_temp_c[h_idx]:.2f}\nEnd",
        ]

    # 5 spatial probes in 3D: [wall_outer, wall_inner, roof_outer, roof_inner, indoor_air]
    probes = [
        mesh_info.wall_outer_probe,
        mesh_info.wall_inner_probe,
        mesh_info.roof_outer_probe,
        mesh_info.roof_inner_probe,
        mesh_info.indoor_probe,
    ]
    probe_flat = " ".join(f"{p[0]} {p[1]} {p[2]}" for p in probes)
    probe_block = f"  Save Coordinates(5,3) = {probe_flat}"

    rendered = (
        tpl.replace("{MESH_DIR}", os.path.basename(mesh_info.mesh_dir))
        .replace("{RESULTS_DIR}", results_dir)
        .replace("{COORDINATE_SYSTEM}", "Cartesian 3D")
        .replace("{TIMESTEP_SIZE_SEC}", str(float(timestep_size_sec)))
        .replace("{TIMESTEP_INTERVALS}", str(int(timestep_intervals)))
        .replace("{BODIES_BLOCK}", "\n\n".join(bodies))
        .replace("{INITIAL_CONDITIONS_BLOCK}", ic_block)
        .replace("{PROBE_COORDS_BLOCK}", probe_block)
        .replace("{MATERIALS_BLOCK}", "\n\n".join(materials))
        .replace("{BODY_FORCES_BLOCK}", body_force_block)
        .replace("{BOUNDARY_CONDITIONS_BLOCK}", "\n\n".join(bc_defs))
    )

    sif_path = os.path.join(work_dir, sif_filename)
    with open(sif_path, "w", encoding="utf-8") as f:
        f.write(rendered)
    return sif_path
