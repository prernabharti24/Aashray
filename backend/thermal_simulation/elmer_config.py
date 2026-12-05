import glob
import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Dict, Optional


class ElmerConfigurationError(RuntimeError):
    """Raised when Elmer FEM executables are missing or cannot execute."""
    pass


@dataclass
class ElmerConfig:
    solver_path: Optional[str]
    grid_path: Optional[str]
    gui_path: Optional[str]
    solver_available: bool
    grid_available: bool
    gui_available: bool
    solver_version: Optional[str] = None
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, object]:
        return {
            "solver_path": self.solver_path,
            "grid_path": self.grid_path,
            "gui_path": self.gui_path,
            "solver_available": self.solver_available,
            "grid_available": self.grid_available,
            "gui_available": self.gui_available,
            "solver_version": self.solver_version,
            "error_message": self.error_message,
        }


def _find_executable(env_var: str, exe_name: str) -> Optional[str]:
    # 1. Explicit environment variable
    env_val = os.environ.get(env_var, "").strip().strip('"')
    if env_val:
        if os.path.isfile(env_val):
            return os.path.abspath(env_val)
        # If user pointed env var to bin directory
        candidate = os.path.join(env_val, exe_name)
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)

    # 2. System PATH
    in_path = shutil.which(exe_name) or shutil.which(exe_name.replace(".exe", ""))
    if in_path and os.path.isfile(in_path):
        return os.path.abspath(in_path)

    # 3. Dynamic scan across common Windows / Linux installation roots
    search_patterns = [
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Elmer*", "bin", exe_name),
        os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Elmer*", "bin", exe_name),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Elmer*", "bin", exe_name),
        os.path.join(r"C:\Elmer*", "bin", exe_name),
        f"/usr/bin/{exe_name.replace('.exe', '')}",
        f"/usr/local/bin/{exe_name.replace('.exe', '')}",
    ]
    for pattern in search_patterns:
        if not pattern:
            continue
        matches = sorted(glob.glob(pattern), reverse=True)
        for m in matches:
            if os.path.isfile(m):
                return os.path.abspath(m)

    return None


def _probe_elmer_solver(solver_path: str) -> Optional[str]:
    try:
        proc = subprocess.run(
            [solver_path, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        for line in out.splitlines():
            if "Version:" in line or "ELMER SOLVER" in line:
                return line.strip()
        if proc.returncode == 0:
            return "ElmerSolver detected"
    except Exception:
        return None
    return None


def detect_elmer_installation(verify_execution: bool = True) -> ElmerConfig:
    """
    Detects ElmerSolver, ElmerGrid, and ElmerGUI on the host system using
    ELMER_SOLVER_PATH / ELMER_GRID_PATH / ELMER_GUI_PATH environment variables,
    system PATH, or dynamic installation directory scanning.
    """
    solver_path = _find_executable("ELMER_SOLVER_PATH", "ElmerSolver.exe" if os.name == "nt" else "ElmerSolver")
    grid_path = _find_executable("ELMER_GRID_PATH", "ElmerGrid.exe" if os.name == "nt" else "ElmerGrid")
    gui_path = _find_executable("ELMER_GUI_PATH", "ElmerGUI.exe" if os.name == "nt" else "ElmerGUI")

    solver_ok = bool(solver_path and os.path.isfile(solver_path))
    grid_ok = bool(grid_path and os.path.isfile(grid_path))
    gui_ok = bool(gui_path and os.path.isfile(gui_path))

    version_str: Optional[str] = None
    error_msg: Optional[str] = None

    if not solver_ok:
        error_msg = (
            "ElmerSolver executable was not found. Set ELMER_SOLVER_PATH in backend/.env "
            "(e.g., ELMER_SOLVER_PATH=C:\\Program Files\\Elmer 26.2-Release\\bin\\ElmerSolver.exe) "
            "or add Elmer's bin directory to system PATH."
        )
    elif verify_execution:
        version_str = _probe_elmer_solver(solver_path)  # type: ignore[arg-type]
        if not version_str:
            solver_ok = False
            error_msg = (
                f"ElmerSolver was found at '{solver_path}' but failed to execute '--version'. "
                "Verify file permissions and Elmer runtime libraries."
            )

    if not grid_ok:
        grid_err = (
            "ElmerGrid executable was not found. Set ELMER_GRID_PATH in backend/.env "
            "or add Elmer's bin directory to system PATH."
        )
        error_msg = f"{error_msg} {grid_err}".strip() if error_msg else grid_err

    return ElmerConfig(
        solver_path=solver_path,
        grid_path=grid_path,
        gui_path=gui_path,
        solver_available=solver_ok,
        grid_available=grid_ok,
        gui_available=gui_ok,
        solver_version=version_str,
        error_message=error_msg,
    )


def require_elmer_config() -> ElmerConfig:
    cfg = detect_elmer_installation(verify_execution=True)
    if not cfg.solver_available or not cfg.grid_available:
        raise ElmerConfigurationError(
            cfg.error_message or "Elmer FEM installation is incomplete or misconfigured."
        )
    return cfg
