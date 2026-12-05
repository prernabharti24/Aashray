import os
import tempfile
from typing import Any, Dict, List, Optional

from .elmer_config import ElmerConfig, require_elmer_config
from .elmer_service import run_elmer_solver
from .material_properties import ResolvedThermalLayer
from .mesh_generator import generate_multilayer_wall_mesh
from .result_parser import extract_probe_columns, parse_elmer_scalars, parse_vtu_ascii
from .sif_generator import generate_multilayer_wall_sif


def validate_simulation_inputs(design: Any, simulation_type: str) -> None:
    if simulation_type not in ("steady_state", "transient"):
        raise ValueError("simulation_type must be 'steady_state' or 'transient'.")
    if design.length_m < 1.5 or design.width_m < 1.5 or design.height_m < 1.8:
        raise ValueError("Shelter dimensions are below minimum physical bounds (L>=1.5m, W>=1.5m, H>=1.8m).")


def validate_elmer_temperatures(temps: List[float], label: str = "nodal temperatures") -> None:
    if not temps:
        raise ValueError(f"Elmer output produced empty {label}.")
    for t in temps:
        if t < -100.0 or t > 150.0:
            raise ValueError(f"Unphysical {label} detected in Elmer result: {t}°C.")


def compute_analytical_1d_heat_flux(
    layers: List[ResolvedThermalLayer],
    t_exterior_c: float,
    t_interior_c: float,
    h_exterior_w_m2k: Optional[float] = None,
    h_interior_w_m2k: Optional[float] = None,
) -> Dict[str, float]:
    """
    Analytical 1D multilayer heat conduction solution:
      R_cond = sum(L_i / k_i)
      R_total = R_cond + (1/h_ext if h_ext else 0) + (1/h_int if h_int else 0)
      q = (T_ext - T_int) / R_total
    """
    r_cond = sum(l.thickness_m / l.conductivity_w_mk for l in layers)
    r_conv_ext = (1.0 / h_exterior_w_m2k) if h_exterior_w_m2k else 0.0
    r_conv_int = (1.0 / h_interior_w_m2k) if h_interior_w_m2k else 0.0
    r_total = r_cond + r_conv_ext + r_conv_int
    q = (t_exterior_c - t_interior_c) / r_total
    return {
        "r_conduction_m2k_w": round(r_cond, 6),
        "r_convection_ext_m2k_w": round(r_conv_ext, 6),
        "r_convection_int_m2k_w": round(r_conv_int, 6),
        "r_total_m2k_w": round(r_total, 6),
        "analytical_heat_flux_w_m2": round(q, 6),
    }


def run_multilayer_analytical_validation(
    layers: Optional[List[ResolvedThermalLayer]] = None,
    t_exterior_c: float = 40.0,
    t_interior_c: float = 25.0,
    h_exterior_w_m2k: Optional[float] = None,
    h_interior_w_m2k: Optional[float] = None,
    work_dir: Optional[str] = None,
    config: Optional[ElmerConfig] = None,
) -> Dict[str, Any]:
    """
    Executes a real ElmerSolver steady-state simulation on a multilayer wall
    (default: Brick 0.23m + Concrete 0.15m, 40°C exterior, 25°C interior)
    and validates the FEM solution against the analytical 1D resistance formula.
    """
    cfg = config or require_elmer_config()

    if layers is None:
        layers = [
            ResolvedThermalLayer(
                name="Solid Burnt Clay Brick (230mm)",
                material_id="red_brick",
                material_family="Brick",
                thickness_m=0.23,
                conductivity_w_mk=0.98,
                density_kg_m3=1920.0,
                specific_heat_j_kgk=800.0,
                solar_absorptance=0.70,
                thermal_absorptance=0.90,
                verification_status="verified",
            ),
            ResolvedThermalLayer(
                name="RCC Concrete (150mm)",
                material_id="rcc_concrete",
                material_family="RCC Concrete",
                thickness_m=0.15,
                conductivity_w_mk=1.58,
                density_kg_m3=2400.0,
                specific_heat_j_kgk=880.0,
                solar_absorptance=0.70,
                thermal_absorptance=0.90,
                verification_status="verified",
            ),
        ]

    analytical = compute_analytical_1d_heat_flux(
        layers=layers,
        t_exterior_c=t_exterior_c,
        t_interior_c=t_interior_c,
        h_exterior_w_m2k=h_exterior_w_m2k,
        h_interior_w_m2k=h_interior_w_m2k,
    )

    def _run_in_dir(target_dir: str) -> Dict[str, Any]:
        mesh_info = generate_multilayer_wall_mesh(
            work_dir=target_dir,
            layers=layers,
            mesh_name="validation_mesh",
            config=cfg,
        )
        generate_multilayer_wall_sif(
            work_dir=target_dir,
            mesh_info=mesh_info,
            layers=layers,
            t_exterior_c=t_exterior_c,
            t_interior_c=t_interior_c,
            h_exterior_w_m2k=h_exterior_w_m2k,
            h_interior_w_m2k=h_interior_w_m2k,
            simulation_type="steady_state",
            sif_filename="validation.sif",
            results_dir="results",
        )
        exec_res = run_elmer_solver("validation.sif", work_dir=target_dir, config=cfg)

        results_dir = os.path.join(target_dir, "results")
        scalars = parse_elmer_scalars(results_dir)
        probes = extract_probe_columns(scalars)

        vtu_path = os.path.join(results_dir, "case_t0001.vtu")
        vtu = parse_vtu_ascii(vtu_path)
        validate_elmer_temperatures(vtu.temperatures, "validation nodal temperatures")

        elmer_flux = probes["wall_outer_flux_mag"][-1]
        elmer_ext_t = probes["wall_outer_temp"][-1]
        elmer_int_t = probes["wall_inner_temp"][-1]
        q_ref = abs(analytical["analytical_heat_flux_w_m2"])
        rel_err_pct = (abs(elmer_flux - q_ref) / max(1e-6, q_ref)) * 100.0

        return {
            "passed": rel_err_pct < 0.5,
            "relative_error_percent": round(rel_err_pct, 6),
            "elmer_heat_flux_w_m2": round(elmer_flux, 6),
            "elmer_exterior_surface_temp_c": round(elmer_ext_t, 4),
            "elmer_interior_surface_temp_c": round(elmer_int_t, 4),
            "mesh_nodes": mesh_info.nodes,
            "mesh_elements": mesh_info.elements,
            "solver_duration_sec": exec_res.duration_sec,
            **analytical,
        }

    if work_dir:
        os.makedirs(work_dir, exist_ok=True)
        return _run_in_dir(work_dir)

    with tempfile.TemporaryDirectory(prefix="aashray_elmer_val_") as tmpdir:
        return _run_in_dir(tmpdir)
