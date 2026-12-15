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


def _vtk_transform_open_lid(angle_deg: float) -> vtk.vtkTransform:
    """Transforma a tampa do sistema local (z=0..10) para z=32 rotacionada `angle_deg` ao redor do pino."""
    tf = vtk.vtkTransform()
    tf.PostMultiply()
    tf.Translate(0.0, 0.0, config.BASE_HEIGHT)
    tf.Translate(0.0, -config.HINGE_Y_PIN, -config.HINGE_Z_PIN_GLOBAL)
    # Rotação ao redor do eixo -X para levantar a borda -Y para cima/trás
    tf.RotateX(-angle_deg)
    tf.Translate(0.0, config.HINGE_Y_PIN, config.HINGE_Z_PIN_GLOBAL)
    return tf


def _load_stl_actor(
    stl_path: Path,
    color: tuple[float, float, float],
    metallic: float = 0.05,
    roughness: float = 0.45,
    specular: float = 0.25,
    transform: Optional[vtk.vtkTransform] = None,
) -> vtk.vtkActor:
    reader = vtk.vtkSTLReader()
    reader.SetFileName(str(stl_path))
    reader.Update()

    normals = vtk.vtkPolyDataNormals()
    normals.SetInputConnection(reader.GetOutputPort())
    normals.SetFeatureAngle(35.0)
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
    prop.SetAmbient(0.20)
    prop.SetDiffuse(0.76)
    prop.SetSpecular(specular)
    prop.SetSpecularPower(28.0 if metallic < 0.3 else 65.0)
    if transform is not None:
        actor.SetUserTransform(transform)
    return actor


def _crop_pcb_texture(pcb_preview_png: Path) -> Optional[vtk.vtkTexture]:
    """Extrai o disco da PCB de preview_front.png com UV alinhado (N=+Y, S=-Y)."""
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
    # Recorta exatamente o círculo Edge.Cuts (R = 50.0 / 50.35 da aura externa da prévia)
    r_px = 0.5 * (xs.max() - xs.min()) * (50.0 / 50.35)
    box = (
        max(0, int(round(cx - r_px))),
        max(0, int(round(cy - r_px))),
        min(w, int(round(cx + r_px))),
        min(h, int(round(cy + r_px))),
    )
    cropped = img.crop(box).resize((1024, 1024), Image.Resampling.LANCZOS)
    # VTK espera linhas de baixo para cima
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
    """Cria disco PCB Ø100.0 x 1.6 mm texturizado e encaixado no rebaixo z_lid=8.2..9.8 mm."""
    z_bot = config.LID_HEIGHT - config.PCB_RECESS_DEPTH
    z_top = z_bot + config.PCB_THICKNESS
    r = config.PCB_DIAM / 2.0
    n_seg = 128

    # Lateral + fundo FR-4 / soldermask preto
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

    # Face frontal texturizada com preview_front.png
    pts = vtk.vtkPoints()
    tcoords = vtk.vtkFloatArray()
    tcoords.SetNumberOfComponents(2)
    tcoords.SetName("TextureCoordinates")
    polys = vtk.vtkCellArray()

    pts.InsertNextPoint(0.0, 0.0, z_top + 0.03)
    tcoords.InsertNextTuple2(0.5, 0.5)
    for i in range(n_seg):
        ang = 2.0 * math.pi * i / n_seg
        x = r * math.cos(ang)
        y = r * math.sin(ang)
        pts.InsertNextPoint(x, y, z_top + 0.03)
        tcoords.InsertNextTuple2(0.5 + x / config.PCB_DIAM, 0.5 + y / config.PCB_DIAM)
    for i in range(n_seg):
        nxt = 1 if i == n_seg - 1 else i + 2
        tri = vtk.vtkTriangle()
        tri.GetPointIds().SetId(0, 0)
        tri.GetPointIds().SetId(1, i + 1)
        tri.GetPointIds().SetId(2, nxt)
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
        top_actor.GetProperty().SetAmbient(0.52)
        top_actor.GetProperty().SetDiffuse(0.55)
        top_actor.GetProperty().SetSpecular(0.18)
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
    tf.RotateZ(90.0)  # eixo do vtkCylinderSource vai de Y para X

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


def _setup_lighting(ren: vtk.vtkRenderer, underside: bool = False) -> None:
    ren.SetBackground(0.075, 0.088, 0.115)
    ren.SetBackground2(0.045, 0.052, 0.070)
    ren.GradientBackgroundOn()
    ren.AutomaticLightCreationOff()

    if underside:
        lights = [
            ((190.0, -170.0, -250.0), (1.0, 0.98, 0.94), 1.10),
            ((-180.0, 140.0, -210.0), (0.78, 0.88, 1.0), 0.72),
            ((140.0, 160.0, 60.0), (0.92, 0.88, 0.82), 0.48),
            ((0.0, -220.0, -90.0), (0.85, 0.90, 1.0), 0.55),
        ]
    else:
        lights = [
            ((240.0, -180.0, 290.0), (1.0, 0.98, 0.94), 0.98),
            ((-230.0, 160.0, 210.0), (0.76, 0.86, 1.0), 0.62),
            ((160.0, 250.0, 160.0), (0.98, 0.92, 0.82), 0.66),
            ((0.0, -120.0, -240.0), (0.65, 0.72, 0.88), 0.35),
        ]
    for pos, col, intensity in lights:
        lt = vtk.vtkLight()
        lt.SetPosition(*pos)
        lt.SetFocalPoint(0.0, 0.0, 20.0 if not underside else 5.0)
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
    underside: bool = False,
) -> Image.Image:
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(width, height)
    rw.SetMultiSamples(4)

    ren = vtk.vtkRenderer()
    _setup_lighting(ren, underside=underside)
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
    """Renderiza painel 3D composto (preview_case_3d.png) a partir dos arquivos STL reais."""
    lid_stl = stl_dir / "lid_pcb_holder.stl"
    base_stl = stl_dir / "base_ring_box.stl"
    cover_stl = stl_dir / "bottom_cover.stl"

    col_base = (0.21, 0.24, 0.29)   # Nylon MJF PA12 grafite escuro
    col_lid = (0.25, 0.28, 0.34)    # Contraste sutil na tampa
    col_cover = (0.18, 0.21, 0.26)  # Tampa do fundo

    # Painel 1 (Hero Esquerda): Caixa aberta 88° vista lado direito / traseiro elevado
    # Enquadra o conjunto inteiro: PCB na tampa, fendas dos anéis na base, dobradiça, USB-C e grade 7 furos
    tf_hero = _vtk_transform_open_lid(88.0)
    hero_actors = [
        _load_stl_actor(base_stl, col_base, specular=0.28),
        _load_stl_actor(lid_stl, col_lid, specular=0.30, transform=tf_hero),
        _build_hinge_pin_actor(),
        *_build_pcb_actors(pcb_preview_png, tf_hero),
    ]
    img_hero = _render_panel(
        1280,
        1340,
        hero_actors,
        cam_pos=(255.0, 200.0, 255.0),
        focal_pt=(0.0, 12.0, 68.0),
        view_angle=32.0,
        zoom=1.08,
    )

    # Painel 2 (Superior Direito): Vista frontal-lateral 3/4 (aberta a 96°) — berço dos anéis + ímã 6h
    tf_front = _vtk_transform_open_lid(96.0)
    front_actors = [
        _load_stl_actor(base_stl, col_base, specular=0.28),
        _load_stl_actor(lid_stl, col_lid, specular=0.30, transform=tf_front),
        _build_hinge_pin_actor(),
        *_build_pcb_actors(pcb_preview_png, tf_front),
    ]
    img_front = _render_panel(
        1060,
        655,
        front_actors,
        cam_pos=(215.0, -225.0, 210.0),
        focal_pt=(0.0, 12.0, 66.0),
        view_angle=32.0,
        zoom=1.02,
    )

    # Painel 3 (Inferior Direito): Vista explodida inferior — cavidade 96x18 mm, suportes e tampa
    tf_cover_expl = vtk.vtkTransform()
    tf_cover_expl.Translate(0.0, 0.0, -34.0)
    under_actors = [
        _load_stl_actor(base_stl, col_base, specular=0.32),
        _load_stl_actor(cover_stl, col_cover, specular=0.34, transform=tf_cover_expl),
    ]
    img_under = _render_panel(
        1060,
        655,
        under_actors,
        cam_pos=(190.0, -165.0, -165.0),
        focal_pt=(0.0, 0.0, -4.0),
        view_up=(0.0, 0.0, 1.0),
        view_angle=32.0,
        zoom=1.05,
        underside=True,
    )

    # Composição final 2400 x 1500 px em tela escura de estúdio
    canvas = Image.new("RGB", (2400, 1500), (14, 17, 23))
    draw = ImageDraw.Draw(canvas)

    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 28)
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
        font_foot = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 19)
    except Exception:
        font_title = ImageFont.load_default()
        font_sub = font_title
        font_foot = font_title

    canvas.paste(img_hero, (24, 84))
    canvas.paste(img_front, (1320, 84))
    canvas.paste(img_under, (1320, 769))

    # Molduras sutis nos painéis
    draw.rectangle((23, 83, 1304, 1424), outline=(45, 53, 68), width=2)
    draw.rectangle((1319, 83, 2380, 739), outline=(45, 53, 68), width=2)
    draw.rectangle((1319, 768, 2380, 1424), outline=(45, 53, 68), width=2)

    draw.text(
        (30, 26),
        "CAIXA DE MÚSICA & PORTA-ANÉIS Ø108×42 mm  •  PCB ESTELAR Ø100×1.6 mm  •  SLA / MJF JLCPCB",
        fill=(228, 234, 244),
        font=font_title,
    )
    draw.text((42, 96), "ABERTURA 88° (PCB + DOBRADIÇA 100° + USB-C + GRADE)", fill=(224, 186, 98), font=font_sub)
    draw.text((1338, 96), "BERÇO DOS ANÉIS (2x 22×3.5×12 mm) & ÍMÃ 6h", fill=(224, 186, 98), font=font_sub)
    draw.text((1338, 781), "CAVIDADE Ø96×18 mm (TP4056 / 28 mm / REED) & TAMPA", fill=(224, 186, 98), font=font_sub)
    draw.text(
        (30, 1450),
        "Arquivos STL: lid_pcb_holder.stl | base_ring_box.stl | bottom_cover.stl  •  Malhas 100% Watertight / Manifold (pin 2.0 mm, M2, TP4056, DY-SV17F, falante 28 mm)",
        fill=(158, 170, 190),
        font=font_foot,
    )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)
