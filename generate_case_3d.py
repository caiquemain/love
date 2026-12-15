#!/usr/bin/env python3
"""Gerador paramétrico 3D (CadQuery / STL) para a caixa de música e porta-anéis estilo astrolábio.

Uso:
    python3 generate_case_3d.py
    python3 generate_case_3d.py --skip-render
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cadquery as cq

from case_3d import config
from case_3d.geometry import (
    build_base,
    build_bezel,
    build_bottom_cover,
    build_lid,
    verify_kinematics,
)
from case_3d.render import render_case_preview
from case_3d.validate import save_validation_report, validate_stl


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Gera os modelos .stl watertight e prévia 3D da caixa porta-anéis estilo astrolábio."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output/3d_case"),
        help="Pasta de saída dos arquivos .stl e prévia (padrão: output/3d_case)",
    )
    parser.add_argument(
        "--pcb-preview",
        type=Path,
        default=Path("output/preview_front.png"),
        help="Imagem frontal da PCB usada para texturizar o encaixe na renderização 3D",
    )
    parser.add_argument(
        "--skip-render",
        action="store_true",
        help="Gera apenas os arquivos .stl e relatório de validação sem renderizar o PNG",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    out_dir: Path = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    print("1/4 Construindo sólidos B-Rep paramétricos estilo astrolábio via CadQuery...")
    lid = build_lid()
    bezel = build_bezel()
    base = build_base()
    cover = build_bottom_cover()

    print("2/4 Validando cinemática da dobradiça (0°..100°), bezel interno e encaixe da PCB invertida...")
    kin = verify_kinematics(lid, bezel, base, cover)
    print(
        f"    Interferência tampa/base: {kin['cover_base_interference_mm3']} mm³ | "
        f"bezel/tampa: {kin['bezel_lid_interference_mm3']} mm³ | "
        f"PCB/tampa: {kin['pcb_lid_interference_mm3']} mm³ | "
        f"PCB/bezel: {kin['pcb_bezel_interference_mm3']} mm³"
    )
    print(f"    Varredura dobradiça (batente 100°): {kin['hinge_sweep_mm3']}")

    print("3/4 Exportando malhas .stl binárias e validando integridade watertight/manifold...")
    y_span_hinge = config.OUTER_APOTHEM + config.HINGE_Y_PIN + config.HINGE_KNUCKLE_R
    y_span_lid_hinge = config.OUTER_APOTHEM + config.HINGE_Y_PIN + 5.15
    exports = [
        (
            "lid_pcb_holder.stl",
            lid,
            (config.OUTER_DIAM, y_span_lid_hinge, config.LID_HEIGHT + config.HINGE_KNUCKLE_R),
        ),
        (
            "lid_bezel_ring.stl",
            bezel,
            (config.BEZEL_OD, config.BEZEL_OD, config.BEZEL_HEIGHT),
        ),
        (
            "base_ring_box.stl",
            base,
            (config.OUTER_DIAM, y_span_hinge, config.BASE_HEIGHT + config.HINGE_KNUCKLE_R),
        ),
        (
            "bottom_cover.stl",
            cover,
            (config.COVER_DIAM, config.COVER_DIAM, config.COVER_THICKNESS),
        ),
    ]

    validation_results: dict[str, object] = {"kinematics": kin, "meshes": {}}
    for filename, wp, expected_dims in exports:
        stl_path = out_dir / filename
        cq.exporters.export(wp, str(stl_path), exportType="STL", tolerance=0.02, angularTolerance=0.1)
        rep = validate_stl(stl_path, expected_dims, tol_mm=0.8)
        validation_results["meshes"][filename] = rep
        print(
            f"    {filename:<20} | {rep['faces']:>6} faces | "
            f"extents={rep['extents_mm']} mm | "
            f"vol={rep['volume_mm3']:.1f} mm³ | "
            f"watertight={rep['is_watertight']} | non_manifold={rep['non_manifold_edges']}"
        )

    report_path = out_dir / "mesh_validation.json"
    save_validation_report(validation_results, report_path)
    print(f"    Relatório salvo em: {report_path}")

    if not args.skip_render:
        preview_png = out_dir / "preview_case_3d.png"
        print("4/4 Renderizando prévia 3D offscreen (preview_case_3d.png)...")
        render_case_preview(out_dir, args.pcb_preview, preview_png)
        print(f"    Prévia 3D salva em: {preview_png}")

    print("\nConcluído! Modelos prontos para impressão 3D SLA/MJF na JLCPCB em output/3d_case/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
