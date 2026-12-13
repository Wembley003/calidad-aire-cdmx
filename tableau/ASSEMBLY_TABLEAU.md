# Guía de ensamblaje y verificación — Tableau Desktop (Windows)

> ⚠️ **ESTADO: NO VERIFICADO.** Este workbook se generó a mano (XML) en
> una máquina **sin Tableau Desktop**. Los pasos de abajo son los que hay
> que hacer en Windows para comprobar que todo funciona. Si algo falla,
> al final hay un plan B que no depende del `.twb`.

## 1. Archivos

| Archivo | Qué es |
|---|---|
| `tableau/Calidad_Aire_CDMX.twb` | Workbook con 3 hojas + 1 dashboard. Referencia los CSV con rutas relativas (`../data/clean/`). **Ábrelo con la carpeta del proyecto intacta** (el `.twb` debe seguir en `tableau/` y los CSV en `data/clean/`). |
| `tableau/Calidad_Aire_CDMX.twbx` | Paquete: el mismo workbook + los 8 CSV de `data/clean/` en `Data/`. Ábrelo solo, sin necesitar el resto del proyecto. |

Recomendado: probar primero el **`.twbx`** (no depende de rutas) y luego
el **`.twb`** (para trabajar con el proyecto y actualizar los datos).

## 2. Abrir en Tableau Desktop

1. Copia la carpeta completa del proyecto a Windows (o al menos
   `tableau/` + `data/clean/` para el `.twb`, o solo el `.twbx`).
2. Doble clic en `Calidad_Aire_CDMX.twbx`. Tableau Desktop 2018.1 o
   superior debería abrirlo y, si hace falta, migrar el formato.
3. Si Tableau pregunta dónde están los datos (solo con el `.twb`):
   apunta cada datasource a su CSV en `data/clean/`.

## 3. Qué verificar (checklist)

- [ ] **Las 3 hojas existen y cargan sin error:**
  - `Serie temporal O3 y PM2.5` — línea con dos series (O3 y PM2.5),
    eje X 2024-01-01 a 2026-09-30. El pico de PM2.5 debe estar el
    1 ene 2026 (349 µg/m³) y el de O3 el 23 feb 2024 (187 ppb).
  - `Excedencias por mes y contaminante` — barras por mes; marzo–mayo
    deben ser los meses más altos en O3.
  - `Estaciones: días de excedencia` — barras por estación; arriba
    deben estar UIZ (805 días), TLI (766) y NEZ (746).
- [ ] **El dashboard `Calidad del aire CDMX — tablero` reúne las 3 hojas.**
- [ ] **Los campos coinciden**: en cada hoja, botón derecho en el
  datasource → *Ver datos*: las columnas deben ser las del CSV
  (`fecha`, `contaminante`, `max_zmvm`, …). Si falta una columna,
  Tableau la marcará con `!` en rojo.
- [ ] **Los números cuadran**: filtra la hoja 1 a O3 y comprueba que el
  máximo sea 187 (23 feb 2024). En la hoja 2, el total de días de
  excedencia de O3 debe ser 852 (289 + 302 + 261).
- [ ] **Fechas**: el eje temporal debe ir de ene 2024 a sep 2026. Si
  Tableau interpreta `fecha` como texto, cambia el tipo a Fecha.

## 4. Ajustes habituales (opcionales)

- **Ordenar las estaciones por días de excedencia** (hoja 3): por
  defecto Tableau ordena alfabéticamente. Clic en el icono de ordenar
  de la barra, o botón derecho en `[estacion]` → *Ordenar por* →
  `dias_excedencia_total` descendente.
- **Convertir la hoja 3 en mapa**: el CSV `gold_estaciones_resumen.csv`
  ya trae `latitud` y `longitud` (aproximadas, ver README). En la hoja,
  arrastra `[longitud]` a Columnas y `[latitud]` a Filas, cambia la
  marca a *Mapa*, y pon `[estacion]` en Detalle y
  `[dias_excedencia_total]` en Tamaño/Color. Las coordenadas son
  aproximadas (geocodificación Nominatim/OSM): ubican la estación en su
  zona, no miden distancias.
- **Añadir las contingencias al dashboard**: conecta
  `gold_contingencias.csv` como datasource nuevo y crea una hoja de
  tabla con fecha, contaminante, zona y fase; o añade
  `gold_dias_doble_hnc.csv` como referencia de los 33 días de Doble
  Hoy No Circula.
- **Extraer los datos** (para publicar sin depender de los CSV):
  en cada datasource, botón derecho → *Extraer datos*. Tableau genera
  un `.hyper` y el workbook ya no necesita los CSV.

## 5. Publicar (opcional)

- **Tableau Public** (gratis): *Servidor → Publicar en Tableau Public*.
  Necesita cuenta de Tableau Public; el workbook queda público.
- **Tableau Cloud / Server**: *Servidor → Publicar libro de trabajo*,
  con las credenciales de tu sitio.
- **GitHub** (el repo de este proyecto): sube el `.twb` y el `.twbx`
  junto con `data/clean/` (los CSV que reference el `.twb`), `scripts/`,
  `tests/`, `README.md` e `informe-validacion.md`. **No** subas
  `data/raw/`, `data/bronze/` ni `data/silver/` (ver `.gitignore`):
  pesan ~230 MB y el `.xls`/Silver se regeneran con `run_all.sh`.

## 6. Si algo falla (plan B)

El `.twb` es XML autorado a mano: si Tableau rechaza alguna parte, el
trabajo no se pierde. Reconstruye las hojas en 10 minutos desde los CSV:

1. Tableau Desktop → *Conectar a datos → Archivo de texto* →
   `data/clean/gold_serie_zmvm_o3_pm25.csv`.
2. Hoja 1: `[fecha]` a Columnas, `AVG([max_zmvm])` a Filas,
   `[contaminante]` a Color, marca *Línea*.
3. Nueva conexión a `gold_excedencias_mensual.csv`. Hoja 2: `[mes]` a
   Columnas, `SUM([dias_excedencia])` a Filas, `[contaminante]` a Color,
   marca *Barra*.
4. Nueva conexión a `gold_estaciones_resumen.csv`. Hoja 3:
   `[estacion]` a Filas, `SUM([dias_excedencia_total])` a Columnas,
   `[peor_contaminante]` a Color, marca *Barra*.
5. Dashboard nuevo → arrastra las 3 hojas.

Y avisa: si el `.twb` falló, anota el mensaje exacto de Tableau para
corregir el generador (`scripts/04_build_twb.py`).
