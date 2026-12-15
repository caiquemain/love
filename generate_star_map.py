#!/usr/bin/env python3
"""Gerador completo da PCB artística Luminária Estelar (KiCad 8 + PCBA JLCPCB).

Uso rápido:
    python3 generate_star_map.py
    python3 generate_star_map.py --preview-only
"""

from __future__ import annotations

import argparse
from pathlib import Path

from star_map.astronomy import compute_sky_data, format_star_summary
from star_map.jlcpcb_export import (
    export_bom_csv,
    export_cpl_csv,
    export_gerbers_and_zip,
    run_kicad_drc,
)
from star_map.kicad_writer import write_kicad_pcb
from star_map.preview import render_previews
from star_map.router import route_board


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Gera placa KiCad 8, Gerbers/BOM/CPL para JLCPCB e prévias PNG do mapa estelar."
    )
    parser.add_argument("--output-dir", type=Path, default=Path("output"), help="Diretório de saída (padrão: output)")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Cache de dados astronômicos (padrão: data)")
    parser.add_argument(
        "--preview-only",
        action="store_true",
        help="Gera apenas preview_front.png e preview_back.png (iteração rápida)",
    )
    parser.add_argument(
        "--skip-kicad",
        action="store_true",
        help="Não executa kicad-cli (pula DRC e compactação de Gerbers)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    out_dir: Path = args.output_dir
    data_dir: Path = args.data_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    print("1/5 Calculando posições estelares e projeção estereográfica...")
    sky = compute_sky_data(data_dir)
    print(format_star_summary(sky))

    print("\n2/5 Posicionando componentes em B.Cu e roteando trilhas (0.30 mm / clearance >= 0.20 mm)...")
    layout = route_board(sky)
    print(
        f"Componentes: {len(layout.components)} (somente Bottom / B.Cu) | "
        f"Jumpers 0Ω: {layout.jumper_count} | "
        f"Segmentos: {len(layout.tracks)} ({layout.total_trace_length_mm:.2f} mm) | "
        f"Serigrafia traseira centrada em ({layout.plaque.cx:.1f}, {layout.plaque.cy:.1f}) mm"
    )

    front_png = out_dir / "preview_front.png"
    back_png = out_dir / "preview_back.png"
    print("\n3/5 Renderizando prévias PNG de alta resolução...")
    render_previews(sky, layout, front_png, back_png)
    print(f"Prévias salvas em: {front_png} e {back_png}")

    if args.preview_only:
        print("\nModo --preview-only concluído.")
        return 0

    pcb_path = out_dir / "star_map.kicad_pcb"
    print(f"\n4/5 Escrevendo {pcb_path} (KiCad 8)...")
    write_kicad_pcb(sky, layout, pcb_path)

    bom_path = out_dir / "BOM.csv"
    cpl_path = out_dir / "CPL.csv"
    bom_rows = export_bom_csv(layout, bom_path)
    print(f"BOM.csv gerado ({len(bom_rows)} linhas únicas): {bom_path}")

    if args.skip_kicad:
        cpl_info = export_cpl_csv(layout, cpl_path, pcb_path=None)
        print(f"CPL.csv gerado ({cpl_info['rows']} linhas): {cpl_path}")
        print("\nExecução concluída (--skip-kicad).")
        return 0

    print("\n5/5 Validando DRC e exportando pacote JLCPCB via kicad-cli...")
    drc_path = out_dir / "drc_report.json"
    drc = run_kicad_drc(pcb_path, drc_path)
    print(
        f"DRC KiCad 8: {drc['error_count']} erros, {drc['warning_count']} avisos, "
        f"{drc['unconnected_count']} redes desconectadas"
    )
    if drc["violation_types"]:
        print(f"Detalhes de violações/avisos: {drc['violation_types']}")

    zip_path = out_dir / "gerbers.zip"
    archived = export_gerbers_and_zip(pcb_path, zip_path)
    print(f"gerbers.zip gerado ({len(archived)} arquivos): {zip_path}")

    cpl_info = export_cpl_csv(layout, cpl_path, pcb_path=pcb_path)
    print(
        f"CPL.csv gerado ({cpl_info['rows']} componentes Bottom) | "
        f"Validação kicad-cli pos: {cpl_info['pos_check']['verified']} checados, "
        f"delta máx = {cpl_info['pos_check']['max_delta_mm']:.4f} mm"
    )

    if drc["error_count"] > 0 or drc["unconnected_count"] > 0:
        print("\nATENÇÃO: Foram detectados erros ou itens desconectados no DRC! Verifique output/drc_report.json.")
        return 1

    print("\nPipeline concluído com sucesso! Placa pronta para fabricação e montagem na JLCPCB.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
