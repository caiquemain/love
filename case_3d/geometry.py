"""Construtores B-Rep paramétricos (CadQuery / OpenCascade) para as 3 peças do estojo 3D."""

from __future__ import annotations

import math

import cadquery as cq

from . import config


def _stadium_2d(wp: cq.Workplane, length: float, width: float) -> cq.Workplane:
    """Desenha um perfil oblongo (slot2D) com comprimento ao longo de Y e largura ao longo de X."""
    # cq.Workplane.slot2D(length, diameter, angle) orienta comprimento ao longo de X; 90° gira para Y.
    return wp.slot2D(length, width, 90.0)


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
    """Cria um sólido de setor anular no plano YZ centrado em (y_c, z_c), extrudado em X."""
    pts: list[tuple[float, float]] = []
    for i in range(n_pts + 1):
        ang = math.radians(deg_start + (deg_end - deg_start) * i / n_pts)
        pts.append((y_c + r_out * math.cos(ang), z_c + r_out * math.sin(ang)))
    for i in range(n_pts, -1, -1):
        ang = math.radians(deg_start + (deg_end - deg_start) * i / n_pts)
        pts.append((y_c + r_in * math.cos(ang), z_c + r_in * math.sin(ang)))

    width = x_max - x_min
    return (
        cq.Workplane("YZ")
        .workplane(offset=x_min)
        .polyline(pts)
        .close()
        .extrude(width)
    )


def _wire_arc_groove_solid(
    r_in: float,
    r_out: float,
    z_min: float,
    z_max: float,
    ang_deg_start: float,
    ang_deg_end: float,
    n_pts: int = 48,
) -> cq.Workplane:
    """Canal curvo no plano XY (ângulo medido a partir de +X no sentido anti-horário)."""
    pts: list[tuple[float, float]] = []
    for i in range(n_pts + 1):
        ang = math.radians(ang_deg_start + (ang_deg_end - ang_deg_start) * i / n_pts)
        pts.append((r_out * math.cos(ang), r_out * math.sin(ang)))
    for i in range(n_pts, -1, -1):
        ang = math.radians(ang_deg_start + (ang_deg_end - ang_deg_start) * i / n_pts)
        pts.append((r_in * math.cos(ang), r_in * math.sin(ang)))

    return (
        cq.Workplane("XY")
        .workplane(offset=z_min)
        .polyline(pts)
        .close()
        .extrude(z_max - z_min)
    )


def build_lid() -> cq.Workplane:
    """Peça 1 — Tampa Superior (lid_pcb_holder.stl) no sistema local z = 0..10.0 mm."""
    # 1. Cilindro principal com fillet superior de 1.5 mm e chanfro sutil na borda inferior
    lid = (
        cq.Workplane("XY")
        .circle(config.OUTER_RADIUS)
        .extrude(config.LID_HEIGHT)
        .edges(">Z")
        .fillet(config.OUTER_FILLET)
        .edges("<Z")
        .chamfer(config.SEAM_CHAMFER)
    )

    # 2. Nós internos da dobradiça traseira (+Y) em local z=0.0 (global z=32.0, y=56.0)
    # Com pequeno ressalto angular (0°..+18°) que encosta no batente da Base em 100°
    for x0, x1 in config.LID_KNUCKLE_SPANS_X:
        w = x1 - x0
        # Braço de ligação entre a parede traseira (y=48) e o eixo (y=56)
        arm = (
            cq.Workplane("YZ")
            .workplane(offset=x0)
            .polyline(
                [
                    (48.0, 0.0),
                    (config.HINGE_Y_PIN, 0.0),
                    (config.HINGE_Y_PIN, config.HINGE_KNUCKLE_R),
                    (52.2, 6.4),
                    (48.0, 6.4),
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
        # Aba do batente mecânico em φ ∈ [0°, +20°] acima de z=0 (gira até -100° para parar)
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

    # 3. Folga cilíndrica para os dois nós externos da Base (0°..100° sem colisão)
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

    # 4. Furo do pino metálico / filamento de 2.0 mm no eixo da dobradiça
    pin_hole = (
        cq.Workplane("YZ")
        .workplane(offset=-17.0)
        .center(config.HINGE_Y_PIN, 0.0)
        .circle(config.HINGE_PIN_HOLE_DIAM / 2.0)
        .extrude(34.0)
    )
    lid = lid.cut(pin_hole)

    # 5. Rebaixo superior para encaixar a PCB de 100.0 x 1.6 mm nivelada (Ø100.5 x 1.8 mm)
    pcb_recess = (
        cq.Workplane("XY")
        .workplane(offset=config.LID_HEIGHT - config.PCB_RECESS_DEPTH)
        .circle(config.PCB_RECESS_RADIUS)
        .extrude(config.PCB_RECESS_DEPTH + 1.0)
    )
    lid = lid.cut(pcb_recess)

    # 6. Cavidade interna de 92.0 mm Ø x 4.5 mm para componentes SMD sob a PCB (z = 3.7..8.2 mm)
    smd_cavity = (
        cq.Workplane("XY")
        .workplane(offset=config.LID_HEIGHT - config.PCB_RECESS_DEPTH - config.SMD_CAVITY_DEPTH)
        .circle(config.SMD_CAVITY_RADIUS)
        .extrude(config.SMD_CAVITY_DEPTH + 0.5)
    )
    lid = lid.cut(smd_cavity)

    # 7. Alívio local na posição 6 horas (-Y) para o conector USB-C SMD (C2681548) sob a PCB
    usbc_pocket = (
        cq.Workplane("XY")
        .workplane(offset=config.USBC_RELIEF_Z_MIN)
        .center(0.0, 0.5 * (config.USBC_RELIEF_Y_MIN + config.USBC_RELIEF_Y_MAX))
        .rect(config.USBC_RELIEF_W, config.USBC_RELIEF_Y_MAX - config.USBC_RELIEF_Y_MIN)
        .extrude(config.LID_HEIGHT - config.PCB_RECESS_DEPTH - config.USBC_RELIEF_Z_MIN + 0.4)
    )
    lid = lid.cut(usbc_pocket)

    # 8. Canal discreto interno para 2 fios do USB-C (6h, -90°) pelo aro (+X) até a dobradiça (12h, +90°)
    wire_arc = _wire_arc_groove_solid(
        r_in=config.WIRE_CH_INNER_R,
        r_out=config.WIRE_CH_OUTER_R,
        z_min=config.WIRE_CH_Z_MIN,
        z_max=config.WIRE_CH_Z_MAX,
        ang_deg_start=-84.0,
        ang_deg_end=88.0,
        n_pts=48,
    )
    lid = lid.cut(wire_arc)

    # Ligação direta do alívio USB-C (-84°) ao início do canal lateral
    usbc_wire_join = (
        cq.Workplane("XY")
        .workplane(offset=config.WIRE_CH_Z_MIN)
        .center(5.5, -46.8)
        .rect(4.5, 3.0)
        .extrude(config.WIRE_CH_Z_MAX - config.WIRE_CH_Z_MIN + 0.4)
    )
    lid = lid.cut(usbc_wire_join)

    # Túnel traseiro centralizado em 12h (entre os 2 nós da tampa: x ∈ [-2.5, +2.5]) saindo p/ a base
    rear_wire_exit = (
        cq.Workplane("XY")
        .workplane(offset=-0.2)
        .center(0.0, 50.0)
        .rect(config.WIRE_CH_REAR_W, 9.2)
        .extrude(config.WIRE_CH_Z_MAX + 0.2)
    )
    lid = lid.cut(rear_wire_exit)

    # Ligação em 12h do arco (+88°) até o túnel central x ∈ [-1.8, +1.8]
    rear_arc_join = (
        cq.Workplane("XY")
        .workplane(offset=config.WIRE_CH_Z_MIN)
        .center(1.5, 47.0)
        .rect(4.2, 2.8)
        .extrude(config.WIRE_CH_Z_MAX - config.WIRE_CH_Z_MIN)
    )
    lid = lid.cut(rear_arc_join)

    # 9. Alojamento oculto na face inferior (6h) para ímã de neodímio Ø6.2 x 2.2 mm
    magnet_pocket = (
        cq.Workplane("XY")
        .workplane(offset=-0.2)
        .center(config.MAGNET_X, config.MAGNET_Y)
        .circle(config.MAGNET_POCKET_DIAM / 2.0)
        .extrude(config.MAGNET_POCKET_DEPTH + 0.2)
    )
    lid = lid.cut(magnet_pocket)

    return lid


def _ring_slot_cutter(x_center: float) -> cq.Workplane:
    """Cria o cortador curvo de cada fenda porta-anel (22.6 x 4.1 x 12.0 mm no ponto central)."""
    # Perfil vertical oblongo de z=14.0..27.0 mm
    prism = (
        _stadium_2d(
            cq.Workplane("XY").workplane(offset=config.RING_STAGE_Z - config.RING_SLOT_DEPTH).center(x_center, 0.0),
            config.RING_SLOT_LENGTH,
            config.RING_SLOT_WIDTH,
        )
        .extrude(config.RING_SLOT_DEPTH + 1.5)
    )

    # Raio do cilindro horizontal ao longo de X que forma o berço curvo acompanhando o aro do anel
    half_len = config.RING_SLOT_LENGTH / 2.0
    rise = config.RING_SLOT_CURVE_RISE
    r_arc = (half_len**2 + rise**2) / (2.0 * rise)
    z_floor_mid = config.RING_STAGE_Z - config.RING_SLOT_DEPTH  # 14.0 mm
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
    """Peça 2 — Base Inferior Porta-Anéis (base_ring_box.stl) em z = 0..32.0 mm."""
    # 1. Cilindro sólido 108.0 x 32.0 mm com fillet inferior 1.5 mm e chanfro na junta superior
    base = (
        cq.Workplane("XY")
        .circle(config.OUTER_RADIUS)
        .extrude(config.BASE_HEIGHT)
        .edges("<Z")
        .fillet(config.OUTER_FILLET)
        .edges(">Z")
        .chamfer(config.SEAM_CHAMFER)
    )

    # 2. Nós externos da dobradiça traseira em z = 32.0, y = 56.0 (com reforço na parede)
    for x0, x1 in config.BASE_KNUCKLE_SPANS_X:
        w = x1 - x0
        arm = (
            cq.Workplane("YZ")
            .workplane(offset=x0)
            .polyline(
                [
                    (48.0, 22.0),
                    (52.2, 22.0),
                    (config.HINGE_Y_PIN + config.HINGE_KNUCKLE_R, 30.0),
                    (config.HINGE_Y_PIN + config.HINGE_KNUCKLE_R, 32.0),
                    (48.0, 32.0),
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

    # 3. Batente mecânico integral em exatamente 100° sob os nós internos da tampa
    for sx0, sx1 in config.BASE_STOP_SPANS_X:
        stop_wedge = _sector_prism_yz(
            y_c=config.HINGE_Y_PIN,
            z_c=config.BASE_HEIGHT,
            r_in=config.HINGE_CLEARANCE_R,
            r_out=5.60,
            deg_start=-148.0,
            deg_end=-config.HINGE_OPEN_LIMIT_DEG,
            x_min=sx0,
            x_max=sx1,
            n_pts=14,
        )
        # Ponte estrutural ligando o batente à parede traseira externa abaixo de z=27.6 mm
        stop_buttress = (
            cq.Workplane("YZ")
            .workplane(offset=sx0)
            .polyline([(49.5, 23.0), (54.4, 23.0), (55.2, 26.8), (52.0, 27.6), (49.5, 27.6)])
            .close()
            .extrude(sx1 - sx0)
        )
        base = base.union(stop_wedge).union(stop_buttress)

    # Folga cilíndrica na base para livre giro dos nós internos da tampa (R = 3.95 mm)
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

    # Furo do pino 2.0 mm através dos nós externos
    pin_hole = (
        cq.Workplane("YZ")
        .workplane(offset=-17.0)
        .center(config.HINGE_Y_PIN, config.BASE_HEIGHT)
        .circle(config.HINGE_PIN_HOLE_DIAM / 2.0)
        .extrude(34.0)
    )
    base = base.cut(pin_hole)

    # 4. Berço superior dos anéis (Ø92.0 mm, piso plano 6 mm abaixo da borda superior -> z = 26.0)
    ring_well = (
        cq.Workplane("XY")
        .workplane(offset=config.RING_STAGE_Z)
        .circle(config.RING_WELL_RADIUS)
        .extrude(config.BASE_HEIGHT - config.RING_STAGE_Z + 1.0)
    )
    base = base.cut(ring_well)

    # 5. Cavidade eletrônica inferior (Ø96.0 x 18.0 mm: z = 2.0..20.0), preservando cápsula central
    # A cápsula central sob as fendas mantém parede fechada >= 1.8 mm entre o berço e a eletrônica.
    elec_cavity = (
        cq.Workplane("XY")
        .workplane(offset=config.ELEC_CAVITY_Z_MIN)
        .circle(config.ELEC_CAVITY_RADIUS)
        .extrude(config.ELEC_CAVITY_Z_MAX - config.ELEC_CAVITY_Z_MIN)
    )
    # Remove apenas fora da cápsula central em z = 12.2..20.0 (ou faz união limpa da cápsula após corte)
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

    # 6. Corta as 2 fendas paralelas curvas na plataforma superior (z = 26.0 mm)
    half_sep = config.RING_SLOT_SPACING_X / 2.0
    for sx in (-half_sep, half_sep):
        cutter = _ring_slot_cutter(sx)
        base = base.cut(cutter)

    # Chanfro/arredondamento suave na boca das fendas (facilita forração em veludo)
    try:
        lip_pts = [(-half_sep, 0.0, config.RING_STAGE_Z), (half_sep, 0.0, config.RING_STAGE_Z)]
        # Seleciona arestas na cota z = 26.0 dentro da região dos anéis
        base = base.edges(
            cq.selectors.BoxSelector((-12.0, -12.5, config.RING_STAGE_Z - 0.05), (12.0, 12.5, config.RING_STAGE_Z + 0.05))
        ).fillet(config.RING_SLOT_FILLET)
    except Exception:
        pass

    # 7. Rebaixo inferior para bottom_cover.stl (Ø102.5 x 2.05 mm)
    bottom_recess = (
        cq.Workplane("XY")
        .workplane(offset=-0.2)
        .circle(config.BOTTOM_RECESS_DIAM / 2.0)
        .extrude(2.25)  # corta até z = 2.05 mm
    )
    base = base.cut(bottom_recess)

    # 8. Quatro torres integrais para microparafusos M2 (45°, 135°, 225°, 315°)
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

    # 9. Suporte interno do módulo carregador TP4056 alinhado ao recorte traseiro (+Y, 12h)
    rail_x_mid = config.TP4056_BOARD_W / 2.0 + config.TP4056_RAIL_T / 2.0  # 9.6 mm
    rail_len = config.TP4056_Y_MAX - config.TP4056_Y_MIN
    rail_y_mid = 0.5 * (config.TP4056_Y_MIN + config.TP4056_Y_MAX)
    for side in (-1.0, 1.0):
        # Parede guia lateral pendurada no teto z=20.0 até z=8.4
        wall = (
            cq.Workplane("XY")
            .workplane(offset=8.4)
            .center(side * rail_x_mid, rail_y_mid)
            .rect(config.TP4056_RAIL_T, rail_len)
            .extrude(config.ELEC_CAVITY_Z_MAX - 8.4 + 0.5)
        )
        # Aba superior de encosto em z=11.4..20.0 posicionando a placa TP4056 a 8.5 mm do fundo
        shelf = (
            cq.Workplane("XY")
            .workplane(offset=config.TP4056_SHELF_Z)
            .center(side * (config.TP4056_BOARD_W / 2.0 - 0.75), rail_y_mid)
            .rect(1.6, rail_len)
            .extrude(config.ELEC_CAVITY_Z_MAX - config.TP4056_SHELF_Z + 0.5)
        )
        base = base.union(wall).union(shelf)
    # Batente traseiro (y = 22.0) limitando a inserção do módulo TP4056 a 26 mm
    tp_stop = (
        cq.Workplane("XY")
        .workplane(offset=9.5)
        .center(0.0, config.TP4056_Y_MIN - 1.0)
        .rect(config.TP4056_BOARD_W + 2.0 * config.TP4056_RAIL_T, 2.0)
        .extrude(config.ELEC_CAVITY_Z_MAX - 9.5 + 0.5)
    )
    base = base.union(tp_stop)

    # 10. Colar interno do alto-falante de 28 mm em 3 horas (+X = 30.5 mm), com janela p/ a grade
    spk_collar = (
        cq.Workplane("XY")
        .workplane(offset=config.SPEAKER_RING_Z_MIN)
        .center(config.SPEAKER_RING_CENTER_X, config.SPEAKER_RING_CENTER_Y)
        .circle(config.SPEAKER_OD / 2.0)
        .circle(config.SPEAKER_ID / 2.0)
        .extrude(config.ELEC_CAVITY_Z_MAX - config.SPEAKER_RING_Z_MIN + 0.5)
    )
    base = base.union(spk_collar)
    # Abertura acústica no colar voltada para a parede +X (evita bloqueio lateral da câmara)
    spk_gap = (
        cq.Workplane("XY")
        .workplane(offset=config.SPEAKER_RING_Z_MIN - 0.2)
        .center(config.SPEAKER_RING_CENTER_X + config.SPEAKER_OD / 2.0 - 1.0, 0.0)
        .rect(6.0, 12.0)
        .extrude(4.5)
    )
    base = base.cut(spk_gap)

    # 11. Recorte traseiro padrão USB-C (9.2 x 3.4 mm) + rebaixo de alívio externo p/ plugue
    usbc_bezel = (
        cq.Workplane("XZ")
        .workplane(offset=-config.USBC_BEZEL_Y_INNER)
        .center(0.0, config.USBC_CUT_Z_CENTER)
        .slot2D(config.USBC_BEZEL_W, config.USBC_BEZEL_H, 0.0)
        .extrude(-4.0)  # extruda em +Y (normal de XZ aponta para -Y)
    )
    base = base.cut(usbc_bezel)

    usbc_slot = (
        cq.Workplane("XZ")
        .workplane(offset=-47.0)
        .center(0.0, config.USBC_CUT_Z_CENTER)
        .slot2D(config.USBC_CUT_W, config.USBC_CUT_H, 0.0)
        .extrude(-10.0)
    )
    base = base.cut(usbc_slot)

    # 12. Grade acústica discreta hexagonal (7 microfuros Ø1.8 mm) na parede direita (+X / 3h)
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
            .extrude(9.0)
        )
        base = base.cut(hole)

    # 13. Alojamento oculto do sensor Reed Switch (6h / -Y, abaixo do ímã da tampa)
    reed_slot = (
        cq.Workplane("XY")
        .workplane(offset=config.ELEC_CAVITY_Z_MAX - 0.5)
        .center(config.MAGNET_X, config.MAGNET_Y)
        .rect(config.REED_POCKET_LEN_X, config.REED_POCKET_W_Y)
        .extrude(config.REED_POCKET_Z_TOP - (config.ELEC_CAVITY_Z_MAX - 0.5))
    )
    base = base.cut(reed_slot)

    # 14. Passagem discreta dos 2 fios da dobradiça (12h / +Y) direto para a cavidade eletrônica
    rear_wire_tunnel = (
        cq.Workplane("XY")
        .workplane(offset=config.ELEC_CAVITY_Z_MAX - 0.5)
        .center(0.0, 50.8)
        .rect(4.0, 6.4)
        .extrude(config.BASE_HEIGHT - config.ELEC_CAVITY_Z_MAX + 1.0)
    )
    base = base.cut(rear_wire_tunnel)

    return base


def build_bottom_cover() -> cq.Workplane:
    """Peça 3 — Tampa do Fundo (bottom_cover.stl): disco Ø102.0 x 2.0 mm com 4 furos M2 escareados."""
    cover = (
        cq.Workplane("XY")
        .circle(config.COVER_RADIUS)
        .extrude(config.COVER_THICKNESS)
        .edges("<Z or >Z")
        .chamfer(0.30)
    )

    # 4 furos passantes M2 escareados na face inferior (z=0) para parafusos cabeçotes rentes
    for bx, by in config.M2_POSITIONS:
        cover = (
            cover.faces("<Z")
            .workplane(centerOption="CenterOfBoundBox")
            .center(bx, by)
            .cskHole(config.COVER_M2_CLEAR_DIAM, config.COVER_M2_CSK_DIAM, config.COVER_M2_CSK_ANGLE)
        )

    # Entalhe discreto de alavanca na borda traseira (+Y) para facilitar manutenção
    pry_notch = (
        cq.Workplane("XY")
        .workplane(offset=-0.2)
        .center(0.0, config.COVER_RADIUS)
        .rect(3.6, 1.6)
        .extrude(1.0)
    )
    cover = cover.cut(pry_notch)

    return cover


def rotate_lid(lid: cq.Workplane, angle_deg: float) -> cq.Workplane:
    """Translada a tampa local para o topo da base (z=32) e gira `angle_deg` ao redor do eixo X da dobradiça."""
    positioned = lid.translate((0.0, 0.0, config.BASE_HEIGHT))
    if abs(angle_deg) < 1e-6:
        return positioned
    # Rotação horária vista de +X (gira -Y para cima e +Y para trás -> eixo (-1, 0, 0))
    return positioned.rotate(
        (0.0, config.HINGE_Y_PIN, config.HINGE_Z_PIN_GLOBAL),
        (-1.0, config.HINGE_Y_PIN, config.HINGE_Z_PIN_GLOBAL),
        angle_deg,
    )


def verify_kinematics(lid: cq.Workplane, base: cq.Workplane, cover: cq.Workplane) -> dict:
    """Verifica ausência de interferência na montagem fechada, abertura 0..99° e batente em 100°."""
    results: dict[str, object] = {}

    # 1. Garante que cada peça é um único sólido B-Rep válido
    for label, wp in (("lid", lid), ("base", base), ("cover", cover)):
        solids = wp.solids().vals()
        if len(solids) != 1:
            raise RuntimeError(f"Peça {label} gerou {len(solids)} sólidos (esperado: 1 único sólido contínuo).")
        if not solids[0].isValid():
            raise RuntimeError(f"B-Rep da peça {label} é inválido!")

    # 2. Encaixe tampa de fundo <-> base
    cover_base_inter = cover.intersect(base).val().Volume()
    results["cover_base_interference_mm3"] = round(float(cover_base_inter), 4)
    if cover_base_inter > 1e-3:
        raise RuntimeError(f"Colisão entre bottom_cover e base: {cover_base_inter:.4f} mm³")

    # 3. Encaixe virtual da PCB Ø100.0 x 1.6 mm dentro do rebaixo da tampa
    pcb_disk = (
        cq.Workplane("XY")
        .workplane(offset=config.LID_HEIGHT - config.PCB_RECESS_DEPTH)
        .circle(config.PCB_DIAM / 2.0)
        .extrude(config.PCB_THICKNESS)
    )
    pcb_lid_inter = pcb_disk.intersect(lid).val().Volume()
    results["pcb_lid_interference_mm3"] = round(float(pcb_lid_inter), 4)
    if pcb_lid_inter > 1e-3:
        raise RuntimeError(f"Colisão entre PCB Ø100 x 1.6 mm e rebaixo da tampa: {pcb_lid_inter:.4f} mm³")

    # 4. Varredura cinemática da dobradiça (0°..99° livre, 102° travada pelo batente 100°)
    sweep: dict[str, float] = {}
    for ang in (0.0, 30.0, 60.0, 90.0, 98.5):
        vol = rotate_lid(lid, ang).intersect(base).val().Volume()
        sweep[f"{ang:g}deg"] = round(float(vol), 4)
        if vol > 1e-2:
            raise RuntimeError(f"Interferência na dobradiça em {ang}°: {vol:.4f} mm³")

    stop_vol = rotate_lid(lid, 102.5).intersect(base).val().Volume()
    sweep["102.5deg_stop"] = round(float(stop_vol), 4)
    if stop_vol <= 0.1:
        raise RuntimeError(f"Batente de 100° não atuou em 102.5° (volume={stop_vol:.4f} mm³)")

    results["hinge_sweep_mm3"] = sweep
    return results
