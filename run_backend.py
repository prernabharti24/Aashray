import os
import subprocess
import sys

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_PYTHON = os.path.join(ROOT_DIR, "venv", "Scripts", "python.exe")

# Ensure this launcher always runs with the project's existing virtual environment
if os.path.isfile(VENV_PYTHON):
    _current_exe = os.path.normcase(os.path.abspath(sys.executable))
    _venv_exe = os.path.normcase(os.path.abspath(VENV_PYTHON))
    if _current_exe != _venv_exe and os.environ.get("AASHRAY_VENV_REEXEC") != "1":
        _env = os.environ.copy()
        _env["AASHRAY_VENV_REEXEC"] = "1"
        raise SystemExit(subprocess.call([VENV_PYTHON, os.path.abspath(__file__), *sys.argv[1:]], env=_env))

# Ensure backend package can be imported regardless of working directory
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")


def _disable_sqlalchemy_cext_dlls():
    """
    Windows Application Control can block SQLAlchemy Cython .pyd extensions.
    Rename any blocked .pyd extension files inside the active environment so
    SQLAlchemy falls back to pure Python cleanly.
    """
    import glob
    import importlib.util

    spec = importlib.util.find_spec("sqlalchemy")
    if not spec or not spec.origin:
        return
    sa_root = os.path.dirname(spec.origin)
    for pyd in glob.glob(os.path.join(sa_root, "**", "*.pyd"), recursive=True):
        blocked_name = pyd + ".blocked"
        if not os.path.exists(blocked_name):
            try:
                os.rename(pyd, blocked_name)
            except OSError:
                pass


_disable_sqlalchemy_cext_dlls()

import uvicorn  # noqa: E402
from backend.main import app  # noqa: E402


if __name__ == "__main__":
    host = os.getenv("AASHRAY_HOST", "127.0.0.1")
    port = int(os.getenv("AASHRAY_PORT", "8000"))

    print("========================================================")
    print("AASHRAY: Mitti Se Mausam Tak")
    print("FastAPI MySQL + Elmer FEM Thermal Simulation Server")
    print(f"Python: {sys.executable}")
    print(f"API documentation: http://localhost:{port}/docs")
    print("========================================================")
    uvicorn.run(app, host=host, port=port, reload=False)
