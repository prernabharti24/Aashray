from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from ..material_service import validate_material_for_simulation
from .simulation_models import ThermalLayerInput


class MaterialDataUnavailableError(ValueError):
    """Raised when a selected material lacks verified thermal properties."""
    def __init__(self, message: str, missing_properties: Optional[List[Dict[str, str]]] = None):
        super().__init__(message)
        self.missing_properties = missing_properties or []


@dataclass
class ResolvedThermalLayer:
    name: str
    material_id: str
    material_family: str
    thickness_m: float
    conductivity_w_mk: float
    density_kg_m3: float
    specific_heat_j_kgk: float
    solar_absorptance: float
    thermal_absorptance: float
    verification_status: str

    @property
    def r_value(self) -> float:
        return self.thickness_m / max(1e-6, self.conductivity_w_mk)


@dataclass
class ResolvedShelterMaterials:
    wall_layers: List[ResolvedThermalLayer]
    roof_layers: List[ResolvedThermalLayer]
    floor_layer: ResolvedThermalLayer
    glazing_u_value: float
    glazing_shgc: float
    glazing_name: str
    glazing_id: str
    insulation_id: str
    insulation_name: str

    @property
    def wall_total_thickness(self) -> float:
        return sum(l.thickness_m for l in self.wall_layers)

    @property
    def roof_total_thickness(self) -> float:
        return sum(l.thickness_m for l in self.roof_layers)


def _lookup_material(materials_db: Dict[str, Any], group_key: str, mat_id: str) -> Optional[Dict[str, Any]]:
    return next((m for m in materials_db.get(group_key, []) if m.get("id") == mat_id), None)


def _build_layer_from_dict(
    mat: Dict[str, Any],
    thickness_override: Optional[float] = None,
    default_alpha: float = 0.65,
) -> ResolvedThermalLayer:
    thickness = float(thickness_override if thickness_override is not None else mat["thickness_m"])
    return ResolvedThermalLayer(
        name=str(mat["name"]),
        material_id=str(mat["id"]),
        material_family=str(mat.get("material_family") or mat.get("category") or "Building Material"),
        thickness_m=thickness,
        conductivity_w_mk=float(mat["conductivity_w_mk"]),
        density_kg_m3=float(mat["density_kg_m3"]),
        specific_heat_j_kgk=float(mat["specific_heat_j_kgk"]),
        solar_absorptance=float(mat.get("solar_absorptance") if mat.get("solar_absorptance") is not None else default_alpha),
        thermal_absorptance=float(mat.get("thermal_absorptance") if mat.get("thermal_absorptance") is not None else (mat.get("emissivity") if mat.get("emissivity") is not None else 0.90)),
        verification_status=str(mat.get("verification_status") or "verified"),
    )


def _resolve_extra_layer(
    layer_in: ThermalLayerInput,
    materials_db: Dict[str, Any],
) -> ResolvedThermalLayer:
    if layer_in.material_id:
        for grp in ("wall_materials", "roof_materials", "insulation_materials"):
            found = _lookup_material(materials_db, grp, layer_in.material_id)
            if found:
                issues = validate_material_for_simulation(found, grp.split("_")[0])
                if issues:
                    raise MaterialDataUnavailableError(
                        "; ".join(i["reason"] for i in issues),
                        missing_properties=issues,
                    )
                return _build_layer_from_dict(found, thickness_override=layer_in.thickness_m)

    if layer_in.conductivity_w_mk is None or layer_in.density_kg_m3 is None or layer_in.specific_heat_j_kgk is None:
        raise MaterialDataUnavailableError(
            f"Custom layer '{layer_in.name}' requires conductivity_w_mk, density_kg_m3, and specific_heat_j_kgk."
        )
    return ResolvedThermalLayer(
        name=layer_in.name,
        material_id=layer_in.material_id or "custom_layer",
        material_family="Custom Layer",
        thickness_m=float(layer_in.thickness_m),
        conductivity_w_mk=float(layer_in.conductivity_w_mk),
        density_kg_m3=float(layer_in.density_kg_m3),
        specific_heat_j_kgk=float(layer_in.specific_heat_j_kgk),
        solar_absorptance=0.65,
        thermal_absorptance=0.90,
        verification_status="user_verified",
    )


def resolve_shelter_materials(
    design: Any,
    materials_db: Dict[str, Any],
    wall_thickness_override: Optional[float] = None,
    roof_thickness_override: Optional[float] = None,
    insulation_thickness_override: Optional[float] = None,
    extra_wall_layers: Optional[List[ThermalLayerInput]] = None,
    extra_roof_layers: Optional[List[ThermalLayerInput]] = None,
) -> ResolvedShelterMaterials:
    """
    Resolves verified materials from AASHRAY's database into Elmer-ready physical layers.
    Raises MaterialDataUnavailableError if any selected material or core property is missing/unverified.
    """
    wall_mat = _lookup_material(materials_db, "wall_materials", design.wall_material_id)
    roof_mat = _lookup_material(materials_db, "roof_materials", design.roof_material_id)
    insul_mat = _lookup_material(materials_db, "insulation_materials", design.insulation_id)
    glazing = _lookup_material(materials_db, "glazing_types", design.glazing_id)

    issues = (
        validate_material_for_simulation(wall_mat, "wall")
        + validate_material_for_simulation(roof_mat, "roof")
        + validate_material_for_simulation(insul_mat, "insulation")
        + validate_material_for_simulation(glazing, "glazing")
    )
    if issues:
        raise MaterialDataUnavailableError(
            "Cannot execute Elmer FEM simulation with unverified/unavailable material properties: "
            + "; ".join(i["reason"] for i in issues),
            missing_properties=issues,
        )

    assert wall_mat and roof_mat and insul_mat and glazing

    wall_layers: List[ResolvedThermalLayer] = [
        _build_layer_from_dict(wall_mat, thickness_override=wall_thickness_override, default_alpha=0.65)
    ]
    roof_layers: List[ResolvedThermalLayer] = [
        _build_layer_from_dict(roof_mat, thickness_override=roof_thickness_override, default_alpha=0.70)
    ]

    # Add insulation layer to wall and roof if insulation is selected and thickness > 0
    insul_thick = (
        insulation_thickness_override
        if insulation_thickness_override is not None
        else float(insul_mat.get("thickness_m") or 0.0)
    )
    if insul_mat.get("id") != "none" and insul_thick > 0:
        insul_layer = _build_layer_from_dict(insul_mat, thickness_override=insul_thick, default_alpha=0.60)
        wall_layers.append(insul_layer)
        roof_layers.append(insul_layer)

    if extra_wall_layers:
        for el in extra_wall_layers:
            wall_layers.append(_resolve_extra_layer(el, materials_db))
    if extra_roof_layers:
        for el in extra_roof_layers:
            roof_layers.append(_resolve_extra_layer(el, materials_db))

    # Ground floor plinth slab (M25 concrete slab reference from BEE ECBC / IS 456)
    floor_ref = _lookup_material(materials_db, "roof_materials", "rcc_concrete")
    if floor_ref:
        floor_layer = _build_layer_from_dict(floor_ref, thickness_override=0.15, default_alpha=0.65)
        floor_layer.name = "Ground Concrete Plinth Slab (150mm)"
    else:
        floor_layer = ResolvedThermalLayer(
            name="Ground Concrete Plinth Slab (150mm)",
            material_id="rcc_concrete",
            material_family="RCC Concrete",
            thickness_m=0.15,
            conductivity_w_mk=1.58,
            density_kg_m3=2400.0,
            specific_heat_j_kgk=880.0,
            solar_absorptance=0.68,
            thermal_absorptance=0.90,
            verification_status="verified",
        )

    return ResolvedShelterMaterials(
        wall_layers=wall_layers,
        roof_layers=roof_layers,
        floor_layer=floor_layer,
        glazing_u_value=float(glazing["u_value"]),
        glazing_shgc=float(glazing["shgc"]),
        glazing_name=str(glazing["name"]),
        glazing_id=str(glazing["id"]),
        insulation_id=str(insul_mat["id"]),
        insulation_name=str(insul_mat["name"]),
    )
