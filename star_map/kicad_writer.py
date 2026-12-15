"""Gerador do arquivo KiCad 8 (.kicad_pcb) em formato S-expression nativo."""

from __future__ import annotations

import math
import uuid
from pathlib import Path

from . import config
from .astronomy import SkyData
from .router import BoardLayout, PlacedComponent


def _uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"star-map-pcb:{seed}"))


def _kb(x_mm: float, y_mm: float) -> tuple[float, float]:
    """Converte coordenadas locais centradas em (0, 0) para coordenadas da placa no KiCad."""
    return config.BOARD_CENTER_X + x_mm, config.BOARD_CENTER_Y + y_mm


def _sky_xy(radius_mm: float, az_deg: float) -> tuple[float, float]:
    """Coordenada local no plano do céu (N=cima, L=esquerda, S=baixo, O=direita)."""
    az = math.radians(az_deg)
    return -radius_mm * math.sin(az), -radius_mm * math.cos(az)


def _fmt_layers(layers: tuple[str, ...]) -> str:
    return " ".join(f'"{layer}"' for layer in layers)


def _gr_line(
    lines: list[str],
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    width: float,
    layer: str,
    seed: str,
) -> None:
    kx1, ky1 = _kb(x1, y1)
    kx2, ky2 = _kb(x2, y2)
    lines.append(
        f'  (gr_line (start {kx1:.4f} {ky1:.4f}) (end {kx2:.4f} {ky2:.4f}) '
        f'(stroke (width {width:.3f}) (type solid)) (layer "{layer}") (uuid "{_uuid(seed)}"))'
    )


def _gr_arc_az(
    lines: list[str],
    radius_mm: float,
    az_start: float,
    az_mid: float,
    az_end: float,
    width: float,
    layer: str,
    seed: str,
) -> None:
    sx, sy = _kb(*_sky_xy(radius_mm, az_start))
    mx, my = _kb(*_sky_xy(radius_mm, az_mid))
    ex, ey = _kb(*_sky_xy(radius_mm, az_end))
    lines.append(
        f'  (gr_arc (start {sx:.4f} {sy:.4f}) (mid {mx:.4f} {my:.4f}) (end {ex:.4f} {ey:.4f}) '
        f'(stroke (width {width:.3f}) (type solid)) (layer "{layer}") (uuid "{_uuid(seed)}"))'
    )


def _emit_front_aesthetics(lines: list[str], sky: SkyData) -> None:
    """Camadas frontais F.Cu + F.Mask (ouro ENIG) e F.SilkS (anel graduado)."""
    # 1. Contorno circular da placa (100 mm Ø) em Edge.Cuts
    cx, cy = _kb(0.0, 0.0)
    lines.append(
        f'  (gr_circle (center {cx:.4f} {cy:.4f}) (end {cx + config.BOARD_RADIUS_MM:.4f} {cy:.4f}) '
        f'(stroke (width 0.100) (type solid)) (fill none) (layer "Edge.Cuts") (uuid "{_uuid("edge_cuts")}"))'
    )

    # 2. Círculo completo do horizonte (92 mm Ø, r=46 mm) em F.Cu + F.Mask (conector USB-C 100% SMD)
    for layer in ("F.Cu", "F.Mask"):
        lines.append(
            f'  (gr_circle (center {cx:.4f} {cy:.4f}) (end {cx + config.SKY_RADIUS_MM:.4f} {cy:.4f}) '
            f'(stroke (width {config.HORIZON_RING_WIDTH_MM:.3f}) (type solid)) (fill none) (layer "{layer}") '
            f'(uuid "{_uuid(f"horizon_{layer}")}"))'
        )

    # 3. Linhas de constelações expostas em ouro ENIG (0.25 mm em F.Cu + F.Mask)
    for idx, seg in enumerate(sky.constellation_segments):
        for layer in ("F.Cu", "F.Mask"):
            _gr_line(
                lines,
                seg.x1,
                seg.y1,
                seg.x2,
                seg.y2,
                width=config.CONSTELLATION_TRACK_WIDTH_MM,
                layer=layer,
                seed=f"const_{idx}_{layer}",
            )

    # 4. Estrelas não-iluminadas expostas em ouro ENIG (F.Cu + F.Mask, 0.40..1.10 mm Ø)
    stroke_w = 0.05
    for idx, star in enumerate(sky.non_led_stars):
        sx, sy = _kb(star.x_mm, star.y_mm)
        outer_r = star.diam_mm / 2.0
        # No KiCad, o raio preenchido inclui metade do stroke quando fill=solid
        r_draw = max(0.04, outer_r - stroke_w / 2.0)
        for layer in ("F.Cu", "F.Mask"):
            lines.append(
                f'  (gr_circle (center {sx:.4f} {sy:.4f}) (end {sx + r_draw:.4f} {sy:.4f}) '
                f'(stroke (width {stroke_w:.3f}) (type solid)) (fill solid) (layer "{layer}") '
                f'(uuid "{_uuid(f"star_{star.hip}_{idx}_{layer}")}"))'
            )

    # 5. Anel graduado frontal em F.SilkS (94 mm a 97 mm Ø -> r = 47.0..48.5 mm)
    # 4 arcos simétricos deixando janelas de ±9° nos pontos cardeais (N, L, S, O).
    quadrants = (
        (9.0, 45.0, 81.0),
        (99.0, 135.0, 171.0),
        (189.0, 225.0, 261.0),
        (279.0, 315.0, 351.0),
    )
    for q_idx, (a0, amid, a1) in enumerate(quadrants):
        _gr_arc_az(
            lines,
            radius_mm=config.AZIMUTH_RING_INNER_R,
            az_start=a0,
            az_mid=amid,
            az_end=a1,
            width=0.15,
            layer="F.SilkS",
            seed=f"az_inner_{q_idx}",
        )
        _gr_arc_az(
            lines,
            radius_mm=config.AZIMUTH_RING_OUTER_R,
            az_start=a0,
            az_mid=amid,
            az_end=a1,
            width=0.15,
            layer="F.SilkS",
            seed=f"az_outer_{q_idx}",
        )

    # Ticks de graduação a cada 5° (pulando janelas cardeais)
    degree_label_angles = {30, 60, 120, 150, 210, 240, 300, 330}
    for deg in range(0, 360, 5):
        mod90 = deg % 90
        if mod90 < 10 or mod90 > 80:
            continue
        if deg in degree_label_angles:
            # Pequenas marcas internas e externas liberando espaço para o número do ângulo
            x0, y0 = _sky_xy(46.60, float(deg))
            x1, y1 = _sky_xy(config.AZIMUTH_RING_INNER_R, float(deg))
            _gr_line(lines, x0, y0, x1, y1, width=0.16, layer="F.SilkS", seed=f"tick_in_{deg}")
            x2, y2 = _sky_xy(config.AZIMUTH_RING_OUTER_R, float(deg))
            x3, y3 = _sky_xy(48.92, float(deg))
            _gr_line(lines, x2, y2, x3, y3, width=0.16, layer="F.SilkS", seed=f"tick_out_{deg}")

            lx, ly = _kb(*_sky_xy(47.75, float(deg)))
            rot = float(deg if (deg < 90 or deg > 270) else (deg + 180) % 360)
            lines.append(
                f'  (gr_text "{deg}°" (at {lx:.4f} {ly:.4f} {rot:.1f}) (layer "F.SilkS") '
                f'(uuid "{_uuid(f"deg_lbl_{deg}")}")\n'
                f'    (effects (font (size 0.82 0.82) (thickness 0.15)))\n'
                f'  )'
            )
        elif deg % 15 == 0:
            x0, y0 = _sky_xy(46.72, float(deg))
            x1, y1 = _sky_xy(48.72, float(deg))
            _gr_line(lines, x0, y0, x1, y1, width=0.16, layer="F.SilkS", seed=f"tick_med_{deg}")
        else:
            x0, y0 = _sky_xy(config.AZIMUTH_RING_INNER_R, float(deg))
            x1, y1 = _sky_xy(47.65, float(deg))
            _gr_line(lines, x0, y0, x1, y1, width=0.12, layer="F.SilkS", seed=f"tick_min_{deg}")

    # Pontos cardeais N (0°), L (90°), S (180°), O (270°)
    cardinals = (
        ("N", 0.0),
        ("L", 90.0),
        ("S", 180.0),
        ("O", 270.0),
    )
    for label, az in cardinals:
        kx, ky = _kb(*_sky_xy(47.75, az))
        lines.append(
            f'  (gr_text "{label}" (at {kx:.4f} {ky:.4f} 0) (layer "F.SilkS") '
            f'(uuid "{_uuid(f"card_{label}")}")\n'
            f'    (effects (font (size 1.45 1.45) (thickness 0.24)))\n'
            f'  )'
        )


def _fp_line(lines: list[str], x1: float, y1: float, x2: float, y2: float, width: float, layer: str, seed: str) -> None:
    lines.append(
        f'    (fp_line (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f})\n'
        f'      (stroke (width {width:.3f}) (type solid)) (layer "{layer}") (uuid "{_uuid(seed)}"))'
    )


def _fp_rect(lines: list[str], x1: float, y1: float, x2: float, y2: float, width: float, layer: str, seed: str) -> None:
    lines.append(
        f'    (fp_rect (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f})\n'
        f'      (stroke (width {width:.3f}) (type solid)) (fill none) (layer "{layer}") (uuid "{_uuid(seed)}"))'
    )


def _emit_footprint(lines: list[str], comp: PlacedComponent, nets: dict[str, int]) -> None:
    """Emite footprint individual montado na camada B.Cu."""
    bare_fp = comp.part.footprint_kicad.split(":")[-1]
    kx, ky = _kb(comp.x_mm, comp.y_mm)

    lines.append(f'  (footprint "{bare_fp}"')
    lines.append(f'    (layer "{comp.layer}")')
    lines.append(f'    (uuid "{_uuid(f"fp_{comp.designator}")}")')
    lines.append(f'    (at {kx:.4f} {ky:.4f} {comp.rot_deg:.2f})')
    lines.append('    (attr smd)')

    # Propriedades KiCad 8: Reference oculto em B.Fab (mantém B.SilkS 100% limpa; preservado em BOM/CPL)
    lines.append(
        f'    (property "Reference" "{comp.designator}" (at 0 0 0) '
        f'(layer "B.Fab") (hide yes) (uuid "{_uuid(f"ref_{comp.designator}")}")\n'
        f'      (effects (font (size 0.82 0.82) (thickness 0.15)) (justify mirror))\n'
        f'    )'
    )
    lines.append(
        f'    (property "Value" "{comp.value}" (at 0 0 0) (layer "B.Fab") (hide yes) '
        f'(uuid "{_uuid(f"val_{comp.designator}")}")\n'
        f'      (effects (font (size 0.7 0.7) (thickness 0.12)) (justify mirror))\n'
        f'    )'
    )
    lines.append(
        f'    (property "Footprint" "{comp.part.footprint_kicad}" (at 0 0 0) (layer "B.Fab") (hide yes) '
        f'(uuid "{_uuid(f"fprop_{comp.designator}")}")\n'
        f'      (effects (font (size 0.7 0.7) (thickness 0.12)) (justify mirror))\n'
        f'    )'
    )
    lines.append(
        f'    (property "LCSC" "{comp.part.lcsc}" (at 0 0 0) (layer "B.Fab") (hide yes) '
        f'(uuid "{_uuid(f"lcsc_{comp.designator}")}")\n'
        f'      (effects (font (size 0.7 0.7) (thickness 0.12)) (justify mirror))\n'
        f'    )'
    )

    # Courtyard e serigrafia de corpo sem tocar abertura de máscara (evita silk_over_copper)
    if comp.designator == "J1":
        _fp_rect(lines, -6.65, -4.70, 6.65, 2.75, 0.05, "B.CrtYd", f"cy_{comp.designator}")
        # Contorno mínimo B.SilkS longe dos 10 pads SMD e dentro da borda circular Edge.Cuts
        _fp_line(lines, -4.65, -0.80, -4.65, 0.95, 0.15, "B.SilkS", "j1_s1")
        _fp_line(lines, 4.65, -0.80, 4.65, 0.95, 0.15, "B.SilkS", "j1_s2")
        _fp_line(lines, -4.05, 2.75, -3.45, 2.75, 0.15, "B.SilkS", "j1_s3")
        _fp_line(lines, 3.45, 2.75, 4.05, 2.75, 0.15, "B.SilkS", "j1_s4")
        _fp_rect(lines, -4.50, -4.625, 4.50, 2.206, 0.10, "B.Fab", "j1_fab")
    elif bare_fp.startswith("LED_1206"):
        hw, hh = comp.courtyard_w / 2.0, comp.courtyard_h / 2.0
        _fp_rect(lines, -hw, -hh, hw, hh, 0.05, "B.CrtYd", f"cy_{comp.designator}")
        # Colchete em U indicando Cátodo (-) no pad 1 (-X) e barra curta no Ânodo (+X)
        _fp_line(lines, -2.45, -1.15, -2.45, 1.15, 0.15, "B.SilkS", f"led_k1_{comp.designator}")
        _fp_line(lines, -2.45, -1.15, -1.25, -1.15, 0.15, "B.SilkS", f"led_k2_{comp.designator}")
        _fp_line(lines, -2.45, 1.15, -1.25, 1.15, 0.15, "B.SilkS", f"led_k3_{comp.designator}")
        _fp_line(lines, 2.45, -0.55, 2.45, 0.55, 0.15, "B.SilkS", f"led_a1_{comp.designator}")
        _fp_rect(lines, -1.60, -0.80, 1.60, 0.80, 0.10, "B.Fab", f"fab_{comp.designator}")
    else:
        hw, hh = comp.courtyard_w / 2.0, comp.courtyard_h / 2.0
        _fp_rect(lines, -hw, -hh, hw, hh, 0.05, "B.CrtYd", f"cy_{comp.designator}")
        _fp_line(lines, -0.22, -0.66, 0.22, -0.66, 0.15, "B.SilkS", f"rs1_{comp.designator}")
        _fp_line(lines, -0.22, 0.66, 0.22, 0.66, 0.15, "B.SilkS", f"rs2_{comp.designator}")
        _fp_rect(lines, -0.80, -0.40, 0.80, 0.40, 0.10, "B.Fab", f"fab_{comp.designator}")

    # Emite todos os pads com geometria exata
    for p_idx, pad in enumerate(comp.pads):
        net_id = nets.get(pad.net, 0)
        net_expr = f'(net {net_id} "{pad.net}") ' if pad.net else ""
        if pad.pad_type == "thru_hole":
            if abs(pad.drill_x - pad.drill_y) < 1e-4:
                drill_expr = f"(drill {pad.drill_x:.3f}) "
            else:
                drill_expr = f"(drill oval {pad.drill_x:.3f} {pad.drill_y:.3f}) "
        else:
            drill_expr = ""
        rr_expr = "(roundrect_rratio 0.25) " if pad.shape == "roundrect" else ""
        layers_str = _fmt_layers(pad.layers)
        lines.append(
            f'    (pad "{pad.name}" {pad.pad_type} {pad.shape} '
            f'(at {pad.local_x:.4f} {pad.local_y:.4f} {pad.rot_deg:.2f}) '
            f'(size {pad.size_x:.4f} {pad.size_y:.4f}) '
            f'{drill_expr}{rr_expr}(layers {layers_str}) '
            f'{net_expr}(uuid "{_uuid(f"pad_{comp.designator}_{p_idx}")}"))'
        )

    lines.append("  )")


def _emit_back_silkscreen_plaque(lines: list[str], layout: BoardLayout) -> None:
    """Serigrafia traseira em fonte monoespaçada com coordenadas, timestamp ISO e bloco de código."""
    px, py = _kb(layout.plaque.cx, layout.plaque.cy)
    rule_hw = min(26.5, layout.plaque.width / 2.0 - 0.5)

    # Moldura minimalista horizontal acima e abaixo do bloco de código
    _gr_line(
        lines,
        layout.plaque.cx - rule_hw,
        layout.plaque.cy - 4.2,
        layout.plaque.cx + rule_hw,
        layout.plaque.cy - 4.2,
        width=0.15,
        layer="B.SilkS",
        seed="plaque_rule_top",
    )
    _gr_line(
        lines,
        layout.plaque.cx - rule_hw,
        layout.plaque.cy + 4.2,
        layout.plaque.cx + rule_hw,
        layout.plaque.cy + 4.2,
        width=0.15,
        layer="B.SilkS",
        seed="plaque_rule_bot",
    )

    coords_escaped = config.BACK_COORDS.replace('"', '\\"')
    ts_escaped = config.BACK_TIMESTAMP.replace('"', '\\"')
    code_escaped = config.BACK_CODE.replace('"', '\\"')

    lines.append(
        f'  (gr_text "{coords_escaped}" (at {px:.4f} {py - 2.4:.4f} 0) (layer "B.SilkS") '
        f'(uuid "{_uuid("back_coords")}")\n'
        f'    (effects (font (face "DejaVu Sans Mono") (size 1.15 1.15) (thickness 0.20) (bold yes)) (justify mirror))\n'
        f'  )'
    )
    lines.append(
        f'  (gr_text "{ts_escaped}" (at {px:.4f} {py - 0.1:.4f} 0) (layer "B.SilkS") '
        f'(uuid "{_uuid("back_timestamp")}")\n'
        f'    (effects (font (face "DejaVu Sans Mono") (size 1.15 1.15) (thickness 0.20) (bold yes)) (justify mirror))\n'
        f'  )'
    )
    lines.append(
        f'  (gr_text "{code_escaped}" (at {px:.4f} {py + 2.4:.4f} 0) (layer "B.SilkS") '
        f'(uuid "{_uuid("back_code")}")\n'
        f'    (effects (font (face "DejaVu Sans Mono") (size 1.35 1.05) (thickness 0.20) (bold yes)) (justify mirror))\n'
        f'  )'
    )


def _emit_back_keepout_zone(lines: list[str], layout: BoardLayout) -> None:
    """Zona keepout em B.Cu protegendo a área da serigrafia traseira contra passagem de trilhas."""
    kx0, ky0 = _kb(layout.plaque.cx - layout.plaque.width / 2.0, layout.plaque.cy - layout.plaque.height / 2.0)
    kx1, ky1 = _kb(layout.plaque.cx + layout.plaque.width / 2.0, layout.plaque.cy + layout.plaque.height / 2.0)
    lines.append(
        f'  (zone (net 0) (net_name "") (layer "B.Cu") (uuid "{_uuid("plaque_keepout")}")\n'
        f'    (hatch edge 0.5)\n'
        f'    (connect_pads (clearance 0))\n'
        f'    (min_thickness 0.25)\n'
        f'    (keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))\n'
        f'    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))\n'
        f'    (polygon (pts (xy {kx0:.4f} {ky0:.4f}) (xy {kx1:.4f} {ky0:.4f}) (xy {kx1:.4f} {ky1:.4f}) (xy {kx0:.4f} {ky1:.4f})))\n'
        f'  )'
    )


def _emit_tracks(lines: list[str], layout: BoardLayout) -> None:
    for idx, seg in enumerate(layout.tracks):
        kx1, ky1 = _kb(seg.x1, seg.y1)
        kx2, ky2 = _kb(seg.x2, seg.y2)
        net_id = layout.nets[seg.net]
        lines.append(
            f'  (segment (start {kx1:.4f} {ky1:.4f}) (end {kx2:.4f} {ky2:.4f}) '
            f'(width {seg.width:.3f}) (layer "{seg.layer}") (net {net_id}) '
            f'(uuid "{_uuid(f"trk_{idx}")}"))'
        )


def write_kicad_pcb(sky: SkyData, layout: BoardLayout, out_path: Path) -> None:
    """Escreve o arquivo .kicad_pcb completo compatível com KiCad 8."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = [
        "(kicad_pcb",
        "  (version 20240108)",
        '  (generator "star_map_pcb")',
        '  (generator_version "8.0")',
        "  (general",
        "    (thickness 1.6)",
        "    (legacy_teardrops no)",
        "  )",
        '  (paper "A4")',
        "  (layers",
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (34 "B.Paste" user)',
        '    (35 "F.Paste" user)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user "B.Mask")',
        '    (39 "F.Mask" user "F.Mask")',
        '    (44 "Edge.Cuts" user)',
        '    (46 "B.CrtYd" user "B.Courtyard")',
        '    (47 "F.CrtYd" user "F.Courtyard")',
        '    (48 "B.Fab" user "B.Fab")',
        '    (49 "F.Fab" user "F.Fab")',
        "  )",
        "  (setup",
        "    (pad_to_mask_clearance 0)",
        "    (allow_soldermask_bridges_in_footprints no)",
        f"    (aux_axis_origin {config.AUX_ORIGIN_X:.1f} {config.AUX_ORIGIN_Y:.1f})",
        "    (pcbplotparams",
        "      (layerselection 0x00010fc_ffffffff)",
        "      (plot_on_all_layers_selection 0x0000000_00000000)",
        "      (disablemacros no)",
        "      (usegerberextensions yes)",
        "      (usegerberattributes yes)",
        "      (usegerberadvancedattributes yes)",
        "      (creategerberjobfile yes)",
        "      (useauxorigin yes)",
        "    )",
        "  )",
    ]

    for net_name, net_id in sorted(layout.nets.items(), key=lambda kv: kv[1]):
        lines.append(f'  (net {net_id} "{net_name}")')

    _emit_front_aesthetics(lines, sky)
    for comp in layout.components:
        _emit_footprint(lines, comp, layout.nets)
    _emit_back_keepout_zone(lines, layout)
    _emit_tracks(lines, layout)
    _emit_back_silkscreen_plaque(lines, layout)

    lines.append(")")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
