"""Cálculo astronômico do céu visível usando Skyfield, catálogo Hipparcos e Stellarium."""

from __future__ import annotations

import math
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
from skyfield.api import Loader, Star, wgs84
from skyfield.data import hipparcos, stellarium

from . import config

# Nomes populares das estrelas mais brilhantes (para log e inspeção)
COMMON_STAR_NAMES: dict[int, str] = {
    32349: "Sirius",
    30438: "Canopus",
    71683: "Alpha Centauri",
    69673: "Arcturus",
    91262: "Vega",
    24608: "Capella",
    24436: "Rigel",
    37279: "Procyon",
    7588: "Achernar",
    68702: "Hadar (Beta Cen)",
    97649: "Altair",
    60718: "Acrux",
    21421: "Aldebaran",
    65474: "Spica",
    80763: "Antares",
    37826: "Pollux",
    113368: "Fomalhaut",
    62434: "Mimosa (Beta Cru)",
    102098: "Deneb",
    49669: "Regulus",
    33579: "Adhara",
    61084: "Gacrux",
    85927: "Shaula",
    25336: "Bellatrix",
    25428: "Elnath",
    45238: "Miaplacidus",
    26311: "Alnilam",
    109268: "Alnair",
    68002: "Zeta Cen",
    68933: "Menkent",
    86228: "Sargas",
    82273: "Atria",
    100751: "Peacock",
    46390: "Alphard",
    59803: "Gienah",
    54061: "Dubhe",
    67301: "Alkaid",
    57632: "Denebola",
    50583: "Algieba",
    86032: "Rasalhague",
    84143: "Sabik",
    85696: "Lesath",
    82396: "Epsilon Sco",
    78820: "Graffias",
    78401: "Dschubba",
    72622: "Zubenelgenubi",
    74785: "Zubeneschamali",
    65109: "Iota Cen",
    67464: "Mu Cen",
    70576: "Eta Cen",
    59747: "Delta Cru",
    58884: "Epsilon Cru",
    41037: "Avior",
    45556: "Aspidiske",
    52419: "Theta Car",
    50099: "Omega Car",
    48002: "Upsilon Car",
    57363: "Lambda Mus",
    57399: "Alpha Mus",
    61585: "Beta Mus",
    73273: "Beta Lup",
    71860: "Alpha Lup",
    76297: "Gamma Lup",
    68756: "Thuban",
    44816: "Suhail",
    39429: "Naos",
    42913: "Alsephina",
    27989: "Betelgeuse",
    26727: "Alnitak",
    25930: "Mintaka",
    34444: "Wezen",
    35904: "Aludra",
    30324: "Mirzam",
    61932: "Gamma Cen",
    61199: "Gamma Mus",
    66657: "Epsilon Cen",
    67472: "Nu Cen",
    65936: "Zeta Cen",
    64408: "Gamma Hya",
    55425: "Beta Hya",
    57936: "Beta Vir",
    61941: "Porrima",
    63608: "Vindemiatrix",
    53910: "Merak",
    56211: "Alula Australis",
    54872: "Zosma",
    48455: "Rasalas",
    71075: "Seginus",
    72105: "Izar",
    76267: "Alphecca",
    77070: "Unukalhai",
    87073: "Gamma Ara",
    85792: "Alpha Ara",
    85258: "Beta Ara",
    83081: "Zeta Ara",
    84012: "Eta Oph",
    81266: "Tau Sco",
    82514: "Mu1 Sco",
    82671: "Zeta2 Sco",
    86670: "Kappa Sco",
    90185: "Kaus Australis",
    92855: "Nunki",
    93506: "Ascella",
    89931: "Kaus Media",
    89642: "Kaus Borealis",
    107315: "Enif",
    62956: "Alioth",
    39953: "Gamma Velorum",
}


@dataclass(frozen=True)
class StarRecord:
    hip: int
    mag: float
    alt_deg: float
    az_deg: float
    x_mm: float
    y_mm: float
    radius_mm: float
    is_led: bool
    diam_mm: float
    constellations: tuple[str, ...]
    common_name: str = ""


@dataclass(frozen=True)
class SkySegment:
    constellation: str
    hip1: int
    hip2: int
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass
class SkyData:
    led_stars: list[StarRecord]
    non_led_stars: list[StarRecord]
    all_visual_stars: list[StarRecord]
    constellation_segments: list[SkySegment]
    raw_constellation_edges: int
    visible_constellations: list[str]


def _download_file(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "star-map-pcb/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = resp.read()
    dest.write_bytes(data)


def ensure_astronomy_data(data_dir: Path) -> tuple[Path, Path, Path]:
    """Garante o download/cache de de421.bsp, hip_main.dat e constellationship.fab."""
    data_dir.mkdir(parents=True, exist_ok=True)
    loader = Loader(str(data_dir))
    eph_path = data_dir / "de421.bsp"
    if not eph_path.exists():
        print("[Astro] Baixando efeméride JPL de421.bsp...")
        loader("de421.bsp")

    hip_path = data_dir / "hip_main.dat"
    if not hip_path.exists() or hip_path.stat().st_size < 1_000_000:
        print("[Astro] Baixando catálogo Hipparcos (hip_main.dat)...")
        try:
            _download_file(hipparcos.URL, hip_path)
        except Exception as exc:
            print(
                f"[Astro] Fonte primária Hipparcos indisponível ({exc}); "
                "usando espelho Internet Archive..."
            )
            _download_file(config.HIPPARCOS_FALLBACK_URL, hip_path)

    const_path = data_dir / "constellationship.fab"
    if not const_path.exists() or const_path.stat().st_size < 1_000:
        print("[Astro] Baixando linhas de constelações (Stellarium constellationship.fab)...")
        _download_file(config.STELLARIUM_CONSTELLATION_URL, const_path)

    return eph_path, hip_path, const_path


def project_stereographic(alt_deg: np.ndarray | float, az_deg: np.ndarray | float) -> tuple[np.ndarray | float, np.ndarray | float]:
    """Projeção estereográfica azimutal centrada no zênite (Alt=90° -> r=0, Alt=0° -> r=46mm).

    Convenção olhando PARA CIMA (mapa celeste real):
      - Norte (Az=0°)   -> (0, -46)  [topo]
      - Leste (Az=90°)  -> (-46, 0)  [esquerda]
      - Sul   (Az=180°) -> (0, +46)  [baixo]
      - Oeste (Az=270°) -> (+46, 0)  [direita]
    """
    zenith_dist_rad = np.radians(90.0 - alt_deg)
    az_rad = np.radians(az_deg)
    r = config.SKY_RADIUS_MM * np.tan(zenith_dist_rad / 2.0)
    x = -r * np.sin(az_rad)
    y = -r * np.cos(az_rad)
    return x, y


def _in_usbc_shield_keepout(x: float, y: float, extra_margin: float = 0.0) -> bool:
    for sx, sy in config.USBC_SHIELD_SLOTS_LOCAL:
        if math.hypot(x - sx, y - sy) <= (1.15 + extra_margin):
            return True
    return False


def _in_usbc_body_keepout(x: float, y: float) -> bool:
    return abs(x) <= 8.8 and y >= 35.0


def _segment_circle_intersections(
    x1: float, y1: float, x2: float, y2: float, cx: float, cy: float, r: float
) -> list[tuple[float, float]]:
    """Retorna os intervalos paramétricos t in [0, 1] onde o segmento está dentro do círculo."""
    dx = x2 - x1
    dy = y2 - y1
    fx = x1 - cx
    fy = y1 - cy
    a = dx * dx + dy * dy
    if a < 1e-12:
        return []
    b = 2.0 * (fx * dx + fy * dy)
    c = fx * fx + fy * fy - r * r
    disc = b * b - 4.0 * a * c
    if disc <= 0.0:
        return []
    sq = math.sqrt(disc)
    t_lo = (-b - sq) / (2.0 * a)
    t_hi = (-b + sq) / (2.0 * a)
    t_lo = max(0.0, t_lo)
    t_hi = min(1.0, t_hi)
    if t_hi <= t_lo:
        return []
    return [(t_lo, t_hi)]


def _subtract_intervals(base: list[tuple[float, float]], cuts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    intervals = list(base)
    for c0, c1 in cuts:
        nxt: list[tuple[float, float]] = []
        for a, b in intervals:
            if c1 <= a or c0 >= b:
                nxt.append((a, b))
            else:
                if c0 > a:
                    nxt.append((a, c0))
                if c1 < b:
                    nxt.append((c1, b))
        intervals = nxt
    return intervals


def _seg_seg_intersection_t(
    x1: float, y1: float, x2: float, y2: float,
    x3: float, y3: float, x4: float, y4: float,
) -> Optional[tuple[float, float]]:
    """Retorna (t, u) se os segmentos se intersectam estritamente no interior."""
    dx1, dy1 = x2 - x1, y2 - y1
    dx2, dy2 = x4 - x3, y4 - y3
    denom = dx1 * dy2 - dy1 * dx2
    if abs(denom) < 1e-9:
        return None
    dx3, dy3 = x3 - x1, y3 - y1
    t = (dx3 * dy2 - dy3 * dx2) / denom
    u = (dx3 * dy1 - dy3 * dx1) / denom
    if 0.005 < t < 0.995 and 0.005 < u < 0.995:
        return (t, u)
    return None


def _point_to_segment_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def compute_sky_data(data_dir: Path) -> SkyData:
    """Calcula posições estelares, seleciona 18 estrelas LED e recorta linhas de constelações."""
    eph_path, hip_path, const_path = ensure_astronomy_data(data_dir)

    loader = Loader(str(data_dir))
    ts = loader.timescale()
    eph = loader("de421.bsp")
    earth = eph["earth"]

    dt = datetime.fromisoformat(config.DATETIME_ISO)
    t = ts.from_datetime(dt)

    observer = earth + wgs84.latlon(
        config.LAT,
        config.LON,
        elevation_m=config.ELEVATION_M,
    )

    with hip_path.open("rb") as f:
        df = hipparcos.load_dataframe(f)

    # Remove estrelas sem posição válida no catálogo
    df = df.dropna(subset=["ra_degrees", "dec_degrees", "magnitude"]).copy()

    with const_path.open("rb") as f:
        constellations = stellarium.parse_constellations(f)

    star_to_consts: dict[int, list[str]] = {}
    const_hip_set: set[int] = set()
    for cname, edges in constellations:
        for h1, h2 in edges:
            const_hip_set.add(h1)
            const_hip_set.add(h2)
            star_to_consts.setdefault(h1, [])
            if cname not in star_to_consts[h1]:
                star_to_consts[h1].append(cname)
            star_to_consts.setdefault(h2, [])
            if cname not in star_to_consts[h2]:
                star_to_consts[h2].append(cname)

    # Observa todas as estrelas com mag <= 4.8 + todas as estrelas que formam constelações
    mask = (df["magnitude"] <= config.MAX_VISUAL_MAG) | df.index.isin(const_hip_set)
    sub = df.loc[mask].copy()

    stars_obj = Star.from_dataframe(sub)
    astrometric = observer.at(t).observe(stars_obj)
    apparent = astrometric.apparent()
    alt, az, _ = apparent.altaz()

    sub["alt_deg"] = alt.degrees
    sub["az_deg"] = az.degrees
    x_arr, y_arr = project_stereographic(sub["alt_deg"].to_numpy(), sub["az_deg"].to_numpy())
    sub["x_mm"] = x_arr
    sub["y_mm"] = y_arr
    sub["r_mm"] = np.hypot(x_arr, y_arr)

    # Mapa completo de posições para constelações acima do horizonte
    hip_coords: dict[int, tuple[float, float, float, float, float]] = {}
    for hip, row in sub.iterrows():
        hip_coords[int(hip)] = (
            float(row["x_mm"]),
            float(row["y_mm"]),
            float(row["alt_deg"]),
            float(row["az_deg"]),
            float(row["magnitude"]),
        )

    # Filtra estrelas visuais (mag <= 4.8 e dentro do círculo celeste, fora dos slots do USB-C)
    vis_df = sub[
        (sub["magnitude"] <= config.MAX_VISUAL_MAG)
        & (sub["alt_deg"] >= config.MIN_ALTITUDE_DEG)
        & (sub["r_mm"] <= config.SKY_RADIUS_MM - 0.8)
    ].sort_values("magnitude", ascending=True)

    # 1. Seleção gulosa das 18 estrelas mais brilhantes para LEDs (dist >= 4.5 mm + keepout USB-C)
    led_hips: set[int] = set()
    led_candidates: list[tuple[int, float, float, float, float, float]] = []
    for hip, row in vis_df.iterrows():
        if len(led_candidates) >= config.NUM_LED_STARS:
            break
        x = float(row["x_mm"])
        y = float(row["y_mm"])
        r = float(row["r_mm"])
        if r > config.MAX_LED_RADIUS_MM:
            continue
        if _in_usbc_body_keepout(x, y):
            continue
        # Exige >= 4.5 mm entre centros de LEDs para segurança de montagem SMT e distância de pads
        if any(math.hypot(x - cx, y - cy) < config.MIN_LED_SPACING_MM for _, _, _, cx, cy, _ in led_candidates):
            continue
        hip_int = int(hip)
        led_hips.add(hip_int)
        led_candidates.append(
            (hip_int, float(row["magnitude"]), float(row["alt_deg"]), x, y, float(row["az_deg"]))
        )

    if len(led_candidates) < config.NUM_LED_STARS:
        raise RuntimeError(
            f"Foram encontradas apenas {len(led_candidates)} estrelas elegíveis para LED "
            f"(esperado: {config.NUM_LED_STARS})."
        )

    led_stars: list[StarRecord] = []
    for hip_int, mag, alt_deg, x, y, az_deg in led_candidates:
        led_stars.append(
            StarRecord(
                hip=hip_int,
                mag=mag,
                alt_deg=alt_deg,
                az_deg=az_deg,
                x_mm=x,
                y_mm=y,
                radius_mm=math.hypot(x, y),
                is_led=True,
                diam_mm=config.LED_GOLD_RING_DIAM_MM,
                constellations=tuple(star_to_consts.get(hip_int, ())),
                common_name=COMMON_STAR_NAMES.get(hip_int, ""),
            )
        )

    # 2. Estrelas não-iluminadas (diâmetro proporcional à magnitude: 0.40 a 1.10 mm)
    # Remove estrelas cujo círculo ficaria a < 0.28 mm de um anel LED ou estrela mais brilhante
    # (mantém DRC 100% limpo na camada F.Cu).
    non_led_stars: list[StarRecord] = []
    min_fcu_gap = 0.28
    for hip, row in vis_df.iterrows():
        hip_int = int(hip)
        if hip_int in led_hips:
            continue
        x = float(row["x_mm"])
        y = float(row["y_mm"])
        r = float(row["r_mm"])
        mag = float(row["magnitude"])

        if _in_usbc_shield_keepout(x, y, extra_margin=0.45):
            continue

        # Mapeamento linear de magnitude [0.0 .. 4.8] -> [1.10 .. 0.40 mm]
        t_mag = max(0.0, min(1.0, mag / config.MAX_VISUAL_MAG))
        diam = config.NON_LED_MAX_DIAM_MM - t_mag * (
            config.NON_LED_MAX_DIAM_MM - config.NON_LED_MIN_DIAM_MM
        )
        rad = diam / 2.0

        # Checa folga para anéis LED e estrelas já adicionadas
        too_close = False
        for ls in led_stars:
            if math.hypot(x - ls.x_mm, y - ls.y_mm) < (rad + config.LED_GOLD_RING_DIAM_MM / 2.0 + min_fcu_gap):
                too_close = True
                break
        if too_close:
            continue
        for ns in non_led_stars:
            if math.hypot(x - ns.x_mm, y - ns.y_mm) < (rad + ns.diam_mm / 2.0 + min_fcu_gap):
                too_close = True
                break
        if too_close:
            continue

        # Garante distância segura para o anel do horizonte (r = 46 mm)
        if abs(r - config.SKY_RADIUS_MM) < (rad + config.HORIZON_RING_WIDTH_MM / 2.0 + 0.25):
            continue

        non_led_stars.append(
            StarRecord(
                hip=hip_int,
                mag=mag,
                alt_deg=float(row["alt_deg"]),
                az_deg=float(row["az_deg"]),
                x_mm=x,
                y_mm=y,
                radius_mm=r,
                is_led=False,
                diam_mm=diam,
                constellations=tuple(star_to_consts.get(hip_int, ())),
                common_name=COMMON_STAR_NAMES.get(hip_int, ""),
            )
        )

    all_visual_stars = led_stars + non_led_stars

    # 3. Constrói e recorta segmentos das constelações para F.Cu sem violações de clearance
    raw_edges: list[tuple[str, int, int, float, float, float, float]] = []
    seen_pairs: set[tuple[int, int]] = set()
    visible_const_set: set[str] = set()

    for cname, edges in constellations:
        for h1, h2 in edges:
            pair = (min(h1, h2), max(h1, h2))
            if pair in seen_pairs:
                continue
            if h1 not in hip_coords or h2 not in hip_coords:
                continue
            x1, y1, alt1, _, _ = hip_coords[h1]
            x2, y2, alt2, _, _ = hip_coords[h2]
            if alt1 < config.MIN_ALTITUDE_DEG or alt2 < config.MIN_ALTITUDE_DEG:
                continue
            if math.hypot(x1, y1) > config.SKY_RADIUS_MM - 0.5 or math.hypot(x2, y2) > config.SKY_RADIUS_MM - 0.5:
                continue
            seen_pairs.add(pair)
            raw_edges.append((cname, h1, h2, x1, y1, x2, y2))
            visible_const_set.add(cname)

    # Lista de obstáculos circulares para recortar linhas de constelações (inclui raio da linha 0.125 + 0.26 de folga)
    line_half = config.CONSTELLATION_TRACK_WIDTH_MM / 2.0
    star_clip_circles: list[tuple[int, float, float, float]] = []
    for s in all_visual_stars:
        clip_r = (s.diam_mm / 2.0) + line_half + 0.28
        star_clip_circles.append((s.hip, s.x_mm, s.y_mm, clip_r))

    # Também recorta ao redor dos slots do USB-C (F.Cu tem furos PTH do shield!)
    shield_clip_circles: list[tuple[float, float, float]] = [
        (sx, sy, 1.35 + line_half + 0.28) for sx, sy in config.USBC_SHIELD_SLOTS_LOCAL
    ]

    # Também recorta caso múltiplos raios se aproximem perto do mesmo vértice (ângulo agudo)
    # Mantém a distância mínima entre pontos finais de constelações diferentes >= 0.35 mm
    clipped_prelim: list[tuple[str, int, int, float, float, float, float]] = []
    for cname, h1, h2, x1, y1, x2, y2 in raw_edges:
        cuts: list[tuple[float, float]] = []
        for _, cx, cy, cr in star_clip_circles:
            cuts.extend(_segment_circle_intersections(x1, y1, x2, y2, cx, cy, cr))
        for cx, cy, cr in shield_clip_circles:
            cuts.extend(_segment_circle_intersections(x1, y1, x2, y2, cx, cy, cr))

        pieces = _subtract_intervals([(0.0, 1.0)], cuts)
        dx, dy = x2 - x1, y2 - y1
        seg_len = math.hypot(dx, dy)
        for t0, t1 in pieces:
            if (t1 - t0) * seg_len < 0.45:
                continue
            px1, py1 = x1 + t0 * dx, y1 + t0 * dy
            px2, py2 = x1 + t1 * dx, y1 + t1 * dy
            clipped_prelim.append((cname, h1, h2, px1, py1, px2, py2))

    # Resolve cruzamentos/proximidades entre segmentos distintos da camada F.Cu (se houver)
    # Se dois segmentos de constelações diferentes ou ângulos agudos chegarem a < 0.35 mm,
    # encurta levemente um deles para evitar colisão de cobre sem rede no KiCad DRC.
    final_segments: list[SkySegment] = []
    min_seg_clearance = config.CONSTELLATION_TRACK_WIDTH_MM + 0.25  # 0.50 mm centro-a-centro

    for cname, h1, h2, x1, y1, x2, y2 in clipped_prelim:
        cuts: list[tuple[float, float]] = []
        dx, dy = x2 - x1, y2 - y1
        seg_len = math.hypot(dx, dy)
        if seg_len < 0.45:
            continue

        for existing in final_segments:
            # 1. Cruzamento direto
            hit = _seg_seg_intersection_t(x1, y1, x2, y2, existing.x1, existing.y1, existing.x2, existing.y2)
            if hit is not None:
                t_hit, _ = hit
                half_gap = (min_fcu_gap + config.CONSTELLATION_TRACK_WIDTH_MM + 0.10) / seg_len
                cuts.append((max(0.0, t_hit - half_gap), min(1.0, t_hit + half_gap)))
                continue

            # 2. Pontas muito próximas (< min_seg_clearance)
            if _point_to_segment_dist(x1, y1, existing.x1, existing.y1, existing.x2, existing.y2) < min_seg_clearance:
                trim_t = min(0.35, 0.55 / seg_len)
                cuts.append((0.0, trim_t))
            if _point_to_segment_dist(x2, y2, existing.x1, existing.y1, existing.x2, existing.y2) < min_seg_clearance:
                trim_t = min(0.35, 0.55 / seg_len)
                cuts.append((1.0 - trim_t, 1.0))

        pieces = _subtract_intervals([(0.0, 1.0)], cuts)
        for t0, t1 in pieces:
            if (t1 - t0) * seg_len < 0.40:
                continue
            final_segments.append(
                SkySegment(
                    constellation=cname,
                    hip1=h1,
                    hip2=h2,
                    x1=x1 + t0 * dx,
                    y1=y1 + t0 * dy,
                    x2=x1 + t1 * dx,
                    y2=y1 + t1 * dy,
                )
            )

    return SkyData(
        led_stars=led_stars,
        non_led_stars=non_led_stars,
        all_visual_stars=all_visual_stars,
        constellation_segments=final_segments,
        raw_constellation_edges=len(raw_edges),
        visible_constellations=sorted(visible_const_set),
    )


def format_star_summary(sky: SkyData) -> str:
    """Formata tabela resumida das 18 estrelas LED para inspeção."""
    lines = [
        f"Total de estrelas visuais (mag <= {config.MAX_VISUAL_MAG}): {len(sky.all_visual_stars)} "
        f"(18 LED + {len(sky.non_led_stars)} ouro ENIG)",
        f"Constelações visíveis ({len(sky.visible_constellations)}): {', '.join(sky.visible_constellations)}",
        f"Segmentos de constelações: {len(sky.constellation_segments)} (arestas brutas: {sky.raw_constellation_edges})",
        "",
        "18 Estrelas Iluminadas (LED Reverse-Mount):",
        f"{'Desig':<6} {'HIP':<7} {'Nome':<20} {'Const':<8} {'Mag':>5} {'Alt':>6} {'Az':>6} {'X(mm)':>7} {'Y(mm)':>7}",
        "-" * 78,
    ]
    for i, s in enumerate(sky.led_stars, start=1):
        consts = "/".join(s.constellations[:2]) if s.constellations else "-"
        name = s.common_name or f"HIP {s.hip}"
        lines.append(
            f"D{i:<5} {s.hip:<7} {name:<20} {consts:<8} {s.mag:5.2f} {s.alt_deg:6.1f} {s.az_deg:6.1f} {s.x_mm:7.2f} {s.y_mm:7.2f}"
        )

    # Verifica distância mínima par-a-par entre os 18 LEDs
    min_d = min(
        math.hypot(a.x_mm - b.x_mm, a.y_mm - b.y_mm)
        for i, a in enumerate(sky.led_stars)
        for b in sky.led_stars[i + 1 :]
    )
    lines.append(f"\nDistância mínima entre centros dos 18 LEDs: {min_d:.2f} mm (requisito >= {config.MIN_LED_SPACING_MM:.2f} mm)")
    return "\n".join(lines)
