"""Construtores B-Rep paramétricos (CadQuery / OpenCascade) para o estojo estilo astrolábio."""

from __future__ import annotations

import math

import cadquery as cq

from . import config


def _polygon_16_pts(apothem: float) -> list[tuple[float, float]]:
    """Vértices de um hexadecágono regular com faces planas perpendiculares a ±X e ±Y."""
    n = config.BODY_SIDES
    r_vertex = apothem / math.cos(math.pi / n)
    pts: list[tuple[float, float]] = []
    for k in range(n):
        ang = math.radians((0.5 + k) * (360.0 / n))
        pts.append((r_vertex * math.cos(ang), r_vertex * math.sin(ang)))
    return pts


def _build_stepped_16gon(stations: list[tuple[float, float]]) -> cq.Workplane:
    """Constrói prisma/tronco poligonal de 16 lados a partir de estações (z, apothem)."""
    solids: list[cq.Shape] = []
    for (z0, a0), (z1, a1) in zip(stations[:-1], stations[1:]):
        dz = z1 - z0
        if dz <= 1e-6:
            continue
        pts0 = _polygon_16_pts(a0)
        if abs(a1 - a0) <= 1e-6:
            seg = cq.Workplane("XY").workplane(offset=z0).polyline(pts0).close().extrude(dz)
        else:
            pts1 = _polygon_16_pts(a1)
            seg = (
                cq.Workplane("XY")
                .workplane(offset=z0)
                .polyline(pts0)
                .close()
                .workplane(offset=dz)
                .polyline(pts1)
                .close()
                .loft(ruled=True)
            )
        solids.append(seg.val())

    merged = solids[0]
    for s in solids[1:]:
        merged = merged.fuse(s)
    return cq.Workplane("XY").add(merged).clean()


def _ring_cutter_solid(
    r_mid: float,
    width: float,
    z_bot: float,
    z_top: float,
    cx: float = 0.0,
    cy: float = 0.0,
) -> cq.Shape:
    return (
        cq.Workplane("XY")
        .workplane(offset=z_bot)
        .center(cx, cy)
        .circle(r_mid + width / 2.0)
        .circle(r_mid - width / 2.0)
        .extrude(z_top - z_bot)
        .val()
    )


def _arc_cutter_solid(
    r_mid: float,
    width: float,
    z_bot: float,
    z_top: float,
    deg_start: float,
    deg_end: float,
    n_pts: int = 64,
) -> cq.Shape:
    r_in = r_mid - width / 2.0
    r_out = r_mid + width / 2.0
    pts: list[tuple[float, float]] = []
    for i in range(n_pts + 1):
        ang = math.radians(deg_start + (deg_end - deg_start) * i / n_pts)
        pts.append((r_out * math.cos(ang), r_out * math.sin(ang)))
    for i in range(n_pts, -1, -1):
        ang = math.radians(deg_start + (deg_end - deg_start) * i / n_pts)
        pts.append((r_in * math.cos(ang), r_in * math.sin(ang)))
    return (
        cq.Workplane("XY")
        .workplane(offset=z_bot)
        .polyline(pts)
        .close()
        .extrude(z_top - z_bot)
        .val()
    )


def _diamond_cutter_solid(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    z_bot: float,
    z_top: float,
    rot_deg: float = 0.0,
) -> cq.Shape:
    wp = (
        cq.Workplane("XY")
        .workplane(offset=z_bot)
        .polyline([(rx, 0.0), (0.0, ry), (-rx, 0.0), (0.0, -ry)])
        .close()
        .extrude(z_top - z_bot)
    )
    if abs(rot_deg) > 1e-6:
        wp = wp.rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), rot_deg)
    return wp.translate((cx, cy, 0.0)).val()


def _star4_cutter_solid(
    cx: float,
    cy: float,
    r_outer: float,
    r_inner: float,
    z_bot: float,
    z_top: float,
) -> cq.Shape:
    pts: list[tuple[float, float]] = []
    for k in range(8):
        r = r_outer if k % 2 == 0 else r_inner
        ang = math.radians(90.0 + k * 45.0)
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return (
        cq.Workplane("XY")
        .workplane(offset=z_bot)
        .polyline(pts)
        .close()
        .extrude(z_top - z_bot)
        .val()
    )


def _sector_prism_yz(
    y_c: float,
    z_c: float,
    r_in: float,
    r_out: float,
    deg_start: float,
    deg_end: float,
    x_min: float,
    x_max: float,
    n_pts: int = 24,
) -> cq.Workplane:
    pts: list[tuple[float, float]] = []
    for i in range(n_pts + 1):
        ang = math.radians(deg_start + (deg_end - deg_start) * i / n_pts)
        pts.append((y_c + r_out * math.cos(ang), z_c + r_out * math.sin(ang)))
    for i in range(n_pts, -1, -1):
        ang = math.radians(deg_start + (deg_end - deg_start) * i / n_pts)
        pts.append((y_c + r_in * math.cos(ang), z_c + r_in * math.sin(ang)))

    return (
        cq.Workplane("YZ")
        .workplane(offset=x_min)
        .polyline(pts)
        .close()
        .extrude(x_max - x_min)
    )


def _stadium_2d(wp: cq.Workplane, length: float, width: float) -> cq.Workplane:
    return wp.slot2D(length, width, 90.0)


def _build_astrolabe_engraving_batches() -> list[cq.Compound]:
    """Esculpe em baixo-relevo (0.60 mm) o astrolábio em lotes disjuntos (evita autointerseção OCCT)."""
    z_bot = config.CROWN_T2_Z1 - config.ASTROLABE_DEPTH  # 12.40 mm
    z_top = config.CROWN_T2_Z1 + 0.25  # +0.25 mm acima do topo para corte limpo

    # Lote 1: Anéis concêntricos, marcações radiais, meridianos internos, estrela, lua, cardeais e texto
    batch1: list[cq.Shape] = []
    for r_mid, w in ((40.5, 0.85), (32.5, 0.80), (24.5, 0.75)):
        batch1.append(_ring_cutter_solid(r_mid, w, z_bot, z_top))

    # 32 marcações radiais fora de R=40.925 mm (r_in >= 41.25 mm -> totalmente disjuntas)
    for k in range(32):
        if k % 8 == 0:
            continue
        deg = k * (360.0 / 32.0)
        tick_len = 2.1 if k % 4 == 0 else 1.4
        tick_w = 0.75 if k % 4 == 0 else 0.55
        r_mid = 41.25 + tick_len / 2.0
        tick = (
            cq.Workplane("XY")
            .workplane(offset=z_bot)
            .rect(tick_len, tick_w)
            .extrude(z_top - z_bot)
            .translate((r_mid, 0.0, 0.0))
            .rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), deg)
        )
        batch1.append(tick.val())

    # 4 segmentos diagonais entre R=24.875 e R=32.10 mm (R ∈ [25.5, 31.5] -> disjuntos)
    for deg in (45.0, 135.0, 225.0, 315.0):
        bar = (
            cq.Workplane("XY")
            .workplane(offset=z_bot)
            .rect(6.0, 0.65)
            .extrude(z_top - z_bot)
            .translate((28.5, 0.0, 0.0))
            .rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), deg)
        )
        batch1.append(bar.val())

    # Eixos horizontais/verticais internos (todos com R <= 22.0 mm)
    for y_line in (-4.4, 4.4):
        bar = (
            cq.Workplane("XY")
            .workplane(offset=z_bot)
            .center(0.0, y_line)
            .rect(31.0, 0.55)
            .extrude(z_top - z_bot)
        )
        batch1.append(bar.val())
    for y_tick in (19.6, -19.6):
        vt = (
            cq.Workplane("XY")
            .workplane(offset=z_bot)
            .center(0.0, y_tick)
            .rect(0.60, 4.2)
            .extrude(z_top - z_bot)
        )
        batch1.append(vt.val())

    # Estrela zenital de 4 pontas no topo do mostrador interno e lua crescente na base
    batch1.append(_star4_cutter_solid(0.0, 12.6, r_outer=3.8, r_inner=1.05, z_bot=z_bot, z_top=z_top))
    moon = (
        cq.Workplane("XY")
        .workplane(offset=z_bot)
        .center(0.0, -12.6)
        .circle(2.8)
        .extrude(z_top - z_bot)
        .cut(
            cq.Workplane("XY")
            .workplane(offset=z_bot - 0.1)
            .center(1.25, -11.9)
            .circle(2.45)
            .extrude(z_top - z_bot + 0.2)
        )
    )
    batch1.append(moon.val())

    # Pontos cardeais N / S / L / O (R=36.5) e ponteiros em losango fora de R=40.925 (R=42.5 ± 1.2)
    for label, cx, cy, pdx, pdy in (
        ("N", 0.0, 36.5, 0.0, 42.5),
        ("S", 0.0, -36.5, 0.0, -42.5),
        ("L", 36.5, 0.0, 42.5, 0.0),
        ("O", -36.5, 0.0, -42.5, 0.0),
    ):
        batch1.append(
            cq.Workplane("XY")
            .workplane(offset=z_bot)
            .center(cx, cy)
            .text(label, 4.3, z_top - z_bot, font="Liberation Serif", kind="bold", halign="center", valign="center")
            .val()
        )
        batch1.append(_diamond_cutter_solid(pdx, pdy, 1.20, 1.20, z_bot, z_top))

    # 16 indexadores radiais discretos no degrau 1 da coroa (z=11.35..12.05)
    t1_z_bot = config.CROWN_T1_Z1 - 0.45
    t1_z_top = config.CROWN_T1_Z1 + 0.25
    for k in range(16):
        deg = k * (360.0 / 16.0)
        idx = (
            cq.Workplane("XY")
            .workplane(offset=t1_z_bot)
            .rect(3.0, 0.80)
            .extrude(t1_z_top - t1_z_bot)
            .translate((47.6, 0.0, 0.0))
            .rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), deg)
        )
        batch1.append(idx.val())

    # Texto central solicitado
    batch1.append(
        cq.Workplane("XY")
        .workplane(offset=z_bot)
        .text(
            config.ASTROLABE_TEXT,
            3.0,
            z_top - z_bot,
            font="DejaVu Sans",
            kind="bold",
            halign="center",
            valign="center",
        )
        .val()
    )

    # Lote 2: Anel eclíptico excêntrico (cortado isoladamente pois cruza R=24.5)
    batch2 = [_ring_cutter_solid(27.0, 0.70, z_bot, z_top, cx=0.0, cy=4.5)]

    # Lote 3: 3 nodos planetários sobre o anel eclíptico
    batch3: list[cq.Shape] = []
    for deg in (58.0, 148.0, 312.0):
        rad = math.radians(deg)
        nx = 27.0 * math.cos(rad)
        ny = 4.5 + 27.0 * math.sin(rad)
        batch3.append(
            cq.Workplane("XY")
            .workplane(offset=z_bot)
            .center(nx, ny)
            .circle(1.20)
            .extrude(z_top - z_bot)
            .val()
        )

    return [cq.Compound.makeCompound(b) for b in (batch1, batch2, batch3)]


def _build_moat_engraving_batches() -> list[cq.Compound]:
    """Grava 'while(alive) { love(you); }' em baixo-relevo (0.50 mm) no rebaixo perimetral."""
    z_bot = config.RING_MOAT_Z - config.MOAT_TEXT_DEPTH  # 23.50 mm
    z_top = config.RING_MOAT_Z + 0.25

    # Lote 1: Letras curvas + arco ornamental traseiro (disjuntos entre si)
    batch1: list[cq.Shape] = []
    txt = config.MOAT_TEXT
    n_chars = len(txt)
    start_deg = -90.0 - 0.5 * (n_chars - 1) * config.MOAT_TEXT_STEP_DEG
    for i, ch in enumerate(txt):
        if ch == " ":
            continue
        ang_deg = start_deg + i * config.MOAT_TEXT_STEP_DEG
        rad = math.radians(ang_deg)
        cx = config.MOAT_TEXT_RADIUS * math.cos(rad)
        cy = config.MOAT_TEXT_RADIUS * math.sin(rad)
        glyph = (
            cq.Workplane("XY")
            .workplane(offset=z_bot)
            .text(
                ch,
                config.MOAT_TEXT_SIZE,
                z_top - z_bot,
                font="DejaVu Sans Mono",
                kind="bold",
                halign="center",
                valign="center",
            )
            .rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), ang_deg + 90.0)
            .translate((cx, cy, 0.0))
        )
        batch1.append(glyph.val())

    batch1.append(_arc_cutter_solid(config.MOAT_TEXT_RADIUS, 0.65, z_bot, z_top, -38.0, 218.0))

    # Lote 2: Losangos ornamentais em -42°, 0°, 90°, 180° e 222° (separados do arco para não autointersecionar)
    batch2: list[cq.Shape] = []
    for ang_deg in (-42.0, 0.0, 90.0, 180.0, 222.0):
        rad = math.radians(ang_deg)
        batch2.append(
            _diamond_cutter_solid(
                config.MOAT_TEXT_RADIUS * math.cos(rad),
                config.MOAT_TEXT_RADIUS * math.sin(rad),
                1.10,
                1.10,
                z_bot,
                z_top,
                rot_deg=ang_deg,
            )
        )

    return [cq.Compound.makeCompound(batch1), cq.Compound.makeCompound(batch2)]


def _build_thumb_notch_cutter(
    width: float,
    y_inner: float,
    z_bot: float,
    z_top: float,
    bevel_x: float = 4.0,
    bevel_z: float = 2.6,
) -> cq.Workplane:
    """Gera cortador ergonômico chanfrado para abertura com o polegar na posição 6 horas (-Y)."""
    half_w = width / 2.0
    half_top_y = -y_inner  # positivo
    y_outer = -59.0
    pts_bot = [
        (-half_w + bevel_x, -half_top_y),
        (half_w - bevel_x, -half_top_y),
        (half_w + bevel_x * 0.4, y_outer),
        (-half_w - bevel_x * 0.4, y_outer),
    ]
    pts_top = [
        (-half_w, y_inner),
        (half_w, y_inner),
        (half_w + bevel_x, y_outer),
        (-half_w - bevel_x, y_outer),
    ]
    z_mid = z_bot + bevel_z
    lower = (
        cq.Workplane("XY")
        .workplane(offset=z_bot)
        .polyline([(-half_w + bevel_x, -55.8), (half_w - bevel_x, -55.8), (half_w, y_outer), (-half_w, y_outer)])
        .close()
        .workplane(offset=z_mid - z_bot)
        .polyline(pts_top)
        .close()
        .loft(ruled=True)
    )
    upper = (
        cq.Workplane("XY")
        .workplane(offset=z_mid)
        .polyline(pts_top)
        .close()
        .extrude(z_top - z_mid)
    )
    return lower.union(upper)


def build_lid() -> cq.Workplane:
    """Peça 1 — Tampa Superior Astrolábio com PCB invertida (lid_pcb_holder.stl), z = 0..13.0 mm."""
    # 1. Corpo poligonal de 16 lados com cintura inferior escalonada e chanfro superior de 1.2 mm
    lid = _build_stepped_16gon(
        [
            (0.0, config.WAIST_APOTHEM - config.SEAM_BEVEL),
            (config.SEAM_BEVEL, config.WAIST_APOTHEM),
            (1.9, config.WAIST_APOTHEM),
            (3.1, config.OUTER_APOTHEM),
            (9.4, config.OUTER_APOTHEM),
            (10.6, config.OUTER_APOTHEM - config.CHAMFER_OUTER),
        ]
    )

    # Coroa circular escalonada em 2 degraus (z = 10.6..13.0 mm)
    crown = (
        cq.Workplane("XY")
        .workplane(offset=10.0)
        .circle(config.CROWN_T1_R)
        .extrude(config.CROWN_T1_Z1 - 10.0)
        .edges(">Z")
        .chamfer(config.CROWN_T1_CHAMFER)
    )
    tier2 = (
        cq.Workplane("XY")
        .workplane(offset=config.CROWN_T1_Z1 - 0.3)
        .circle(config.CROWN_T2_R)
        .extrude(config.CROWN_T2_Z1 - (config.CROWN_T1_Z1 - 0.3))
        .edges(">Z")
        .chamfer(config.CROWN_T2_CHAMFER)
    )
    lid = lid.union(crown).union(tier2).clean()

    # 2. Nós internos da dobradiça traseira (+Y) em local z=0.0 (global y=57.5, z=35.5)
    for x0, x1 in config.LID_KNUCKLE_SPANS_X:
        w = x1 - x0
        arm = (
            cq.Workplane("YZ")
            .workplane(offset=x0)
            .polyline(
                [
                    (50.5, 0.0),
                    (config.HINGE_Y_PIN, 0.0),
                    (config.HINGE_Y_PIN, config.HINGE_KNUCKLE_R),
                    (55.0, 7.2),
                    (50.5, 7.2),
                ]
            )
            .close()
            .extrude(w)
        )
        knuckle = (
            cq.Workplane("YZ")
            .workplane(offset=x0)
            .center(config.HINGE_Y_PIN, 0.0)
            .circle(config.HINGE_KNUCKLE_R)
            .extrude(w)
        )
        stop_lug = _sector_prism_yz(
            y_c=config.HINGE_Y_PIN,
            z_c=0.0,
            r_in=2.2,
            r_out=5.15,
            deg_start=0.0,
            deg_end=20.0,
            x_min=x0 + 0.15,
            x_max=x1 - 0.15,
            n_pts=10,
        )
        lid = lid.union(arm).union(knuckle).union(stop_lug)

    # 3. Folga cilíndrica para os nós externos da Base (0°..100° livres) + furo pino 2.0 mm
    for bx0, bx1 in config.BASE_KNUCKLE_SPANS_X:
        x_start = bx0 - 0.30
        x_end = bx1 + 0.30
        clr_cyl = (
            cq.Workplane("YZ")
            .workplane(offset=x_start)
            .center(config.HINGE_Y_PIN, 0.0)
            .circle(config.HINGE_CLEARANCE_R)
            .extrude(x_end - x_start)
        )
        lid = lid.cut(clr_cyl)

    pin_hole = (
        cq.Workplane("YZ")
        .workplane(offset=-17.0)
        .center(config.HINGE_Y_PIN, 0.0)
        .circle(config.HINGE_PIN_HOLE_DIAM / 2.0)
        .extrude(34.0)
    )
    lid = lid.cut(pin_hole)

    # 4. Sede do bezel interno (z=0.0..2.0 mm), rebaixo invertido da PCB (z=2.0..3.8 mm) e cavidade SMD (z=3.8..8.3 mm)
    bezel_seat = (
        cq.Workplane("XY")
        .workplane(offset=-0.2)
        .circle(config.BEZEL_SEAT_RADIUS)
        .extrude(config.BEZEL_SEAT_DEPTH + 0.2)
    )
    lid = lid.cut(bezel_seat)

    pcb_recess = (
        cq.Workplane("XY")
        .workplane(offset=config.BEZEL_SEAT_DEPTH - 0.1)
        .circle(config.PCB_RECESS_RADIUS)
        .extrude(config.PCB_RECESS_DEPTH + 0.1)
    )
    lid = lid.cut(pcb_recess)

    smd_cavity = (
        cq.Workplane("XY")
        .workplane(offset=config.BEZEL_SEAT_DEPTH + config.PCB_RECESS_DEPTH - 0.1)
        .circle(config.SMD_CAVITY_RADIUS)
        .extrude(config.SMD_CAVITY_DEPTH + 0.1)
    )
    lid = lid.cut(smd_cavity)

    # 5. Alívio do conector USB-C SMD em 12h (+Y) e canaleta oculta direta para a dobradiça
    usbc_pocket = (
        cq.Workplane("XY")
        .workplane(offset=config.USBC_RELIEF_Z_MIN - 0.1)
        .center(0.0, 0.5 * (config.USBC_RELIEF_Y_MIN + config.USBC_RELIEF_Y_MAX))
        .rect(config.USBC_RELIEF_W, config.USBC_RELIEF_Y_MAX - config.USBC_RELIEF_Y_MIN)
        .extrude(config.USBC_RELIEF_Z_MAX - config.USBC_RELIEF_Z_MIN + 0.1)
    )
    lid = lid.cut(usbc_pocket)

    wire_feed = (
        cq.Workplane("XY")
        .workplane(offset=config.USBC_RELIEF_Z_MIN)
        .center(0.0, 0.5 * (49.4 + config.WIRE_CH_Y_MAX))
        .rect(config.WIRE_CH_REAR_W, config.WIRE_CH_Y_MAX - 49.4)
        .extrude(config.WIRE_CH_Z_MAX - config.USBC_RELIEF_Z_MIN)
    )
    lid = lid.cut(wire_feed)

    rear_wire_exit = (
        cq.Workplane("XY")
        .workplane(offset=-0.2)
        .center(0.0, 0.5 * (config.WIRE_CH_Y_MIN + config.WIRE_CH_Y_MAX))
        .rect(config.WIRE_CH_REAR_W, config.WIRE_CH_Y_MAX - config.WIRE_CH_Y_MIN)
        .extrude(config.WIRE_CH_Z_MAX + 0.2)
    )
    lid = lid.cut(rear_wire_exit)

    # 6. Alojamento oculto para ímã de neodímio Ø6.2 x 2.2 mm acima da borda 6h da PCB (oculto após montagem)
    magnet_pocket = (
        cq.Workplane("XY")
        .workplane(offset=config.BEZEL_SEAT_DEPTH + config.PCB_RECESS_DEPTH - 0.1)
        .center(config.MAGNET_X, config.MAGNET_Y)
        .circle(config.MAGNET_POCKET_DIAM / 2.0)
        .extrude(config.MAGNET_POCKET_DEPTH + 0.1)
    )
    lid = lid.cut(magnet_pocket)

    # 7. Chanfro frontal ergonômico complementar na borda inferior (6h)
    lid_thumb = (
        cq.Workplane("XY")
        .workplane(offset=-0.2)
        .polyline([(-9.5, -53.2), (9.5, -53.2), (11.5, -57.0), (-11.5, -57.0)])
        .close()
        .workplane(offset=config.LID_THUMB_Z_MAX + 0.2)
        .polyline([(-8.5, -54.5), (8.5, -54.5), (10.5, -57.0), (-10.5, -57.0)])
        .close()
        .loft(ruled=True)
    )
    lid = lid.cut(lid_thumb)

    # 8. Gravação em baixo-relevo (0.60 mm) do diagrama astronômico estilo astrolábio no topo da tampa
    for astro_batch in _build_astrolabe_engraving_batches():
        lid = cq.Workplane("XY").add(lid.val().cut(astro_batch))

    return lid


def build_bezel() -> cq.Workplane:
    """Peça 2 — Aro / Bezel Interno Chanfrado de Retenção da PCB (lid_bezel_ring.stl), z = 0..1.95 mm."""
    # Revolução do perfil transversal no plano XZ em torno do eixo Z (lábio de 1.2 mm + chanfro 45°)
    r_in = config.BEZEL_INNER_RADIUS       # 48.80 mm (cobre 1.2 mm da PCB Ø100 mm)
    r_open = config.BEZEL_INNER_OPEN_RADIUS  # 49.90 mm (abertura chanfrada)
    r_out = config.BEZEL_OUTER_RADIUS      # 50.90 mm (folga radial 0.20 mm na sede 51.10)
    h = config.BEZEL_HEIGHT                # 1.95 mm
    h_shelf_bot = h - config.BEZEL_SHELF_THICKNESS  # 1.35 mm

    profile_pts = [
        (r_open, 0.0),
        (r_out - 0.25, 0.0),
        (r_out, 0.25),
        (r_out, h - 0.20),
        (r_out - 0.20, h),
        (r_in, h),
        (r_in, h_shelf_bot),
    ]
    bezel = (
        cq.Workplane("XZ")
        .polyline(profile_pts)
        .close()
        .revolve(360.0, (0.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    )

    # 4 pequenos alívios de colagem / encaixe na borda externa em 45°/135°/225°/315°
    for ang_deg in (45.0, 135.0, 225.0, 315.0):
        slot = (
            cq.Workplane("XY")
            .workplane(offset=-0.1)
            .rect(1.0, 3.2)
            .extrude(h + 0.2)
            .translate((r_out, 0.0, 0.0))
            .rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), ang_deg)
        )
        bezel = bezel.cut(slot)

    return bezel


def _ring_slot_cutter(x_center: float) -> cq.Workplane:
    """Cortador curvo de cada fenda porta-anel (22.6 x 4.1 x 12.0 mm a partir do topo do pedestal)."""
    z_top = config.PEDESTAL_TOP_Z
    z_floor_mid = z_top - config.RING_SLOT_DEPTH  # 16.0 mm
    prism = (
        _stadium_2d(
            cq.Workplane("XY").workplane(offset=z_floor_mid).center(x_center, 0.0),
            config.RING_SLOT_LENGTH,
            config.RING_SLOT_WIDTH,
        )
        .extrude(config.RING_SLOT_DEPTH + 1.5)
    )

    half_len = config.RING_SLOT_LENGTH / 2.0
    rise = config.RING_SLOT_CURVE_RISE
    r_arc = (half_len**2 + rise**2) / (2.0 * rise)
    z_arc_center = z_floor_mid + r_arc

    cradle_cyl = (
        cq.Workplane("YZ")
        .workplane(offset=x_center - config.RING_SLOT_WIDTH)
        .center(0.0, z_arc_center)
        .circle(r_arc)
        .extrude(2.0 * config.RING_SLOT_WIDTH)
    )
    return prism.intersect(cradle_cyl)


def build_base() -> cq.Workplane:
    """Peça 3 — Base Inferior Porta-Anéis com 16 facetas e pedestal gravado (base_ring_box.stl)."""
    # 1. Corpo externo de 16 lados com chanfro inferior de 1.2 mm e cintura escalonada superior
    base = _build_stepped_16gon(
        [
            (0.0, config.OUTER_APOTHEM - config.CHAMFER_OUTER),
            (config.CHAMFER_OUTER, config.OUTER_APOTHEM),
            (31.8, config.OUTER_APOTHEM),
            (33.0, config.WAIST_APOTHEM),
            (config.BASE_HEIGHT - config.SEAM_BEVEL, config.WAIST_APOTHEM),
            (config.BASE_HEIGHT, config.WAIST_APOTHEM - config.SEAM_BEVEL),
        ]
    )

    # 2. Nós externos da dobradiça traseira em z = 35.5, y = 57.5
    for x0, x1 in config.BASE_KNUCKLE_SPANS_X:
        w = x1 - x0
        arm = (
            cq.Workplane("YZ")
            .workplane(offset=x0)
            .polyline(
                [
                    (50.5, 25.0),
                    (55.0, 25.0),
                    (config.HINGE_Y_PIN + config.HINGE_KNUCKLE_R, 33.5),
                    (config.HINGE_Y_PIN + config.HINGE_KNUCKLE_R, config.BASE_HEIGHT),
                    (50.5, config.BASE_HEIGHT),
                ]
            )
            .close()
            .extrude(w)
        )
        knuckle = (
            cq.Workplane("YZ")
            .workplane(offset=x0)
            .center(config.HINGE_Y_PIN, config.BASE_HEIGHT)
            .circle(config.HINGE_KNUCKLE_R)
            .extrude(w)
        )
        base = base.union(arm).union(knuckle)

    # 3. Batente mecânico integral em 100° sob os nós internos da tampa
    for sx0, sx1 in config.BASE_STOP_SPANS_X:
        stop_wedge = _sector_prism_yz(
            y_c=config.HINGE_Y_PIN,
            z_c=config.BASE_HEIGHT,
            r_in=config.HINGE_CLEARANCE_R,
            r_out=5.60,
            deg_start=-152.0,
            deg_end=-config.HINGE_OPEN_LIMIT_DEG,
            x_min=sx0,
            x_max=sx1,
            n_pts=14,
        )
        stop_buttress = (
            cq.Workplane("YZ")
            .workplane(offset=sx0)
            .polyline([(51.0, 26.5), (56.0, 26.5), (56.6, 30.3), (53.4, 31.1), (51.0, 31.1)])
            .close()
            .extrude(sx1 - sx0)
        )
        base = base.union(stop_wedge).union(stop_buttress)

    for lx0, lx1 in config.LID_KNUCKLE_SPANS_X:
        x_start = lx0 - 0.25
        x_end = lx1 + 0.25
        lid_clr = (
            cq.Workplane("YZ")
            .workplane(offset=x_start)
            .center(config.HINGE_Y_PIN, config.BASE_HEIGHT)
            .circle(config.HINGE_CLEARANCE_R)
            .extrude(x_end - x_start)
        )
        base = base.cut(lid_clr)

    pin_hole = (
        cq.Workplane("YZ")
        .workplane(offset=-17.0)
        .center(config.HINGE_Y_PIN, config.BASE_HEIGHT)
        .circle(config.HINGE_PIN_HOLE_DIAM / 2.0)
        .extrude(34.0)
    )
    base = base.cut(pin_hole)

    # 4. Galeria superior alargada (piso rebaixo em z = 24.0 mm, parede lateral cônica até R=47.5 em z=35.5)
    gallery_cut = (
        cq.Workplane("XY")
        .workplane(offset=config.RING_MOAT_Z)
        .circle(config.RING_WELL_R_BOT)
        .workplane(offset=config.BASE_HEIGHT - config.RING_MOAT_Z)
        .circle(config.RING_WELL_R_TOP)
        .loft(ruled=True)
    )
    gallery_top_lip = (
        cq.Workplane("XY")
        .workplane(offset=config.BASE_HEIGHT - 0.6)
        .circle(config.RING_WELL_R_TOP)
        .workplane(offset=1.0)
        .circle(config.RING_WELL_R_TOP + 0.9)
        .loft(ruled=True)
    )
    base = base.cut(gallery_cut).cut(gallery_top_lip)

    # 5. Cavidade eletrônica inferior (Ø96.0 x 18.0 mm: z = 2.0..20.0 mm) + cápsula protetora central
    elec_cavity = (
        cq.Workplane("XY")
        .workplane(offset=config.ELEC_CAVITY_Z_MIN)
        .circle(config.ELEC_CAVITY_RADIUS)
        .extrude(config.ELEC_CAVITY_Z_MAX - config.ELEC_CAVITY_Z_MIN)
    )
    base = base.cut(elec_cavity)

    cradle_pod = (
        cq.Workplane("XY")
        .workplane(offset=config.RING_POD_BOTTOM_Z)
        .rect(2.0 * config.RING_POD_HALF_X, 2.0 * config.RING_POD_HALF_Y)
        .extrude(config.ELEC_CAVITY_Z_MAX - config.RING_POD_BOTTOM_Z + 0.5)
        .edges("|Z")
        .fillet(3.0)
    )
    base = base.union(cradle_pod)

    # 6. Pedestal central elevado (Ø64.0 mm x 4.0 mm em z = 24.0..28.0 mm com chanfro 45°)
    pedestal_skirt = (
        cq.Workplane("XY")
        .workplane(offset=config.RING_MOAT_Z - 0.2)
        .circle(config.PEDESTAL_RADIUS)
        .extrude(config.PEDESTAL_HEIGHT - config.PEDESTAL_CHAMFER + 0.2)
    )
    pedestal_bevel = (
        cq.Workplane("XY")
        .workplane(offset=config.RING_MOAT_Z + config.PEDESTAL_HEIGHT - config.PEDESTAL_CHAMFER)
        .circle(config.PEDESTAL_RADIUS)
        .workplane(offset=config.PEDESTAL_CHAMFER)
        .circle(config.PEDESTAL_RADIUS - config.PEDESTAL_CHAMFER)
        .loft(ruled=True)
    )
    base = base.union(pedestal_skirt).union(pedestal_bevel)

    # Duas fendas paralelas curvas para os anéis no topo do pedestal (z = 28.0 -> 16.0 mm)
    half_sep = config.RING_SLOT_SPACING_X / 2.0
    for sx in (-half_sep, half_sep):
        base = base.cut(_ring_slot_cutter(sx))

    try:
        base = base.edges(
            cq.selectors.BoxSelector(
                (-12.0, -12.5, config.PEDESTAL_TOP_Z - 0.05),
                (12.0, 12.5, config.PEDESTAL_TOP_Z + 0.05),
            )
        ).fillet(config.RING_SLOT_FILLET)
    except Exception:
        pass

    # 7. Gravação em baixo-relevo (0.50 mm) no rebaixo perimetral: 'while(alive) { love(you); }'
    for moat_batch in _build_moat_engraving_batches():
        base = cq.Workplane("XY").add(base.val().cut(moat_batch))

    # 8. Recorte frontal ergonômico de polegar (thumb notch chanfrado em 6h / -Y)
    thumb_notch = _build_thumb_notch_cutter(
        width=config.THUMB_NOTCH_WIDTH,
        y_inner=config.THUMB_NOTCH_Y_INNER,
        z_bot=config.THUMB_NOTCH_Z_MIN,
        z_top=config.BASE_HEIGHT + 0.5,
        bevel_x=4.5,
        bevel_z=2.3,
    )
    base = base.cut(thumb_notch)

    # 9. Rebaixo inferior para bottom_cover.stl (Ø102.5 x 2.05 mm) + 4 torres M2
    bottom_recess = (
        cq.Workplane("XY")
        .workplane(offset=-0.2)
        .circle(config.BOTTOM_RECESS_DIAM / 2.0)
        .extrude(2.25)
    )
    base = base.cut(bottom_recess)

    for bx, by in config.M2_POSITIONS:
        boss = (
            cq.Workplane("XY")
            .workplane(offset=2.05)
            .center(bx, by)
            .circle(config.M2_BOSS_DIAM / 2.0)
            .extrude(9.5)
        )
        base = base.union(boss)
    for bx, by in config.M2_POSITIONS:
        pilot = (
            cq.Workplane("XY")
            .workplane(offset=1.9)
            .center(bx, by)
            .circle(config.M2_PILOT_DIAM / 2.0)
            .extrude(config.M2_PILOT_DEPTH)
        )
        base = base.cut(pilot)

    # 10. Suporte interno do módulo TP4056 (12h / +Y)
    rail_x_mid = config.TP4056_BOARD_W / 2.0 + config.TP4056_RAIL_T / 2.0
    rail_len = config.TP4056_Y_MAX - config.TP4056_Y_MIN
    rail_y_mid = 0.5 * (config.TP4056_Y_MIN + config.TP4056_Y_MAX)
    for side in (-1.0, 1.0):
        wall = (
            cq.Workplane("XY")
            .workplane(offset=8.4)
            .center(side * rail_x_mid, rail_y_mid)
            .rect(config.TP4056_RAIL_T, rail_len)
            .extrude(config.ELEC_CAVITY_Z_MAX - 8.4 + 0.5)
        )
        shelf = (
            cq.Workplane("XY")
            .workplane(offset=config.TP4056_SHELF_Z)
            .center(side * (config.TP4056_BOARD_W / 2.0 - 0.75), rail_y_mid)
            .rect(1.6, rail_len)
            .extrude(config.ELEC_CAVITY_Z_MAX - config.TP4056_SHELF_Z + 0.5)
        )
        base = base.union(wall).union(shelf)
    tp_stop = (
        cq.Workplane("XY")
        .workplane(offset=9.5)
        .center(0.0, config.TP4056_Y_MIN - 1.0)
        .rect(config.TP4056_BOARD_W + 2.0 * config.TP4056_RAIL_T, 2.0)
        .extrude(config.ELEC_CAVITY_Z_MAX - 9.5 + 0.5)
    )
    base = base.union(tp_stop)

    # 11. Colar interno do alto-falante 28 mm em 3h (+X = 30.5 mm) com janela acústica
    spk_collar = (
        cq.Workplane("XY")
        .workplane(offset=config.SPEAKER_RING_Z_MIN)
        .center(config.SPEAKER_RING_CENTER_X, config.SPEAKER_RING_CENTER_Y)
        .circle(config.SPEAKER_OD / 2.0)
        .circle(config.SPEAKER_ID / 2.0)
        .extrude(config.ELEC_CAVITY_Z_MAX - config.SPEAKER_RING_Z_MIN + 0.5)
    )
    base = base.union(spk_collar)
    spk_gap = (
        cq.Workplane("XY")
        .workplane(offset=config.SPEAKER_RING_Z_MIN - 0.2)
        .center(config.SPEAKER_RING_CENTER_X + config.SPEAKER_OD / 2.0 - 1.0, 0.0)
        .rect(6.0, 12.0)
        .extrude(4.5)
    )
    base = base.cut(spk_gap)

    # 12. Recorte traseiro padrão USB-C (9.2 x 3.4 mm) na face plana traseira (+Y = 55.5 mm)
    usbc_bezel = (
        cq.Workplane("XZ")
        .workplane(offset=-config.USBC_BEZEL_Y_INNER)
        .center(0.0, config.USBC_CUT_Z_CENTER)
        .slot2D(config.USBC_BEZEL_W, config.USBC_BEZEL_H, 0.0)
        .extrude(-4.0)
    )
    base = base.cut(usbc_bezel)

    usbc_slot = (
        cq.Workplane("XZ")
        .workplane(offset=-47.0)
        .center(0.0, config.USBC_CUT_Z_CENTER)
        .slot2D(config.USBC_CUT_W, config.USBC_CUT_H, 0.0)
        .extrude(-11.0)
    )
    base = base.cut(usbc_slot)

    # 13. Grade acústica discreta hexagonal (7 microfuros Ø1.8 mm) na face plana direita (+X = 55.5 mm)
    hex_offsets = [(0.0, 0.0)] + [
        (
            config.SPEAKER_HEX_RING_R * math.cos(math.radians(60.0 * k)),
            config.SPEAKER_HEX_RING_R * math.sin(math.radians(60.0 * k)),
        )
        for k in range(6)
    ]
    for hy, hz in hex_offsets:
        hole = (
            cq.Workplane("YZ")
            .workplane(offset=46.5)
            .center(hy, config.SPEAKER_GRILLE_Z + hz)
            .circle(config.SPEAKER_HOLE_DIAM / 2.0)
            .extrude(11.0)
        )
        base = base.cut(hole)

    # 14. Alojamento oculto do sensor Reed Switch em 6h (-Y, abaixo do ímã da tampa) + acesso à cavidade
    reed_slot = (
        cq.Workplane("XY")
        .workplane(offset=config.ELEC_CAVITY_Z_MAX - 0.5)
        .center(config.MAGNET_X, config.MAGNET_Y)
        .rect(config.REED_POCKET_LEN_X, config.REED_POCKET_W_Y)
        .extrude(config.REED_POCKET_Z_TOP - (config.ELEC_CAVITY_Z_MAX - 0.5))
    )
    reed_throat = (
        cq.Workplane("XY")
        .workplane(offset=config.ELEC_CAVITY_Z_MAX - 0.5)
        .center(config.MAGNET_X, -48.7)
        .rect(config.REED_POCKET_LEN_X, 4.4)  # y = -50.9..-46.5 entra na cavidade R=48 mm em z=19.5..22.8
        .extrude(3.3)
    )
    base = base.cut(reed_slot).cut(reed_throat)

    # 15. Canaleta inclinada oculta levando os 2 fios da dobradiça (12h) para a cavidade eletrônica
    wire_chute = (
        cq.Workplane("XY")
        .workplane(offset=config.ELEC_CAVITY_Z_MAX - 0.5)
        .center(0.0, 47.0)
        .rect(4.0, 2.4)
        .workplane(offset=config.BASE_HEIGHT + 0.5 - (config.ELEC_CAVITY_Z_MAX - 0.5))
        .center(0.0, 5.7)  # y = 52.7 mm, alinhado a WIRE_CH_Y_MIN..MAX (51.9..53.5)
        .rect(4.0, 2.0)
        .loft(ruled=True)
    )
    base = base.cut(wire_chute)

    return base


def build_bottom_cover() -> cq.Workplane:
    """Peça 4 — Tampa do Fundo (bottom_cover.stl): disco Ø102.0 x 2.0 mm com 4 furos M2 escareados."""
    cover = (
        cq.Workplane("XY")
        .circle(config.COVER_RADIUS)
        .extrude(config.COVER_THICKNESS)
        .edges("<Z or >Z")
        .chamfer(0.30)
    )

    for bx, by in config.M2_POSITIONS:
        cover = (
            cover.faces("<Z")
            .workplane(centerOption="CenterOfBoundBox")
            .center(bx, by)
            .cskHole(config.COVER_M2_CLEAR_DIAM, config.COVER_M2_CSK_DIAM, config.COVER_M2_CSK_ANGLE)
        )

    pry_notch = (
        cq.Workplane("XY")
        .workplane(offset=-0.2)
        .center(0.0, config.COVER_RADIUS)
        .rect(3.6, 1.6)
        .extrude(1.0)
    )
    cover = cover.cut(pry_notch)

    return cover


def rotate_lid(wp_in_lid_frame: cq.Workplane, angle_deg: float) -> cq.Workplane:
    """Translada sólido local da tampa para z=BASE_HEIGHT e gira `angle_deg` ao redor do eixo da dobradiça."""
    positioned = wp_in_lid_frame.translate((0.0, 0.0, config.BASE_HEIGHT))
    if abs(angle_deg) < 1e-6:
        return positioned
    return positioned.rotate(
        (0.0, config.HINGE_Y_PIN, config.HINGE_Z_PIN_GLOBAL),
        (-1.0, config.HINGE_Y_PIN, config.HINGE_Z_PIN_GLOBAL),
        angle_deg,
    )


def verify_kinematics(lid: cq.Workplane, bezel: cq.Workplane, base: cq.Workplane, cover: cq.Workplane) -> dict:
    """Verifica ausência de interferência no conjunto (tampa, bezel, PCB, base e tampa do fundo)."""
    results: dict[str, object] = {}

    for label, wp in (("lid", lid), ("bezel", bezel), ("base", base), ("cover", cover)):
        solids = wp.solids().vals()
        if len(solids) != 1:
            raise RuntimeError(f"Peça {label} gerou {len(solids)} sólidos (esperado: 1 único sólido contínuo).")
        if not solids[0].isValid():
            raise RuntimeError(f"B-Rep da peça {label} é inválido!")

    # Bezel posicionado em z_lid = 0.05..2.00 mm (STL descansando em z=0..1.95 mm)
    bezel_in_lid = bezel.translate((0.0, 0.0, 0.05))

    cover_base_inter = cover.intersect(base).val().Volume()
    results["cover_base_interference_mm3"] = round(float(cover_base_inter), 4)
    if cover_base_inter > 1e-3:
        raise RuntimeError(f"Colisão entre bottom_cover e base: {cover_base_inter:.4f} mm³")

    bezel_lid_inter = bezel_in_lid.intersect(lid).val().Volume()
    results["bezel_lid_interference_mm3"] = round(float(bezel_lid_inter), 4)
    if bezel_lid_inter > 1e-3:
        raise RuntimeError(f"Colisão entre bezel e tampa: {bezel_lid_inter:.4f} mm³")

    # PCB virtual Ø100.0 x 1.6 mm encaixada em z_lid = 2.05..3.65 mm (F.Cu voltado para -Z)
    pcb_disk = (
        cq.Workplane("XY")
        .workplane(offset=config.BEZEL_SEAT_DEPTH + 0.05)
        .circle(config.PCB_DIAM / 2.0)
        .extrude(config.PCB_THICKNESS)
    )
    pcb_lid_inter = pcb_disk.intersect(lid).val().Volume()
    results["pcb_lid_interference_mm3"] = round(float(pcb_lid_inter), 4)
    if pcb_lid_inter > 1e-3:
        raise RuntimeError(f"Colisão entre PCB Ø100 x 1.6 mm e rebaixo da tampa: {pcb_lid_inter:.4f} mm³")

    pcb_bezel_inter = pcb_disk.intersect(bezel_in_lid).val().Volume()
    results["pcb_bezel_interference_mm3"] = round(float(pcb_bezel_inter), 4)
    if pcb_bezel_inter > 1e-3:
        raise RuntimeError(f"Colisão entre PCB Ø100 x 1.6 mm e bezel interno: {pcb_bezel_inter:.4f} mm³")

    sweep: dict[str, float] = {}
    for ang in (0.0, 30.0, 60.0, 90.0, 95.0, 98.5):
        vol_lid = rotate_lid(lid, ang).intersect(base).val().Volume()
        vol_bez = rotate_lid(bezel_in_lid, ang).intersect(base).val().Volume()
        vol = vol_lid + vol_bez
        sweep[f"{ang:g}deg"] = round(float(vol), 4)
        if vol > 1e-2:
            raise RuntimeError(f"Interferência na dobradiça em {ang}°: {vol:.4f} mm³")

    stop_vol = rotate_lid(lid, 102.5).intersect(base).val().Volume()
    sweep["102.5deg_stop"] = round(float(stop_vol), 4)
    if stop_vol <= 0.1:
        raise RuntimeError(f"Batente de 100° não atuou em 102.5° (volume={stop_vol:.4f} mm³)")

    results["hinge_sweep_mm3"] = sweep
    return results
