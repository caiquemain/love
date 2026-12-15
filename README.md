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
│   ├── config.py            # Parâmetros dimensionais do corpo 16 lados, astrolábio e snap-fit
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
        ├── lid_pcb_holder.stl   # Peça 1: Tampa astrolábio (PCB invertida c/ 4 travas snap-fit)
        ├── base_ring_box.stl    # Peça 2: Base 16 facetas com pedestal, inscrição e cavidade
        ├── bottom_cover.stl     # Peça 3: Tampa inferior de fechamento (4× M2)
        ├── mesh_validation.json # Relatório de validação watertight/manifold (trimesh)
        └── preview_case_3d.png  # Prévia 3D (tampa fechada, aberta 95° e vista explodida)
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

O gerador paramétrico `generate_case_3d.py` modela em **CadQuery / OpenCascade** um estojo joalheiro estilo **astrolábio** de **16 facetas (`Ø 111,0 mm` face-a-face)** sob medida para alojar a PCB estelar invertida (`Ø 100,0 × 1,6 mm`), dois anéis de compromisso e toda a eletrônica embarcada, validando as malhas `.stl` com `trimesh` e renderizando `output/3d_case/preview_case_3d.png`.

### Gerar os arquivos STL e a prévia 3D

```bash
python3 generate_case_3d.py
```

### Especificações das 3 Peças

- **Peça 1 — `lid_pcb_holder.stl` (Tampa Superior Estilo Astrolábio):**
  - Corpo prismático de **16 lados** (`Ø 111,0 mm`) com chanfro externo de `1,2 mm`, cintura escalonada e coroa superior em 2 degraus (`13,0 mm` de altura total).
  - Face externa gravada em baixo-relevo (`0,60 mm`) com anéis orbitais concêntricos, eclíptica excêntrica, marcadores cardeais (`N / S / L / O`), estrela zenital, lua crescente e o texto `"2026.06.06 • ARACAJU"` no centro.
  - Rebaixo interno invertido (`Ø 100,5 × 1,8 mm`) com boca chanfrada a `45°` e **4 travas integrais *snap-fit*** (`45°, 135°, 225°, 315°`, saliência radial de `0,60 mm` com chanfro de entrada suave) que fixam a PCB de `100,0 × 1,6 mm` por pressão sem necessidade de anel separado, deixando a face estrelada (`F.Cu`) iluminando os anéis.
  - Cavidade SMD (`Ø 92,0 × 4,5 mm`), alívio USB-C + canaleta oculta de 2 fios até a dobradiça (12h), bolso oculto para ímã de neodímio (`Ø 6,2 × 2,2 mm`) às 6h e dobradiça integrada para pino de `2,0 mm` (`Ø 2,25 mm`) limitada a `100°`.
- **Peça 2 — `base_ring_box.stl` (Base 16 Facetas & Pedestal Porta-Anéis):**
  - Corpo de 16 lados com chanfro inferior de `1,2 mm`, cintura escalonada na junção com a tampa e recorte frontal ergonômico chanfrado para o polegar (*thumb notch*) às 6h.
  - Galeria interna com pedestal central elevado (`Ø 64,0 mm × 4,0 mm`, borda chanfrada a `45°`) contendo duas fendas paralelas curvas (`22,6 × 4,1 × 12,0 mm` com `0,6 mm` de folga para veludo), cercado por rebaixo perimetral gravado em baixo-relevo (`0,50 mm`) com `while(alive) { love(you); }`.
  - Cavidade eletrônica inferior preservada (`Ø 96,0 mm × 18,0 mm`) para `DY-SV17F`, bateria LiPo, `TP4056 + MT3608` (com recorte traseiro USB-C `9,2 × 3,4 mm`), alto-falante `Ø 28 mm` (grade lateral hexagonal com 7 microfuros `Ø 1,8 mm`) e sensor `Reed Switch` abaixo do ímã da tampa.
- **Peça 3 — `bottom_cover.stl` (Tampa do Fundo):**
  - Disco de fechamento (`Ø 102,0 mm × 2,0 mm`) com 4 furos escareados para microparafusos `M2`.

### Fabricação via JLCPCB 3D Printing

- Envie apenas os 3 arquivos `.stl` da pasta `output/3d_case/` selecionando unidade em **mm** (todas as peças atendem ao mínimo industrial `2 × 2 × 10 mm`).
- Processos recomendados: **SLA Resina** (máxima nitidez nas gravações de `0,5–0,6 mm`) ou **MJF Nylon (PA12)** (elasticidade ideal para o encaixe *snap-fit* e resistência na dobradiça).
- Monte inserindo o ímã `Ø 6 × 2 mm` antes de encaixar a PCB por pressão nas 4 travas *snap-fit*; finalize com pino `Ø 2,0 mm` na dobradiça e 4 parafusos `M2` na tampa inferior.



