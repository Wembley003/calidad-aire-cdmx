# Informe de validación — Calidad del aire y Hoy No Circula en la CDMX

Fecha de construcción: **5 de diciembre de 2026**.
Periodo de datos: **1 ene 2024 – 30 sep 2026** (1,004 días).
Pruebas: **23 pytest en verde**
(`TMPDIR=$PWD/.pytest-tmp pytest tests/ --basetemp=$PWD/.pytest-tmp -q`).

> ⚠️ **ADVERTENCIA EXPLÍCITA: el workbook Tableau (.twb y .twbx) NO fue
> abierto en Tableau Desktop.** No hay Tableau Desktop en la VM de
> construcción. El `.twb` se generó a mano como XML (formato Tableau
> 2018.1, conexión textscan) y lo único verificado automáticamente es:
> XML bien formado, estructura (3 datasources, 3 hojas, 1 dashboard),
> que los CSV referenciados existan y que todas las columnas usadas en
> las hojas existan en los CSV. Que Tableau Desktop lo abra sin errores
> y que las hojas se vean como se pretende es un paso **pendiente** en
> Windows — ver `tableau/ASSEMBLY_TABLEAU.md`.

## 1. Fuentes y descargas (verificación)

| Archivo | Origen | Tamaño | Fecha de descarga |
|---|---|---|---|
| `data/raw/24RAMA.zip` | https://www.aire.cdmx.gob.mx/descargas/Opendata/Bases_publicas/RAMA/24RAMA.zip | 3,166,043 B | 05/12/2026 |
| `data/raw/25RAMA.zip` | …/RAMA/25RAMA.zip | 3,118,698 B | 05/12/2026 |
| `data/raw/26RAMA.zip` | …/RAMA/26RAMA.zip | 1,891,158 B | 05/12/2026 |
| `pcaa-historico-contingencias.pdf` (origen de `gold_contingencias.csv`) | https://www.aire.cdmx.gob.mx/descargas/ultima-hora/calidad-aire/pcaa/pcaa-historico-contingencias.pdf (4 pp., 310,607 B) | — | 05/12/2026 |
| `docs/comunicado-came-49-2026-12-02.pdf` | https://www.aire.cdmx.gob.mx/contingencias/notas/comunicado49_12022026.pdf (705,800 B) | — | 05/12/2026 |
| `docs/boletin-came-53-2026-12-03.pdf` | https://www.aire.cdmx.gob.mx/contingencias/notas/comunicado53_12022026.pdf (689,436 B) | — | 05/12/2026 |
| `docs/informe-anual-calidad-aire-2023.pdf` | https://aire.cdmx.gob.mx/descargas/publicaciones/informe-anual-calidad-del-aire-2023.pdf (24,127,408 B) | — | 05/12/2026 |
| `docs/RAMAxls-especificacion.pdf` | https://www.aire.cdmx.gob.mx/descargas/datos/excel/RAMAxls.pdf (150,111 B) | — | 05/12/2026 |

- El portal de datos abiertos **datos.cdmx.gob.mx no respondió** desde
  esta VM (ni por curl ni por el lector web: "Empty reply from server" /
  error de red). No hizo falta: la fuente primaria
  (aire.cdmx.gob.mx) funcionó y es la que publica las bases.
- La estructura de los `.xls` coincide con la especificación oficial:
  FECHA (serial Excel), HORA 1–24, una columna por estación; nulos `-99`.
  2024 tiene 8,784 horas (año bisiesto), 2025 tiene 8,760 y 2026 llega
  hasta el 30 sep (6,552 h).

## 2. Reconciliación Bronze → Silver → Gold

| Tabla | Filas | Rango de fechas | Estaciones | Contaminantes |
|---|---|---|---|---|
| Silver 2024 | 1,396,613 | 2024-01-01 – 2024-12-31 | 33 | 9 |
| Silver 2025 | 1,417,060 | 2025-01-01 – 2025-12-31 | 33 | 9 |
| Silver 2026 | 921,309 | 2026-01-01 – 2026-09-30 | 31 | 8 (sin CO) |
| **Silver total** | **3,734,982** | — | — | — |
| Gold serie diaria | 163,910 estación-días | 2024-01-01 – 2026-09-30 | 33 | 9 |
| Gold serie ZMVM O3/PM2.5 | 2,007 | ídem | — | 2 |
| Gold excedencias mensual | 288 | 2024-01 – 2026-09 | — | 9 |
| Gold estaciones resumen | 33 | — | 33 | — |
| Gold contingencias | 111 | 1988–2026 | — | Ozono, PM2.5, PM10 |
| Gold días Doble HNC | 33 | 2024–2026 | — | Ozono, PM2.5 |
| dim estaciones | 36 | — | 36 | — |
| dim programa HNC | 7 | — | — | — |

Verificado por pruebas:

- **Gold cuadra exacto con Silver**: el conjunto de claves
  (fecha, estación, contaminante) de `gold_serie_diaria.csv` es
  idéntico al de Silver (prueba `test_gold_cuadra_con_silver_conteos`).
- **Agregados recomputados**: en 4 estación-días de muestra, `n_horas`,
  `max_1h` y `media_24h` de Gold coinciden con Silver al decimal.
- **Excedencias mensuales cuadran**: los días y estación-días de
  `gold_excedencias_mensual.csv` coinciden con el recuento en la serie
  diaria para cada (mes, contaminante).
- **Resumen por estación cuadra**: los días de excedencia por estación
  coinciden con la serie diaria.

## 3. Cruces contra fuentes independientes (lo que da confianza)

| Comprobación | Valor en Gold | Fuente independiente | Resultado |
|---|---|---|---|
| O3 máx 13/05/2024, UAM-Iztapalapa | 156 ppb | Histórico PCAA: activación 156 ppb | ✅ exacto |
| O3 máx 14/05/2024, Cuautitlán | 181 ppb | Histórico PCAA: máximo 181 ppb | ✅ exacto |
| O3 máx 25/04/2026, FES-Acatlán | 163 ppb | Histórico PCAA: activación 163 ppb | ✅ exacto |
| O3 máx 23/02/2024, FES-Aragón | 187 ppb | Histórico PCAA: máximo 187 ppb | ✅ exacto |
| PM2.5 media 24h 01/01/2026, Santiago Acahualtepec | 147.75 µg/m³ | Histórico PCAA: valor de desactivación 147.8 | ✅ (Δ 0.05) |
| Doble HNC dic 2026 | 03 y 04/12/2026 | Boletines CAMe + prensa (Milenio, El Financiero) | ✅ exacto |
| CO sin excedencias | 0 estación-días | Informe Anual 2023: "el CO fue el único contaminante que cumplió con todos los estándares" | ✅ coherente |
| O3 y PM2.5 los peores | O3 14,590 estación-días con excedencia; PM2.5 1,233 | Informe Anual 2023: "los niveles de O3 y PM2.5 continúan excediendo todos los estándares" | ✅ coherente |

El cruce de los máximos horarios contra el PDF de contingencias es la
prueba más fuerte: son dos fuentes distintas (las bases horarias RAMA y
la tabla impresa del PCAA) que coinciden al ppb.

## 4. Contingencias vs excedencias (contraste pedido)

- Contingencias 2024–2026: **27** (23 ozono, 4 PM2.5).
- Días con O3 ≥ 155 ppb en alguna estación: **33**. No coinciden porque
  el PCAA no se activa solo por cruzar 155 ppb en una estación: importan
  la zona, el promedio móvil de 12 h y el índice AIRE Y SALUD.
- Días con Doble Hoy No Circula derivados: **33** (17 en 2024, 5 en
  2025, 11 en 2026). La regla operativa está documentada en
  `scripts/02_silver_to_gold.py` (se excluye el día de activación si la
  activación fue a las 13:00 o después); reproduce exactamente los días
  conocidos de diciembre 2026 (3 y 4) y los 1 de enero de 2025 y 2026.
- El Histórico del PCAA descargado el 05/12/2026 **cierra el
  12/09/2026**: la contingencia del 2–4 dic 2026 no está en el PDF y se
  agregó desde los comunicados CAMe (activación 167 ppb en CCA el
  02/12 a las 15:00; máximo 188 ppb en CCA el 03/12 a las 16:00;
  suspensión 04/12 a las 20:00). Queda marcada con su fuente propia en
  `gold_contingencias.csv`.

## 5. Anomalías encontradas y cómo se trataron

1. **CO 2026 ausente.** El ZIP `26RAMA.zip` trae 8 archivos, no 9:
   falta `2026CO.xls`. No se inventó: Silver 2026 no tiene CO y la
   ausencia queda registrada en `data/interim/bronce_inventario.csv`.
2. **Valores `-1` en los .xls de 2026** (12 casos, NO y SO2). La
   especificación solo documenta `-99` como nulo, pero una concentración
   negativa no existe físicamente. Se trata todo valor < 0 como nulo
   (`scripts/01_bronze_to_silver.py`). Son 12 horas de 921,321: ningún
   día pierde su validez por esto.
3. **COY, SFE y SJA sin datos.** Aparecen como columnas en los `.xls`
   pero todas sus celdas son `-99` en 2024–2026 (estaciones retiradas o
   sin reportar). Se conservan en `dim_estaciones.csv` con coordenadas
   aproximadas, pero no aparecen en `gold_estaciones_resumen.csv` (33
   estaciones con datos, no 36).
4. **Erratas del PDF de contingencias** (corregidas y documentadas en
   `scripts/03_parse_contingencias.py`): "Pedegal" por "Pedregal", y la
   desactivación de la contingencia de PM10 del 06/01/2017 impresa como
   "07/01/2016" (un año antes de la activación: imposible; se corrigió a
   07/01/2017).
5. **Valores de desactivación "147.8/26"** en PM2.5: es
   concentración/promedio ponderado de 12 h / índice AIRE Y SALUD,
   según la nota al pie del PDF. Se separan en
   `valor_desactivacion_conc` e `valor_desactivacion_indice`.
6. **Coordenadas aproximadas.** La SEDEMA no publica lat/lon en las
   bases abiertas: se geocodificaron los nombres con Nominatim
   (OpenStreetMap). CCA y COY resolvían al mismo centroide de Coyoacán;
   CCA se corrigió a Ciudad Universitaria (19.3216, -99.1849) y AJM a
   Picacho Ajusco (19.2762, -99.2088). Todas las coordenadas están
   dentro de la cuenca (lat 19.0–19.85, lon -99.45–-98.80) y cada fila
   guarda el lugar geocodificado para auditarlo.

## 6. Limitaciones

- **Workbook sin verificar en Tableau Desktop** (ver advertencia al
  inicio). Es el riesgo principal de este proyecto: la estructura XML
  sigue el formato Tableau 2018.1 y las pruebas validan consistencia
  interna, pero solo la apertura real en Desktop confirma que las hojas
  se dibujen bien.
- **2026 parcial y con límites NOM más estrictos** (O3 8h 51 ppb,
  PM2.5 24h 25 µg/m³, PM10 24h 50 µg/m³ desde 2026): sus conteos de
  excedencia no son directamente comparables con 2024–2025, y el
  periodo ene–sep incluye la temporada de ozono pero no el trimestre
  limpio de oct–dic.
- **La evaluación de excedencia diaria no es la evaluación formal de
  la NOM** (que usa percentiles P99 y promedios trianuales con
  suficiencia ≥ 75 % por trimestre): aquí se cuenta el día en que la
  métrica diaria supera el valor límite vigente ese año. Es un conteo
  operativo para el análisis, no un dictamen de cumplimiento.
- **Doble Hoy No Circula derivado, no transcrito día a día**: la regla
  operativa ( §4 ) es una aproximación; los boletines diarios de la CAMe
  son la fuente autoritativa para cada fecha concreta.
- **El mapa de estaciones es aproximado** ( §5.6 ): las coordenadas
  vienen de geocodificación del nombre del sitio, no de la caseta.
  Por eso la hoja 3 se entregó como barras y el mapa queda como paso
  opcional en la guía de ensamblaje.
- **HORA 1–24**: se interpreta la hora 1 como 00:00–01:00 y la 24 como
  23:00–24:00 del mismo día (convención documentada en el script 01).
  Un desplazamiento de una hora no cambia ningún máximo diario, pero
  sí recorre levemente los promedios móviles de 8 h.
