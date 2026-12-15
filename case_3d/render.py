"""Renderização offscreen 3D de alta resolução (VTK + Pillow) para preview_case_3d.png."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

import numpy as np
import vtk
from PIL import Image, ImageDraw, ImageFont
from vtk.util import numpy_support

from . import config


def _vtk_transform_open_lid(angle_deg: float, z_local_offset: float = 0.0) -> vtk.vtkTransform:
    """Transforma peça no referencial da tampa para z=BASE_HEIGHT rotacionada `angle_deg` no pino."""
    tf = vtk.vtkTransform()
    tf.PostMultiply()
    tf.Translate(0.0, 0.0, config.BASE_HEIGHT + z_local_offset)
    if abs(angle_deg) > 1e-6:
        tf.Translate(0.0, -config.HINGE_Y_PIN, -config.HINGE_Z_PIN_GLOBAL)
        tf.RotateX(-angle_deg)
        tf.Translate(0.0, config.HINGE_Y_PIN, config.HINGE_Z_PIN_GLOBAL)
    return tf


def _vtk_translate_z(dz: float) -> vtk.vtkTransform:
    tf = vtk.vtkTransform()
    tf.Translate(0.0, 0.0, dz)
    return tf


def _load_stl_actor(
    stl_path: Path,
    color: tuple[float, float, float],
    metallic: float = 0.08,
    specular: float = 0.30,
    transform: Optional[vtk.vtkTransform] = None,
) -> vtk.vtkActor:
    reader = vtk.vtkSTLReader()
    reader.SetFileName(str(stl_path))
    reader.Update()

    normals = vtk.vtkPolyDataNormals()
    normals.SetInputConnection(reader.GetOutputPort())
    normals.SetFeatureAngle(20.0)  # preserva arestas vivas nas 16 facetas, chanfros e gravações
    normals.SplittingOn()
    normals.ConsistencyOn()
    normals.ComputePointNormalsOn()
    normals.Update()

    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(normals.GetOutputPort())
    mapper.ScalarVisibilityOff()

    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    prop = actor.GetProperty()
    prop.SetColor(*color)
    prop.SetAmbient(0.21)
    prop.SetDiffuse(0.82)
    prop.SetSpecular(specular)
    prop.SetSpecularPower(32.0 if metallic < 0.3 else 68.0)
    if transform is not None:
        actor.SetUserTransform(transform)
    return actor


def _crop_pcb_texture(pcb_preview_png: Path) -> Optional[vtk.vtkTexture]:
    """Extrai o disco da PCB de preview_front.png."""
    if not pcb_preview_png.exists():
        return None
    img = Image.open(pcb_preview_png).convert("RGB")
    arr = np.asarray(img)
    bg = arr[5, 5].astype(int)
    h, w, _ = arr.shape
    y0_b, y1_b = int(h * 0.055), int(h * 0.91)
    x0_b, x1_b = int(w * 0.08), int(w * 0.92)
    sub = arr[y0_b:y1_b, x0_b:x1_b, :].astype(int)
    fg = np.abs(sub - bg).sum(axis=2) > 12
    ys, xs = np.where(fg)
    if len(xs) == 0:
        return None
    cx = 0.5 * (xs.min() + xs.max()) + x0_b
    cy = 0.5 * (ys.min() + ys.max()) + y0_b
    r_px = 0.5 * (xs.max() - xs.min()) * (50.0 / 50.35)
    box = (
        max(0, int(round(cx - r_px))),
        max(0, int(round(cy - r_px))),
        min(w, int(round(cx + r_px))),
        min(h, int(round(cy + r_px))),
    )
    cropped = img.crop(box).resize((1024, 1024), Image.Resampling.LANCZOS)
    arr_vtk = np.ascontiguousarray(np.flipud(np.asarray(cropped)))

    vtk_img = vtk.vtkImageData()
    vtk_img.SetDimensions(1024, 1024, 1)
    vtk_arr = numpy_support.numpy_to_vtk(arr_vtk.reshape(-1, 3), deep=True, array_type=vtk.VTK_UNSIGNED_CHAR)
    vtk_img.GetPointData().SetScalars(vtk_arr)

    tex = vtk.vtkTexture()
    tex.SetInputData(vtk_img)
    tex.InterpolateOn()
    tex.EdgeClampOn()
    return tex


def _build_pcb_actors(pcb_preview_png: Path, transform: vtk.vtkTransform) -> list[vtk.vtkActor]:
    """Cria disco PCB invertido (F.Cu voltado para -Z, z_lid = 2.05..3.65 mm, N em -Y)."""
    z_bot = config.BEZEL_SEAT_DEPTH + 0.05  # 2.05 mm
    z_top = z_bot + config.PCB_THICKNESS     # 3.65 mm
    r = config.PCB_DIAM / 2.0
    n_seg = 128

    cyl = vtk.vtkCylinderSource()
    cyl.SetRadius(r)
    cyl.SetHeight(config.PCB_THICKNESS)
    cyl.SetResolution(n_seg)
    cyl.Update()

    cyl_tf = vtk.vtkTransform()
    cyl_tf.Translate(0.0, 0.0, 0.5 * (z_bot + z_top))
    cyl_tf.RotateX(90.0)
    cyl_filt = vtk.vtkTransformPolyDataFilter()
    cyl_filt.SetInputConnection(cyl.GetOutputPort())
    cyl_filt.SetTransform(cyl_tf)
    cyl_filt.Update()

    body_mapper = vtk.vtkPolyDataMapper()
    body_mapper.SetInputConnection(cyl_filt.GetOutputPort())
    body_actor = vtk.vtkActor()
    body_actor.SetMapper(body_mapper)
    body_actor.GetProperty().SetColor(0.05, 0.06, 0.08)
    body_actor.GetProperty().SetSpecular(0.25)
    body_actor.SetUserTransform(transform)

    # Face F.Cu voltada para -Z_lid (aponta para dentro da caixa ao fechar e p/ o observador ao abrir 95°)
    pts = vtk.vtkPoints()
    tcoords = vtk.vtkFloatArray()
    tcoords.SetNumberOfComponents(2)
    tcoords.SetName("TextureCoordinates")
    polys = vtk.vtkCellArray()

    z_face = z_bot - 0.03
    pts.InsertNextPoint(0.0, 0.0, z_face)
    tcoords.InsertNextTuple2(0.5, 0.5)
    for i in range(n_seg):
        ang = 2.0 * math.pi * i / n_seg
        x = r * math.cos(ang)
        y = r * math.sin(ang)
        pts.InsertNextPoint(x, y, z_face)
        # N (+Y da imagem -> v=1.0) fica em -Y_lid para subir ao abrir a tampa 95°
        tcoords.InsertNextTuple2(0.5 + x / config.PCB_DIAM, 0.5 - y / config.PCB_DIAM)
    for i in range(n_seg):
        nxt = 1 if i == n_seg - 1 else i + 2
        tri = vtk.vtkTriangle()
        tri.GetPointIds().SetId(0, 0)
        tri.GetPointIds().SetId(1, nxt)
        tri.GetPointIds().SetId(2, i + 1)
        polys.InsertNextCell(tri)

    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(polys)
    pd.GetPointData().SetTCoords(tcoords)

    top_mapper = vtk.vtkPolyDataMapper()
    top_mapper.SetInputData(pd)
    top_actor = vtk.vtkActor()
    top_actor.SetMapper(top_mapper)
    tex = _crop_pcb_texture(pcb_preview_png)
    if tex is not None:
        top_actor.SetTexture(tex)
        top_actor.GetProperty().SetColor(1.0, 1.0, 1.0)
        top_actor.GetProperty().SetAmbient(0.76)
        top_actor.GetProperty().SetDiffuse(0.45)
        top_actor.GetProperty().SetSpecular(0.22)
    else:
        top_actor.GetProperty().SetColor(0.84, 0.69, 0.32)
    top_actor.SetUserTransform(transform)

    return [body_actor, top_actor]


def _build_hinge_pin_actor() -> vtk.vtkActor:
    """Pino metálico em latão Ø2.0 x 33.2 mm atravessando a dobradiça traseira."""
    pin = vtk.vtkCylinderSource()
    pin.SetRadius(1.0)
    pin.SetHeight(33.2)
    pin.SetResolution(40)
    pin.Update()

    tf = vtk.vtkTransform()
    tf.Translate(0.0, config.HINGE_Y_PIN, config.HINGE_Z_PIN_GLOBAL)
    tf.RotateZ(90.0)

    filt = vtk.vtkTransformPolyDataFilter()
    filt.SetInputConnection(pin.GetOutputPort())
    filt.SetTransform(tf)
    filt.Update()

    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(filt.GetOutputPort())
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetColor(0.86, 0.69, 0.30)
    actor.GetProperty().SetSpecular(0.75)
    actor.GetProperty().SetSpecularPower(70.0)
    return actor


def _setup_lighting(ren: vtk.vtkRenderer, mode: str = "open") -> None:
    ren.SetBackground(0.068, 0.080, 0.106)
    ren.SetBackground2(0.038, 0.045, 0.062)
    ren.GradientBackgroundOn()
    ren.AutomaticLightCreationOff()

    if mode == "exploded":
        lights = [
            ((220.0, -180.0, -240.0), (1.0, 0.97, 0.92), 1.08),
            ((-190.0, 140.0, -180.0), (0.76, 0.86, 1.0), 0.72),
            ((160.0, -140.0, 140.0), (0.98, 0.90, 0.76), 0.78),
            ((0.0, -230.0, -40.0), (0.85, 0.90, 1.0), 0.56),
        ]
        focal = (0.0, 0.0, 28.0)
    elif mode == "closed":
        # Iluminação rasante e preenchimento lateral destacam o astrolábio e as 16 facetas
        lights = [
            ((185.0, -195.0, 225.0), (1.0, 0.96, 0.88), 1.18),
            ((-240.0, 130.0, 105.0), (0.72, 0.86, 1.0), 0.72),
            ((0.0, 240.0, 130.0), (1.0, 0.90, 0.74), 0.55),
            ((-120.0, -150.0, 250.0), (0.85, 0.90, 0.98), 0.42),
        ]
        focal = (0.0, 0.0, 32.0)
    else:
        lights = [
            ((240.0, -210.0, 270.0), (1.0, 0.97, 0.92), 0.96),
            ((-230.0, 150.0, 220.0), (0.76, 0.86, 1.0), 0.60),
            # Luz quente simulando a PCB estelar no teto iluminando o pedestal dos anéis
            ((0.0, 28.0, 96.0), (1.0, 0.84, 0.46), 0.66),
            ((160.0, 240.0, 150.0), (0.94, 0.90, 0.84), 0.48),
        ]
        focal = (0.0, 0.0, 32.0)

    for pos, col, intensity in lights:
        lt = vtk.vtkLight()
        lt.SetPosition(*pos)
        lt.SetFocalPoint(*focal)
        lt.SetColor(*col)
        lt.SetIntensity(intensity)
        ren.AddLight(lt)


def _render_panel(
    width: int,
    height: int,
    actors: list[vtk.vtkActor],
    cam_pos: tuple[float, float, float],
    focal_pt: tuple[float, float, float],
    view_up: tuple[float, float, float] = (0.0, 0.0, 1.0),
    view_angle: float = 30.0,
    zoom: float = 1.0,
    light_mode: str = "open",
) -> Image.Image:
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(width, height)
    rw.SetMultiSamples(4)

    ren = vtk.vtkRenderer()
    _setup_lighting(ren, mode=light_mode)
    for act in actors:
        ren.AddActor(act)

    cam = ren.GetActiveCamera()
    cam.SetPosition(*cam_pos)
    cam.SetFocalPoint(*focal_pt)
    cam.SetViewUp(*view_up)
    cam.SetViewAngle(view_angle)
    ren.ResetCameraClippingRange()
    cam.Zoom(zoom)

    rw.AddRenderer(ren)
    rw.Render()

    w2if = vtk.vtkWindowToImageFilter()
    w2if.SetInput(rw)
    w2if.SetInputBufferTypeToRGB()
    w2if.ReadFrontBufferOff()
    w2if.Update()

    vtk_img = w2if.GetOutput()
    dims = vtk_img.GetDimensions()
    arr = numpy_support.vtk_to_numpy(vtk_img.GetPointData().GetScalars())
    arr = arr.reshape(dims[1], dims[0], 3)
    arr = np.flipud(arr)
    return Image.fromarray(arr)


def render_case_preview(
    stl_dir: Path,
    pcb_preview_png: Path,
    out_png: Path,
) -> None:
    """Renderiza painel 3D composto (preview_case_3d.png) com os 3 ângulos solicitados."""
    lid_stl = stl_dir / "lid_pcb_holder.stl"
    bezel_stl = stl_dir / "lid_bezel_ring.stl"
    base_stl = stl_dir / "base_ring_box.stl"
    cover_stl = stl_dir / "bottom_cover.stl"

    col_base = (0.17, 0.20, 0.25)   # Ardósia / Nylon MJF PA12 grafite escuro
    col_lid = (0.21, 0.24, 0.30)    # Tampa superior grafite acetinado
    col_bezel = (0.68, 0.56, 0.32)  # Aro/bezel interno dourado champanhe chanfrado
    col_cover = (0.15, 0.18, 0.23)  # Tampa do fundo

    # Painel (b) — Hero Esquerda: Caixa aberta a 95° com PCB no teto + bezel 1.2 mm + pedestal dos anéis
    tf_open = _vtk_transform_open_lid(95.0)
    tf_bezel_open = _vtk_transform_open_lid(95.0, z_local_offset=0.05)
    open_actors = [
        _load_stl_actor(base_stl, col_base, specular=0.32),
        _load_stl_actor(lid_stl, col_lid, specular=0.34, transform=tf_open),
        _load_stl_actor(bezel_stl, col_bezel, metallic=0.6, specular=0.55, transform=tf_bezel_open),
        _build_hinge_pin_actor(),
        *_build_pcb_actors(pcb_preview_png, tf_open),
    ]
    img_open = _render_panel(
        1280,
        1340,
        open_actors,
        cam_pos=(130.0, -206.0, 352.0),
        focal_pt=(0.0, 12.0, 60.0),
        view_angle=31.0,
        zoom=0.95,
        light_mode="open",
    )

    # Painel (a) — Superior Direito: Caixa fechada vista superior/ângulo mostrando relevo de astrolábio + 16 facetas
    tf_closed_lid = _vtk_transform_open_lid(0.0)
    closed_actors = [
        _load_stl_actor(base_stl, col_base, specular=0.34),
        _load_stl_actor(lid_stl, (0.23, 0.27, 0.34), specular=0.40, transform=tf_closed_lid),
        _build_hinge_pin_actor(),
    ]
    img_closed = _render_panel(
        1060,
        655,
        closed_actors,
        cam_pos=(88.0, -162.0, 224.0),
        focal_pt=(0.0, 2.0, 26.0),
        view_angle=29.0,
        zoom=1.03,
        light_mode="closed",
    )

    # Painel (c) — Inferior Direito: Vista explodida interna (tampa do fundo, base, bezel, PCB e tampa astrolábio)
    expl_actors = [
        _load_stl_actor(cover_stl, col_cover, specular=0.34, transform=_vtk_translate_z(-30.0)),
        _load_stl_actor(base_stl, col_base, specular=0.32),
        _load_stl_actor(bezel_stl, col_bezel, metallic=0.6, specular=0.55, transform=_vtk_translate_z(54.0)),
        *_build_pcb_actors(pcb_preview_png, _vtk_translate_z(70.0)),
        _load_stl_actor(lid_stl, col_lid, specular=0.34, transform=_vtk_translate_z(92.0)),
    ]
    img_expl = _render_panel(
        1060,
        655,
        expl_actors,
        cam_pos=(262.0, -222.0, -90.0),
        focal_pt=(0.0, 0.0, 36.0),
        view_up=(0.0, 0.0, 1.0),
        view_angle=32.0,
        zoom=0.91,
        light_mode="exploded",
    )

    # Composição final 2400 x 1500 px em tela escura de estúdio
    canvas = Image.new("RGB", (2400, 1500), (12, 15, 21))
    draw = ImageDraw.Draw(canvas)

    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 27)
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 19)
        font_foot = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 18)
    except Exception:
        font_title = ImageFont.load_default()
        font_sub = font_title
        font_foot = font_title

    canvas.paste(img_open, (24, 84))
    canvas.paste(img_closed, (1320, 84))
    canvas.paste(img_expl, (1320, 769))

    draw.rectangle((23, 83, 1304, 1424), outline=(45, 53, 68), width=2)
    draw.rectangle((1319, 83, 2380, 739), outline=(45, 53, 68), width=2)
    draw.rectangle((1319, 768, 2380, 1424), outline=(45, 53, 68), width=2)

    draw.text(
        (30, 26),
        "ESTOJO ASTROLÁBIO 16 FACETAS Ø111 mm  •  PCB INTERNA INVERTIDA Ø100 mm  •  SLA / MJF JLCPCB",
        fill=(228, 234, 244),
        font=font_title,
    )
    draw.text((42, 96), "(b) ABERTA 95° — PCB ILUMINADA NO TETO, BEZEL 1.2 mm & PEDESTAL", fill=(224, 186, 98), font=font_sub)
    draw.text((1338, 96), "(a) FECHADA — RELEVO ASTROLÁBIO & CORPO 16 FACETAS", fill=(224, 186, 98), font=font_sub)
    draw.text((1338, 781), "(c) EXPLODIDA — TAMPA / PCB / BEZEL / CAVIDADE Ø96×18 mm", fill=(224, 186, 98), font=font_sub)
    draw.text(
        (30, 1450),
        "STLs Watertight: lid_pcb_holder.stl | lid_bezel_ring.stl | base_ring_box.stl | bottom_cover.stl  •  while(alive) { love(you); }",
        fill=(158, 170, 190),
        font=font_foot,
    )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)
