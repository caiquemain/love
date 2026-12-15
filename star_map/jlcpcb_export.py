"""Exportação para fabricação e montagem PCBA (JLCPCB) + validação via kicad-cli."""

from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
from typing import Optional

from . import config
from .router import BoardLayout, PlacedComponent


def _nat_sort_key(designator: str) -> tuple[str, int, str]:
    m = re.match(r"^([A-Za-z]+)(\d+)(.*)$", designator)
    if not m:
        return (designator, 0, "")
    return (m.group(1), int(m.group(2)), m.group(3))


def run_kicad_drc(pcb_path: Path, report_path: Path) -> dict:
    """Executa KiCad 8 DRC completo (--severity-all) e retorna resumo estruturado."""
    if shutil.which("kicad-cli") is None:
        raise RuntimeError("kicad-cli não encontrado no PATH.")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "kicad-cli",
        "pcb",
        "drc",
        "--severity-all",
        "--format",
        "json",
        "--output",
        str(report_path),
        str(pcb_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not report_path.exists():
        raise RuntimeError(f"Falha ao executar kicad-cli pcb drc (code {res.returncode}): {res.stderr}")

    data = json.loads(report_path.read_text(encoding="utf-8"))
    violations = data.get("violations", [])
    unconnected = data.get("unconnected_items", [])
    errors = [v for v in violations if v.get("severity") == "error"]
    warnings = [v for v in violations if v.get("severity") == "warning"]
    type_counts = Counter(f"{v.get('severity')}:{v.get('type')}" for v in violations)

    return {
        "error_count": len(errors),
        "warning_count": len(warnings),
        "unconnected_count": len(unconnected),
        "violation_types": dict(type_counts),
        "errors": errors,
        "warnings": warnings,
        "unconnected": unconnected,
    }


def export_gerbers_and_zip(pcb_path: Path, zip_path: Path) -> list[str]:
    """Gera Gerbers + arquivos de furação Excellon via kicad-cli e compacta em gerbers.zip."""
    if shutil.which("kicad-cli") is None:
        raise RuntimeError("kicad-cli não encontrado no PATH.")

    zip_path.parent.mkdir(parents=True, exist_ok=True)
    layers = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"

    with tempfile.TemporaryDirectory(prefix="starmap_gerbers_") as tmp:
        tmp_dir = Path(tmp)
        gerber_cmd = [
            "kicad-cli",
            "pcb",
            "export",
            "gerbers",
            "--output",
            str(tmp_dir) + "/",
            "--layers",
            layers,
            "--use-drill-file-origin",
            str(pcb_path),
        ]
        res_g = subprocess.run(gerber_cmd, capture_output=True, text=True, check=False)
        if res_g.returncode != 0:
            raise RuntimeError(f"Erro ao exportar Gerbers: {res_g.stderr}")

        drill_cmd = [
            "kicad-cli",
            "pcb",
            "export",
            "drill",
            "--output",
            str(tmp_dir) + "/",
            "--format",
            "excellon",
            "--drill-origin",
            "plot",
            "--excellon-units",
            "mm",
            "--excellon-separate-th",
            str(pcb_path),
        ]
        res_d = subprocess.run(drill_cmd, capture_output=True, text=True, check=False)
        if res_d.returncode != 0:
            raise RuntimeError(f"Erro ao exportar furação Excellon: {res_d.stderr}")

        exported_files = sorted(p for p in tmp_dir.iterdir() if p.is_file())
        if not exported_files:
            raise RuntimeError("Nenhum arquivo Gerber ou drill foi gerado pelo kicad-cli.")

        archived: list[str] = []
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fpath in exported_files:
                zf.write(fpath, arcname=fpath.name)
                archived.append(fpath.name)
        return archived


def export_bom_csv(layout: BoardLayout, bom_path: Path) -> list[dict[str, str]]:
    """Gera BOM.csv no formato exato exigido pela JLCPCB PCBA."""
    bom_path.parent.mkdir(parents=True, exist_ok=True)
    grouped: dict[tuple[str, str, str], list[str]] = {}
    for comp in layout.components:
        key = (comp.part.comment, comp.part.footprint_bom, comp.part.lcsc)
        grouped.setdefault(key, []).append(comp.designator)

    rows: list[dict[str, str]] = []
    # Ordem legível: J1 primeiro, depois LEDs, depois resistores
    order_priority = {"C2681548": 0, "C23186": 1, "C424133": 2, "C21190": 3, "C21189": 4}
    for (comment, footprint, lcsc), desigs in sorted(
        grouped.items(), key=lambda kv: (order_priority.get(kv[0][2], 99), kv[0][2])
    ):
        desigs_sorted = sorted(desigs, key=_nat_sort_key)
        rows.append(
            {
                "Comment": comment,
                "Designator": ",".join(desigs_sorted),
                "Footprint": footprint,
                "LCSC Part #": lcsc,
            }
        )

    with bom_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Comment", "Designator", "Footprint", "LCSC Part #"])
        writer.writeheader()
        writer.writerows(rows)

    return rows


def _fmt_rot(rot_deg: float) -> str:
    val = round(rot_deg % 360.0, 2)
    if abs(val) < 1e-6 or abs(val - 360.0) < 1e-6:
        return "0"
    return f"{val:g}"


def _verify_cpl_against_kicad(cpl_rows: list[dict[str, str]], pcb_path: Path) -> dict[str, float]:
    """Confere coordenadas Mid X / Mid Y do CPL.csv contra o `kicad-cli pcb export pos`."""
    if shutil.which("kicad-cli") is None:
        return {"verified": 0, "max_delta_mm": 0.0}

    with tempfile.TemporaryDirectory(prefix="starmap_pos_") as tmp:
        pos_path = Path(tmp) / "kicad_back.pos.csv"
        cmd = [
            "kicad-cli",
            "pcb",
            "export",
            "pos",
            "--format",
            "csv",
            "--units",
            "mm",
            "--side",
            "back",
            "--use-drill-file-origin",
            "--output",
            str(pos_path),
            str(pcb_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not pos_path.exists():
            raise RuntimeError(f"Erro ao exportar posições via kicad-cli: {res.stderr}")

        kicad_pos: dict[str, tuple[float, float]] = {}
        with pos_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                ref = row["Ref"].strip()
                kicad_pos[ref] = (float(row["PosX"]), float(row["PosY"]))

        max_delta = 0.0
        for row in cpl_rows:
            desig = row["Designator"]
            if desig not in kicad_pos:
                raise RuntimeError(f"Componente {desig} ausente na saída `kicad-cli pcb export pos`!")
            mx = float(row["Mid X"].removesuffix("mm"))
            my = float(row["Mid Y"].removesuffix("mm"))
            kx, ky = kicad_pos[desig]
            delta = max(abs(mx - kx), abs(my - ky))
            max_delta = max(max_delta, delta)
            if delta > 0.01:
                raise RuntimeError(
                    f"Divergência de coordenada CPL em {desig}: calculado ({mx:.4f}, {my:.4f}) "
                    f"vs kicad-cli ({kx:.4f}, {ky:.4f})"
                )

        return {"verified": len(cpl_rows), "max_delta_mm": max_delta}


def export_cpl_csv(
    layout: BoardLayout,
    cpl_path: Path,
    pcb_path: Optional[Path] = None,
) -> dict:
    """Gera CPL.csv no padrão JLCPCB (Bottom SMT) e valida contra o kicad-cli."""
    cpl_path.parent.mkdir(parents=True, exist_ok=True)
    # Coordenadas em mm relativas ao aux_axis_origin (50, 150) => placa [0..100] x [0..100]
    offset_x = config.BOARD_CENTER_X - config.AUX_ORIGIN_X  # 50.0 mm
    offset_y = config.AUX_ORIGIN_Y - config.BOARD_CENTER_Y  # 50.0 mm

    rows: list[dict[str, str]] = []
    ordered: list[PlacedComponent] = sorted(layout.components, key=lambda c: _nat_sort_key(c.designator))
    for comp in ordered:
        mid_x = offset_x + comp.x_mm
        mid_y = offset_y - comp.y_mm
        # Conversão padrão KiCad Bottom -> JLCPCB Bottom CPL
        jlc_rot = (180.0 - comp.rot_deg + comp.part.cpl_rotation_offset) % 360.0
        rows.append(
            {
                "Designator": comp.designator,
                "Mid X": f"{mid_x:.4f}mm",
                "Mid Y": f"{mid_y:.4f}mm",
                "Layer": "Bottom",
                "Rotation": _fmt_rot(jlc_rot),
            }
        )

    with cpl_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        writer.writeheader()
        writer.writerows(rows)

    check = {"verified": 0, "max_delta_mm": 0.0}
    if pcb_path is not None and pcb_path.exists():
        check = _verify_cpl_against_kicad(rows, pcb_path)

    return {"rows": len(rows), "pos_check": check}
