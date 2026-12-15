"""Parâmetros dimensionais e de montagem da caixa de música / porta-anéis em 3D.

Convenção do sistema global de coordenadas (mm):
  - Origem (0, 0, 0): centro da base inferior com a tampa fechada.
  - Eixo +Z: para cima (Base: 0..32 mm | Tampa fechada: 32..42 mm).
  - Eixo -Y (posição 6 horas / frente): conector USB-C da PCB, ímã da tampa e Reed switch.
  - Eixo +Y (posição 12 horas / trás): dobradiça 100°, entrada de fios e recorte USB-C do TP4056.
  - Eixo +X (posição 3 horas / direita): grade acústica hexagonal e suporte do alto-falante 28 mm.
"""

from __future__ import annotations

import math


# =============================================================================
# 1. Dimensões Gerais e Tolerâncias Industriais (JLCPCB SLA / MJF PA12)
# =============================================================================
OUTER_DIAM: float = 108.0
OUTER_RADIUS: float = OUTER_DIAM / 2.0  # 54.0 mm
OUTER_FILLET: float = 1.5
SEAM_CHAMFER: float = 0.4

PCB_DIAM: float = 100.0
PCB_THICKNESS: float = 1.6

# Folga padrão SLA/MJF entre peças móveis / encaixes
FIT_CLEARANCE: float = 0.25


# =============================================================================
# 2. Peça 1 — Tampa Superior (lid_pcb_holder.stl)
# =============================================================================
LID_HEIGHT: float = 10.0  # local z = 0..10.0 (fechada: global z = 32..42)

# Rebaixo superior preciso para a PCB circular de 100.0 x 1.6 mm
PCB_RECESS_DIAM: float = 100.5
PCB_RECESS_RADIUS: float = PCB_RECESS_DIAM / 2.0  # 50.25 mm
PCB_RECESS_DEPTH: float = 1.8  # piso em z_lid = 8.2 mm

# Cavidade interna sob a PCB para alojar os LEDs reverse-mount e resistores SMD
SMD_CAVITY_DIAM: float = 92.0
SMD_CAVITY_RADIUS: float = SMD_CAVITY_DIAM / 2.0  # 46.0 mm
SMD_CAVITY_DEPTH: float = 4.5  # z_lid = 3.7..8.2 mm (piso interno sólido de 3.7 mm)

# Alívio local do conector USB-C SMD (C2681548) em 6 horas (-Y) sob a PCB
USBC_RELIEF_W: float = 13.6
USBC_RELIEF_Y_MIN: float = -50.25
USBC_RELIEF_Y_MAX: float = -43.0
USBC_RELIEF_Z_MIN: float = 4.6  # 3.6 mm livre abaixo da face B.Cu (z_lid=8.2)

# Canal discreto de 2 fios da borda 6h (-Y) pelo aro interno até a dobradiça 12h (+Y)
WIRE_CH_INNER_R: float = 45.6
WIRE_CH_OUTER_R: float = 48.4
WIRE_CH_Z_MIN: float = 3.7
WIRE_CH_Z_MAX: float = 6.2
WIRE_CH_REAR_W: float = 3.6  # saída central na parede 12h entre os nós da dobradiça

# Alojamento oculto na face inferior da tampa (6h) para ímã de neodímio Ø6 x 2 mm
MAGNET_POCKET_DIAM: float = 6.2
MAGNET_POCKET_DEPTH: float = 2.2
MAGNET_X: float = 0.0
MAGNET_Y: float = -49.2


# =============================================================================
# 3. Dobradiça Traseira Integrada (+Y / 12 horas) com Batente em 100°
# =============================================================================
HINGE_Y_PIN: float = 56.0
HINGE_Z_PIN_GLOBAL: float = 32.0  # local Base z=32.0 | local Tampa z=0.0
HINGE_PIN_HOLE_DIAM: float = 2.25  # para pino metálico / filamento de 2.0 mm
HINGE_KNUCKLE_R: float = 3.6
HINGE_CLEARANCE_R: float = 3.95
HINGE_OPEN_LIMIT_DEG: float = 100.0

# Posições no eixo X: 2 nós externos na Base, 2 internos na Tampa (vão central 5 mm p/ fios)
BASE_KNUCKLE_SPANS_X: tuple[tuple[float, float], ...] = ((-16.0, -9.2), (9.2, 16.0))
LID_KNUCKLE_SPANS_X: tuple[tuple[float, float], ...] = ((-8.9, -2.5), (2.5, 8.9))
BASE_STOP_SPANS_X: tuple[tuple[float, float], ...] = ((-8.8, -2.6), (2.6, 8.8))


# =============================================================================
# 4. Peça 2 — Base Inferior Porta-Anéis (base_ring_box.stl)
# =============================================================================
BASE_HEIGHT: float = 32.0  # global z = 0..32.0

# Plataforma superior dos anéis (6 mm abaixo da borda superior = z 26.0)
RING_WELL_DIAM: float = 92.0
RING_WELL_RADIUS: float = RING_WELL_DIAM / 2.0  # 46.0 mm
RING_STAGE_Z: float = BASE_HEIGHT - 6.0  # 26.0 mm

# Duas fendas paralelas curvas para anéis de compromisso (+0.6 mm de folga p/ veludo)
RING_SLOT_LENGTH: float = 22.0 + 0.6  # 22.6 mm
RING_SLOT_WIDTH: float = 3.5 + 0.6    # 4.1 mm
RING_SLOT_DEPTH: float = 12.0         # profundidade máxima no centro (z = 14.0 mm)
RING_SLOT_CURVE_RISE: float = 2.6     # perfil curvo suave acompanhando o aro do anel
RING_SLOT_SPACING_X: float = 16.0     # centros em x = -8.0 e x = +8.0
RING_SLOT_FILLET: float = 0.8

# Cápsula protetora fechada sob as 2 fendas (evita abrir passagem para a eletrônica)
RING_POD_HALF_X: float = 12.2
RING_POD_HALF_Y: float = 13.5
RING_POD_BOTTOM_Z: float = 12.2  # 1.8 mm de parede abaixo do fundo das fendas (z=14.0)

# Cavidade eletrônica inferior (96.0 mm Ø x 18.0 mm de altura)
ELEC_CAVITY_DIAM: float = 96.0
ELEC_CAVITY_RADIUS: float = ELEC_CAVITY_DIAM / 2.0  # 48.0 mm
ELEC_CAVITY_Z_MIN: float = 2.0
ELEC_CAVITY_Z_MAX: float = 20.0  # teto interno (altura livre = 18.0 mm)

# Rebaixo da tampa de fundo + 4 torres para microparafusos M2
BOTTOM_RECESS_DIAM: float = 102.5
BOTTOM_RECESS_DEPTH: float = 2.15  # 2.0 mm disco + 0.15 mm folga de assentamento
M2_BOLT_CIRCLE_R: float = 46.5
M2_ANGLES_DEG: tuple[float, ...] = (45.0, 135.0, 225.0, 315.0)
M2_BOSS_DIAM: float = 5.4
M2_PILOT_DIAM: float = 1.75
M2_PILOT_DEPTH: float = 7.5
M2_POSITIONS: tuple[tuple[float, float], ...] = tuple(
    (M2_BOLT_CIRCLE_R * math.cos(math.radians(a)), M2_BOLT_CIRCLE_R * math.sin(math.radians(a)))
    for a in M2_ANGLES_DEG
)

# Alojamento oculto do Reed Switch (6h / -Y exatamente abaixo do ímã da tampa)
REED_POCKET_LEN_X: float = 15.0
REED_POCKET_W_Y: float = 2.8
REED_POCKET_Z_TOP: float = 29.2  # parede superior de 2.8 mm até a junta da tampa

# Recorte traseiro USB-C (12h / +Y) + trilhos de apoio do módulo TP4056
USBC_CUT_W: float = 9.2
USBC_CUT_H: float = 3.4
USBC_CUT_Z_CENTER: float = 8.5
USBC_BEZEL_W: float = 11.4
USBC_BEZEL_H: float = 5.6
USBC_BEZEL_Y_INNER: float = 52.6  # leve face plana no exterior curvo para o plugue USB-C

TP4056_BOARD_W: float = 17.4  # folga p/ módulo TP4056 padrão 17 mm
TP4056_RAIL_T: float = 1.8
TP4056_Y_MIN: float = 22.0
TP4056_Y_MAX: float = 48.0
TP4056_SHELF_Z: float = 11.4  # apoia a face oposta aos componentes centrando USB-C em z=8.5 mm

# Grade acústica hexagonal lateral (+X / 3h) + colar para alto-falante 28 mm
SPEAKER_HOLE_DIAM: float = 1.8
SPEAKER_HEX_RING_R: float = 3.8
SPEAKER_GRILLE_Z: float = 10.5
SPEAKER_RING_CENTER_X: float = 30.5
SPEAKER_RING_CENTER_Y: float = 0.0
SPEAKER_ID: float = 28.6
SPEAKER_OD: float = 31.6
SPEAKER_RING_Z_MIN: float = 14.0


# =============================================================================
# 5. Peça 3 — Tampa do Fundo (bottom_cover.stl)
# =============================================================================
COVER_DIAM: float = 102.0
COVER_RADIUS: float = COVER_DIAM / 2.0  # 51.0 mm
COVER_THICKNESS: float = 2.0
COVER_M2_CLEAR_DIAM: float = 2.3
COVER_M2_CSK_DIAM: float = 4.2
COVER_M2_CSK_ANGLE: float = 90.0
