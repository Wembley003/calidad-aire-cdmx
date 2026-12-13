#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
01_bronze_to_silver.py — De los .xls horarios de la RAMA a una tabla tidy.

La RAMA guarda cada contaminante en su propio .xls anual: una fila por hora,
una columna por estación. Es el formato cómodo para quien lo imprime, no
para quien lo analiza: para comparar estaciones hay que derretir la tabla
(melt) a formato largo — fecha_hora, estación, contaminante, valor — que es
lo que pandas y Tableau entienden sin pelear.

Dos detalles físicos que no se pueden pasar por alto:
  * El -99 no es una concentración, es el código de "el sensor no midió":
    se convierte en nulo y se descarta. Un -99 promediado arruinaría el día.
  * La HORA va de 1 a 24: la hora 1 es el intervalo 00:00-01:00 y la 24 es
    23:00-24:00 del mismo día. El ozono tiene su máximo típico entre las
    13:00 y las 16:00, cuando la radiación UV ya rompió bastantes moléculas
    de NO2; si se desplazara una hora, el máximo diario no cambia, pero el
    promedio móvil de 8 h sí se recorrería. Se documenta la convención.

Uso: python3 scripts/01_bronze_to_silver.py
"""
import sys
from pathlib import Path

import pandas as pd
import xlrd

ROOT = Path(__file__).resolve().parent.parent
BRONZE = ROOT / "data" / "bronze"
SILVER = ROOT / "data" / "silver"

# Unidades de la especificación oficial RAMA (RAMAxls.pdf, SEDEMA).
UNIDADES = {
    "O3": "ppb", "NO2": "ppb", "NOX": "ppb", "NO": "ppb", "SO2": "ppb",
    "CO": "ppm", "PM10": "µg/m³", "PM25": "µg/m³", "PMCO": "µg/m³",
}
ANIOS = [2024, 2025, 2026]
NULO = -99  # código de dato faltante en las bases RAMA.
# En los .xls de 2026 aparecen además -1 sueltos (12 casos, NO y SO2):
# una concentración negativa no existe físicamente, así que todo valor
# < 0 se trata como nulo, sea -99 o -1.


def leer_xls(path: Path, contaminante: str) -> pd.DataFrame:
    """Un .xls anual -> DataFrame largo (una fila por estación-hora válida)."""
    wb = xlrd.open_workbook(path)
    sh = wb.sheet_by_index(0)
    header = [sh.cell_value(0, c) for c in range(sh.ncols)]
    assert header[0] == "FECHA" and header[1] == "HORA", f"{path}: encabezado inesperado {header[:2]}"
    estaciones = [str(h) for h in header[2:]]
    # Lectura vectorizada por columnas: xlrd fila a fila es lento con 8 784 h.
    n = sh.nrows - 1
    fechas = pd.to_datetime(
        [sh.cell_value(r, 0) for r in range(1, sh.nrows)],
        origin="1899-12-30", unit="D",
    )
    horas = pd.Series(
        [int(sh.cell_value(r, 1)) for r in range(1, sh.nrows)], dtype="int16",
    )
    fecha_hora = fechas + pd.to_timedelta(horas - 1, unit="h")
    bloques = []
    for j, est in enumerate(estaciones, start=2):
        vals = pd.Series(
            [sh.cell_value(r, j) for r in range(1, sh.nrows)], dtype="float32",
        )
        ok = vals >= 0
        if not ok.any():
            continue
        mask = ok.to_numpy()
        bloques.append(pd.DataFrame({
            "fecha": fechas[mask].date,
            "fecha_hora": fecha_hora[mask].values,
            "estacion": est,
            "contaminante": contaminante,
            "valor": vals[mask].values,
            "unidad": UNIDADES[contaminante],
        }))
    if not bloques:
        return pd.DataFrame(columns=["fecha", "fecha_hora", "estacion",
                                     "contaminante", "valor", "unidad"])
    return pd.concat(bloques, ignore_index=True)


def main() -> int:
    SILVER.mkdir(parents=True, exist_ok=True)
    inventario = []
    for anio in ANIOS:
        piezas, resumen = [], []
        for cont in UNIDADES:
            path = BRONZE / str(anio) / f"{anio}{cont}.xls"
            if not path.exists():
                # 2026 no trae CO: el ZIP se publicó en noviembre y el archivo
                # de CO de ese año no estaba. Se registra, no se inventa.
                print(f"  !! falta {path.name} (no publicado por SEDEMA)")
                inventario.append(dict(anio=anio, contaminante=cont,
                                       archivo=path.name, estado="AUSENTE",
                                       filas=0, estaciones=0,
                                       fecha_min="", fecha_max=""))
                continue
            df = leer_xls(path, cont)
            piezas.append(df)
            inventario.append(dict(
                anio=anio, contaminante=cont, archivo=path.name,
                estado="OK", filas=len(df),
                estaciones=df["estacion"].nunique(),
                fecha_min=str(df["fecha"].min()) if len(df) else "",
                fecha_max=str(df["fecha"].max()) if len(df) else "",
            ))
            print(f"  {anio} {cont:5s} {len(df):>9,} registros válidos, "
                  f"{df['estacion'].nunique():>2} estaciones")
        silver = pd.concat(piezas, ignore_index=True)
        silver = silver.sort_values(["fecha_hora", "contaminante", "estacion"])
        out = SILVER / f"silver_horario_{anio}.csv"
        silver.to_csv(out, index=False)
        print(f"  -> {out} ({len(silver):,} filas, "
              f"{silver['fecha'].min()} a {silver['fecha'].max()})")
    pd.DataFrame(inventario).to_csv(
        ROOT / "data" / "interim" / "bronce_inventario.csv", index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
