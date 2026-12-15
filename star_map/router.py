"""Posicionamento em camada única (B.Cu) e autorouter planar com fallback de jumper 0Ω."""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import Optional

import numpy as np

from . import config
from .astronomy import SkyData, StarRecord


@dataclass(frozen=True)
class PadDef:
    name: str
    net: str
    local_x: float
    local_y: float
    board_x: float
    board_y: float
    size_x: float
    size_y: float
    rot_deg: float
    shape: str = "roundrect"
    pad_type: str = "smd"
    drill_x: float = 0.0
    drill_y: float = 0.0
    layers: tuple[str, ...] = ("B.Cu", "B.Mask", "B.Paste")


@dataclass
class PlacedComponent:
    designator: str
    part: config.PartSpec
    value: str
    x_mm: float
    y_mm: float
    rot_deg: float
    layer: str
    courtyard_w: float
    courtyard_h: float
    pads: list[PadDef]
    star_hip: Optional[int] = None
    ref_x_offset: float = 0.0
    ref_y_offset: float = 1.35


@dataclass(frozen=True)
class TrackSegment:
    x1: float
    y1: float
    x2: float
    y2: float
    width: float
    net: str
    layer: str = "B.Cu"


@dataclass(frozen=True)
class PlaqueBox:
    cx: float
    cy: float
    width: float
    height: float


@dataclass
class BoardLayout:
    components: list[PlacedComponent]
    tracks: list[TrackSegment]
    nets: dict[str, int]
    plaque: PlaqueBox
    jumper_count: int
    total_trace_length_mm: float


def kicad_local_to_board(
    fp_x: float, fp_y: float, fp_rot_deg: float, px: float, py: float
) -> tuple[float, float]:
    """Converte coordenada local de pad no KiCad (Y para baixo) para coordenada da placa."""
    rad = math.radians(fp_rot_deg)
    c = math.cos(rad)
    s = math.sin(rad)
    bx = fp_x + px * c + py * s
    by = fp_y - px * s + py * c
    return bx, by


def _build_usbc_component() -> PlacedComponent:
    """Conector USB-C 6 pinos 100% SMD (C2681548 / SHOU HAN TYPE-C 6P QT073) na face B.Cu."""
    fp_x, fp_y, fp_rot = config.USBC_X, config.USBC_Y, 180.0
    # Coordenadas locais após espelho F.Cu -> B.Cu (py -> -py) e rotação 180° (boca em board_y = 50.000 mm)
    raw_pads = [
        ("B12", "GND", -2.750, 1.825, 0.90, 1.30, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
        ("B9", "+5V", -1.520, 1.825, 0.80, 1.30, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
        ("A5", "CC1", -0.500, 1.825, 0.70, 1.30, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
        ("B5", "CC2", 0.500, 1.825, 0.70, 1.30, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
        ("A9", "+5V", 1.520, 1.825, 0.80, 1.30, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
        ("A12", "GND", 2.750, 1.825, 0.90, 1.30, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
        ("SH", "GND", 5.269, 1.775, 2.20, 1.00, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
        ("SH", "GND", -5.269, 1.775, 2.20, 1.00, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
        ("SH", "GND", 5.320, -1.825, 2.00, 1.40, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
        ("SH", "GND", -5.320, -1.825, 2.00, 1.40, "roundrect", "smd", 0.0, 0.0, ("B.Cu", "B.Mask", "B.Paste")),
    ]
    pads: list[PadDef] = []
    for name, net, lx, ly, sx, sy, shape, ptype, dx, dy, layers in raw_pads:
        bx, by = kicad_local_to_board(fp_x, fp_y, fp_rot, lx, ly)
        pads.append(
            PadDef(
                name=name,
                net=net,
                local_x=lx,
                local_y=ly,
                board_x=bx,
                board_y=by,
                size_x=sx,
                size_y=sy,
                rot_deg=fp_rot,
                shape=shape,
                pad_type=ptype,
                drill_x=dx,
                drill_y=dy,
                layers=layers,
            )
        )
    return PlacedComponent(
        designator="J1",
        part=config.PART_USBC,
        value="TYPE-C 6P QT073",
        x_mm=fp_x,
        y_mm=fp_y,
        rot_deg=fp_rot,
        layer="B.Cu",
        courtyard_w=13.30,
        courtyard_h=7.40,
        pads=pads,
        ref_x_offset=-6.45,
        ref_y_offset=0.20,
    )


def _build_resistor_0603(
    designator: str,
    part: config.PartSpec,
    value: str,
    x_mm: float,
    y_mm: float,
    rot_deg: float,
    net1: str,
    net2: str,
    ref_offset: tuple[float, float] = (0.0, -1.25),
) -> PlacedComponent:
    pads: list[PadDef] = []
    for pname, net, lx in (("1", net1, -0.825), ("2", net2, 0.825)):
        bx, by = kicad_local_to_board(x_mm, y_mm, rot_deg, lx, 0.0)
        pads.append(
            PadDef(
                name=pname,
                net=net,
                local_x=lx,
                local_y=0.0,
                board_x=bx,
                board_y=by,
                size_x=0.80,
                size_y=0.95,
                rot_deg=rot_deg,
                shape="roundrect",
                pad_type="smd",
                layers=("B.Cu", "B.Mask", "B.Paste"),
            )
        )
    return PlacedComponent(
        designator=designator,
        part=part,
        value=value,
        x_mm=x_mm,
        y_mm=y_mm,
        rot_deg=rot_deg,
        layer="B.Cu",
        courtyard_w=2.96,
        courtyard_h=1.46,
        pads=pads,
        ref_x_offset=ref_offset[0],
        ref_y_offset=ref_offset[1],
    )


def _build_led_1206_reverse(
    designator: str,
    star: StarRecord,
    rot_deg: float,
    anode_net: str,
    ref_offset: tuple[float, float] = (0.0, -1.55),
) -> PlacedComponent:
    """LED 1206 Reverse-Mount (C424133) centralizado exatamente no furo óptico de 1.70 mm.

    Pad 1 = Cátodo (GND) em (-1.76, 0)
    Pad 2 = Ânodo (LED_A_i) em (+1.76, 0)
    Pad "" = Furo óptico PTH dourado Ø1.70 mm com anel Ø2.24 mm no centro (0, 0).
    """
    x_mm, y_mm = star.x_mm, star.y_mm
    pads: list[PadDef] = [
        PadDef(
            name="",
            net="",
            local_x=0.0,
            local_y=0.0,
            board_x=x_mm,
            board_y=y_mm,
            size_x=config.LED_GOLD_RING_DIAM_MM,
            size_y=config.LED_GOLD_RING_DIAM_MM,
            rot_deg=0.0,
            shape="circle",
            pad_type="thru_hole",
            drill_x=config.LED_HOLE_DRILL_MM,
            drill_y=config.LED_HOLE_DRILL_MM,
            layers=("*.Cu", "*.Mask"),
        )
    ]
    for pname, net, lx in (("1", "GND", -1.76), ("2", anode_net, 1.76)):
        bx, by = kicad_local_to_board(x_mm, y_mm, rot_deg, lx, 0.0)
        pads.append(
            PadDef(
                name=pname,
                net=net,
                local_x=lx,
                local_y=0.0,
                board_x=bx,
                board_y=by,
                size_x=0.84,
                size_y=1.60,
                rot_deg=rot_deg,
                shape="roundrect",
                pad_type="smd",
                layers=("B.Cu", "B.Mask", "B.Paste"),
            )
        )
    return PlacedComponent(
        designator=designator,
        part=config.PART_LED,
        value="24-21UYC/S530-A3/TR8",
        x_mm=x_mm,
        y_mm=y_mm,
        rot_deg=rot_deg,
        layer="B.Cu",
        courtyard_w=4.90,
        courtyard_h=2.50,
        pads=pads,
        star_hip=star.hip,
        ref_x_offset=ref_offset[0],
        ref_y_offset=ref_offset[1],
    )


def _rotated_box_corners(cx: float, cy: float, w: float, h: float, rot_deg: float) -> list[tuple[float, float]]:
    hw, hh = w / 2.0, h / 2.0
    rad = math.radians(rot_deg)
    c, s = math.cos(rad), math.sin(rad)
    corners = []
    for lx, ly in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
        corners.append((cx + lx * c + ly * s, cy - lx * s + ly * c))
    return corners


def _boxes_overlap(
    cx1: float, cy1: float, w1: float, h1: float, rot1: float,
    cx2: float, cy2: float, w2: float, h2: float, rot2: float,
    margin: float = 0.0,
) -> bool:
    """SAT (Separating Axis Theorem) entre dois retângulos rotacionados."""
    pts1 = _rotated_box_corners(cx1, cy1, w1 + 2 * margin, h1 + 2 * margin, rot1)
    pts2 = _rotated_box_corners(cx2, cy2, w2 + 2 * margin, h2 + 2 * margin, rot2)

    for pts in (pts1, pts2):
        for i in range(2):
            ax = pts[i + 1][0] - pts[i][0]
            ay = pts[i + 1][1] - pts[i][1]
            nx, ny = -ay, ax
            p1 = [px * nx + py * ny for px, py in pts1]
            p2 = [px * nx + py * ny for px, py in pts2]
            if max(p1) < min(p2) or max(p2) < min(p1):
                return False
    return True


def select_back_plaque_box(led_stars: list[StarRecord]) -> PlaqueBox:
    """Encontra automaticamente uma faixa retangular livre de LEDs para o bloco de texto no verso."""
    plaque_w = 56.0
    plaque_h = 9.4
    best_box: Optional[PlaqueBox] = None
    best_clearance = -1.0

    for cy in np.linspace(-34.0, 32.0, 133):
        if cy > 27.0:
            continue
        half_w = min(plaque_w / 2.0, math.sqrt(max(0.0, 44.5**2 - (abs(cy) + plaque_h / 2.0) ** 2)) - 0.5)
        if half_w < 23.0:
            continue
        actual_w = 2.0 * half_w
        min_dist = float("inf")
        for s in led_stars:
            dx = max(0.0, abs(s.x_mm) - actual_w / 2.0)
            dy = max(0.0, abs(s.y_mm - cy) - plaque_h / 2.0)
            d = math.hypot(dx, dy)
            if d < min_dist:
                min_dist = d
        if min_dist > best_clearance:
            best_clearance = min_dist
            best_box = PlaqueBox(cx=0.0, cy=float(cy), width=actual_w, height=plaque_h)

    if best_box is None or best_clearance < 2.0:
        return PlaqueBox(cx=0.0, cy=-19.5, width=56.0, height=9.4)
    return best_box


def _point_in_plaque(x: float, y: float, plaque: PlaqueBox, margin: float = 0.8) -> bool:
    return (
        abs(x - plaque.cx) <= (plaque.width / 2.0 + margin)
        and abs(y - plaque.cy) <= (plaque.height / 2.0 + margin)
    )


def _place_leds_and_resistors(
    sky: SkyData,
    j1: PlacedComponent,
    r1: PlacedComponent,
    r2: PlacedComponent,
    plaque: PlaqueBox,
) -> list[PlacedComponent]:
    """Orienta os 18 LEDs (Ânodo para dentro, Cátodo para fora) e posiciona R3..R20 sem colisões."""
    placed_leds: list[PlacedComponent] = []
    fixed_obstacles: list[PlacedComponent] = [j1, r1, r2]

    for idx, star in enumerate(sky.led_stars, start=1):
        desig = f"D{idx}"
        anode_net = f"LED_A_{idx}"
        best_led: Optional[PlacedComponent] = None
        best_score = -1e9

        # Orientação radial: Ânodo (+X local) apontando para o centro (0,0), Cátodo (GND) para fora
        radial_inward = math.degrees(math.atan2(star.y_mm, -star.x_mm)) if (star.x_mm or star.y_mm) else 0.0
        candidate_rots = [0.0, 90.0, 180.0, 270.0, 45.0, 135.0, 225.0, 315.0]

        for rot in candidate_rots:
            cand = _build_led_1206_reverse(desig, star, rot, anode_net)
            if any(math.hypot(p.board_x, p.board_y) > 45.8 for p in cand.pads):
                continue
            collides = False
            for obs in fixed_obstacles + placed_leds:
                if _boxes_overlap(
                    cand.x_mm, cand.y_mm, cand.courtyard_w, cand.courtyard_h, cand.rot_deg,
                    obs.x_mm, obs.y_mm, obs.courtyard_w, obs.courtyard_h, obs.rot_deg,
                    margin=0.25,
                ):
                    collides = True
                    break
            if collides:
                continue

            min_neighbor = min(
                (
                    math.hypot(p.board_x - s2.x_mm, p.board_y - s2.y_mm)
                    for p in cand.pads if p.name in ("1", "2")
                    for s2 in sky.led_stars if s2.hip != star.hip
                ),
                default=10.0,
            )
            pad_in_plaque = sum(
                1 for p in cand.pads if _point_in_plaque(p.board_x, p.board_y, plaque, margin=0.8)
            )
            angle_diff = abs(((rot - radial_inward + 180.0) % 360.0) - 180.0)
            # Cátodo mais longe da origem que o ângulo do LED ajuda topologia planar +5V interno / GND externo
            cath_r = math.hypot(cand.pads[1].board_x, cand.pads[1].board_y)
            anod_r = math.hypot(cand.pads[2].board_x, cand.pads[2].board_y)
            radial_bonus = 2.0 if cath_r >= anod_r else -2.0
            score = min_neighbor * 1.4 + radial_bonus - 0.03 * angle_diff - 50.0 * pad_in_plaque
            if score > best_score:
                best_score = score
                best_led = cand

        if best_led is None:
            best_led = _build_led_1206_reverse(desig, star, 0.0, anode_net)
        placed_leds.append(best_led)

    # Posiciona R3..R20 (1kΩ 0603) perto do pad Ânodo de cada LED
    placed_resistors: list[PlacedComponent] = []
    all_placed = fixed_obstacles + placed_leds

    for idx, led in enumerate(placed_leds, start=1):
        desig = f"R{idx + 2}"
        anode_net = f"LED_A_{idx}"
        anode_pad = next(p for p in led.pads if p.name == "2")
        cathode_pad = next(p for p in led.pads if p.name == "1")

        best_res: Optional[PlacedComponent] = None
        best_score = -1e9

        base_rad = math.radians(led.rot_deg)
        for dist in (2.85, 3.10, 3.45, 3.85, 4.30):
            for offset_deg in (0, 25, -25, 50, -50, 80, -80, 110, -110, 145, -145, 180):
                ang = base_rad + math.radians(offset_deg)
                rx = led.x_mm + dist * math.cos(ang)
                ry = led.y_mm - dist * math.sin(ang)

                if math.hypot(rx, ry) > 44.8:
                    continue
                if _point_in_plaque(rx, ry, plaque, margin=1.25):
                    continue

                for r_rot in (
                    led.rot_deg % 360.0,
                    (led.rot_deg + 90.0) % 360.0,
                    (led.rot_deg + 180.0) % 360.0,
                    (led.rot_deg + 270.0) % 360.0,
                ):
                    cand = _build_resistor_0603(
                        designator=desig,
                        part=config.PART_RES_LED,
                        value="1k",
                        x_mm=rx,
                        y_mm=ry,
                        rot_deg=r_rot,
                        net1="+5V",
                        net2=anode_net,
                    )
                    if any(math.hypot(p.board_x, p.board_y) > 45.6 for p in cand.pads):
                        continue
                    if any(_point_in_plaque(p.board_x, p.board_y, plaque, margin=0.95) for p in cand.pads):
                        continue

                    collides = False
                    for obs in all_placed + placed_resistors:
                        if _boxes_overlap(
                            cand.x_mm, cand.y_mm, cand.courtyard_w, cand.courtyard_h, cand.rot_deg,
                            obs.x_mm, obs.y_mm, obs.courtyard_w, obs.courtyard_h, obs.rot_deg,
                            margin=0.30,
                        ):
                            collides = True
                            break
                    if collides:
                        continue

                    pad_clearance_ok = True
                    for p_new in cand.pads:
                        for obs in all_placed + placed_resistors:
                            for p_old in obs.pads:
                                if p_new.net == p_old.net and p_new.net != "":
                                    continue
                                r_new = max(p_new.size_x, p_new.size_y) / 2.0
                                r_old = max(p_old.size_x, p_old.size_y) / 2.0
                                if math.hypot(p_new.board_x - p_old.board_x, p_new.board_y - p_old.board_y) < (
                                    r_new + r_old + 0.38
                                ):
                                    pad_clearance_ok = False
                                    break
                            if not pad_clearance_ok:
                                break
                        if not pad_clearance_ok:
                            break
                    if not pad_clearance_ok:
                        continue

                    p5v = cand.pads[0]
                    pan = cand.pads[1]
                    d_anode = math.hypot(pan.board_x - anode_pad.board_x, pan.board_y - anode_pad.board_y)
                    d_cathode = math.hypot(pan.board_x - cathode_pad.board_x, pan.board_y - cathode_pad.board_y)
                    d_5v_to_led = math.hypot(p5v.board_x - led.x_mm, p5v.board_y - led.y_mm)
                    polarity_bonus = 2.0 if d_5v_to_led > d_anode else -2.5
                    cathode_bonus = 1.2 if d_cathode > d_anode else -1.5
                    inward_bonus = 1.0 if math.hypot(p5v.board_x, p5v.board_y) <= math.hypot(led.x_mm, led.y_mm) + 0.5 else -0.5
                    score = -d_anode * 2.5 + polarity_bonus + cathode_bonus + inward_bonus - 0.3 * dist
                    if score > best_score:
                        best_score = score
                        best_res = cand

        if best_res is None:
            raise RuntimeError(f"Não foi possível posicionar o resistor {desig} perto de {led.designator} sem colisão.")
        placed_resistors.append(best_res)

    return fixed_obstacles + placed_leds + placed_resistors


def _point_to_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _pad_half_extents_world(pad: PadDef) -> tuple[float, float]:
    rad = math.radians(pad.rot_deg)
    c, s = abs(math.cos(rad)), abs(math.sin(rad))
    hx = (pad.size_x * c + pad.size_y * s) / 2.0
    hy = (pad.size_x * s + pad.size_y * c) / 2.0
    return hx, hy


class SingleLayerGridRouter:
    """Roteador em grade A* 8-direções para a camada única B.Cu."""

    def __init__(
        self,
        components: list[PlacedComponent],
        plaque: PlaqueBox,
        grid_step: float = 0.16,
        trace_width: float = config.TRACE_WIDTH_MM,
        clearance: float = config.TARGET_ROUTE_CLEARANCE_MM,
    ) -> None:
        self.step = grid_step
        self.half_span = 49.0
        self.n = int(round((2.0 * self.half_span) / self.step)) + 1
        self.trace_width = trace_width
        self.clearance = clearance
        self.components = components
        self.plaque = plaque

        self.grid = np.zeros((self.n, self.n), dtype=np.int32)
        self.net_ids: dict[str, int] = {"": 0}
        self._init_board_mask()

        self.all_pads: list[PadDef] = [p for c in components for p in c.pads]
        for p in self.all_pads:
            if p.net and p.net not in self.net_ids:
                self.net_ids[p.net] = len(self.net_ids)

    def idx_to_mm(self, ix: int, iy: int) -> tuple[float, float]:
        return (-self.half_span + ix * self.step, -self.half_span + iy * self.step)

    def mm_to_idx(self, x: float, y: float) -> tuple[int, int]:
        ix = int(round((x + self.half_span) / self.step))
        iy = int(round((y + self.half_span) / self.step))
        return max(0, min(self.n - 1, ix)), max(0, min(self.n - 1, iy))

    def _init_board_mask(self) -> None:
        xs = np.linspace(-self.half_span, self.half_span, self.n)
        ys = np.linspace(-self.half_span, self.half_span, self.n)
        xx, yy = np.meshgrid(xs, ys, indexing="ij")
        rr = np.hypot(xx, yy)
        self.rr = rr
        # Mantém trilhas dentro de r <= 47.4 mm (folga >= 2.4 mm da borda Edge.Cuts = 50 mm)
        self.grid[rr > 47.4] = -1

        body_mask = (np.abs(xx) <= 6.6) & (yy >= 45.8)
        self.grid[body_mask] = -1

        self.cost_bias_base = np.zeros((self.n, self.n), dtype=np.float32)
        keepout_margin = self.trace_width / 2.0 + 0.35
        plaque_mask = (
            (np.abs(xx - self.plaque.cx) <= (self.plaque.width / 2.0 + keepout_margin))
            & (np.abs(yy - self.plaque.cy) <= (self.plaque.height / 2.0 + keepout_margin))
        )
        # Zona de exclusão rígida: nenhuma trilha (+5V, GND, etc.) atravessa a área do texto no verso
        self.grid[plaque_mask] = -1

    def _stamp_segment(self, x1: float, y1: float, x2: float, y2: float, net_id: int, radius: float) -> None:
        min_x = min(x1, x2) - radius
        max_x = max(x1, x2) + radius
        min_y = min(y1, y2) - radius
        max_y = max(y1, y2) + radius
        i0, j0 = self.mm_to_idx(min_x, min_y)
        i1, j1 = self.mm_to_idx(max_x, max_y)
        for ix in range(i0, i1 + 1):
            px = -self.half_span + ix * self.step
            for iy in range(j0, j1 + 1):
                py = -self.half_span + iy * self.step
                if _point_to_seg_dist(px, py, x1, y1, x2, y2) <= radius:
                    if self.grid[ix, iy] == 0:
                        self.grid[ix, iy] = net_id

    def _build_pad_obstacle_grid(self, active_net_id: int, extra_segments: list[TrackSegment]) -> np.ndarray:
        blocked = self.grid == -1
        other_net = (self.grid > 0) & (self.grid != active_net_id)
        blocked |= other_net

        pad_inflate = self.trace_width / 2.0 + self.clearance
        for p in self.all_pads:
            p_net_id = self.net_ids.get(p.net, 0)
            if p_net_id == active_net_id and active_net_id != 0:
                continue
            hx, hy = _pad_half_extents_world(p)
            bx0, by0 = self.mm_to_idx(p.board_x - hx - pad_inflate, p.board_y - hy - pad_inflate)
            bx1, by1 = self.mm_to_idx(p.board_x + hx + pad_inflate, p.board_y + hy + pad_inflate)
            if p.shape == "circle":
                r_lim = hx + pad_inflate
                for ix in range(bx0, bx1 + 1):
                    px = -self.half_span + ix * self.step
                    for iy in range(by0, by1 + 1):
                        py = -self.half_span + iy * self.step
                        if math.hypot(px - p.board_x, py - p.board_y) <= r_lim:
                            blocked[ix, iy] = True
            else:
                blocked[bx0 : bx1 + 1, by0 : by1 + 1] = True

        seg_inflate = self.trace_width + self.clearance + 0.04
        for seg in extra_segments:
            s_net_id = self.net_ids.get(seg.net, 0)
            if s_net_id == active_net_id:
                continue
            min_x = min(seg.x1, seg.x2) - seg_inflate
            max_x = max(seg.x1, seg.x2) + seg_inflate
            min_y = min(seg.y1, seg.y2) - seg_inflate
            max_y = max(seg.y1, seg.y2) + seg_inflate
            i0, j0 = self.mm_to_idx(min_x, min_y)
            i1, j1 = self.mm_to_idx(max_x, max_y)
            for ix in range(i0, i1 + 1):
                px = -self.half_span + ix * self.step
                for iy in range(j0, j1 + 1):
                    py = -self.half_span + iy * self.step
                    if _point_to_seg_dist(px, py, seg.x1, seg.y1, seg.x2, seg.y2) <= seg_inflate:
                        blocked[ix, iy] = True

        return blocked

    def _route_astar(
        self,
        start_mm: tuple[float, float],
        goal_cells: list[tuple[int, int]],
        goal_mask: np.ndarray,
        blocked: np.ndarray,
        prefer_outer: bool = False,
    ) -> Optional[list[tuple[float, float]]]:
        sx, sy = self.mm_to_idx(*start_mm)
        blocked = blocked.copy()
        blocked[sx, sy] = False
        for gx, gy in goal_cells:
            blocked[gx, gy] = False

        if goal_mask[sx, sy]:
            return [start_mm, self.idx_to_mm(sx, sy)]

        goals_arr = np.argwhere(goal_mask)
        if len(goals_arr) == 0:
            return None

        sample_goals = goals_arr[:: max(1, len(goals_arr) // 32)]

        def heuristic(ix: int, iy: int) -> float:
            d = np.hypot(sample_goals[:, 0] - ix, sample_goals[:, 1] - iy)
            return float(d.min())

        dirs = (
            (1, 0, 1.0),
            (-1, 0, 1.0),
            (0, 1, 1.0),
            (0, -1, 1.0),
            (1, 1, 1.4142),
            (1, -1, 1.4142),
            (-1, 1, 1.4142),
            (-1, -1, 1.4142),
        )

        g_score = np.full((self.n, self.n), np.inf, dtype=np.float32)
        g_score[sx, sy] = 0.0
        parent_x = np.full((self.n, self.n), -1, dtype=np.int16)
        parent_y = np.full((self.n, self.n), -1, dtype=np.int16)
        parent_dir = np.full((self.n, self.n), -1, dtype=np.int8)

        pq: list[tuple[float, int, int, int]] = [(heuristic(sx, sy), 0, sx, sy)]
        visited = np.zeros((self.n, self.n), dtype=bool)
        n = self.n
        if prefer_outer:
            cost_bias = self.cost_bias_base + np.where(self.rr < 41.0, 0.06, 0.0).astype(np.float32)
        else:
            cost_bias = self.cost_bias_base + np.where(self.rr > 42.5, 0.12, 0.0).astype(np.float32)

        while pq:
            _, _, cx, cy = heapq.heappop(pq)
            if visited[cx, cy]:
                continue
            visited[cx, cy] = True

            if goal_mask[cx, cy]:
                path_idx = [(cx, cy)]
                px, py = int(parent_x[cx, cy]), int(parent_y[cx, cy])
                while px != -1:
                    path_idx.append((px, py))
                    npx, npy = int(parent_x[px, py]), int(parent_y[px, py])
                    px, py = npx, npy
                path_idx.reverse()
                pts = [start_mm] + [self.idx_to_mm(ix, iy) for ix, iy in path_idx[1:-1]] + [
                    self.idx_to_mm(*path_idx[-1])
                ]
                return pts

            cur_g = float(g_score[cx, cy])
            cur_d = int(parent_dir[cx, cy])

            for d_idx, (dx, dy, step_cost) in enumerate(dirs):
                nx, ny = cx + dx, cy + dy
                if nx < 0 or nx >= n or ny < 0 or ny >= n:
                    continue
                if visited[nx, ny] or blocked[nx, ny]:
                    continue
                if dx != 0 and dy != 0:
                    if blocked[cx + dx, cy] or blocked[cx, cy + dy]:
                        continue
                bend = 0.18 if (cur_d != -1 and cur_d != d_idx) else 0.0
                ng = cur_g + step_cost + bend + float(cost_bias[nx, ny])
                if ng < float(g_score[nx, ny]):
                    g_score[nx, ny] = ng
                    parent_x[nx, ny] = cx
                    parent_y[nx, ny] = cy
                    parent_dir[nx, ny] = d_idx
                    heapq.heappush(pq, (ng + heuristic(nx, ny), d_idx, nx, ny))

        return None


def _simplify_polyline(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if len(pts) <= 2:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        x0, y0 = out[-1]
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        dx1, dy1 = x1 - x0, y1 - y0
        dx2, dy2 = x2 - x1, y2 - y1
        if abs(dx1 * dy2 - dy1 * dx2) > 1e-6:
            out.append((x1, y1))
    out.append(pts[-1])
    return out


def _build_usbc_harness_tracks(j1: PlacedComponent, r1: PlacedComponent, r2: PlacedComponent) -> list[TrackSegment]:
    w = config.TRACE_WIDTH_MM
    p_map: dict[str, list[PadDef]] = {}
    for p in j1.pads:
        p_map.setdefault(p.name, []).append(p)

    a12 = p_map["A12"][0]
    b12 = p_map["B12"][0]
    a9 = p_map["A9"][0]
    b9 = p_map["B9"][0]
    b5 = p_map["B5"][0]
    a5 = p_map["A5"][0]
    sh_left = sorted([p for p in p_map["SH"] if p.board_x < 0], key=lambda p: p.board_y)
    sh_right = sorted([p for p in p_map["SH"] if p.board_x > 0], key=lambda p: p.board_y)
    sh_tl, sh_bl = sh_left
    sh_tr, sh_br = sh_right

    r1_cc, r1_gnd = r1.pads[0], r1.pads[1]
    r2_cc, r2_gnd = r2.pads[0], r2.pads[1]

    return [
        # Ponte +5V sob o corpo do USB-C SMD (y = 45.10 mm) e saída pela esquerda (-2.50, 36.60)
        TrackSegment(a9.board_x, a9.board_y, a9.board_x, 45.10, w, "+5V"),
        TrackSegment(a9.board_x, 45.10, b9.board_x, 45.10, w, "+5V"),
        TrackSegment(b9.board_x, 45.10, b9.board_x, b9.board_y, w, "+5V"),
        TrackSegment(a9.board_x, a9.board_y, a9.board_x, 41.60, w, "+5V"),
        TrackSegment(a9.board_x, 41.60, -2.50, 40.62, w, "+5V"),
        TrackSegment(-2.50, 40.62, -2.50, 36.60, w, "+5V"),

        # Ponte GND sob o corpo do USB-C (y = 46.30 mm) + 4 pads SMD de blindagem
        TrackSegment(a12.board_x, a12.board_y, a12.board_x, 46.30, w, "GND"),
        TrackSegment(a12.board_x, 46.30, b12.board_x, 46.30, w, "GND"),
        TrackSegment(b12.board_x, 46.30, b12.board_x, b12.board_y, w, "GND"),
        TrackSegment(sh_tl.board_x, sh_tl.board_y, sh_bl.board_x, sh_bl.board_y, w, "GND"),
        TrackSegment(sh_bl.board_x, sh_bl.board_y, a12.board_x, sh_bl.board_y, w, "GND"),
        TrackSegment(a12.board_x, sh_bl.board_y, a12.board_x, 46.30, w, "GND"),
        TrackSegment(sh_tr.board_x, sh_tr.board_y, sh_br.board_x, sh_br.board_y, w, "GND"),
        TrackSegment(sh_br.board_x, sh_br.board_y, b12.board_x, sh_br.board_y, w, "GND"),
        TrackSegment(b12.board_x, sh_br.board_y, b12.board_x, 46.30, w, "GND"),

        # CC2 -> R1.1 e CC1 -> R2.1
        TrackSegment(b5.board_x, b5.board_y, b5.board_x, 41.40, w, "CC2"),
        TrackSegment(b5.board_x, 41.40, r1_cc.board_x, 40.85, w, "CC2"),
        TrackSegment(r1_cc.board_x, 40.85, r1_cc.board_x, r1_cc.board_y, w, "CC2"),
        TrackSegment(a5.board_x, a5.board_y, a5.board_x, 41.40, w, "CC1"),
        TrackSegment(a5.board_x, 41.40, r2_cc.board_x, 40.85, w, "CC1"),
        TrackSegment(r2_cc.board_x, 40.85, r2_cc.board_x, r2_cc.board_y, w, "CC1"),

        # R1.2 & R2.2 -> GND conectados diretamente ao barramento GND do USB-C
        TrackSegment(r1_gnd.board_x, r1_gnd.board_y, r2_gnd.board_x, r2_gnd.board_y, w, "GND"),
        TrackSegment(r2_gnd.board_x, r2_gnd.board_y, b12.board_x, r2_gnd.board_y, w, "GND"),
        TrackSegment(b12.board_x, r2_gnd.board_y, b12.board_x, b12.board_y, w, "GND"),
    ]


def _closest_point_on_segment(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> tuple[float, float, float]:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return x1, y1, math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    qx, qy = x1 + t * dx, y1 + t * dy
    return qx, qy, math.hypot(px - qx, py - qy)


def _snap_endpoint_to_tree(
    pts: list[tuple[float, float]],
    net_name: str,
    all_tracks: list[TrackSegment],
    seed_points: Optional[list[tuple[float, float]]] = None,
) -> list[tuple[float, float]]:
    if not pts:
        return pts
    px, py = pts[-1]
    best_dist = float("inf")
    best_pt: Optional[tuple[float, float]] = None

    for seg in all_tracks:
        if seg.net != net_name:
            continue
        qx, qy, d = _closest_point_on_segment(px, py, seg.x1, seg.y1, seg.x2, seg.y2)
        if d < best_dist:
            best_dist = d
            best_pt = (qx, qy)

    if seed_points:
        for sx, sy in seed_points:
            d = math.hypot(px - sx, py - sy)
            if d < best_dist:
                best_dist = d
                best_pt = (sx, sy)

    if best_pt is not None and 1e-5 < best_dist <= 0.35:
        return list(pts) + [best_pt]
    return pts


def _stamp_polyline_to_tree(
    router: SingleLayerGridRouter,
    pts: list[tuple[float, float]],
    net_name: str,
    nid: int,
    tree_mask: np.ndarray,
    goal_cells: list[tuple[int, int]],
    all_tracks: list[TrackSegment],
    seed_points: Optional[list[tuple[float, float]]] = None,
) -> None:
    pts = _snap_endpoint_to_tree(pts, net_name, all_tracks, seed_points=seed_points)
    simp = _simplify_polyline(pts)
    for a, b in zip(simp[:-1], simp[1:]):
        all_tracks.append(TrackSegment(a[0], a[1], b[0], b[1], router.trace_width, net_name))
        router._stamp_segment(a[0], a[1], b[0], b[1], nid, radius=router.trace_width / 2.0)
        steps = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / (router.step * 0.7)) + 1)
        for k in range(steps + 1):
            t = k / steps
            ix, iy = router.mm_to_idx(a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            tree_mask[ix, iy] = True
            goal_cells.append((ix, iy))


def _try_route_all(
    components: list[PlacedComponent],
    plaque: PlaqueBox,
    harness: list[TrackSegment],
    order_mode: str = "5v_first",
) -> Optional[list[TrackSegment]]:
    router = SingleLayerGridRouter(components=components, plaque=plaque)
    all_tracks: list[TrackSegment] = list(harness)
    for seg in harness:
        router._stamp_segment(seg.x1, seg.y1, seg.x2, seg.y2, router.net_ids[seg.net], radius=router.trace_width / 2.0)

    # 1. Redes locais LED_A_i
    for net_name in sorted(n for n in router.net_ids if n.startswith("LED_A_")):
        nid = router.net_ids[net_name]
        pads = [p for p in router.all_pads if p.net == net_name]
        if len(pads) != 2:
            continue
        blocked = router._build_pad_obstacle_grid(nid, all_tracks)
        gm = np.zeros((router.n, router.n), dtype=bool)
        gx, gy = router.mm_to_idx(pads[1].board_x, pads[1].board_y)
        gm[gx, gy] = True
        pts = router._route_astar((pads[0].board_x, pads[0].board_y), [(gx, gy)], gm, blocked)
        if pts is None:
            return None
        pts[-1] = (pads[1].board_x, pads[1].board_y)
        simp = _simplify_polyline(pts)
        for a, b in zip(simp[:-1], simp[1:]):
            all_tracks.append(TrackSegment(a[0], a[1], b[0], b[1], router.trace_width, net_name))
            router._stamp_segment(a[0], a[1], b[0], b[1], nid, radius=router.trace_width / 2.0)

    def route_tree(net_name: str, seed_points: list[tuple[float, float]], prefer_outer: bool) -> bool:
        nid = router.net_ids[net_name]
        tree_mask = np.zeros((router.n, router.n), dtype=bool)
        goal_cells: list[tuple[int, int]] = []
        for sx_mm, sy_mm in seed_points:
            ix, iy = router.mm_to_idx(sx_mm, sy_mm)
            tree_mask[ix, iy] = True
            goal_cells.append((ix, iy))

        for seg in all_tracks:
            if seg.net != net_name:
                continue
            steps = max(2, int(math.hypot(seg.x2 - seg.x1, seg.y2 - seg.y1) / (router.step * 0.7)) + 1)
            for k in range(steps + 1):
                t = k / steps
                ix, iy = router.mm_to_idx(seg.x1 + t * (seg.x2 - seg.x1), seg.y1 + t * (seg.y2 - seg.y1))
                tree_mask[ix, iy] = True
                goal_cells.append((ix, iy))

        unconnected = [
            p for c in components if c.designator not in ("J1", "R1", "R2")
            for p in c.pads if p.net == net_name
        ]

        while unconnected:
            blocked = router._build_pad_obstacle_grid(nid, all_tracks)
            tree_pts = np.argwhere(tree_mask)
            best_idx = min(
                range(len(unconnected)),
                key=lambda i: float(
                    np.hypot(
                        tree_pts[:, 0] - router.mm_to_idx(unconnected[i].board_x, unconnected[i].board_y)[0],
                        tree_pts[:, 1] - router.mm_to_idx(unconnected[i].board_x, unconnected[i].board_y)[1],
                    ).min()
                ),
            )
            pad = unconnected.pop(best_idx)
            pts = router._route_astar((pad.board_x, pad.board_y), goal_cells, tree_mask, blocked, prefer_outer=prefer_outer)
            if pts is None:
                return False
            _stamp_polyline_to_tree(router, pts, net_name, nid, tree_mask, goal_cells, all_tracks, seed_points=seed_points)

        return True

    seed_5v = [(-2.50, 36.60)]
    seed_gnd = [(2.75, 38.375), (-1.05, 38.375), (-5.269, 43.60), (5.269, 43.60)]

    if order_mode == "5v_first":
        if not route_tree("+5V", seed_5v, prefer_outer=False):
            return None
        if not route_tree("GND", seed_gnd, prefer_outer=True):
            return None
    elif order_mode == "gnd_first":
        if not route_tree("GND", seed_gnd, prefer_outer=True):
            return None
        if not route_tree("+5V", seed_5v, prefer_outer=False):
            return None
    elif order_mode == "gnd_inner_first":
        if not route_tree("GND", seed_gnd, prefer_outer=False):
            return None
        if not route_tree("+5V", seed_5v, prefer_outer=False):
            return None

    return all_tracks


def _route_with_jumper_fallback(
    components: list[PlacedComponent],
    plaque: PlaqueBox,
    harness: list[TrackSegment],
) -> tuple[list[PlacedComponent], list[TrackSegment], int]:
    """Tenta roteamento planar puro em múltiplas estratégias; usa jumper 0Ω 0603 se necessário."""
    for mode in ("5v_first", "gnd_first", "gnd_inner_first"):
        tracks = _try_route_all(components, plaque, harness, order_mode=mode)
        if tracks is not None:
            return components, tracks, 0

    # Fallback com inserção automática de jumper 0Ω (C21189) sobre trilha +5V
    router = SingleLayerGridRouter(components=components, plaque=plaque)
    all_tracks: list[TrackSegment] = list(harness)
    for seg in harness:
        router._stamp_segment(seg.x1, seg.y1, seg.x2, seg.y2, router.net_ids[seg.net], radius=router.trace_width / 2.0)

    for net_name in sorted(n for n in router.net_ids if n.startswith("LED_A_")):
        nid = router.net_ids[net_name]
        pads = [p for p in router.all_pads if p.net == net_name]
        blocked = router._build_pad_obstacle_grid(nid, all_tracks)
        gm = np.zeros((router.n, router.n), dtype=bool)
        gx, gy = router.mm_to_idx(pads[1].board_x, pads[1].board_y)
        gm[gx, gy] = True
        pts = router._route_astar((pads[0].board_x, pads[0].board_y), [(gx, gy)], gm, blocked)
        if pts is None:
            raise RuntimeError(f"Falha ao rotear rede local {net_name}")
        pts[-1] = (pads[1].board_x, pads[1].board_y)
        simp = _simplify_polyline(pts)
        for a, b in zip(simp[:-1], simp[1:]):
            all_tracks.append(TrackSegment(a[0], a[1], b[0], b[1], router.trace_width, net_name))
            router._stamp_segment(a[0], a[1], b[0], b[1], nid, radius=router.trace_width / 2.0)

    nid_5v = router.net_ids["+5V"]
    tree_5v = np.zeros((router.n, router.n), dtype=bool)
    goals_5v: list[tuple[int, int]] = []
    for seg in all_tracks:
        if seg.net == "+5V":
            steps = max(2, int(math.hypot(seg.x2 - seg.x1, seg.y2 - seg.y1) / (router.step * 0.7)) + 1)
            for k in range(steps + 1):
                t = k / steps
                ix, iy = router.mm_to_idx(seg.x1 + t * (seg.x2 - seg.x1), seg.y1 + t * (seg.y2 - seg.y1))
                tree_5v[ix, iy] = True
                goals_5v.append((ix, iy))
    unconn_5v = [p for c in components if c.designator not in ("J1", "R1", "R2") for p in c.pads if p.net == "+5V"]
    while unconn_5v:
        blocked = router._build_pad_obstacle_grid(nid_5v, all_tracks)
        tp = np.argwhere(tree_5v)
        bi = min(
            range(len(unconn_5v)),
            key=lambda i: float(np.hypot(tp[:, 0] - router.mm_to_idx(unconn_5v[i].board_x, unconn_5v[i].board_y)[0], tp[:, 1] - router.mm_to_idx(unconn_5v[i].board_x, unconn_5v[i].board_y)[1]).min()),
        )
        pad = unconn_5v.pop(bi)
        pts = router._route_astar((pad.board_x, pad.board_y), goals_5v, tree_5v, blocked, prefer_outer=False)
        if pts is None:
            raise RuntimeError("Falha ao rotear +5V")
        _stamp_polyline_to_tree(router, pts, "+5V", nid_5v, tree_5v, goals_5v, all_tracks)

    extra_comps = list(components)
    jumper_idx = 0
    nid_gnd = router.net_ids["GND"]
    tree_gnd = np.zeros((router.n, router.n), dtype=bool)
    goals_gnd: list[tuple[int, int]] = []
    for seg in all_tracks:
        if seg.net == "GND":
            steps = max(2, int(math.hypot(seg.x2 - seg.x1, seg.y2 - seg.y1) / (router.step * 0.7)) + 1)
            for k in range(steps + 1):
                t = k / steps
                ix, iy = router.mm_to_idx(seg.x1 + t * (seg.x2 - seg.x1), seg.y1 + t * (seg.y2 - seg.y1))
                tree_gnd[ix, iy] = True
                goals_gnd.append((ix, iy))

    unconn_gnd = [p for c in extra_comps if c.designator not in ("J1", "R1", "R2") for p in c.pads if p.net == "GND"]
    while unconn_gnd:
        blocked = router._build_pad_obstacle_grid(nid_gnd, all_tracks)
        tp = np.argwhere(tree_gnd)
        bi = min(
            range(len(unconn_gnd)),
            key=lambda i: float(np.hypot(tp[:, 0] - router.mm_to_idx(unconn_gnd[i].board_x, unconn_gnd[i].board_y)[0], tp[:, 1] - router.mm_to_idx(unconn_gnd[i].board_x, unconn_gnd[i].board_y)[1]).min()),
        )
        pad = unconn_gnd.pop(bi)
        pts = router._route_astar((pad.board_x, pad.board_y), goals_gnd, tree_gnd, blocked, prefer_outer=True)
        if pts is not None:
            _stamp_polyline_to_tree(router, pts, "GND", nid_gnd, tree_gnd, goals_gnd, all_tracks)
            continue

        # Insere jumper 0Ω 0603 (C21189) cruzando perpendicularmente uma trilha +5V disponível
        placed_jumper = False
        cand_segs = [
            s for s in all_tracks
            if s.net == "+5V" and math.hypot(s.x2 - s.x1, s.y2 - s.y1) >= 1.8 and s.y1 < 35.5
        ]
        cand_segs.sort(
            key=lambda s: math.hypot((s.x1 + s.x2) / 2.0 - pad.board_x, (s.y1 + s.y2) / 2.0 - pad.board_y)
        )
        for seg in cand_segs:
            for frac in (0.5, 0.35, 0.65):
                mx = seg.x1 + frac * (seg.x2 - seg.x1)
                my = seg.y1 + frac * (seg.y2 - seg.y1)
                if math.hypot(mx, my) > 44.5 or _point_in_plaque(mx, my, plaque, margin=1.0):
                    continue
                ang_deg = math.degrees(math.atan2(-(seg.y2 - seg.y1), seg.x2 - seg.x1))
                j_rot = (ang_deg + 90.0) % 360.0
                cand = _build_resistor_0603(
                    designator=f"R{21 + jumper_idx}",
                    part=config.PART_RES_JUMPER,
                    value="0R",
                    x_mm=mx,
                    y_mm=my,
                    rot_deg=j_rot,
                    net1="GND",
                    net2="GND",
                )
                if any(
                    _boxes_overlap(
                        cand.x_mm, cand.y_mm, cand.courtyard_w, cand.courtyard_h, cand.rot_deg,
                        obs.x_mm, obs.y_mm, obs.courtyard_w, obs.courtyard_h, obs.rot_deg,
                        margin=0.20,
                    )
                    for obs in extra_comps
                ):
                    continue
                # Verifica que os 2 pads do jumper não tocam nenhuma outra trilha
                pad_ok = True
                for jp in cand.pads:
                    for other_seg in all_tracks:
                        if other_seg.net == "GND":
                            continue
                        if _point_to_seg_dist(jp.board_x, jp.board_y, other_seg.x1, other_seg.y1, other_seg.x2, other_seg.y2) < 0.78:
                            pad_ok = False
                            break
                    if not pad_ok:
                        break
                if not pad_ok:
                    continue

                jumper_idx += 1
                extra_comps.append(cand)
                router.all_pads.extend(cand.pads)
                # Conecta ambos os pads do jumper para atravessar a trilha +5V
                p_a, p_b = cand.pads
                pts_a = router._route_astar((p_a.board_x, p_a.board_y), goals_gnd, tree_gnd, router._build_pad_obstacle_grid(nid_gnd, all_tracks), prefer_outer=True)
                pts_b = router._route_astar((p_b.board_x, p_b.board_y), goals_gnd, tree_gnd, router._build_pad_obstacle_grid(nid_gnd, all_tracks), prefer_outer=True)
                if pts_a is not None and pts_b is None:
                    _stamp_polyline_to_tree(router, pts_a, "GND", nid_gnd, tree_gnd, goals_gnd, all_tracks)
                    # Agora p_b está conectado via componente R21 a p_a: adiciona p_b como semente GND!
                    ix, iy = router.mm_to_idx(p_b.board_x, p_b.board_y)
                    tree_gnd[ix, iy] = True
                    goals_gnd.append((ix, iy))
                    unconn_gnd.append(pad)
                    placed_jumper = True
                    break
                elif pts_b is not None and pts_a is None:
                    _stamp_polyline_to_tree(router, pts_b, "GND", nid_gnd, tree_gnd, goals_gnd, all_tracks)
                    ix, iy = router.mm_to_idx(p_a.board_x, p_a.board_y)
                    tree_gnd[ix, iy] = True
                    goals_gnd.append((ix, iy))
                    unconn_gnd.append(pad)
                    placed_jumper = True
                    break
                else:
                    jumper_idx -= 1
                    extra_comps.pop()
                    router.all_pads = router.all_pads[:-2]
            if placed_jumper:
                break

        if not placed_jumper:
            raise RuntimeError("Não foi possível rotear todos os pads GND nem com jumper 0Ω.")

    return extra_comps, all_tracks, jumper_idx


def _assign_clean_reference_positions(components: list[PlacedComponent], plaque: PlaqueBox) -> None:
    all_pads = [p for c in components for p in c.pads]
    placed_refs: list[tuple[float, float]] = []

    for comp in components:
        if comp.designator == "J1":
            comp.ref_x_offset = -6.45
            comp.ref_y_offset = 0.20
            placed_refs.append((comp.x_mm + comp.ref_x_offset, comp.y_mm + comp.ref_y_offset))
            continue

        candidates = [
            (0.0, -1.65),
            (0.0, 1.65),
            (-1.9, -1.35),
            (1.9, -1.35),
            (0.0, -2.15),
            (0.0, 2.15),
            (-2.7, 0.0),
            (2.7, 0.0),
        ]
        best = candidates[0]
        best_clear = -1e9
        for ox, oy in candidates:
            rx, ry = comp.x_mm + ox, comp.y_mm + oy
            if math.hypot(rx, ry) > 46.2:
                continue
            if _point_in_plaque(rx, ry, plaque, margin=0.8):
                continue
            min_pad_d = min(
                math.hypot(rx - p.board_x, ry - p.board_y) - max(p.size_x, p.size_y) / 2.0
                for p in all_pads
            )
            min_ref_d = min((math.hypot(rx - px, ry - py) for px, py in placed_refs), default=5.0)
            score = min(min_pad_d, 1.2) * 3.0 + min(min_ref_d, 2.5)
            if score > best_clear:
                best_clear = score
                best = (ox, oy)
        comp.ref_x_offset, comp.ref_y_offset = best
        placed_refs.append((comp.x_mm + best[0], comp.y_mm + best[1]))


def _segment_intersects_box(
    x1: float, y1: float, x2: float, y2: float,
    xmin: float, xmax: float, ymin: float, ymax: float,
) -> bool:
    """Teste exato de Liang-Barsky para interseção segmento-retângulo."""
    dx = x2 - x1
    dy = y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - xmin), (dx, xmax - x1), (-dy, y1 - ymin), (dy, ymax - y1)):
        if abs(p) < 1e-12:
            if q < 0.0:
                return False
        else:
            r = q / p
            if p < 0.0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 <= t1


def route_board(sky: SkyData) -> BoardLayout:
    """Posiciona componentes na face traseira (B.Cu) e executa roteamento completo."""
    plaque = select_back_plaque_box(sky.led_stars)
    j1 = _build_usbc_component()
    r1 = _build_resistor_0603("R1", config.PART_RES_CC, "5.1k", -1.05, 39.20, 90.0, "CC2", "GND")
    r2 = _build_resistor_0603("R2", config.PART_RES_CC, "5.1k", 1.05, 39.20, 90.0, "CC1", "GND")

    components = _place_leds_and_resistors(sky, j1, r1, r2, plaque)
    harness = _build_usbc_harness_tracks(j1, r1, r2)
    components, tracks, jumpers = _route_with_jumper_fallback(components, plaque, harness)
    _assign_clean_reference_positions(components, plaque)

    xmin = plaque.cx - plaque.width / 2.0
    xmax = plaque.cx + plaque.width / 2.0
    ymin = plaque.cy - plaque.height / 2.0
    ymax = plaque.cy + plaque.height / 2.0
    for seg in tracks:
        pad_r = seg.width / 2.0
        if _segment_intersects_box(
            seg.x1, seg.y1, seg.x2, seg.y2,
            xmin - pad_r, xmax + pad_r, ymin - pad_r, ymax + pad_r,
        ):
            raise RuntimeError(
                f"Trilha {seg.net} invadiu zona keepout do texto traseiro: "
                f"({seg.x1:.2f},{seg.y1:.2f})->({seg.x2:.2f},{seg.y2:.2f})"
            )

    nets: dict[str, int] = {"": 0, "+5V": 1, "GND": 2, "CC1": 3, "CC2": 4}
    for comp in components:
        for p in comp.pads:
            if p.net and p.net not in nets:
                nets[p.net] = len(nets)

    total_len = sum(math.hypot(t.x2 - t.x1, t.y2 - t.y1) for t in tracks)
    return BoardLayout(
        components=components,
        tracks=tracks,
        nets=nets,
        plaque=plaque,
        jumper_count=jumpers,
        total_trace_length_mm=total_len,
    )
