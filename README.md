# Luminária Estelar PCB — Mapa Celeste de Aracaju (06/06/2026)

Projeto em Python que gera programaticamente uma placa de circuito impresso (PCB) artística e funcional compatível com **KiCad 8** (`.kicad_pcb`) e pronta para fabricação e montagem **PCBA Single-Sided (Bottom)** na **JLCPCB**.

## Visão Geral do Projeto

- **Céu calculado com precisão astronômica (`skyfield`)**:
  - **Local:** Aracaju, SE, Brasil (`Lat: -10.9255`, `Lon: -37.0519`, Elevação: `10 m`)
  - **Data/Hora:** `2026-06-06T20:00:00-03:00` (UTC-3)
  - **Catálogo & Constelações:** Hipparcos (`hip_main.dat`) + linhas oficiais do Stellarium (`constellationship.fab`) + efeméride JPL `de421.bsp`
  - **Projeção:** Estereográfica azimutal centrada no zênite (`Alt = 90° → r = 0 mm`, `Alt = 0° → r = 46 mm`) em placa circular de **100 mm Ø**, orientada olhando para cima (`N` no topo, `L` à esquerda, `S` embaixo, `O` à direita)
- **Face Frontal (`F.Cu` / `F.Mask` / `F.SilkS`) — Zero componentes soldados:**
  - Acabamento pensado para **Soldermask Matte Black + ENIG (ouro de imersão)**
  - Linhas das constelações visíveis em `0.25 mm` (`F.Cu + F.Mask`) e estrelas não-iluminadas proporcionais à magnitude aparente (`mag ≤ 4.8`, diâmetro de `0.40 mm` a `1.10 mm`)
  - **18 estrelas mais brilhantes** (espaçamento mínimo `≥ 4.5 mm`) com furo óptico dourado de `1.70 mm` e anel ENIG de `2.24 mm`, iluminadas pela face traseira via LEDs *reverse-mount*
  - Anel graduado frontal em `F.SilkS` (`94 mm` a `97 mm`) com pontos cardeais (`N, L, S, O`) e marcações de azimute a cada `5° / 15° / 30°`
- **Face Traseira (`B.Cu` / `B.SilkS`) — Montagem SMT em um único lado:**
  - Conector **USB-C 6 pinos 100% SMD (apenas alimentação)** na borda inferior (`TYPE-C 6P QT073`), alinhado ao contorno `Edge.Cuts` e sem furos passantes atravessando a placa
  - Par de resistores pulldown **5.1 kΩ (0603)** em `CC1` e `CC2` para negociação padrão de **5V** em carregadores USB-C
  - **18× LEDs SMD 1206 Reverse-Mount** branco quente / âmbar (`24-21UYC/S530-A3/TR8`, 589 nm) centralizados sobre os furos ópticos, cada um com resistor limitador **1 kΩ (0603)** (`~3 mA/LED`, consumo total `< 60 mA`)
  - Roteamento planar em camada única (`B.Cu`, trilhas `0.30 mm`, clearance `≥ 0.20 mm`) com zona *keepout* protegendo a placa de texto em fonte monoespaçada (`DejaVu Sans Mono`), mantendo `B.SilkS` sem designadores (`D1`, `R1`, `J1`, preservados em `BOM.csv`/`CPL.csv`)

## Estrutura do Projeto

```text
.
├── generate_star_map.py     # Ponto de entrada CLI da PCB estelar
├── generate_case_3d.py      # Ponto de entrada CLI da caixa musical e porta-anéis 3D
├── requirements.txt         # Dependências Python
├── star_map/
│   ├── config.py            # Parâmetros astronômicos, geometria, LCSC BOM e textos
│   ├── astronomy.py         # Download automático/cache, Skyfield, projeção e recorte F.Cu
│   ├── router.py            # Posicionamento B.Cu e autorouter planar A* com fallback de jumper 0Ω
│   ├── kicad_writer.py      # Gerador S-expression KiCad 8 (.kicad_pcb)
│   ├── jlcpcb_export.py     # DRC, Gerbers/Excellon (.zip), BOM.csv e CPL.csv (validado com kicad-cli)
│   └── preview.py           # Renderização de preview_front.png e preview_back.png (2400×2400)
├── case_3d/
│   ├── config.py            # Parâmetros dimensionais da caixa 3D, dobradiça e folgas mecânicas
│   ├── geometry.py          # Modelagem CadQuery/OpenCascade das 3 peças e checagem cinemática
│   ├── validate.py          # Auditoria de malha (watertight, manifold, volume, bounding box)
│   └── render.py            # Renderização offscreen VTK (preview_case_3d.png)
└── output/
    ├── star_map.kicad_pcb   # Placa KiCad 8 pronta para inspeção
    ├── gerbers.zip          # Gerbers + furação Excellon (PTH/NPTH)
    ├── BOM.csv              # Lista de materiais padrão JLCPCB
    ├── CPL.csv              # Arquivo Pick & Place padrão JLCPCB (Bottom)
    ├── drc_report.json      # Relatório completo do kicad-cli pcb drc
    ├── preview_front.png    # Prévia artística da face frontal (ENIG + iluminação)
    ├── preview_back.png     # Prévia técnica da face traseira (visão espelhada direta)
    └── 3d_case/
        ├── lid_pcb_holder.stl   # Peça 1: Tampa superior porta-PCB com dobradiça e canal
        ├── base_ring_box.stl    # Peça 2: Base porta-anéis com berço duplo e cavidade eletrônica
        ├── bottom_cover.stl     # Peça 3: Tampa inferior de fechamento (4× M2)
        ├── mesh_validation.json # Relatório de validação watertight/manifold (trimesh)
        └── preview_case_3d.png  # Prévia 3D da caixa aberta, PCB encaixada e vista explodida
```

## Como Executar

### 1. Pré-requisitos

- **Python 3.10+**
- **KiCad 8** (`kicad-cli` disponível no `PATH` para rodar DRC e exportar Gerbers/Excellon)

```bash
pip install -r requirements.txt
```

### 2. Gerar Prévias Rápidas ou Pacote Completo

Para gerar tudo (cálculo astronômico, `.kicad_pcb`, `drc_report.json`, `gerbers.zip`, `BOM.csv`, `CPL.csv` e prévias PNG):

```bash
python3 generate_star_map.py
```

Para iterar rapidamente apenas nos visuais antes de gerar os arquivos de fabricação:

```bash
python3 generate_star_map.py --preview-only
```

### 3. Personalização Rápida

Edite as constantes em `star_map/config.py` para ajustar coordenadas, data/horário ou o texto em código gravado no verso:

- `LAT`, `LON`, `ELEVATION_M`, `DATETIME_ISO`, `CITY_LABEL`
- `BACK_COORDS`, `BACK_TIMESTAMP`, `BACK_CODE`

Em seguida, execute novamente `python3 generate_star_map.py`.

## Lista de Materiais (BOM / LCSC)

| Qtd | Designators | Descrição | Footprint | LCSC Part # |
|---:|---|---|---|---:|
| 1 | `J1` | Conector USB-C 6 Pinos Power Full-SMD (`TYPE-C 6P QT073`) | `USB-C-SMD_TYPE-C-6P-QT073` | `C2681548` |
| 2 | `R1, R2` | Resistor 5.1 kΩ 1% 1/10W (CC1 / CC2 pulldown) | `0603` | `C23186` |
| 18 | `D1..D18` | LED 1206 Reverse-Mount Âmbar 589 nm (`24-21UYC/S530-A3/TR8`) | `LED_1206_ReverseMount` | `C424133` |
| 18 | `R3..R20` | Resistor 1 kΩ 1% 1/10W (limitador ~3 mA/LED) | `0603` | `C21190` |

## Guia Rápido de Pedido na JLCPCB (PCBA)

1. Envie `output/gerbers.zip` na página de cotação de PCB:
   - **Layers:** `2`
   - **Dimensions:** `100 mm × 100 mm` (circular)
   - **PCB Thickness:** `1.6 mm`
   - **PCB Color:** **Black** (ou **Matte Black** para maior contraste com o ouro)
   - **Silkscreen:** **White**
   - **Surface Finish:** **ENIG (Electroless Nickel Immersion Gold)**
2. Ative **PCB Assembly (PCBA)**:
   - **Assembly Side:** **Bottom Side** (montagem em um único lado)
   - **Tooling Holes:** Added by JLCPCB
3. Envie `output/BOM.csv` e `output/CPL.csv`.
4. Na etapa **Component Placements Preview** da JLCPCB, confira visualmente a orientação do conector USB-C (`J1`) voltado para a borda sul e dos LEDs *reverse-mount* (`D1..D18`) centralizados sobre os furos ópticos de `1.70 mm`.

## Caixa Musical e Porta-Anéis 3D (`output/3d_case/`)

O gerador paramétrico `generate_case_3d.py` modela em **CadQuery / OpenCascade** um gabinete cilíndrico de **Ø 108,0 mm** sob medida para alojar a PCB estelar circular (`Ø 100,0 × 1,6 mm`), dois anéis de compromisso e a eletrônica embarcada, validando as malhas STL com `trimesh` e renderizando `output/3d_case/preview_case_3d.png`.

### Gerar os arquivos STL e a prévia 3D

```bash
python3 generate_case_3d.py
```

### Especificações das 3 Peças

- **Peça 1 — `lid_pcb_holder.stl` (Tampa Superior):**
  - Cilindro de `Ø 108,0 mm × 10,0 mm` com chanfro/fillet externo de `1,5 mm`.
  - Rebaixo frontal de `Ø 100,5 mm × 1,8 mm` para encaixe nivelado da PCB e cavidade traseira de `Ø 92,0 mm × 4,5 mm` livre para os componentes SMD.
  - Alívio do conector USB-C às 6h com canal interno de 2 fios até a dobradiça traseira (12h) e alojamento oculto para ímã de neodímio (`Ø 6,2 × 2,2 mm`).
  - Dobradiça integrada para pino metálico/filamento de `2,0 mm` (furo `Ø 2,25 mm`) com batente angular limitado a `100°`.
- **Peça 2 — `base_ring_box.stl` (Base Porta-Anéis):**
  - Cilindro contínuo de `Ø 108,0 mm × 32,0 mm`.
  - Berço superior a `6,0 mm` abaixo da borda superior (`z = 26,0 mm`) com duas fendas paralelas curvas (`22,6 × 4,1 × 12,0 mm`, já incluindo `0,6 mm` de folga para forração em veludo) espaçadas em `16,0 mm`.
  - Cavidade eletrônica inferior de `Ø 96,0 mm × 18,0 mm` para alojar módulo MP3 `DY-SV17F`, bateria LiPo, módulos `TP4056 + MT3608`, alto-falante `Ø 28 mm` e sensor `Reed Switch` alinhado abaixo do ímã da tampa.
  - Recorte traseiro USB-C (`9,2 × 3,4 mm`) alinhado aos trilhos do `TP4056` e grade acústica lateral hexagonal de 7 microfuros (`Ø 1,8 mm`).
- **Peça 3 — `bottom_cover.stl` (Tampa do Fundo):**
  - Disco de fechamento de `Ø 102,0 mm × 2,0 mm` com 4 furos escareados para microparafusos `M2`.

### Fabricação via JLCPCB 3D Printing

- Envie os 3 arquivos `.stl` da pasta `output/3d_case/` selecionando unidade em **mm**.
- Processos recomendados: **SLA Resina** (acabamento liso e detalhado) ou **MJF Nylon (PA12)** (alta resistência mecânica na dobradiça).
- Utilize um pino metálico ou segmento rígido de filamento `Ø 2,0 mm` na dobradiça traseira e 4 parafusos `M2` na tampa inferior.

