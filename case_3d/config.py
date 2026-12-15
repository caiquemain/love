"""Parâmetros dimensionais e de montagem da caixa musical / porta-anéis estilo astrolábio.

Convenção do sistema global de coordenadas (mm):
  - Origem (0, 0, 0): centro da base inferior com a tampa fechada.
  - Eixo +Z: para cima (Base: 0..35.5 mm | Tampa fechada: 35.5..48.5 mm).
  - Eixo -Y (posição 6 horas / frente): entalhe do polegar, ímã oculto, Reed Switch e texto frontal.
  - Eixo +Y (posição 12 horas / trás): dobradiça 100°, túnel de fios e recorte USB-C do TP4056.
  - Eixo +X (posição 3 horas / direita): grade acústica hexagonal e colar do alto-falante 28 mm.
"""

from __future__ import annotations

import math


# =============================================================================
# 1. Corpo Poligonal Facetado (16 Lados), Cintura Escalonada e Tolerâncias JLCPCB
# =============================================================================
BODY_SIDES: int = 16
OUTER_APOTHEM: float = 55.5  # distância entre faces planas opostas = 111.0 mm
OUTER_DIAM: float = 2.0 * OUTER_APOTHEM  # 111.0 mm (flat-to-flat)
OUTER_RADIUS: float = OUTER_APOTHEM / math.cos(math.pi / BODY_SIDES)  # ~56.587 mm (vértices)

CHAMFER_OUTER: float = 1.2
WAIST_STEP: float = 1.2
WAIST_APOTHEM: float = OUTER_APOTHEM - WAIST_STEP  # 54.3 mm na cintura
SEAM_BEVEL: float = 0.35

PCB_DIAM: float = 100.0
PCB_THICKNESS: float = 1.6
FIT_CLEARANCE: float = 0.20


# =============================================================================
# 2. Peça 1 — Tampa Superior Estilo Astrolábio + PCB Invertida (lid_pcb_holder.stl)
# =============================================================================
LID_HEIGHT: float = 13.0  # local z = 0..13.0 mm (inclui coroa escalonada em 2 degraus)

# Coroa superior escalonada em 2 degraus + relevo de astrolábio (0.60 mm)
CROWN_T1_R: float = 50.5
CROWN_T1_Z0: float = 10.6
CROWN_T1_Z1: float = 11.8
CROWN_T1_CHAMFER: float = 0.5

CROWN_T2_R: float = 44.8
CROWN_T2_Z0: float = 11.8
CROWN_T2_Z1: float = LID_HEIGHT  # 13.0 mm (topo do mostrador)
CROWN_T2_CHAMFER: float = 0.5

ASTROLABE_DEPTH: float = 0.60
ASTROLABE_TEXT: str = "2026.06.06 • ARACAJU"

# Rebaixo interno invertido da PCB (F.Cu voltada para baixo) + sede do aro/bezel
BEZEL_SEAT_DIAM: float = 102.2
BEZEL_SEAT_RADIUS: float = BEZEL_SEAT_DIAM / 2.0  # 51.10 mm
BEZEL_SEAT_DEPTH: float = 2.0  # z_lid = 0.0..2.0

PCB_RECESS_DIAM: float = 100.5
PCB_RECESS_RADIUS: float = PCB_RECESS_DIAM / 2.0  # 50.25 mm
PCB_RECESS_DEPTH: float = 1.8  # z_lid = 2.0..3.8 (PCB em z_lid = 2.05..3.65, face F.Cu em 2.05)

# Cavidade interna acima dos componentes SMD traseiros (z_lid = 3.8..8.3 mm; teto sólido >= 4.1 mm)
SMD_CAVITY_DIAM: float = 92.0
SMD_CAVITY_RADIUS: float = SMD_CAVITY_DIAM / 2.0  # 46.0 mm
SMD_CAVITY_DEPTH: float = 4.5  # z_lid = 3.8..8.3

# Alívio do conector USB-C SMD na borda traseira (+Y / 12h) voltada para a dobradiça
USBC_RELIEF_W: float = 13.6
USBC_RELIEF_Y_MIN: float = 43.0
USBC_RELIEF_Y_MAX: float = 50.25
USBC_RELIEF_Z_MIN: float = 3.8
USBC_RELIEF_Z_MAX: float = 7.6  # 3.8 mm livres acima do teto da PCB

# Canaleta discreta de 2 fios direto da borda 12h até o vão central da dobradiça
WIRE_CH_REAR_W: float = 3.6
WIRE_CH_Y_MIN: float = 51.9
WIRE_CH_Y_MAX: float = 53.5
WIRE_CH_Z_MAX: float = 6.4

# Alojamento oculto para ímã de neodímio Ø6 x 2 mm em 6h (-Y) acima da borda da PCB
MAGNET_POCKET_DIAM: float = 6.2
MAGNET_POCKET_DEPTH: float = 2.2
MAGNET_X: float = 0.0
MAGNET_Y: float = -49.6  # z_lid = 3.8..6.0 (inserido antes da PCB; oculto pelo bezel)

# Chanfro ergonômico frontal inferior da tampa (6h) alinhado ao thumb notch da base
LID_THUMB_WIDTH: float = 19.0
LID_THUMB_Y_INNER: float = -53.2
LID_THUMB_Z_MAX: float = 3.0


# =============================================================================
# 3. Peça 2 — Aro / Bezel Interno Chanfrado de Retenção da PCB (lid_bezel_ring.stl)
# =============================================================================
BEZEL_OD: float = 101.8
BEZEL_OUTER_RADIUS: float = BEZEL_OD / 2.0  # 50.90 mm (folga radial 0.20 mm na sede)
PCB_RETENTION_LIP: float = 1.2
BEZEL_ID: float = PCB_DIAM - 2.0 * PCB_RETENTION_LIP  # 97.60 mm (sobrepõe 1.2 mm na borda PCB)
BEZEL_INNER_RADIUS: float = BEZEL_ID / 2.0  # 48.80 mm
BEZEL_HEIGHT: float = 1.95  # encaixa em z_lid = 0.05..2.00 mm (STL apoiado em z = 0..1.95)
BEZEL_SHELF_THICKNESS: float = 0.60  # apoio plano na borda da PCB
BEZEL_INNER_OPEN_RADIUS: float = 49.90  # chanfro joalheiro interno de 48.80 -> 49.90 mm


# =============================================================================
# 4. Dobradiça Traseira Integrada (+Y / 12 horas) com Batente em 100°
# =============================================================================
HINGE_Y_PIN: float = 57.5
HINGE_Z_PIN_GLOBAL: float = 35.5  # igual a BASE_HEIGHT
HINGE_PIN_HOLE_DIAM: float = 2.25  # para pino metálico / filamento de 2.0 mm
HINGE_KNUCKLE_R: float = 3.6
HINGE_CLEARANCE_R: float = 3.95
HINGE_OPEN_LIMIT_DEG: float = 100.0

BASE_KNUCKLE_SPANS_X: tuple[tuple[float, float], ...] = ((-16.0, -9.2), (9.2, 16.0))
LID_KNUCKLE_SPANS_X: tuple[tuple[float, float], ...] = ((-8.9, -2.5), (2.5, 8.9))
BASE_STOP_SPANS_X: tuple[tuple[float, float], ...] = ((-8.8, -2.6), (2.6, 8.8))


# =============================================================================
# 5. Peça 3 — Base Porta-Anéis com Pedestal Elevado e Inscrição (base_ring_box.stl)
# =============================================================================
BASE_HEIGHT: float = 35.5  # global z = 0..35.5 mm

# Galeria superior aberta e rebaixo perimetral gravado (moat em z = 24.0 mm)
RING_MOAT_Z: float = 24.0
RING_WELL_R_BOT: float = 44.5
RING_WELL_R_TOP: float = 47.5

# Pedestal central elevado (64 mm Ø x 4 mm de altura com chanfro 45° na borda)
PEDESTAL_DIAM: float = 64.0
PEDESTAL_RADIUS: float = PEDESTAL_DIAM / 2.0  # 32.0 mm
PEDESTAL_HEIGHT: float = 4.0  # z = 24.0..28.0 mm
PEDESTAL_CHAMFER: float = 2.2  # 45°: vertical 24.0..25.8, chanfro 25.8..28.0 (topo R=29.8)
PEDESTAL_TOP_Z: float = RING_MOAT_Z + PEDESTAL_HEIGHT  # 28.0 mm

# Duas fendas paralelas curvas para os anéis (+0.6 mm folga p/ veludo)
RING_SLOT_LENGTH: float = 22.0 + 0.6  # 22.6 mm
RING_SLOT_WIDTH: float = 3.5 + 0.6    # 4.1 mm
RING_SLOT_DEPTH: float = 12.0         # fundo central em z = 16.0 mm
RING_SLOT_CURVE_RISE: float = 2.6
RING_SLOT_SPACING_X: float = 16.0     # centros x = -8.0 e +8.0 mm
RING_SLOT_FILLET: float = 0.8

# Cápsula protetora fechada sob as 2 fendas (isola do compartimento eletrônico)
RING_POD_HALF_X: float = 12.2
RING_POD_HALF_Y: float = 13.5
RING_POD_BOTTOM_Z: float = 14.0  # 2.0 mm de fundo sólido abaixo das fendas (z=16.0)

# Gravação em baixo-relevo (0.50 mm) no rebaixo perimetral
MOAT_TEXT: str = "while(alive) { love(you); }"
MOAT_TEXT_DEPTH: float = 0.50
MOAT_TEXT_RADIUS: float = 38.2
MOAT_TEXT_SIZE: float = 3.1
MOAT_TEXT_STEP_DEG: float = 3.25

# Recorte frontal ergonômico de polegar (thumb notch chanfrado em 6h)
THUMB_NOTCH_WIDTH: float = 20.0
THUMB_NOTCH_Y_INNER: float = -52.0
THUMB_NOTCH_Z_MIN: float = 31.6

# Cavidade eletrônica inferior (Ø96.0 mm x 18.0 mm de altura: z = 2.0..20.0 mm)
ELEC_CAVITY_DIAM: float = 96.0
ELEC_CAVITY_RADIUS: float = ELEC_CAVITY_DIAM / 2.0  # 48.0 mm
ELEC_CAVITY_Z_MIN: float = 2.0
ELEC_CAVITY_Z_MAX: float = 20.0

# Rebaixo da tampa de fundo + 4 torres para microparafusos M2
BOTTOM_RECESS_DIAM: float = 102.5
BOTTOM_RECESS_DEPTH: float = 2.15
M2_BOLT_CIRCLE_R: float = 46.5
M2_ANGLES_DEG: tuple[float, ...] = (45.0, 135.0, 225.0, 315.0)
M2_BOSS_DIAM: float = 5.4
M2_PILOT_DIAM: float = 1.75
M2_PILOT_DEPTH: float = 7.5
M2_POSITIONS: tuple[tuple[float, float], ...] = tuple(
    (M2_BOLT_CIRCLE_R * math.cos(math.radians(a)), M2_BOLT_CIRCLE_R * math.sin(math.radians(a)))
    for a in M2_ANGLES_DEG
)

# Alojamento oculto do sensor Reed Switch em 6h (-Y exatamente abaixo do ímã da tampa)
REED_POCKET_LEN_X: float = 15.0
REED_POCKET_W_Y: float = 2.6
REED_POCKET_Z_TOP: float = 30.8  # preserva >= 0.8 mm abaixo do thumb notch e 3.5 mm até topo

# Recorte traseiro padrão USB-C (9.2 x 3.4 mm) + trilhos de apoio do módulo TP4056
USBC_CUT_W: float = 9.2
USBC_CUT_H: float = 3.4
USBC_CUT_Z_CENTER: float = 8.5
USBC_BEZEL_W: float = 11.4
USBC_BEZEL_H: float = 5.6
USBC_BEZEL_Y_INNER: float = 54.3  # face traseira plana em y=55.5 mm (alívio de 1.2 mm)

TP4056_BOARD_W: float = 17.4
TP4056_RAIL_T: float = 1.8
TP4056_Y_MIN: float = 22.0
TP4056_Y_MAX: float = 48.0
TP4056_SHELF_Z: float = 11.4

# Grade acústica discreta hexagonal (7 microfuros Ø1.8 mm) na parede lateral direita (+X)
SPEAKER_HOLE_DIAM: float = 1.8
SPEAKER_HEX_RING_R: float = 3.8
SPEAKER_GRILLE_Z: float = 10.5
SPEAKER_RING_CENTER_X: float = 30.5
SPEAKER_RING_CENTER_Y: float = 0.0
SPEAKER_ID: float = 28.6
SPEAKER_OD: float = 31.6
SPEAKER_RING_Z_MIN: float = 14.0


# =============================================================================
# 6. Peça 4 — Tampa do Fundo (bottom_cover.stl)
# =============================================================================
COVER_DIAM: float = 102.0
COVER_RADIUS: float = COVER_DIAM / 2.0  # 51.0 mm
COVER_THICKNESS: float = 2.0
COVER_M2_CLEAR_DIAM: float = 2.3
COVER_M2_CSK_DIAM: float = 4.2
COVER_M2_CSK_ANGLE: float = 90.0
