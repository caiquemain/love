"""Renderização visual em alta resolução (preview_front.png e preview_back.png)."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Arc, Circle, Polygon, Rectangle

from . import config
from .astronomy import SkyData
from .router import BoardLayout, kicad_local_to_board


def _sky_xy(radius_mm: float, az_deg: float) -> tuple[float, float]:
    az = math.radians(az_deg)
    return -radius_mm * math.sin(az), -radius_mm * math.cos(az)


def render_front_preview(sky: SkyData, out_path: Path) -> None:
    """Renderiza preview_front.png com acabamento ENIG dourado e brilho âmbar nos 18 LEDs."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.0, 8.0), dpi=300, facecolor="#10131a")
    ax.set_facecolor("#10131a")
    ax.set_aspect("equal")
    ax.set_xlim(-56.5, 56.5)
    ax.set_ylim(58.5, -54.5)  # +Y para baixo (Sul); -Y para cima (Norte)
    ax.axis("off")

    # Placa circular 100 mm Ø (Preto Fosco) + borda Edge.Cuts
    ax.add_patch(Circle((0, 0), config.BOARD_RADIUS_MM + 0.35, facecolor="#1c212b", edgecolor="none", zorder=1))
    ax.add_patch(Circle((0, 0), config.BOARD_RADIUS_MM, facecolor="#090b10", edgecolor="#3f4756", linewidth=1.2, zorder=2))

    # Furos de blindagem do conector USB-C visíveis no contorno sul (PTH dourado)
    for sx, sy in config.USBC_SHIELD_SLOTS_LOCAL:
        ax.add_patch(Rectangle((sx - 0.50, sy - 0.85), 1.00, 1.70, facecolor="#cfa84e", edgecolor="none", zorder=3))
        ax.add_patch(Rectangle((sx - 0.25, sy - 0.60), 0.50, 1.20, facecolor="#10131a", edgecolor="none", zorder=4))

    # Anel do horizonte Ø92 mm (F.Cu + F.Mask dourado) com abertura no Sul (170°..190°)
    # Em coordenadas de gráfico com Y invertido, ângulo matplotlib teta a partir de +X no sentido horário = -atan2(y, x)
    # Como ax.set_ylim(58.5, -54.5) inverte Y, usar pontos amostrados garante posição 100% exata.
    angles_deg = [190.0 + i * (340.0 / 360.0) for i in range(361)]
    pts_h = [_sky_xy(config.SKY_RADIUS_MM, a) for a in angles_deg]
    ax.plot([p[0] for p in pts_h], [p[1] for p in pts_h], color="#c9a348", linewidth=0.95, alpha=0.88, zorder=5)

    # Linhas das constelações em ouro ENIG (0.25 mm)
    segs = [[(s.x1, s.y1), (s.x2, s.y2)] for s in sky.constellation_segments]
    if segs:
        lc = LineCollection(segs, colors="#d4af53", linewidths=0.95, capstyle="round", alpha=0.92, zorder=6)
        ax.add_collection(lc)

    # Estrelas não-iluminadas expostas em ouro ENIG
    for star in sky.non_led_stars:
        ax.add_patch(
            Circle((star.x_mm, star.y_mm), radius=star.diam_mm / 2.0, facecolor="#e5c46a", edgecolor="none", zorder=7)
        )

    # 18 Estrelas iluminadas: anel ENIG Ø2.24 mm + furo Ø1.70 mm + halo âmbar quente (589 nm)
    for star in sky.led_stars:
        ax.add_patch(Circle((star.x_mm, star.y_mm), radius=3.3, facecolor="#ff9d2e", alpha=0.11, zorder=8))
        ax.add_patch(Circle((star.x_mm, star.y_mm), radius=1.95, facecolor="#ffb74d", alpha=0.22, zorder=8))
        ax.add_patch(
            Circle((star.x_mm, star.y_mm), radius=config.LED_GOLD_RING_DIAM_MM / 2.0, facecolor="#dfb95c", edgecolor="none", zorder=9)
        )
        ax.add_patch(
            Circle((star.x_mm, star.y_mm), radius=config.LED_HOLE_DRILL_MM / 2.0, facecolor="#ffd479", edgecolor="#a87c24", linewidth=0.35, zorder=10)
        )
        ax.add_patch(Circle((star.x_mm, star.y_mm), radius=0.45, facecolor="#fff5d6", alpha=0.95, zorder=11))

    # Anel graduado em F.SilkS (94..97 mm) com 4 janelas cardeais (±9°)
    silk_col = "#edf1f7"
    quads = [(9.0, 81.0), (99.0, 171.0), (189.0, 261.0), (279.0, 351.0)]
    for a0, a1 in quads:
        samples = [a0 + i * (a1 - a0) / 80.0 for i in range(81)]
        for r_ring in (config.AZIMUTH_RING_INNER_R, config.AZIMUTH_RING_OUTER_R):
            rp = [_sky_xy(r_ring, a) for a in samples]
            ax.plot([p[0] for p in rp], [p[1] for p in rp], color=silk_col, linewidth=0.72, alpha=0.92, zorder=12)

    deg_labels = {30, 60, 120, 150, 210, 240, 300, 330}
    for deg in range(0, 360, 5):
        mod90 = deg % 90
        if mod90 < 10 or mod90 > 80:
            continue
        if deg in deg_labels:
            p0, p1 = _sky_xy(46.60, deg), _sky_xy(config.AZIMUTH_RING_INNER_R, deg)
            p2, p3 = _sky_xy(config.AZIMUTH_RING_OUTER_R, deg), _sky_xy(48.92, deg)
            ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color=silk_col, linewidth=0.75, zorder=12)
            ax.plot([p2[0], p3[0]], [p2[1], p3[1]], color=silk_col, linewidth=0.75, zorder=12)
            lx, ly = _sky_xy(47.75, deg)
            rot = deg if (deg < 90 or deg > 270) else (deg + 180) % 360
            ax.text(
                lx,
                ly,
                f"{deg}°",
                color=silk_col,
                fontsize=4.7,
                fontfamily="monospace",
                fontweight="bold",
                ha="center",
                va="center",
                rotation=rot,
                zorder=13,
            )
        elif deg % 15 == 0:
            p0, p1 = _sky_xy(46.72, deg), _sky_xy(48.72, deg)
            ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color=silk_col, linewidth=0.75, zorder=12)
        else:
            p0, p1 = _sky_xy(config.AZIMUTH_RING_INNER_R, deg), _sky_xy(47.65, deg)
            ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color=silk_col, linewidth=0.52, alpha=0.85, zorder=12)

    for label, az in (("N", 0.0), ("L", 90.0), ("S", 180.0), ("O", 270.0)):
        cx, cy = _sky_xy(47.75, az)
        ax.text(
            cx,
            cy,
            label,
            color="#ffffff",
            fontsize=8.2,
            fontfamily="monospace",
            fontweight="bold",
            ha="center",
            va="center",
            zorder=14,
        )

    ax.text(
        0.0,
        -52.8,
        f"FACE FRONTAL (TOP)  •  {config.CITY_LABEL.upper()} ({config.LAT:.4f}, {config.LON:.4f})  •  {config.DATETIME_ISO}",
        color="#c8d0de",
        fontsize=7.3,
        fontfamily="monospace",
        ha="center",
        va="center",
    )
    ax.text(
        0.0,
        54.3,
        f"Ø100 mm Matte Black ENIG  |  {len(sky.all_visual_stars)} estrelas (mag <= {config.MAX_VISUAL_MAG})  |  18 LEDs Âmbar 589 nm  |  Olhando p/ cima: N cima, L esq, S baixo, O dir",
        color="#9aa5b8",
        fontsize=6.2,
        fontfamily="monospace",
        ha="center",
        va="center",
    )

    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.15, facecolor=fig.get_facecolor())
    plt.close(fig)


def render_back_preview(layout: BoardLayout, out_path: Path) -> None:
    """Renderiza preview_back.png espelhado horizontalmente (visão direta do verso B.Cu)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.0, 8.0), dpi=300, facecolor="#10131a")
    ax.set_facecolor("#10131a")
    ax.set_aspect("equal")
    ax.set_xlim(-56.5, 56.5)
    ax.set_ylim(58.5, -54.5)
    ax.axis("off")

    # Na vista direta do verso (espelhada horizontalmente em relação ao Topo): vx = -x_board, vy = y_board
    ax.add_patch(Circle((0, 0), config.BOARD_RADIUS_MM + 0.35, facecolor="#1c212b", edgecolor="none", zorder=1))
    ax.add_patch(Circle((0, 0), config.BOARD_RADIUS_MM, facecolor="#0b0e14", edgecolor="#3f4756", linewidth=1.2, zorder=2))
    ax.add_patch(Circle((0, 0), config.SKY_RADIUS_MM, facecolor="none", edgecolor="#1e2430", linewidth=0.5, linestyle="--", zorder=3))

    # Trilhas B.Cu coloridas por rede
    net_colors = {
        "+5V": "#e85d4a",
        "GND": "#2ec4d6",
        "CC1": "#b388ff",
        "CC2": "#9d6bff",
    }
    by_color: dict[str, list[list[tuple[float, float]]]] = {}
    for seg in layout.tracks:
        col = net_colors.get(seg.net, "#e5b84b")
        by_color.setdefault(col, []).append([(-seg.x1, seg.y1), (-seg.x2, seg.y2)])
    for col, segs in by_color.items():
        ax.add_collection(LineCollection(segs, colors=col, linewidths=1.35, capstyle="round", alpha=0.92, zorder=4))

    # Componentes SMT em B.Cu
    for comp in layout.components:
        if comp.designator == "J1":
            corners = [(-4.60, -3.40), (4.60, -3.40), (4.60, 3.90), (-4.60, 3.90)]
            poly = [(-bx, by) for lx, ly in corners for bx, by in [kicad_local_to_board(comp.x_mm, comp.y_mm, comp.rot_deg, lx, ly)]]
            ax.add_patch(Polygon(poly, facecolor="#2b313f", edgecolor="#cdd4e0", linewidth=0.8, alpha=0.9, zorder=5))
        elif comp.designator.startswith("D"):
            corners = [(-1.60, -0.80), (1.60, -0.80), (1.60, 0.80), (-1.60, 0.80)]
            poly = [(-bx, by) for lx, ly in corners for bx, by in [kicad_local_to_board(comp.x_mm, comp.y_mm, comp.rot_deg, lx, ly)]]
            ax.add_patch(Polygon(poly, facecolor="#2b261c", edgecolor="#f2f4f8", linewidth=0.65, alpha=0.88, zorder=5))
            # Marcação de Cátodo (-)
            k_pts = [(-1.55, -0.75), (-1.55, 0.75)]
            kp = [(-bx, by) for lx, ly in k_pts for bx, by in [kicad_local_to_board(comp.x_mm, comp.y_mm, comp.rot_deg, lx, ly)]]
            ax.plot([kp[0][0], kp[1][0]], [kp[0][1], kp[1][1]], color="#38d9f0", linewidth=1.1, zorder=6)
        else:
            corners = [(-0.80, -0.40), (0.80, -0.40), (0.80, 0.40), (-0.80, 0.40)]
            poly = [(-bx, by) for lx, ly in corners for bx, by in [kicad_local_to_board(comp.x_mm, comp.y_mm, comp.rot_deg, lx, ly)]]
            ax.add_patch(Polygon(poly, facecolor="#1f2532", edgecolor="#cfd6e2", linewidth=0.55, alpha=0.9, zorder=5))

        for p in comp.pads:
            vx, vy = -p.board_x, p.board_y
            if p.shape == "circle":
                ax.add_patch(Circle((vx, vy), radius=p.size_x / 2.0, facecolor="#dcb558", edgecolor="none", zorder=6))
                ax.add_patch(Circle((vx, vy), radius=p.drill_x / 2.0, facecolor="#ffd479" if comp.designator.startswith("D") else "#10131a", edgecolor="none", zorder=7))
            else:
                hw, hh = p.size_x / 2.0, p.size_y / 2.0
                pad_corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
                rad = math.radians(p.rot_deg)
                c, s = math.cos(rad), math.sin(rad)
                poly = [(-(p.board_x + lx * c + ly * s), p.board_y - lx * s + ly * c) for lx, ly in pad_corners]
                pcol = "#2ec4d6" if p.net == "GND" else ("#e85d4a" if p.net == "+5V" else "#dcb558")
                ax.add_patch(Polygon(poly, facecolor=pcol, edgecolor="#090b10", linewidth=0.25, alpha=0.92, zorder=6))
                if p.pad_type == "thru_hole":
                    ax.add_patch(Circle((vx, vy), radius=min(p.drill_x, p.drill_y) / 2.0, facecolor="#10131a", edgecolor="none", zorder=7))

        # Designador B.SilkS legível na vista espelhada
        rx = -(comp.x_mm + comp.ref_x_offset)
        ry = comp.y_mm + comp.ref_y_offset
        ax.text(
            rx,
            ry,
            comp.designator,
            color="#f0f4fa",
            fontsize=4.2,
            fontfamily="monospace",
            fontweight="bold",
            ha="center",
            va="center",
            zorder=8,
        )

    # Placa de serigrafia traseira (B.SilkS monoespaçada)
    px, py = -layout.plaque.cx, layout.plaque.cy
    hw = min(26.5, layout.plaque.width / 2.0 - 0.5)
    ax.plot([px - hw, px + hw], [py - 4.2, py - 4.2], color="#dce3ef", linewidth=0.75, alpha=0.85, zorder=8)
    ax.plot([px - hw, px + hw], [py + 4.2, py + 4.2], color="#dce3ef", linewidth=0.75, alpha=0.85, zorder=8)
    ax.text(px, py - 2.4, config.BACK_COORDS, color="#ffffff", fontsize=6.6, fontfamily="DejaVu Sans Mono", fontweight="bold", ha="center", va="center", zorder=9)
    ax.text(px, py - 0.1, config.BACK_TIMESTAMP, color="#ffffff", fontsize=6.6, fontfamily="DejaVu Sans Mono", fontweight="bold", ha="center", va="center", zorder=9)
    ax.text(px, py + 2.4, config.BACK_CODE, color="#e6edf7", fontsize=5.6, fontfamily="DejaVu Sans Mono", fontweight="bold", ha="center", va="center", zorder=9)

    ax.text(
        0.0,
        -52.8,
        "VERSO (BOTTOM / B.Cu)  •  PCBA SINGLE-SIDED SMT  •  VISTA DIRETA DA FACE TRASEIRA",
        color="#c8d0de",
        fontsize=7.2,
        fontfamily="monospace",
        ha="center",
        va="center",
    )
    ax.text(
        0.0,
        54.3,
        f"Redes: Vermelho=+5V | Ciano=GND | Dourado=LED_A_i | Violeta=CC1/CC2  •  {len(layout.components)} comps | {layout.jumper_count} jumpers 0Ω | {layout.total_trace_length_mm:.1f} mm trilhas",
        color="#9aa5b8",
        fontsize=6.0,
        fontfamily="monospace",
        ha="center",
        va="center",
    )

    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.15, facecolor=fig.get_facecolor())
    plt.close(fig)


def render_previews(sky: SkyData, layout: BoardLayout, front_path: Path, back_path: Path) -> None:
    render_front_preview(sky, front_path)
    render_back_preview(layout, back_path)
