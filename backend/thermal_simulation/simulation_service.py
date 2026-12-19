import json
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from .. import crud
from ..database import SessionLocal
from ..models import ShelterDesign
import hashlib

from .boundary_conditions import build_boundary_conditions
from .geometry_model import build_shelter_geometry
from .elmer_config import ElmerConfig, require_elmer_config
from .elmer_service import ensure_elmer_gui_case_files, run_elmer_solver
from .material_properties import resolve_shelter_materials
from .mesh_generator import generate_shelter_3d_mesh
from .result_parser import (
    compute_surface_heat_transfer_from_vtu,
    extract_probe_columns,
    extract_surface_temperatures_from_vtu,
    list_vtu_files,
    parse_elmer_scalars,
)
from .sif_generator import generate_shelter_3d_sif
from .simulation_models import (
    ElmerHourlyPoint,
    ElmerSolverMetadata,
    MaterialThermalContribution,
    SurfaceThermalPerformance,
    ThermalSimulationResult,
    ThermalSimulationRunRequest,
    ThermalSimulationStatusResponse,
)
from .validation import compute_analytical_1d_heat_flux, validate_elmer_temperatures, validate_simulation_inputs

SIMULATIONS_ROOT = os.path.join(os.path.dirname(__file__), "simulations")


class ThermalSimulationService:
    """
    Coordinates the complete Elmer FEM thermal simulation workflow:
    1. Input & config validation (ElmerSolver + ElmerGrid).
    2. Retrieve verified Open-Meteo / EPW climate & verified MySQL materials.
    3. Reconstruct 3D Shelter Finite Element Mesh via ElmerGrid.
    4. Generate .sif solver configuration (steady_state or transient).
    5. Execute ElmerSolver in isolated directory.
    6. Parse real .vtu and scalars.dat outputs.
    7. Persist metadata & results to MySQL thermal_simulations table.
    """

    def __init__(self):
        os.makedirs(SIMULATIONS_ROOT, exist_ok=True)
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def _set_job_state(
        self,
        sim_id: str,
        shelter_id: str,
        sim_type: str,
        status: str,
        stage: str,
        error: Optional[str] = None,
        result: Optional[ThermalSimulationResult] = None,
    ) -> None:
        with self._lock:
            entry = self._jobs.setdefault(
                sim_id,
                {
                    "simulation_id": sim_id,
                    "shelter_id": shelter_id,
                    "simulation_type": sim_type,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "completed_at": None,
                },
            )
            entry["status"] = status
            entry["progress_stage"] = stage
            entry["error_message"] = error
            if status in ("completed", "failed"):
                entry["completed_at"] = datetime.now(timezone.utc).isoformat()
            if result is not None:
                entry["result"] = result

    def create_queued_job(
        self,
        req: ThermalSimulationRunRequest,
        user_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> str:
        sim_id = f"elmer_{uuid.uuid4().hex[:12]}"
        self._set_job_state(sim_id, req.design.id, req.simulation_type, "queued", "Queued for Elmer FEM execution")
        if db is not None:
            crud.create_thermal_simulation_record(
                db,
                {
                    "simulation_id": sim_id,
                    "user_id": user_id or req.design.user_id,
                    "shelter_id": req.design.id,
                    "simulation_type": req.simulation_type,
                    "simulation_status": "queued",
                    "input_parameters": req.model_dump(exclude={"climate_override"}),
                },
            )
        return sim_id

    def get_job_status(self, sim_id: str, db: Optional[Session] = None) -> Optional[ThermalSimulationStatusResponse]:
        with self._lock:
            job = self._jobs.get(sim_id)
            if job:
                return ThermalSimulationStatusResponse(
                    simulation_id=sim_id,
                    shelter_id=job["shelter_id"],
                    simulation_type=job["simulation_type"],
                    status=job["status"],
                    progress_stage=job["progress_stage"],
                    error_message=job.get("error_message"),
                    created_at=job.get("created_at"),
                    completed_at=job.get("completed_at"),
                )
        if db is not None:
            rec = crud.get_thermal_simulation_by_id(db, sim_id)
            if rec:
                return ThermalSimulationStatusResponse(
                    simulation_id=rec.simulation_id,
                    shelter_id=rec.shelter_id,
                    simulation_type=rec.simulation_type,
                    status=rec.simulation_status,
                    progress_stage=rec.simulation_status.capitalize(),
                    created_at=str(rec.created_at) if rec.created_at else None,
                    completed_at=str(rec.completed_at) if rec.completed_at else None,
                )
        return None

    def get_job_result(self, sim_id: str, db: Optional[Session] = None) -> Optional[ThermalSimulationResult]:
        with self._lock:
            job = self._jobs.get(sim_id)
            if job and job.get("result") is not None:
                return job["result"]
        if db is not None:
            rec = crud.get_thermal_simulation_by_id(db, sim_id)
            if rec and rec.result_location and os.path.isfile(rec.result_location):
                with open(rec.result_location, "r", encoding="utf-8") as f:
                    return ThermalSimulationResult(**json.load(f))
        return None

    def run_background(self, sim_id: str, req: ThermalSimulationRunRequest, user_id: Optional[str] = None) -> None:
        with SessionLocal() as db:
            try:
                self.execute_simulation(req, sim_id=sim_id, user_id=user_id, db=db)
            except Exception as exc:
                self._set_job_state(sim_id, req.design.id, req.simulation_type, "failed", "Simulation failed", error=str(exc))
                crud.update_thermal_simulation_record(
                    db,
                    sim_id,
                    {
                        "simulation_status": "failed",
                        "completed_at": datetime.utcnow(),
                    },
                )

    def execute_simulation(
        self,
        req: ThermalSimulationRunRequest,
        sim_id: Optional[str] = None,
        user_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> ThermalSimulationResult:
        cfg: ElmerConfig = require_elmer_config()
        design = req.design
        validate_simulation_inputs(design, req.simulation_type)

        sim_id = sim_id or f"elmer_{uuid.uuid4().hex[:12]}"
        sim_dir = os.path.join(SIMULATIONS_ROOT, sim_id)
        results_dir = os.path.join(sim_dir, "results")
        os.makedirs(results_dir, exist_ok=True)

        self._set_job_state(sim_id, design.id, req.simulation_type, "running", "Resolving verified weather & materials")
        if db is not None:
            existing = crud.get_thermal_simulation_by_id(db, sim_id)
            if not existing:
                crud.create_thermal_simulation_record(
                    db,
                    {
                        "simulation_id": sim_id,
                        "user_id": user_id or design.user_id,
                        "shelter_id": design.id,
                        "design_version": req.design_version,
                        "parent_simulation_id": req.parent_simulation_id,
                        "simulation_type": req.simulation_type,
                        "simulation_status": "running",
                        "case_dir": sim_dir,
                        "started_at": datetime.utcnow(),
                        "input_parameters": req.model_dump(exclude={"climate_override"}),
                    },
                )
            else:
                crud.update_thermal_simulation_record(
                    db,
                    sim_id,
                    {
                        "simulation_status": "running",
                        "case_dir": sim_dir,
                        "started_at": datetime.utcnow(),
                    },
                )

        # 1. Load Climate & Materials
        if req.climate_override:
            climate = req.climate_override
        elif db is not None:
            climate = crud.get_climate_by_id(db, design.location_id)
        else:
            with SessionLocal() as s:
                climate = crud.get_climate_by_id(s, design.location_id)

        if db is not None:
            materials_db = crud.get_materials_dict(db)
        else:
            with SessionLocal() as s:
                materials_db = crud.get_materials_dict(s)

        resolved_mats = resolve_shelter_materials(
            design=design,
            materials_db=materials_db,
            wall_thickness_override=req.wall_thickness_m,
            roof_thickness_override=req.roof_thickness_m,
            insulation_thickness_override=req.insulation_thickness_m,
            extra_wall_layers=req.extra_wall_layers,
            extra_roof_layers=req.extra_roof_layers,
        )

        # 2. Build 3D Shelter Finite Element Mesh via ElmerGrid
        self._set_job_state(sim_id, design.id, req.simulation_type, "running", "Generating 3D Finite Element Mesh (ElmerGrid)")
        has_insul = resolved_mats.insulation_id != "none" and len(resolved_mats.wall_layers) > 1
        d_insul = resolved_mats.wall_layers[1].thickness_m if has_insul else 0.0
        d_wall_struct = resolved_mats.wall_layers[0].thickness_m
        d_roof_struct = resolved_mats.roof_layers[0].thickness_m
        has_windows = design.window_count > 0

        mesh_info = generate_shelter_3d_mesh(
            work_dir=sim_dir,
            length_m=design.length_m,
            width_m=design.width_m,
            height_m=design.height_m,
            wall_thickness_m=d_wall_struct,
            roof_thickness_m=d_roof_struct,
            insulation_thickness_m=d_insul,
            floor_thickness_m=resolved_mats.floor_layer.thickness_m,
            has_windows=has_windows,
            window_width_m=design.window_width_m,
            window_height_m=design.window_height_m,
            window_count=design.window_count,
            mesh_name="shelter_mesh",
            config=cfg,
        )
        geometry = build_shelter_geometry(
            design=design,
            wall_thickness_m=d_wall_struct,
            roof_thickness_m=d_roof_struct,
            floor_thickness_m=resolved_mats.floor_layer.thickness_m,
            insulation_thickness_m=d_insul,
            design_version=req.design_version,
        )
        with open(os.path.join(sim_dir, "geometry.json"), "w", encoding="utf-8") as gf:
            json.dump(geometry, gf, indent=2)

        # 3. Build Boundary Conditions from Open-Meteo / EPW climate
        self._set_job_state(sim_id, design.id, req.simulation_type, "running", "Generating ElmerSolver .sif & boundary conditions")
        bc_series = build_boundary_conditions(
            design=design,
            climate=climate,
            resolved_mats=resolved_mats,
            window_mesh_area_m2=mesh_info.window_mesh_area_m2,
            indoor_air_volume_m3=mesh_info.indoor_air_volume_m3,
            duration_hours=req.duration_hours,
        )

        t_init = (
            float(req.initial_temp_c)
            if req.initial_temp_c is not None
            else round(sum(bc_series.outdoor_temp_c[:24]) / 24.0 + 4.0, 2)
        )
        steps = 1 if req.simulation_type == "steady_state" else max(1, int(req.duration_hours * 3600 / req.time_step_sec))

        generate_shelter_3d_sif(
            work_dir=sim_dir,
            mesh_info=mesh_info,
            resolved_mats=resolved_mats,
            bc_series=bc_series,
            simulation_type=req.simulation_type,
            steady_state_hour=req.steady_state_hour,
            timestep_size_sec=req.time_step_sec,
            timestep_intervals=steps,
            initial_temp_c=t_init,
            ground_coupling_factor=design.advanced_settings.ground_coupling_factor,
            has_windows=has_windows,
            sif_filename="shelter.sif",
            results_dir="results",
        )
        # Ensure case.sif and ELMERSOLVER_STARTINFO exist for ElmerGUI desktop inspection
        ensure_elmer_gui_case_files(sim_dir, sif_source_name="shelter.sif")

        # 4. Execute ElmerSolver
        self._set_job_state(sim_id, design.id, req.simulation_type, "running", "Executing ElmerSolver (Heat Equation FEM)")
        exec_res = run_elmer_solver("shelter.sif", work_dir=sim_dir, config=cfg, timeout_sec=180)

        # 5. Parse Actual Elmer Outputs (scalars.dat + VTU XML)
        self._set_job_state(sim_id, design.id, req.simulation_type, "running", "Parsing Elmer VTU & scalar results")
        scalars = parse_elmer_scalars(results_dir)
        probes = extract_probe_columns(scalars)
        vtu_files = list_vtu_files(results_dir)
        if not vtu_files:
            raise RuntimeError("ElmerSolver finished without generating VTU output files.")

        vtu_paths = [os.path.join(results_dir, vf) for vf in vtu_files]
        step_weights: Optional[List[float]] = None
        probe_times = probes.get("time") or []
        if req.simulation_type == "transient" and len(probe_times) == len(vtu_paths) and len(probe_times) > 0:
            step_weights = []
            for idx, t_sec in enumerate(probe_times):
                dt = t_sec if idx == 0 else max(1.0, t_sec - probe_times[idx - 1])
                step_weights.append(dt)

        vtu_surface_data = compute_surface_heat_transfer_from_vtu(
            mesh_dir=mesh_info.mesh_dir,
            vtu_paths=vtu_paths,
            step_weights=step_weights,
        )
        last_vtu = vtu_surface_data["last_vtu"]
        validate_elmer_temperatures(last_vtu.temperatures, "3D shelter VTU temperatures")

        y_roof_top = resolved_mats.floor_layer.thickness_m + design.height_m + d_insul + d_roof_struct
        surface_temps_3d = extract_surface_temperatures_from_vtu(
            vtu=last_vtu,
            length_m=design.length_m,
            width_m=design.width_m,
            y_roof_top=y_roof_top,
            d_wall_total=d_wall_struct + d_insul,
            d_floor=resolved_mats.floor_layer.thickness_m,
        )

        # 6. Build Structured Thermal Metrics & Hourly Series from Elmer Results
        result = self._assemble_result(
            sim_id=sim_id,
            req=req,
            climate=climate,
            resolved_mats=resolved_mats,
            bc_series=bc_series,
            probes=probes,
            last_vtu=last_vtu,
            vtu_surface_data=vtu_surface_data,
            surface_temps_3d=surface_temps_3d,
            mesh_info=mesh_info,
            geometry=geometry,
            exec_res=exec_res,
            vtu_files=vtu_files,
            sim_dir=sim_dir,
            cfg=cfg,
        )

        result_json_path = os.path.join(sim_dir, "elmer_result.json")
        with open(result_json_path, "w", encoding="utf-8") as rf:
            json.dump(result.model_dump(), rf, indent=2)

        metadata_payload = {
            "simulation_id": sim_id,
            "shelter_id": design.id,
            "design_version": req.design_version,
            "parent_simulation_id": req.parent_simulation_id,
            "simulation_type": req.simulation_type,
            "elmer_version": cfg.solver_version,
            "solver_executable": cfg.solver_path,
            "grid_executable": cfg.grid_path,
            "gui_executable": cfg.gui_path,
            "gui_available": cfg.gui_available,
            "climate_dataset_id": climate.get("id"),
            "climate_dataset_hash": result.weather_provenance.get("climate_dataset_hash"),
            "geometry_fingerprint": geometry.get("fingerprint"),
            "mesh_nodes": mesh_info.nodes,
            "mesh_elements": mesh_info.elements,
            "mesh_boundary_elements": mesh_info.boundary_elements,
            "body_map": mesh_info.body_map,
            "boundary_map": mesh_info.boundary_map,
            "execution_time_sec": exec_res.duration_sec,
            "vtu_files": vtu_files,
            "executed_by": "CLI ElmerSolver",
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        with open(os.path.join(sim_dir, "simulation_metadata.json"), "w", encoding="utf-8") as mf:
            json.dump(metadata_payload, mf, indent=2)

        if db is not None:
            crud.update_thermal_simulation_record(
                db,
                sim_id,
                {
                    "simulation_status": "completed",
                    "design_version": req.design_version,
                    "parent_simulation_id": req.parent_simulation_id,
                    "climate_dataset_id": climate.get("id"),
                    "climate_dataset_hash": result.weather_provenance.get("climate_dataset_hash"),
                    "geometry_fingerprint": geometry.get("fingerprint"),
                    "elmer_version": cfg.solver_version,
                    "mesh_info": {
                        "nodes": mesh_info.nodes,
                        "elements": mesh_info.elements,
                        "boundary_elements": mesh_info.boundary_elements,
                        "body_map": mesh_info.body_map,
                        "boundary_map": mesh_info.boundary_map,
                    },
                    "case_dir": sim_dir,
                    "metadata_json": metadata_payload,
                    "weather_conditions": {
                        "location_id": climate.get("id"),
                        "location_name": climate.get("name"),
                        "data_type": climate.get("data_type"),
                        "source_name": climate.get("source_name"),
                        "observation_period": climate.get("observation_period"),
                        "climate_dataset_hash": result.weather_provenance.get("climate_dataset_hash"),
                    },
                    "material_configuration": {
                        "wall": [l.__dict__ for l in resolved_mats.wall_layers],
                        "roof": [l.__dict__ for l in resolved_mats.roof_layers],
                        "glazing": resolved_mats.glazing_name,
                        "insulation": resolved_mats.insulation_name,
                    },
                    "result_location": result_json_path,
                    "solver_log_location": exec_res.log_path,
                    "completed_at": datetime.utcnow(),
                },
            )
            # Persist versioned geometry on the shelter record without overwriting original
            try:
                geom_col = "geometry_config" if req.design_version != "optimized" else "optimized_geometry_config"
                crud.update_shelter(db, design.id, {geom_col: geometry})
            except Exception:
                pass

        self._set_job_state(sim_id, design.id, req.simulation_type, "completed", "Completed", result=result)
        return result

    @staticmethod
    def _interp_series(times_sec: List[float], values: List[float], target_t: float) -> float:
        if not times_sec or not values or len(times_sec) != len(values):
            raise ValueError("Boundary condition time series is missing or misaligned.")
        if target_t <= times_sec[0]:
            return float(values[0])
        if target_t >= times_sec[-1]:
            return float(values[-1])
        for i in range(len(times_sec) - 1):
            t0, t1 = times_sec[i], times_sec[i + 1]
            if t0 <= target_t <= t1:
                if abs(t1 - t0) <= 1e-9:
                    return float(values[i])
                alpha = (target_t - t0) / (t1 - t0)
                return float(values[i] + alpha * (values[i + 1] - values[i]))
        return float(values[-1])

    def _assemble_result(
        self,
        *,
        sim_id: str,
        req: ThermalSimulationRunRequest,
        climate: Dict[str, Any],
        resolved_mats: Any,
        bc_series: Any,
        probes: Dict[str, List[float]],
        last_vtu: Any,
        vtu_surface_data: Dict[str, Any],
        surface_temps_3d: Dict[str, float],
        mesh_info: Any,
        geometry: Dict[str, Any],
        exec_res: Any,
        vtu_files: List[str],
        sim_dir: str,
        cfg: ElmerConfig,
    ) -> ThermalSimulationResult:
        design = req.design
        L, W, H = design.length_m, design.width_m, design.height_m
        area_roof_geom = L * W
        area_win_geom = design.window_count * design.window_width_m * design.window_height_m
        area_walls_geom = max(1.0, 2.0 * (L + W) * H - area_win_geom)

        h_in = design.advanced_settings.internal_convection_coeff
        h_out_mean = sum(bc_series.h_out_w_m2k[:24]) / 24.0
        r_wall_cond = sum(l.r_value for l in resolved_mats.wall_layers)
        r_roof_cond = sum(l.r_value for l in resolved_mats.roof_layers)
        r_wall_tot = r_wall_cond + (1.0 / h_in) + (1.0 / h_out_mean)
        r_roof_tot = r_roof_cond + (1.0 / h_in) + (1.0 / h_out_mean)
        u_wall = 1.0 / r_wall_tot
        u_roof = 1.0 / r_roof_tot
        u_win = resolved_mats.glazing_u_value if design.window_count > 0 else 0.0
        u_floor = 0.8 * design.advanced_settings.ground_coupling_factor

        indoor_series = probes.get("indoor_temp")
        if not indoor_series:
            raise RuntimeError("Elmer scalars.dat is missing indoor probe temperature series.")

        surf_map = vtu_surface_data["surfaces"]
        ts_series = vtu_surface_data["timestep_series"]
        n_vtu = len(ts_series["net_envelope_transfer_w"])
        n_rows = len(indoor_series)

        if req.simulation_type == "transient":
            probe_times = probes.get("time")
            if not probe_times or len(probe_times) != n_rows:
                raise RuntimeError("Elmer scalars.dat is missing 'Time' column aligned with probe rows.")
            if n_vtu != n_rows:
                raise RuntimeError(
                    f"Timestep mismatch between VTU files ({n_vtu}) and scalars.dat rows ({n_rows})."
                )
        else:
            probe_times = [float((req.steady_state_hour % 24) * 3600)]

        hourly_points: List[ElmerHourlyPoint] = []
        total_loss_wh = 0.0
        total_solar_wh = 0.0

        if req.simulation_type == "steady_state":
            h = req.steady_state_hour % 24
            t_sec = float(h * 3600)
            t_in = indoor_series[-1]
            t_out = bc_series.outdoor_temp_c[h]
            q_net_w = ts_series["net_envelope_transfer_w"][-1]
            q_sol_w = max(0.0, area_win_geom * resolved_mats.glazing_shgc * bc_series.solar_irradiance_w_m2[h])
            total_loss_wh = max(0.0, q_net_w) * 24.0
            total_solar_wh = q_sol_w * 24.0

            hourly_points.append(
                ElmerHourlyPoint(
                    hour=h,
                    time_label=f"{h:02d}:00",
                    time_sec=t_sec,
                    outdoor_temp_c=round(t_out, 2),
                    sol_air_roof_c=round(bc_series.sol_air_roof_c[h], 2),
                    indoor_temp_c=round(t_in, 2),
                    wall_ext_temp_c=round(ts_series["walls_ext_temp_c"][-1], 2),
                    wall_int_temp_c=round(ts_series["walls_int_temp_c"][-1], 2),
                    roof_ext_temp_c=round(ts_series["roof_ext_temp_c"][-1], 2),
                    roof_int_temp_c=round(ts_series["roof_int_temp_c"][-1], 2),
                    solar_irradiance_w_m2=round(bc_series.solar_irradiance_w_m2[h], 1),
                    relative_humidity_pct=bc_series.relative_humidity_pct[h],
                    wind_speed_m_s=bc_series.wind_speed_m_s[h],
                    wind_direction_deg=bc_series.wind_direction_deg[h],
                    wall_heat_flux_w_m2=round(ts_series["walls_flux_w_m2"][-1], 2),
                    roof_heat_flux_w_m2=round(ts_series["roof_flux_w_m2"][-1], 2),
                    total_heat_loss_w=round(q_net_w, 1),
                    solar_gain_w=round(q_sol_w, 1),
                    is_sunset=(h == 18),
                    is_2am=(h == 2),
                    is_sunrise=(h == 6),
                )
            )
        else:
            for idx in range(n_rows):
                t_sec = float(probe_times[idx])
                dt_sec = t_sec if idx == 0 else max(1.0, t_sec - float(probe_times[idx - 1]))
                step_hours = dt_sec / 3600.0

                total_minutes = int(round(t_sec / 60.0))
                hh = total_minutes // 60
                mm = total_minutes % 60
                time_label = f"{hh:02d}:{mm:02d}"
                hour_val = hh

                t_in = indoor_series[idx]
                t_out = self._interp_series(bc_series.times_sec, bc_series.outdoor_temp_c, t_sec)
                sol_air_roof = self._interp_series(bc_series.times_sec, bc_series.sol_air_roof_c, t_sec)
                ghi = self._interp_series(bc_series.times_sec, bc_series.solar_irradiance_w_m2, t_sec)
                rh = self._interp_series(bc_series.times_sec, bc_series.relative_humidity_pct, t_sec)
                wind_spd = self._interp_series(bc_series.times_sec, bc_series.wind_speed_m_s, t_sec)
                wind_dir = self._interp_series(bc_series.times_sec, bc_series.wind_direction_deg, t_sec)

                q_net_w = ts_series["net_envelope_transfer_w"][idx]
                q_sol_w = max(0.0, area_win_geom * resolved_mats.glazing_shgc * ghi * 0.65)
                total_loss_wh += max(0.0, q_net_w) * step_hours
                total_solar_wh += q_sol_w * step_hours

                hourly_points.append(
                    ElmerHourlyPoint(
                        hour=hour_val,
                        time_label=time_label,
                        time_sec=round(t_sec, 1),
                        outdoor_temp_c=round(t_out, 2),
                        sol_air_roof_c=round(sol_air_roof, 2),
                        indoor_temp_c=round(t_in, 2),
                        wall_ext_temp_c=round(ts_series["walls_ext_temp_c"][idx], 2),
                        wall_int_temp_c=round(ts_series["walls_int_temp_c"][idx], 2),
                        roof_ext_temp_c=round(ts_series["roof_ext_temp_c"][idx], 2),
                        roof_int_temp_c=round(ts_series["roof_int_temp_c"][idx], 2),
                        solar_irradiance_w_m2=round(ghi, 1),
                        relative_humidity_pct=round(rh, 1),
                        wind_speed_m_s=round(wind_spd, 2),
                        wind_direction_deg=round(wind_dir, 1),
                        wall_heat_flux_w_m2=round(ts_series["walls_flux_w_m2"][idx], 2),
                        roof_heat_flux_w_m2=round(ts_series["roof_flux_w_m2"][idx], 2),
                        total_heat_loss_w=round(q_net_w, 1),
                        solar_gain_w=round(q_sol_w, 1),
                        is_sunset=(hh % 24 == 18 and mm == 0),
                        is_2am=(hh % 24 == 2 and mm == 0),
                        is_sunrise=(hh % 24 == 6 and mm == 0),
                    )
                )

        in_temps = [p.indoor_temp_c for p in hourly_points]
        out_temps = [p.outdoor_temp_c for p in hourly_points]
        mean_in = sum(in_temps) / len(in_temps)
        min_in = min(in_temps)
        max_in = max(in_temps)
        mean_out = sum(out_temps) / len(out_temps)
        p_2am = next((p for p in hourly_points if p.is_2am), hourly_points[0])

        delta_in = max_in - min_in
        delta_out = max(out_temps) - min(out_temps)
        damping = max(0.0, min(0.95, 1.0 - (delta_in / max(0.1, delta_out)))) if req.simulation_type == "transient" and len(hourly_points) > 1 else 0.0

        out_peak_idx = out_temps.index(max(out_temps))
        in_peak_idx = in_temps.index(max_in)
        t_out_peak_h = (hourly_points[out_peak_idx].time_sec or 0.0) / 3600.0
        t_in_peak_h = (hourly_points[in_peak_idx].time_sec or 0.0) / 3600.0
        lag_h = float((t_in_peak_h - t_out_peak_h) % 24.0) if len(hourly_points) > 1 else 0.0

        # Surface-integrated heat flux & transfer from Elmer VTU FluxSolver (Q = integral(q . n) dA)
        walls_vtu = surf_map["walls_envelope"]
        roof_vtu = surf_map["roof_deck"]
        win_vtu = surf_map["windows_glazing"]
        floor_vtu = surf_map["floor_ground"]

        mean_wall_flux = walls_vtu["heat_flux_w_m2"]
        mean_roof_flux = roof_vtu["heat_flux_w_m2"]

        surface_perf = [
            SurfaceThermalPerformance(
                surface_id="walls_envelope",
                name="Exterior Walls (N/S/E/W)",
                area_m2=walls_vtu["area_m2"],
                thickness_m=round(resolved_mats.wall_total_thickness, 4),
                u_value_w_m2k=round(u_wall, 3),
                r_total_m2k_w=round(r_wall_tot, 4),
                mean_exterior_temp_c=walls_vtu["mean_exterior_temp_c"],
                mean_interior_temp_c=walls_vtu["mean_interior_temp_c"],
                min_exterior_temp_c=walls_vtu["min_exterior_temp_c"],
                max_exterior_temp_c=walls_vtu["max_exterior_temp_c"],
                heat_flux_w_m2=walls_vtu["heat_flux_w_m2"],
                heat_transfer_w=walls_vtu["heat_transfer_w"],
                heat_loss_percent=walls_vtu["heat_loss_percent"],
                flux_method=walls_vtu["flux_method"],
                heat_transfer_direction=walls_vtu["heat_transfer_direction"],
            ),
            SurfaceThermalPerformance(
                surface_id="roof_deck",
                name="Roof Assembly",
                area_m2=roof_vtu["area_m2"],
                thickness_m=round(resolved_mats.roof_total_thickness, 4),
                u_value_w_m2k=round(u_roof, 3),
                r_total_m2k_w=round(r_roof_tot, 4),
                mean_exterior_temp_c=roof_vtu["mean_exterior_temp_c"],
                mean_interior_temp_c=roof_vtu["mean_interior_temp_c"],
                min_exterior_temp_c=roof_vtu["min_exterior_temp_c"],
                max_exterior_temp_c=roof_vtu["max_exterior_temp_c"],
                heat_flux_w_m2=roof_vtu["heat_flux_w_m2"],
                heat_transfer_w=roof_vtu["heat_transfer_w"],
                heat_loss_percent=roof_vtu["heat_loss_percent"],
                flux_method=roof_vtu["flux_method"],
                heat_transfer_direction=roof_vtu["heat_transfer_direction"],
            ),
            SurfaceThermalPerformance(
                surface_id="windows_glazing",
                name=(
                    f"Windows & Infiltration ({design.window_count}x {resolved_mats.glazing_name})"
                    if design.window_count > 0
                    else "Air Infiltration Boundary Patch (No Windows)"
                ),
                area_m2=win_vtu["area_m2"],
                thickness_m=0.02 if design.window_count > 0 else round(resolved_mats.wall_total_thickness, 4),
                u_value_w_m2k=round(u_win, 3),
                r_total_m2k_w=round(1.0 / u_win, 4) if u_win > 0.0 else 0.0,
                mean_exterior_temp_c=win_vtu["mean_exterior_temp_c"],
                mean_interior_temp_c=win_vtu["mean_interior_temp_c"],
                min_exterior_temp_c=win_vtu["min_exterior_temp_c"],
                max_exterior_temp_c=win_vtu["max_exterior_temp_c"],
                heat_flux_w_m2=win_vtu["heat_flux_w_m2"],
                heat_transfer_w=win_vtu["heat_transfer_w"],
                heat_loss_percent=win_vtu["heat_loss_percent"],
                flux_method=win_vtu["flux_method"],
                heat_transfer_direction=win_vtu["heat_transfer_direction"],
            ),
            SurfaceThermalPerformance(
                surface_id="floor_ground",
                name="Floor Slab & Ground Coupling",
                area_m2=floor_vtu["area_m2"],
                thickness_m=resolved_mats.floor_layer.thickness_m,
                u_value_w_m2k=round(u_floor, 3),
                r_total_m2k_w=round(1.0 / max(0.1, u_floor), 4),
                mean_exterior_temp_c=floor_vtu["mean_exterior_temp_c"],
                mean_interior_temp_c=floor_vtu["mean_interior_temp_c"],
                min_exterior_temp_c=floor_vtu["min_exterior_temp_c"],
                max_exterior_temp_c=floor_vtu["max_exterior_temp_c"],
                heat_flux_w_m2=floor_vtu["heat_flux_w_m2"],
                heat_transfer_w=floor_vtu["heat_transfer_w"],
                heat_loss_percent=floor_vtu["heat_loss_percent"],
                flux_method=floor_vtu["flux_method"],
                heat_transfer_direction=floor_vtu["heat_transfer_direction"],
            ),
        ]

        mat_perf: List[MaterialThermalContribution] = []
        for idx, wl in enumerate(resolved_mats.wall_layers):
            cap_kj = (area_walls_geom * wl.thickness_m * wl.density_kg_m3 * wl.specific_heat_j_kgk) / 1000.0
            mat_perf.append(
                MaterialThermalContribution(
                    component=f"Wall Layer {idx + 1}",
                    material_id=wl.material_id,
                    material_name=wl.name,
                    material_family=wl.material_family,
                    thickness_m=wl.thickness_m,
                    conductivity_w_mk=wl.conductivity_w_mk,
                    density_kg_m3=wl.density_kg_m3,
                    specific_heat_j_kgk=wl.specific_heat_j_kgk,
                    thermal_resistance_m2k_w=round(wl.r_value, 4),
                    thermal_capacitance_kj_k=round(cap_kj, 1),
                    verification_status=wl.verification_status,
                )
            )
        for idx, rl in enumerate(resolved_mats.roof_layers):
            cap_kj = (area_roof_geom * rl.thickness_m * rl.density_kg_m3 * rl.specific_heat_j_kgk) / 1000.0
            mat_perf.append(
                MaterialThermalContribution(
                    component=f"Roof Layer {idx + 1}",
                    material_id=rl.material_id,
                    material_name=rl.name,
                    material_family=rl.material_family,
                    thickness_m=rl.thickness_m,
                    conductivity_w_mk=rl.conductivity_w_mk,
                    density_kg_m3=rl.density_kg_m3,
                    specific_heat_j_kgk=rl.specific_heat_j_kgk,
                    thermal_resistance_m2k_w=round(rl.r_value, 4),
                    thermal_capacitance_kj_k=round(cap_kj, 1),
                    verification_status=rl.verification_status,
                )
            )

        if min_in < 10.0:
            verdict = "Severe Cold Discomfort — Elmer FEM indicates sub-10°C indoor temperatures; add envelope insulation & airtightness."
        elif min_in < 16.0:
            verdict = "Moderately Cool — Envelope mass dampens swings, but nighttime heat retention can be improved."
        elif max_in > 32.0:
            verdict = "Overheating Risk — High solar/ambient heat load; increase shading and thermal mass lag."
        else:
            verdict = "Thermally Comfortable — Indoor air remains within acceptable comfort bounds."

        suggestions: List[str] = []
        if surface_perf[1].heat_loss_percent >= 30.0:
            suggestions.append(f"Roof drives {surface_perf[1].heat_loss_percent}% of envelope heat transfer (U={u_roof:.2f} W/m²K): add or thicken roof thermal insulation.")
        if surface_perf[0].heat_loss_percent >= 30.0:
            suggestions.append(f"Walls drive {surface_perf[0].heat_loss_percent}% of envelope heat transfer (U={u_wall:.2f} W/m²K): increase wall thickness or use lower-k earth/insulated masonry.")
        if resolved_mats.glazing_id == "single_clear" and area_win_geom > 0:
            suggestions.append("Single glazing has U=5.7 W/m²K: upgrade to Double Glazed Low-E Argon IGU (U=1.6 W/m²K).")
        if not suggestions:
            suggestions.append("Envelope thermal resistance and capacitance are well balanced for this climate.")

        analytical_wall = compute_analytical_1d_heat_flux(
            resolved_mats.wall_layers,
            t_exterior_c=mean_out,
            t_interior_c=mean_in,
            h_exterior_w_m2k=h_out_mean,
            h_interior_w_m2k=h_in,
        )

        last_point = hourly_points[-1]
        sample_step = max(1, len(last_vtu.temperatures) // 400)
        nodal_samples = [
            {
                "x_m": round(last_vtu.points[i][0], 4),
                "y_m": round(last_vtu.points[i][1], 4),
                "z_m": round(last_vtu.points[i][2], 4),
                "temperature_c": round(last_vtu.temperatures[i], 3),
            }
            for i in range(0, len(last_vtu.temperatures), sample_step)
        ]
        climate_blob = json.dumps(
            {
                "id": climate.get("id"),
                "hourly_outdoor_temp": climate.get("hourly_outdoor_temp"),
                "hourly_solar_irradiance": climate.get("hourly_solar_irradiance"),
                "hourly_wind_speed": climate.get("hourly_wind_speed"),
            },
            sort_keys=True,
            default=str,
        )
        climate_hash = hashlib.sha256(climate_blob.encode("utf-8")).hexdigest()[:16]
        nodal_range = {
            "min_c": round(min(last_vtu.temperatures), 2),
            "max_c": round(max(last_vtu.temperatures), 2),
            "mean_c": round(sum(last_vtu.temperatures) / len(last_vtu.temperatures), 2),
            "timestep_index": len(vtu_files),
            "time_sec": last_point.time_sec,
            "time_label": last_point.time_label,
            "vtu_file": vtu_files[-1],
            "node_count": len(last_vtu.temperatures),
        }
        timestep_meta = {
            "simulation_type": req.simulation_type,
            "time_step_sec": req.time_step_sec if req.simulation_type == "transient" else None,
            "duration_hours": req.duration_hours if req.simulation_type == "transient" else None,
            "initial_temp_c": round(
                float(req.initial_temp_c)
                if req.initial_temp_c is not None
                else sum(bc_series.outdoor_temp_c[:24]) / 24.0 + 4.0,
                2,
            ),
            "total_timesteps": len(hourly_points),
            "start_time_sec": hourly_points[0].time_sec,
            "end_time_sec": last_point.time_sec,
            "start_time_label": hourly_points[0].time_label,
            "end_time_label": last_point.time_label,
            "nodal_snapshot_vtu_file": vtu_files[-1],
            "nodal_snapshot_time_label": last_point.time_label,
            "nodal_snapshot_time_sec": last_point.time_sec,
            "flux_integration_method": "boundary_surface_integral_q_dot_n",
            "indoor_temperature_method": "Elmer SaveScalars probe at the indoor-air monitoring node",
            "outdoor_temperature_method": "Climate boundary series interpolated to each solver timestep",
            "geometry_fingerprint": geometry.get("fingerprint"),
            "climate_dataset_hash": climate_hash,
        }

        return ThermalSimulationResult(
            simulation_id=sim_id,
            shelter_id=design.id,
            shelter_name=design.name,
            design_version=req.design_version,
            parent_simulation_id=req.parent_simulation_id,
            simulation_type=req.simulation_type,
            engine_used="Elmer FEM Heat Equation Solver (HeatSolve)",
            status="completed",
            mean_indoor_temp_c=round(mean_in, 2),
            min_indoor_temp_c=round(min_in, 2),
            max_indoor_temp_c=round(max_in, 2),
            indoor_temp_at_2am_c=round(p_2am.indoor_temp_c, 2),
            outdoor_temp_at_2am_c=round(p_2am.outdoor_temp_c, 2),
            mean_outdoor_temp_c=round(mean_out, 2),
            total_heat_loss_kwh=round(total_loss_wh / 1000.0, 2),
            peak_heat_loss_kw=round(max(0.0, max(p.total_heat_loss_w for p in hourly_points)) / 1000.0, 2),
            total_solar_gain_kwh=round(total_solar_wh / 1000.0, 2),
            mean_wall_heat_flux_w_m2=round(mean_wall_flux, 2),
            mean_roof_heat_flux_w_m2=round(mean_roof_flux, 2),
            thermal_damping_ratio=round(damping, 3),
            thermal_lag_hours=round(lag_h, 1),
            comfort_verdict=verdict,
            surface_performance=surface_perf,
            material_performance=mat_perf,
            hourly_data=hourly_points,
            surface_temperatures_3d=surface_temps_3d,
            nodal_temperature_range_c=nodal_range,
            nodal_temperature_samples=nodal_samples,
            geometry=geometry,
            timestep_metadata=timestep_meta,
            weather_provenance={
                "location_id": climate.get("id"),
                "location_name": climate.get("name"),
                "latitude": climate.get("latitude"),
                "longitude": climate.get("longitude"),
                "altitude_m": climate.get("altitude_m"),
                "data_type": climate.get("data_type", "typical_meteorological"),
                "source_name": climate.get("source_name"),
                "source_reference": climate.get("source_reference"),
                "observation_period": climate.get("observation_period") or climate.get("design_day"),
                "climate_dataset_hash": climate_hash,
            },
            solver_metadata=ElmerSolverMetadata(
                solver_executable=cfg.solver_path or "ElmerSolver",
                solver_version=cfg.solver_version,
                mesh_nodes=mesh_info.nodes,
                mesh_elements=mesh_info.elements,
                mesh_boundary_elements=mesh_info.boundary_elements,
                execution_time_sec=exec_res.duration_sec,
                simulation_dir=sim_dir,
                vtu_files=vtu_files,
                scalars_file=os.path.join(sim_dir, "results", "scalars.dat"),
                solver_log_file=exec_res.log_path,
            ),
            design_suggestions=suggestions,
            analytical_check=analytical_wall,
        )

    def to_comparison_simulation_result(self, res: ThermalSimulationResult):
        from ..models import HeatLossBreakdown, HourlyPoint, SimulationResult

        walls_surf = next((s for s in res.surface_performance if s.surface_id == "walls_envelope"), None)
        roof_surf = next((s for s in res.surface_performance if s.surface_id == "roof_deck"), None)
        win_surf = next((s for s in res.surface_performance if s.surface_id == "windows_glazing"), None)
        floor_surf = next((s for s in res.surface_performance if s.surface_id == "floor_ground"), None)

        w_pct = walls_surf.heat_loss_percent if walls_surf else 0.0
        r_pct = roof_surf.heat_loss_percent if roof_surf else 0.0
        win_pct = win_surf.heat_loss_percent if win_surf else 0.0
        g_pct = floor_surf.heat_loss_percent if floor_surf else 0.0
        v_pct = max(0.0, round(100.0 - (w_pct + r_pct + win_pct + g_pct), 1))

        candidates = [
            ("Roof", r_pct),
            ("Walls", w_pct),
            ("Windows", win_pct),
            ("Ground", g_pct),
        ]
        dom_name, dom_val = max(candidates, key=lambda x: x[1])

        return SimulationResult(
            design_id=res.shelter_id,
            design_name=res.shelter_name,
            engine_used=res.engine_used,
            is_reduced_order=False,
            transparency_disclaimer="Calculated via Elmer FEM HeatSolve finite element thermal simulation.",
            mean_indoor_temp=round(res.mean_indoor_temp_c, 2),
            min_indoor_temp=round(res.min_indoor_temp_c, 2),
            max_indoor_temp=round(res.max_indoor_temp_c, 2),
            temp_at_2am=round(res.indoor_temp_at_2am_c, 2),
            outdoor_temp_at_2am=round(res.outdoor_temp_at_2am_c, 2),
            total_heat_loss_kwh=round(res.total_heat_loss_kwh, 2),
            peak_heat_loss_kw=round(res.peak_heat_loss_kw, 2),
            total_solar_gain_kwh=round(res.total_solar_gain_kwh, 2),
            thermal_damping_ratio=round(res.thermal_damping_ratio, 3),
            thermal_lag_hours=round(res.thermal_lag_hours, 1),
            comfort_verdict=res.comfort_verdict,
            hourly_data=[
                HourlyPoint(
                    hour=p.hour,
                    time_label=p.time_label,
                    outdoor_temp=p.outdoor_temp_c,
                    indoor_temp=p.indoor_temp_c,
                    solar_irradiance=p.solar_irradiance_w_m2,
                    solar_gain_w=p.solar_gain_w,
                    heat_loss_w=p.total_heat_loss_w,
                    relative_humidity=p.relative_humidity_pct,
                    wind_speed=p.wind_speed_m_s,
                    wind_direction=p.wind_direction_deg,
                    is_sunset=p.is_sunset,
                    is_2am=p.is_2am,
                    is_sunrise=p.is_sunrise,
                )
                for p in res.hourly_data
            ],
            heat_loss_breakdown=HeatLossBreakdown(
                roof_percent=r_pct,
                roof_watts=roof_surf.heat_transfer_w if roof_surf else 0.0,
                walls_percent=w_pct,
                walls_watts=walls_surf.heat_transfer_w if walls_surf else 0.0,
                windows_percent=win_pct,
                windows_watts=win_surf.heat_transfer_w if win_surf else 0.0,
                ventilation_percent=v_pct,
                ventilation_watts=0.0,
                ground_percent=g_pct,
                ground_watts=floor_surf.heat_transfer_w if floor_surf else 0.0,
                dominant_path=f"{dom_name} ({dom_val}%)",
            ),
            design_suggestions=res.design_suggestions,
            weather_provenance=res.weather_provenance,
        )

    def generate_elmer_recommendation(
        self,
        current_design: ShelterDesign,
        db: Optional[Session] = None,
        initial_simulation_id: Optional[str] = None,
        optimized_simulation_id: Optional[str] = None,
    ):
        from ..models import ChangeRecord, ComparisonMetric, ComparisonResponse
        from .optimizer import build_optimization_plan, evaluate_optimization_outcome

        climate = (
            crud.get_climate_by_id(db, current_design.location_id)
            if db is not None
            else None
        )
        if climate is None:
            with SessionLocal() as s:
                climate = crud.get_climate_by_id(s, current_design.location_id)
        if not climate:
            raise ValueError(
                f"Climate dataset '{current_design.location_id}' is missing. Optimization will not invent weather."
            )

        if db is not None:
            materials_db = crud.get_materials_dict(db)
        else:
            with SessionLocal() as s:
                materials_db = crud.get_materials_dict(s)

        shared_climate = dict(climate)

        # Reuse verified existing initial simulation when supplied (guarantees identical numbers across Results & Comparison!)
        cur_elmer: Optional[ThermalSimulationResult] = None
        if initial_simulation_id:
            cur_elmer = self.get_job_result(initial_simulation_id, db=db)

        if cur_elmer is None:
            cur_elmer = self.execute_simulation(
                ThermalSimulationRunRequest(
                    design=current_design,
                    simulation_type="transient",
                    design_version="current",
                    climate_override=shared_climate,
                ),
                db=db,
            )
        cur_legacy = self.to_comparison_simulation_result(cur_elmer)

        plan = build_optimization_plan(
            design=current_design,
            climate=shared_climate,
            material_performance=cur_elmer.material_performance,
            materials_db=materials_db,
        )
        rec_dict = plan["optimized_design"]
        overrides = plan["thickness_overrides"]
        reasons = plan["reasons"]
        is_cold = plan["is_cold"]
        regime = plan["climate_regime"]
        change_records = [ChangeRecord(**c) for c in plan["change_records"]]

        rec_design = ShelterDesign(**rec_dict)
        if db is not None:
            crud.create_shelter(db, rec_design)

        rec_elmer: Optional[ThermalSimulationResult] = None
        if optimized_simulation_id:
            rec_elmer = self.get_job_result(optimized_simulation_id, db=db)

        if rec_elmer is None:
            base_init_t = cur_elmer.timestep_metadata.get("initial_temp_c")
            rec_elmer = self.execute_simulation(
                ThermalSimulationRunRequest(
                    design=rec_design,
                    simulation_type="transient",
                    design_version="optimized",
                    parent_simulation_id=cur_elmer.simulation_id,
                    climate_override=shared_climate,
                    initial_temp_c=float(base_init_t) if base_init_t is not None else None,
                    duration_hours=int(cur_elmer.timestep_metadata.get("duration_hours") or 24),
                    time_step_sec=int(cur_elmer.timestep_metadata.get("time_step_sec") or 3600),
                    wall_thickness_m=overrides.get("wall_thickness_m"),
                    roof_thickness_m=overrides.get("roof_thickness_m"),
                    insulation_thickness_m=overrides.get("insulation_thickness_m"),
                ),
                db=db,
            )
        rec_legacy = self.to_comparison_simulation_result(rec_elmer)
        if rec_elmer.simulation_id == cur_elmer.simulation_id:
            raise RuntimeError("Optimized simulation cannot reuse the baseline simulation ID.")
        if cur_elmer.geometry.get("fingerprint") == rec_elmer.geometry.get("fingerprint"):
            raise RuntimeError(
                "Optimization did not change the shelter geometry. The second Elmer run was not accepted."
            )
        if cur_elmer.weather_provenance.get("climate_dataset_hash") != rec_elmer.weather_provenance.get("climate_dataset_hash"):
            raise RuntimeError("Initial and optimized simulations did not use the same climate dataset.")
        cur_labels = [p.time_label for p in cur_legacy.hourly_data]
        rec_labels = [p.time_label for p in rec_legacy.hourly_data]
        if cur_labels != rec_labels:
            raise RuntimeError(
                "Initial and optimized simulations have mismatched timestamps or durations and cannot be compared."
            )

        outcome = evaluate_optimization_outcome(regime, cur_legacy, rec_legacy)
        is_hot = regime == "hot_dry"

        temp_diff = round(rec_legacy.temp_at_2am - cur_legacy.temp_at_2am, 2)
        mean_diff = round(rec_legacy.mean_indoor_temp - cur_legacy.mean_indoor_temp, 2)
        loss_diff = round(rec_legacy.total_heat_loss_kwh - cur_legacy.total_heat_loss_kwh, 2)
        solar_diff = round(rec_legacy.total_solar_gain_kwh - cur_legacy.total_solar_gain_kwh, 2)
        damp_cur = round(cur_legacy.thermal_damping_ratio * 100, 1)
        damp_rec = round(rec_legacy.thermal_damping_ratio * 100, 1)

        metrics = [
            ComparisonMetric(
                metric="Critical-Hour Temp (02:00 AM)",
                unit="°C",
                current_value=cur_legacy.temp_at_2am,
                recommended_value=rec_legacy.temp_at_2am,
                difference=temp_diff,
                is_better=(temp_diff > 0 if is_cold else (temp_diff < 0 if is_hot else abs(rec_legacy.temp_at_2am - 22) < abs(cur_legacy.temp_at_2am - 22))),
                explanation="Elmer FEM indoor-air probe temperature at 02:00 AM (identical source as Results page).",
            ),
            ComparisonMetric(
                metric="Mean Indoor Temperature",
                unit="°C",
                current_value=cur_legacy.mean_indoor_temp,
                recommended_value=rec_legacy.mean_indoor_temp,
                difference=mean_diff,
                is_better=(mean_diff > 0 if is_cold else (mean_diff < 0 if is_hot else abs(rec_legacy.mean_indoor_temp - 23) < abs(cur_legacy.mean_indoor_temp - 23))),
                explanation="24-hour mean indoor-air probe temperature from ElmerSolver.",
            ),
            ComparisonMetric(
                metric="Total 24h Heat Loss",
                unit="kWh",
                current_value=cur_legacy.total_heat_loss_kwh,
                recommended_value=rec_legacy.total_heat_loss_kwh,
                difference=loss_diff,
                is_better=(loss_diff < 0),
                explanation="Total 24-hour conductive & infiltration heat loss across the 3D FEM envelope.",
            ),
            ComparisonMetric(
                metric="Passive Solar Heat Gain",
                unit="kWh",
                current_value=cur_legacy.total_solar_gain_kwh,
                recommended_value=rec_legacy.total_solar_gain_kwh,
                difference=solar_diff,
                is_better=(solar_diff > 0 if is_cold else solar_diff < 0),
                explanation="Solar radiation transmitted through orientation-aligned glazing.",
            ),
            ComparisonMetric(
                metric="Thermal Damping Ratio",
                unit="%",
                current_value=damp_cur,
                recommended_value=damp_rec,
                difference=round(damp_rec - damp_cur, 1),
                is_better=(damp_rec >= damp_cur),
                explanation="Attenuation of outdoor diurnal swings via FEM thermal mass.",
            ),
        ]

        geometry_changes = [
            f"Initial geometry fingerprint {cur_elmer.geometry.get('fingerprint')} → optimized {rec_elmer.geometry.get('fingerprint')}.",
            (
                f"Wall thickness {cur_elmer.geometry.get('parameters', {}).get('wall_thickness_m')} m → "
                f"{rec_elmer.geometry.get('parameters', {}).get('wall_thickness_m')} m; "
                f"windows {cur_elmer.geometry.get('parameters', {}).get('window_width_m')}×"
                f"{cur_elmer.geometry.get('parameters', {}).get('window_height_m')} m → "
                f"{rec_elmer.geometry.get('parameters', {}).get('window_width_m')}×"
                f"{rec_elmer.geometry.get('parameters', {}).get('window_height_m')} m; "
                f"orientation {cur_elmer.geometry.get('parameters', {}).get('orientation_deg')}° → "
                f"{rec_elmer.geometry.get('parameters', {}).get('orientation_deg')}°."
            ),
        ]
        if outcome["recommendation_status"] == "not_recommended":
            reasons.append(
                f"Objective check WARNING: modified design scored {outcome['optimized_score']} vs current {outcome['current_score']} "
                f"({outcome['objective_name']}). It is NOT labeled Recommended."
            )
        else:
            reasons.append(
                f"Objective check: {outcome['objective_name']} changed from {outcome['current_score']} to {outcome['optimized_score']} "
                f"(Δ {outcome['score_delta']:+.2f})."
            )

        limitations = list(cur_elmer.geometry.get("limitations") or [])
        limitations.append(
            "Indoor air temperature is the Elmer probe in the indoor-air body, not the mean of every node and not a surface temperature."
        )

        opt_run_id = f"opt_{uuid.uuid4().hex[:12]}"
        resolved_climate_hash = (
            cur_elmer.weather_provenance.get("climate_dataset_hash")
            or rec_elmer.weather_provenance.get("climate_dataset_hash")
            or _hash_climate(shared_climate)
        )
        if db is not None:
            initial_saved = current_design.model_copy(deep=True)
            initial_saved.redesigned_config = {
                "role": "initial",
                "geometry": cur_elmer.geometry,
                "simulation_id": cur_elmer.simulation_id,
                "climate_dataset_hash": resolved_climate_hash,
            }
            crud.create_shelter(db, initial_saved)
            crud.update_shelter(db, current_design.id, {
                "geometry_config": cur_elmer.geometry,
                "optimized_geometry_config": rec_elmer.geometry,
            })
            rec_design.redesigned_config = {
                "role": "optimized",
                "geometry": rec_elmer.geometry,
                "simulation_id": rec_elmer.simulation_id,
                "climate_dataset_hash": resolved_climate_hash,
                "optimization_method": "weighted_rule",
                "recommendation_status": outcome["recommendation_status"],
            }
            crud.create_shelter(db, rec_design)
            # Lifecycle: pending -> running -> completed (or failed on error)
            crud.save_optimization_run(db, {
                "id": opt_run_id,
                "shelter_id": current_design.id,
                "user_id": current_design.user_id,
                "status": "running",
                "engine": "elmer_fem",
                "progress_stage": "Comparing baseline and optimized Elmer FEM runs",
                "initial_simulation_id": cur_elmer.simulation_id,
                "optimized_simulation_id": rec_elmer.simulation_id,
                "climate_dataset_id": str(shared_climate.get("id") or current_design.location_id),
                "climate_dataset_hash": resolved_climate_hash,
                "climate_regime": regime,
                "objective_name": outcome["objective_name"],
                "recommendation_status": "pending",
            })
            try:
                crud.save_optimization_run(db, {
                    "id": opt_run_id,
                    "shelter_id": current_design.id,
                    "user_id": current_design.user_id,
                    "status": "completed",
                    "engine": "elmer_fem",
                    "progress_stage": "Verified comparison completed",
                    "completed_at": datetime.utcnow(),
                    "initial_simulation_id": cur_elmer.simulation_id,
                    "optimized_simulation_id": rec_elmer.simulation_id,
                    "climate_dataset_id": str(shared_climate.get("id") or current_design.location_id),
                    "climate_dataset_hash": resolved_climate_hash,
                    "climate_regime": regime,
                    "objective_name": outcome["objective_name"],
                    "current_score": outcome["current_score"],
                    "optimized_score": outcome["optimized_score"],
                    "recommendation_status": outcome["recommendation_status"],
                    "changes_json": [c.model_dump() for c in change_records],
                    "reasoning_json": reasons,
                    "current_design_json": current_design.model_dump(),
                    "optimized_design_json": rec_design.model_dump(),
                    "current_geometry_json": cur_elmer.geometry,
                    "optimized_geometry_json": rec_elmer.geometry,
                    "thickness_overrides_json": overrides,
                })
            except Exception as save_exc:
                crud.save_optimization_run(db, {
                    "id": opt_run_id,
                    "shelter_id": current_design.id,
                    "user_id": current_design.user_id,
                    "status": "failed",
                    "engine": "elmer_fem",
                    "progress_stage": "Failed to persist verified comparison",
                    "error_message": str(save_exc),
                    "completed_at": datetime.utcnow(),
                    "initial_simulation_id": cur_elmer.simulation_id,
                    "optimized_simulation_id": rec_elmer.simulation_id,
                    "climate_dataset_id": str(shared_climate.get("id") or current_design.location_id),
                    "climate_dataset_hash": resolved_climate_hash,
                })
                raise

        return ComparisonResponse(
            current_design=current_design,
            recommended_design=rec_design,
            current_result=cur_legacy,
            recommended_result=rec_legacy,
            metrics=metrics,
            architectural_reasoning=reasons,
            optimization_method="weighted_rule",
            optimization_run_id=opt_run_id,
            climate_regime=regime,
            objective_name=outcome["objective_name"],
            current_score=outcome["current_score"],
            optimized_score=outcome["optimized_score"],
            recommendation_status=outcome["recommendation_status"],
            change_records=change_records,
            initial_simulation_id=cur_elmer.simulation_id,
            optimized_simulation_id=rec_elmer.simulation_id,
            initial_geometry=cur_elmer.geometry,
            optimized_geometry=rec_elmer.geometry,
            geometry_changes=geometry_changes,
            climate_dataset_id=str(shared_climate.get("id") or current_design.location_id),
            climate_dataset_hash=resolved_climate_hash,
            limitations=limitations,
            thickness_overrides=overrides,
        )

    def generate_elmer_report(self, design: ShelterDesign, db: Optional[Session] = None):
        from ..models import DesignReport

        climate = (
            crud.get_climate_by_id(db, design.location_id)
            if db is not None
            else None
        )
        if climate is None:
            with SessionLocal() as s:
                climate = crud.get_climate_by_id(s, design.location_id)

        comp = self.generate_elmer_recommendation(design, db=db)
        return DesignReport(
            title=f"AASHRAY Elmer FEM Thermal Performance Dossier — {design.name}",
            generated_at=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
            design=design,
            climate_info=climate or {},
            simulation_result=comp.current_result,
            comparison=comp,
            materials_summary={
                "wall": design.wall_material_id,
                "roof": design.roof_material_id,
                "insulation": design.insulation_id,
                "glazing": design.glazing_id,
            },
            engineering_assumptions=[
                "3D Finite Element Method (ElmerSolver HeatSolve) solving rho*Cp*dT/dt = div(k*grad(T)) + Q across conforming hexahedral mesh generated by ElmerGrid.",
                "Time-dependent Sol-Air exterior boundary temperatures and McAdams wind-modulated external convection coefficients.",
                "Verified construction material thermal conductivities, densities, and specific heat capacities from AASHRAY engineering database.",
            ],
            limitations=[
                "Simplified rectangular 3D shelter geometry with the window schedule aggregated into one front-facade glazing patch.",
                "The door is stored in the geometry record and is not a separate conducting body.",
                "Indoor air is a conducting finite-element cavity with an elevated effective conductivity so the zone can equilibrate. That value is not the molecular conductivity of air, and buoyancy is not solved with Navier-Stokes.",
                "Solar gain on glazing is applied from the climate irradiance series; it is not a radiosity radiation solve.",
                "Optimization uses weighted engineering rules. No trained machine-learning model is loaded.",
            ],
        )
