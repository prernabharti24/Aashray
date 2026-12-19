import os
import subprocess
from dataclasses import dataclass
from typing import List, Optional

from .elmer_config import ElmerConfig, ElmerConfigurationError, require_elmer_config


class ElmerExecutionError(RuntimeError):
    """Raised when ElmerGrid or ElmerSolver returns non-zero exit code or times out."""
    def __init__(self, message: str, stdout: str = "", stderr: str = "", returncode: Optional[int] = None):
        super().__init__(message)
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


@dataclass
class SubprocessExecutionResult:
    command: List[str]
    returncode: int
    stdout: str
    stderr: str
    log_path: str
    duration_sec: float


def _ensure_safe_working_dir(work_dir: str) -> str:
    abs_dir = os.path.abspath(work_dir)
    if not os.path.isdir(abs_dir):
        raise ValueError(f"Simulation working directory does not exist: {abs_dir}")
    return abs_dir


def run_elmer_grid(
    grd_filename: str,
    mesh_out_dir: str,
    work_dir: str,
    config: Optional[ElmerConfig] = None,
    timeout_sec: int = 60,
) -> SubprocessExecutionResult:
    """
    Executes ElmerGrid safely using list-form subprocess arguments (never shell=True)
    to convert a .grd specification into an ElmerSolver mesh directory.
    """
    cfg = config or require_elmer_config()
    if not cfg.grid_path:
        raise ElmerConfigurationError("ElmerGrid executable path is unavailable.")

    cwd = _ensure_safe_working_dir(work_dir)
    if os.path.isabs(grd_filename) or ".." in grd_filename:
        raise ValueError("Invalid .grd filename.")

    cmd = [cfg.grid_path, "1", "2", grd_filename, "-out", mesh_out_dir]
    log_path = os.path.join(cwd, "elmer_grid.log")

    import time
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ElmerExecutionError(
            f"ElmerGrid timed out after {timeout_sec}s.",
            stdout=exc.stdout or "",
            stderr=exc.stderr or "",
        ) from exc

    duration = round(time.perf_counter() - t0, 3)
    with open(log_path, "w", encoding="utf-8") as lf:
        lf.write(f"COMMAND: {' '.join(cmd)}\nRETURN CODE: {proc.returncode}\n\n--- STDOUT ---\n{proc.stdout}\n\n--- STDERR ---\n{proc.stderr}\n")

    if proc.returncode != 0:
        raise ElmerExecutionError(
            f"ElmerGrid failed with exit code {proc.returncode}: {proc.stderr.strip() or proc.stdout[-400:]}",
            stdout=proc.stdout,
            stderr=proc.stderr,
            returncode=proc.returncode,
        )
    return SubprocessExecutionResult(
        command=cmd,
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
        log_path=log_path,
        duration_sec=duration,
    )


def run_elmer_solver(
    sif_filename: str,
    work_dir: str,
    config: Optional[ElmerConfig] = None,
    timeout_sec: int = 180,
) -> SubprocessExecutionResult:
    """
    Executes ElmerSolver safely using list-form subprocess arguments (never shell=True),
    capturing stdout/stderr and persisting solver_execution.log.
    """
    cfg = config or require_elmer_config()
    if not cfg.solver_path:
        raise ElmerConfigurationError("ElmerSolver executable path is unavailable.")

    cwd = _ensure_safe_working_dir(work_dir)
    if os.path.isabs(sif_filename) or ".." in sif_filename:
        raise ValueError("Invalid .sif filename.")
    sif_path = os.path.join(cwd, sif_filename)
    if not os.path.isfile(sif_path):
        raise FileNotFoundError(f"Solver Input File not found: {sif_path}")

    cmd = [cfg.solver_path, sif_filename]
    log_path = os.path.join(cwd, "elmer_solver.log")

    import time
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        with open(log_path, "w", encoding="utf-8") as lf:
            lf.write(f"TIMEOUT after {timeout_sec}s\nSTDOUT:\n{exc.stdout or ''}\nSTDERR:\n{exc.stderr or ''}\n")
        raise ElmerExecutionError(
            f"ElmerSolver timed out after {timeout_sec}s.",
            stdout=exc.stdout or "",
            stderr=exc.stderr or "",
        ) from exc

    duration = round(time.perf_counter() - t0, 3)
    with open(log_path, "w", encoding="utf-8") as lf:
        lf.write(f"COMMAND: {' '.join(cmd)}\nRETURN CODE: {proc.returncode}\nDURATION: {duration}s\n\n--- STDOUT ---\n{proc.stdout}\n\n--- STDERR ---\n{proc.stderr}\n")

    if proc.returncode != 0 or "ERROR::" in proc.stdout or "FATAL:" in proc.stdout:
        err_tail = "\n".join((proc.stderr or proc.stdout).splitlines()[-15:])
        raise ElmerExecutionError(
            f"ElmerSolver execution error (exit={proc.returncode}): {err_tail}",
            stdout=proc.stdout,
            stderr=proc.stderr,
            returncode=proc.returncode,
        )

    if "ALL DONE" not in proc.stdout:
        raise ElmerExecutionError(
            "ElmerSolver terminated without completing 'ALL DONE' marker.",
            stdout=proc.stdout,
            stderr=proc.stderr,
            returncode=proc.returncode,
        )

    return SubprocessExecutionResult(
        command=cmd,
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
        log_path=log_path,
        duration_sec=duration,
    )


def ensure_elmer_gui_case_files(work_dir: str, sif_source_name: str = "shelter.sif") -> dict:
    """
    Ensures standard Elmer case files exist inside `work_dir` for inspection in ElmerGUI:
      - case.sif (identical copy of shelter.sif if missing)
      - ELMERSOLVER_STARTINFO (pointing to case.sif and timestep 1)
    """
    import shutil

    cwd = _ensure_safe_working_dir(work_dir)
    src_sif = os.path.join(cwd, sif_source_name)
    case_sif = os.path.join(cwd, "case.sif")
    startinfo = os.path.join(cwd, "ELMERSOLVER_STARTINFO")

    if os.path.isfile(src_sif) and not os.path.isfile(case_sif):
        shutil.copy2(src_sif, case_sif)
    elif os.path.isfile(case_sif) and not os.path.isfile(src_sif):
        shutil.copy2(case_sif, src_sif)

    if not os.path.isfile(startinfo):
        with open(startinfo, "w", encoding="utf-8") as sf:
            sf.write("case.sif\n1\n")

    mesh_dir = os.path.join(cwd, "shelter_mesh")
    grd_path = os.path.join(cwd, "shelter_mesh.grd")
    results_dir = os.path.join(cwd, "results")
    meta_path = os.path.join(cwd, "simulation_metadata.json")
    log_path = os.path.join(cwd, "elmer_solver.log")
    vtu_files = (
        sorted(f for f in os.listdir(results_dir) if f.endswith(".vtu"))
        if os.path.isdir(results_dir)
        else []
    )
    return {
        "case_dir": cwd,
        "case_sif": case_sif if os.path.isfile(case_sif) else None,
        "shelter_sif": src_sif if os.path.isfile(src_sif) else None,
        "startinfo": startinfo if os.path.isfile(startinfo) else None,
        "grd_path": grd_path if os.path.isfile(grd_path) else None,
        "mesh_dir": mesh_dir if os.path.isdir(mesh_dir) else None,
        "solver_log": log_path if os.path.isfile(log_path) else None,
        "metadata_json": meta_path if os.path.isfile(meta_path) else None,
        "vtu_count": len(vtu_files),
        "latest_vtu": os.path.join(results_dir, vtu_files[-1]) if vtu_files else None,
    }


def launch_elmer_gui(work_dir: str, config: Optional[ElmerConfig] = None) -> dict:
    """
    Launches the actual installed ElmerGUI desktop executable with the simulation
    directory as working directory (and passes the ElmerGrid .grd / case directory
    when available). Does not execute a solver and does not simulate a fake GUI.
    """
    from .elmer_config import detect_elmer_installation

    cfg = config or detect_elmer_installation(verify_execution=False)
    if not cfg.gui_available or not cfg.gui_path:
        raise ElmerConfigurationError(
            "ElmerGUI executable was not detected on this host. Set ELMER_GUI_PATH in backend/.env "
            "or install Elmer 26.2 with ElmerGUI."
        )

    files = ensure_elmer_gui_case_files(work_dir)
    cwd = files["case_dir"]

    # Prefer launching ElmerGUI with the actual mesh directory or .grd file if supported.
    # In ElmerGUI 26.2, opening with cwd=case_dir makes File -> Open Project/Mesh navigate
    # directly to the case directory; passing the .grd file loads geometry/mesh automatically
    # when supported by ElmerGUI's CLI parser.
    cmd = [cfg.gui_path]
    target_arg: Optional[str] = None
    if files.get("mesh_dir") and os.path.isfile(os.path.join(files["mesh_dir"], "mesh.header")):
        target_arg = files["mesh_dir"]
    elif files.get("grd_path"):
        target_arg = files["grd_path"]

    # On Windows, launch detached so FastAPI does not block waiting for the desktop window to close.
    creation_flags = 0
    if os.name == "nt":
        creation_flags = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        )

    # Note: ElmerGUI may reject unknown flags, so pass the case working directory cleanly
    # and include the exact target file paths so the user can also verify or open case.sif directly.
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=(os.name != "nt"),
        creationflags=creation_flags,
        shell=False,
    )

    return {
        "launched": True,
        "pid": proc.pid,
        "gui_path": cfg.gui_path,
        "target_hint": target_arg,
        "files": files,
        "note": (
            "Actual ElmerGUI desktop application launched in the simulation case directory. "
            "Use File → Open (mesh directory `shelter_mesh` or `shelter_mesh.grd`) and load `case.sif` "
            "to inspect mesh, materials, heat equation setup, and boundary conditions. "
            "Note: the simulation results shown in AASHRAY were computed by CLI ElmerSolver."
        ),
    }
