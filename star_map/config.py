"""Configurações centralizadas para o projeto da PCB Luminária Estelar.

Edite este arquivo para ajustar facilmente data, horário, coordenadas,
texto da dedicatória no verso, dimensões da placa ou códigos LCSC.
"""

from __future__ import annotations

from dataclasses import dataclass


# =============================================================================
# 1. Dados Astronômicos e Observador (Aracaju, SE, Brasil)
# =============================================================================
LAT: float = -10.9255
LON: float = -37.0519
ELEVATION_M: float = 10.0
DATETIME_ISO: str = "2026-06-06T20:00:00-03:00"
CITY_LABEL: str = "Aracaju, SE"
DATETIME_DISPLAY: str = "2026-06-06 20:00"

# Fontes de dados astronômicos (com fallback automático para Hipparcos)
HIPPARCOS_FALLBACK_URL: str = (
    "https://web.archive.org/web/20250627160000if_/"
    "https://cdsarc.cds.unistra.fr/ftp/cats/I/239/hip_main.dat"
)
STELLARIUM_CONSTELLATION_URL: str = (
    "https://raw.githubusercontent.com/Stellarium/stellarium/"
    "v24.4/skycultures/modern/constellationship.fab"
)


# =============================================================================
# 2. Geometria da Placa e Projeção (milímetros)
# =============================================================================
BOARD_DIAMETER_MM: float = 100.0
BOARD_RADIUS_MM: float = BOARD_DIAMETER_MM / 2.0  # 50.0 mm

SKY_DIAMETER_MM: float = 92.0
SKY_RADIUS_MM: float = SKY_DIAMETER_MM / 2.0  # 46.0 mm (Alt = 0° -> r = 46 mm)

# Anel graduado frontal em F.SilkS (94 mm a 97 mm de diâmetro)
AZIMUTH_RING_INNER_R: float = 47.0  # 94 mm Ø
AZIMUTH_RING_OUTER_R: float = 48.5  # 97 mm Ø

# Origem do KiCad na folha A4 (centro da placa em 100, 100 mm)
# aux_axis_origin em (50, 150) faz Gerbers e CPL ficarem em [0..100] mm (X+, Y cima)
BOARD_CENTER_X: float = 100.0
BOARD_CENTER_Y: float = 100.0
AUX_ORIGIN_X: float = BOARD_CENTER_X - BOARD_RADIUS_MM  # 50.0 mm
AUX_ORIGIN_Y: float = BOARD_CENTER_Y + BOARD_RADIUS_MM  # 150.0 mm


# =============================================================================
# 3. Estrelas, LEDs e Estética Frontal (F.Cu / F.Mask / F.SilkS)
# =============================================================================
MAX_VISUAL_MAG: float = 4.8
MIN_ALTITUDE_DEG: float = 0.5
NUM_LED_STARS: int = 18
MIN_LED_SPACING_MM: float = 4.5  # Mínimo especificado; checado também contra courtyard 1206
MAX_LED_RADIUS_MM: float = 42.2  # Mantém LED 1206 + resistor 0603 dentro da borda e do anel

NON_LED_MIN_DIAM_MM: float = 0.40
NON_LED_MAX_DIAM_MM: float = 1.10
CONSTELLATION_TRACK_WIDTH_MM: float = 0.25
HORIZON_RING_WIDTH_MM: float = 0.20

# Furo óptico PTH dourado + anel ENIG para LED 1206 Reverse-Mount (C424133)
# Lente do 24-21UYC/S530-A3/TR8 encaixa em furo de 1.70 mm; pads 1206 em ±1.76 mm (0.84x1.60 mm)
# deixando >= 0.22 mm de folga entre borda interna do pad (1.34 mm) e anel (1.12 mm).
LED_HOLE_DRILL_MM: float = 1.70
LED_GOLD_RING_DIAM_MM: float = 2.24


# =============================================================================
# 4. Conector USB-C, Roteamento (B.Cu) e Regras DRC
# =============================================================================
USBC_X: float = 0.0
USBC_Y: float = 46.0  # Borda inferior em coordenadas locais (Y para baixo = Sul)

TRACE_WIDTH_MM: float = 0.30
MIN_CLEARANCE_MM: float = 0.20
TARGET_ROUTE_CLEARANCE_MM: float = 0.24  # Folga alvo no autorouter (> 0.20 mm DRC)

# Keepout ao redor dos 4 furos ovais de blindagem do USB-C (±4.32, 43.0) e (±4.32, 46.8)
USBC_SHIELD_SLOTS_LOCAL: tuple[tuple[float, float], ...] = (
    (-4.32, 43.0),
    (4.32, 43.0),
    (-4.32, 46.8),
    (4.32, 46.8),
)


# =============================================================================
# 5. Serigrafia Traseira (B.SilkS) - Fácil de editar
# =============================================================================
BACK_COORDS: str = "10°55'31.8\"S 37°03'06.8\"W"
BACK_TIMESTAMP: str = "2026-06-06T20:00:00-03:00"
BACK_CODE: str = 'const sky = renderStars("2026-06-06 20:00", "Aracaju, SE");'


# =============================================================================
# 6. Lista de Materiais (BOM / LCSC / JLCPCB)
# =============================================================================
@dataclass(frozen=True)
class PartSpec:
    comment: str
    footprint_bom: str
    footprint_kicad: str
    lcsc: str
    cpl_rotation_offset: float


PART_USBC = PartSpec(
    comment="TYPE-C-31-M-17 (6P Power)",
    footprint_bom="USB_C_Receptacle_HRO_TYPE-C-31-M-17",
    footprint_kicad="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-17",
    lcsc="C283540",
    cpl_rotation_offset=0.0,
)

PART_RES_CC = PartSpec(
    comment="5.1kΩ 1% 1/10W",
    footprint_bom="0603",
    footprint_kicad="Resistor_SMD:R_0603_1608Metric",
    lcsc="C23186",
    cpl_rotation_offset=0.0,
)

PART_LED = PartSpec(
    comment="LED 1206 Reverse-Mount Amber 589nm (24-21UYC/S530-A3/TR8)",
    footprint_bom="LED_1206_ReverseMount",
    footprint_kicad="StarMap_Custom:LED_1206_3216Metric_ReverseMount_D1.7mm",
    lcsc="C424133",
    cpl_rotation_offset=180.0,  # Pad 1 = Cátodo à esquerda em 0° no footprint KiCad
)

PART_RES_LED = PartSpec(
    comment="1kΩ 1% 1/10W",
    footprint_bom="0603",
    footprint_kicad="Resistor_SMD:R_0603_1608Metric",
    lcsc="C21190",
    cpl_rotation_offset=0.0,
)

PART_RES_JUMPER = PartSpec(
    comment="0Ω 1% 1/10W Jumper",
    footprint_bom="0603",
    footprint_kicad="Resistor_SMD:R_0603_1608Metric",
    lcsc="C21189",
    cpl_rotation_offset=0.0,
)
