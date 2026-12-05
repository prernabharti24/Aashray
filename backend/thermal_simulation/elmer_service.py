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
