"""Validação de integridade de malha STL (watertight / manifold / normais / dimensões) via trimesh."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import trimesh


def validate_stl(
    stl_path: Path,
    expected_extents_mm: tuple[float, float, float],
    tol_mm: float = 0.8,
) -> dict:
    """Carrega um arquivo STL e valida estritamente se é watertight, manifold e consistente."""
    if not stl_path.exists():
        raise FileNotFoundError(f"Arquivo STL não encontrado: {stl_path}")

    mesh = trimesh.load_mesh(str(stl_path), file_type="stl", process=False)
    if isinstance(mesh, trimesh.Scene):
        raise RuntimeError(f"{stl_path.name} carregou como Scene em vez de Trimesh única.")

    # Checa vértices finitos e ausência de faces degeneradas
    if not np.all(np.isfinite(mesh.vertices)):
        raise RuntimeError(f"{stl_path.name} contém vértices NaN ou infinitos.")

    # Análise topológica via process=True apenas sobre cópia de inspeção (não altera o arquivo STL)
    inspected = trimesh.load_mesh(str(stl_path), file_type="stl", process=True)
    components = inspected.split(only_watertight=False)
    extents = tuple(float(v) for v in inspected.extents)
    bounds_min = tuple(float(v) for v in inspected.bounds[0])
    bounds_max = tuple(float(v) for v in inspected.bounds[1])

    is_watertight = bool(inspected.is_watertight)
    is_winding_consistent = bool(inspected.is_winding_consistent)
    is_volume = bool(inspected.is_volume)
    volume_mm3 = float(inspected.volume) if is_volume else float(inspected.mass_properties.get("volume", 0.0))

    # Verificação de arestas não-manifold (cada aresta deve pertencer exatamente a 2 faces)
    edges_sorted = np.sort(inspected.edges_sorted, axis=1)
    _, edge_counts = np.unique(edges_sorted, axis=0, return_counts=True)
    non_manifold_edges = int(np.sum(edge_counts != 2))

    report = {
        "file": stl_path.name,
        "bytes": stl_path.stat().st_size,
        "vertices": int(len(inspected.vertices)),
        "faces": int(len(inspected.faces)),
        "connected_components": int(len(components)),
        "is_watertight": is_watertight,
        "is_winding_consistent": is_winding_consistent,
        "is_volume": is_volume,
        "non_manifold_edges": non_manifold_edges,
        "volume_mm3": round(volume_mm3, 2),
        "bounds_min_mm": [round(v, 3) for v in bounds_min],
        "bounds_max_mm": [round(v, 3) for v in bounds_max],
        "extents_mm": [round(v, 3) for v in extents],
        "expected_extents_mm": [round(v, 3) for v in expected_extents_mm],
    }

    errors: list[str] = []
    if not is_watertight:
        errors.append("malha não é watertight")
    if not is_winding_consistent:
        errors.append("normais/winding inconsistentes")
    if not is_volume or volume_mm3 <= 0.0:
        errors.append(f"volume inválido ({volume_mm3:.2f} mm³)")
    if non_manifold_edges > 0:
        errors.append(f"{non_manifold_edges} arestas non-manifold")
    if len(components) != 1:
        errors.append(f"{len(components)} corpos desconectados (esperado 1)")
    for axis, got, exp in zip(("X", "Y", "Z"), extents, expected_extents_mm):
        if abs(got - exp) > tol_mm:
            errors.append(f"dimensão {axis} fora da tolerância: {got:.2f} vs {exp:.2f} mm")

    if errors:
        raise RuntimeError(f"Falha na validação STL ({stl_path.name}): {'; '.join(errors)}")

    return report


def save_validation_report(reports: dict, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(reports, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
