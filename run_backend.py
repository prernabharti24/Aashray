import os
import sys

# Ensure backend package can be imported regardless of execution directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

# ─── Fix: Windows Application Control blocks SQLAlchemy Cython .pyd DLL files.
# Rename any blocked .pyd extension files so SQLAlchemy falls back to pure
# Python equivalents automatically. This is a one-time, non-destructive fix.
def _disable_sqlalchemy_cext_dlls():
    import glob, importlib.util
    spec = importlib.util.find_spec("sqlalchemy")
    if not spec or not spec.origin:
        return
    sa_root = os.path.dirname(spec.origin)
    for pyd in glob.glob(os.path.join(sa_root, "**", "*.pyd"), recursive=True):
        blocked_name = pyd + ".blocked"
        if not os.path.exists(blocked_name):
            try:
                os.rename(pyd, blocked_name)
            except Exception:
                pass

_disable_sqlalchemy_cext_dlls()

import uvicorn

if __name__ == "__main__":
    print("========================================================")
    print("AASHRAY: Mitti Se Mausam Tak")
    print("FastAPI MySQL-Only Physics Simulation Server (SIH26051 DRDO)")
    print("API documentation: http://localhost:8000/docs")
    print("========================================================")
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
