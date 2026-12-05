"""
AASHRAY Elmer FEM Thermal Simulation Engine.
"""

from .elmer_config import detect_elmer_installation, ElmerConfig
from .simulation_service import ThermalSimulationService

__all__ = [
    "detect_elmer_installation",
    "ElmerConfig",
    "ThermalSimulationService",
]
