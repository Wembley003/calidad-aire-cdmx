# Calidad del aire y Hoy No Circula en la CDMX

> ⚠️ **WORKBOOK NO VERIFICADO EN TABLEAU DESKTOP.** El `.twb` y el `.twbx`
> de `tableau/` se generaron a mano (XML) en una máquina sin Tableau
> Desktop. Abrirlos y comprobar que las hojas carguen es un paso pendiente
> en Windows — ver [`tableau/ASSEMBLY_TABLEAU.md`](tableau/ASSEMBLY_TABLEAU.md).
> Los datos y las cifras de este README **sí** están verificados (23 pruebas
> pytest en verde; ver [`informe-validacion.md`](informe-validacion.md)).

## La pregunta

¿Qué contaminante dispara las contingencias en la Ciudad de México, cómo se
relaciona con el Hoy No Circula, y qué estaciones y temporadas son peores?

## Respuesta corta

**El ozono.** De las 27 contingencias ambientales de 2024–2026, 23 fueron
por ozono (85 %) y solo 4 por PM2.5 — y esas 4 fueron todas el 1 de enero,
por la pirotecnia de Año Nuevo. El ozono se fabrica en el aire con luz
solar a partir del NO₂ del tráfico, así que sube a mediodía y pega más
fuerte al sur y suroeste de la cuenca, a sotavento: el Centro de Ciencias
de la Atmósfera (CCA) excedió la NOM de ozono en el 71.7 % de sus días
válidos. El Doble Hoy No Circula se activó 33 días en el periodo, la última
vez el 3 y 4 de diciembre de 2026.

## Herramientas

- **Principal: Tableau** — workbook con 3 hojas + 1 dashboard.
- **Anexo: Python/pandas** — preparación de datos (Bronze → Silver → Gold),
  23 pruebas pytest.

## Datos reales (nada sintético)

| Fuente | Qué se descargó | URL | Fecha de descarga |
|---|---|---|---|
| SEDEMA / SIMAT (RAMA) | Bases horarias anuales 2024, 2025 y 2026 (9 contaminantes, .xls por contaminante) | https://www.aire.cdmx.gob.mx/datos.php → `descargas/Opendata/Bases_publicas/RAMA/{24,25,26}RAMA.zip` | 05/12/2026 |
| SEDEMA | Histórico del PCAA 1988–2026 (contingencias, PDF 4 pp.) | https://www.aire.cdmx.gob.mx/descargas/ultima-hora/calidad-aire/pcaa/pcaa-historico-contingencias.pdf | 05/12/2026 |
| CAMe | Comunicado 49/2026 (activación 02/12/2026) y Boletín 53/2026 (continúa 03/12/2026) | https://www.aire.cdmx.gob.mx/contingencias/notas/comunicado49_12022026.pdf | 05/12/2026 |
| SEDEMA | Informe Anual de la Calidad del Aire 2023 (catálogo de estaciones, Tabla A1.1; límites NOM, Tabla 1.1) | https://aire.cdmx.gob.mx/descargas/publicaciones/informe-anual-calidad-del-aire-2023.pdf | 05/12/2026 |
| CAMe / SEDEMA | Programa Hoy No Circula vigente (día → engomado/terminación) | Boletines CAMe 49/2026 y 53/2026; https://sseguridad.edomex.gob.mx/hoy-no-circula | 05/12/2026 |

- **Periodo cubierto: 1 ene 2024 – 30 sep 2026** (1,004 días). 2026 es
  parcial: el ZIP se publicó en noviembre de 2026 y no trae CO.
- **3,734,982 registros horarios válidos** en Silver (9 contaminantes,
  33 estaciones con datos; COY, SFE y SJA aparecen como columnas pero no
  tienen ni un dato válido en 2024–2026).
- Límites NOM aplicados por año (NOM-020/021/022/023/025-SSA1): O3 1h
  90 ppb y 8h 60 ppb (2024–25) / 51 ppb (2026); PM10 24h 60 / 50 µg/m³;
  PM2.5 24h 33 / 25 µg/m³; SO2 1h 75 ppb y 24h 40 ppb; NO2 1h 106 ppb;
  CO 1h 26 ppm y 8h 9 ppm. Categorías del Índice de Calidad del Aire y
  Riesgos a la Salud (NOM-172-SEMARNAT-2019). Un día es válido si tiene
  ≥ 18 horas válidas (75 %, criterio NOM).

## Hallazgos (cifras reales)

### 1. El ozono dispara las contingencias; las partículas, solo en Año Nuevo

| Contaminante | Contingencias 2024 | 2025 | 2026 | Total |
|---|---|---|---|---|
| Ozono | 11 | 5 | 7 | **23** |
| PM2.5 | 1 | 2 | 1 | **4** |

Las 4 de PM2.5 fueron el 1 de enero (2024, 2025 —dos fases— y 2026):
la pirotecnia de Año Nuevo. El 1 ene 2026, Santiago Acahualtepec marcó
**349 µg/m³ de PM2.5 a las 03:00** (la media de 24 h fue 147.8 µg/m³,
casi 6 veces el límite de 25). El ozono, en cambio, activa contingencias
todo el año, con pico en marzo–mayo.

### 2. El ozono excede la NOM casi todos los días en el sur

Días distintos con al menos una estación excediendo la NOM de O3:
**289 en 2024, 302 en 2025 y 261 en ene–sep 2026**. Por estación (%
de días válidos con excedencia de O3): Benito Juárez **72.2 %**, CCA
**71.7 %**, UAM Xochimilco 71.4 %, Milpa Alta 70.9 %, Pedregal 70.3 %.
Las más limpias: Instituto de Investigaciones Nucleares (Ocoyoacac,
fuera de la cuenca) 28.9 %, La Presa 37.0 %, Xalostoc 39.5 %.

La física lo explica: el NO₂ sale del tráfico en el norte y el centro,
y el viento lo arrastra hacia el sur durante la mañana; a mediodía, con
la radiación UV máxima, el NO₂ se rompe y el ozono se acumula justo en
el sur/suroeste (CCA, Pedregal, Ajusco Medio). El peor día del periodo:
**187 ppb en FES-Aragón el 23 feb 2024**. Hubo **53 días** con ozono en
categoría "Extremadamente mala" (NOM-172) en al menos una estación.

### 3. Las partículas son un problema de invierno

PM2.5: media anual de las medias diarias **20.7 µg/m³ (2024), 19.7
(2025), 19.8 (2026)** — el doble del límite anual de la NOM-025
(10 µg/m³). Días con excedencia de PM2.5 por mes (3 años): enero 41,
febrero 41, marzo 43, abril 41, mayo 46, junio 15, julio 12, agosto 8,
septiembre 9, octubre 3, noviembre 25, diciembre 26. De junio a octubre
el aire se limpia (lluvias y ventilación); en invierno se estanca.
El CO **no excedió la NOM ni un solo día** en todo el periodo: es el
único contaminante que cumple siempre (coincide con el Informe Anual
2023 de la SEDEMA).

### 4. Hoy No Circula y contingencias

- **33 días con Doble Hoy No Circula**: 17 en 2024, 5 en 2025, 11 en
  2026. Por día de semana: jueves 7, viernes 7, miércoles 6, domingo 6,
  sábado 3, lunes 2, martes 2 — las contingencias se concentran de
  miércoles a domingo.
- La activación más frecuente fue en la **zona noroeste** (8, con
  Tlalnepantla y FES-Acatlán a la cabeza) y suroeste (7).
- Última contingencia: **Fase I por ozono del 2 al 4 dic 2026** — 167
  ppb en CCA al activar, máximo **188 ppb en CCA el 3 dic a las 16:00**,
  suspendida el 4 dic a las 20:00. Doble Hoy No Circula el 3 y 4 de
  diciembre.
- Hubo **33 días con O3 ≥ 155 ppb** en alguna estación y 23
  contingencias por ozono: cruzar 155 ppb no activa la contingencia por
  sí solo — importan la zona, el promedio de 12 h y el índice
  AIRE Y SALUD del PCAA.

### 5. Programa Hoy No Circula vigente (SEDEMA/CAMe)

| Día | Engomado | No circulan (placas) | Horario |
|---|---|---|---|
| Lunes | amarillo | 5 y 6 | 05:00–22:00 |
| Martes | rosa | 7 y 8 | 05:00–22:00 |
| Miércoles | rojo | 3 y 4 | 05:00–22:00 |
| Jueves | verde | 1 y 2 | 05:00–22:00 |
| Viernes | azul | 9 y 0 | 05:00–22:00 |
| Sábado | sabatino | H1 impares 1er/3er sábado, pares 2º/4º; H2 y foráneos todos | 05:00–22:00 |
| Domingo | — | circulan todos | — |

Aplica a hologramas 1 y 2 y foráneos, en las 16 alcaldías de la CDMX y
18 municipios conurbados del Edomex.

## Estructura

```
calidad-aire-cdmx/
├── README.md                    # este archivo
├── informe-validacion.md        # reconciliación, cruces y limitaciones
├── data/
│   ├── raw/                     # ZIP anuales RAMA tal como se descargaron
│   ├── bronze/                  # .xls descomprimidos (no va a GitHub)
│   ├── silver/                  # serie horaria tidy, 1 CSV por año (no va a GitHub)
│   ├── clean/                   # tablas Gold listas para Tableau
│   │   ├── gold_serie_diaria.csv            # 163,910 estación-días × 9 contaminantes
│   │   ├── gold_serie_zmvm_o3_pm25.csv     # serie diaria ZMVM (hoja 1)
│   │   ├── gold_excedencias_mensual.csv    # días de excedencia por mes (hoja 2)
│   │   ├── gold_estaciones_resumen.csv     # resumen por estación (hoja 3)
│   │   ├── gold_contingencias.csv          # 111 contingencias 1988–2026
│   │   ├── gold_dias_doble_hnc.csv         # 33 días con Doble Hoy No Circula
│   │   ├── dim_estaciones.csv              # catálogo de 36 estaciones (+lat/lon)
│   │   └── dim_programa_hnc.csv            # programa Hoy No Circula
│   └── interim/                 # inventario de Bronze y artefactos de parseo
├── scripts/                     # 00 catálogo, 01 Bronze→Silver, 02 Silver→Gold,
│   │                            # 03 parseo del PDF de contingencias, 04 .twb/.twbx
│   └── run_all.sh               # reconstruye todo y corre las pruebas
├── tests/                       # pytest (23 pruebas)
├── tableau/
│   ├── Calidad_Aire_CDMX.twb   # ⚠️ NO VERIFICADO en Tableau Desktop
│   ├── Calidad_Aire_CDMX.twbx  # ⚠️ NO VERIFICADO en Tableau Desktop
│   └── ASSEMBLY_TABLEAU.md     # cómo abrir y verificar en Windows
└── docs/                        # PDFs fuente (especificación RAMA, Informe
                                 # Anual 2023, comunicados CAMe 49 y 53/2026)
```

## Workbook Tableau (pendiente de verificación)

| Hoja | Datos | Visual |
|---|---|---|
| Serie temporal O3 y PM2.5 | `gold_serie_zmvm_o3_pm25.csv` | Línea: fecha × máx. ZMVM, color por contaminante |
| Excedencias por mes y contaminante | `gold_excedencias_mensual.csv` | Barras: mes × días de excedencia, color por contaminante |
| Estaciones: días de excedencia | `gold_estaciones_resumen.csv` | Barras: estación × días de excedencia, color por peor contaminante |
| Dashboard | las 3 hojas | `Calidad del aire CDMX — tablero` |

El `.twb` referencia los CSV con rutas relativas (`../data/clean/`); el
`.twbx` los lleva empaquetados en `Data/`. La hoja 3 es de barras: el
mapa queda para la verificación en Desktop (el CSV ya trae
`latitud`/`longitud` aproximadas por geocodificación Nominatim/OSM —
ver limitaciones).

## Reproducir

```bash
bash scripts/run_all.sh   # catálogo, Silver, contingencias, Gold, .twb/.twbx, pruebas
```

Requisitos: Python 3.12 con pandas, pytest y xlrd
(`~/workspace/lc-venv` en la VM de construcción). Las pruebas usan
`TMPDIR=$PWD/.pytest-tmp` porque /tmp es un tmpfs de 512 MB.

## Limitaciones (resumen)

- 2026 cubre solo hasta el 30 sep y sin CO; los límites NOM se
  endurecieron en 2026, así que sus conteos de excedencia no son
  directamente comparables con 2024–2025.
- Las coordenadas de las estaciones son **aproximadas** (geocodificación
  Nominatim/OSM del nombre del sitio, no la caseta): sirven para ubicar
  la estación en su zona, no para medir distancias.
- Los días de Doble Hoy No Circula se derivan de las contingencias con
  una regla operativa documentada (se excluye el día de activación si
  fue a las 13:00 o después); los boletines diarios de la CAMe son la
  fuente autoritativa día a día.
- El Histórico del PCAA descargado el 05/12/2026 cierra el 12/09/2026:
  la contingencia del 2–4 dic 2026 se agregó desde los comunicados CAMe
  49/2026 y de suspensión del 04/12/2026.
- Ver el detalle en [`informe-validacion.md`](informe-validacion.md).
