#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
04_build_twb.py — Genera el workbook Tableau (.twb) y el paquete (.twbx).

NO HAY TABLEAU DESKTOP EN ESTA VM: el .twb se autora a mano como XML con
la estructura de un workbook Tableau 2018.1 (version='18.1'), el formato
viejo de conexión textscan, que las versiones modernas de Tableau abren y
migran solas. Las columnas se generan desde los CSV reales (nombres y
tipos inferidos por pandas), así que un campo renombrado en Gold rompería
la generación antes que el workbook. El .twbx es un zip con el .twb en la
raíz y los CSV en Data/ (las rutas del .twb empaquetado apuntan a Data/).

⚠ AMBOS ARCHIVOS VAN MARCADOS COMO NO VERIFICADOS EN TABLEAU DESKTOP.
La verificación real (abrir en Windows, comprobar que las hojas carguen y
que los campos coincidan) queda pendiente de Wembley: ver
tableau/ASSEMBLY_TABLEAU.md.

Uso: python3 scripts/04_build_twb.py
"""
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
TABLEAU = ROOT / "tableau"

TWB_NAME = "Calidad_Aire_CDMX.twb"
TWBX_NAME = "Calidad_Aire_CDMX.twbx"

# Cada hoja usa UN solo CSV (sin filtros en el XML: menos piezas que
# puedan fallar al abrir). La columna de color separa las series.
HOJAS = [
    dict(
        nombre="Serie temporal O3 y PM2.5",
        csv="gold_serie_zmvm_o3_pm25.csv",
        datasource="textscan.1",
        titulo="Serie temporal O3 y PM2.5",
        columnas=[("fecha", "date", "dimension", "ordinal"),
                  ("contaminante", "string", "dimension", "ordinal"),
                  ("max_zmvm", "real", "measure", "quantitative")],
        rows="AVG([max_zmvm])", cols="[fecha]",
        mark="Line", color="[contaminante]",
    ),
    dict(
        nombre="Excedencias por mes y contaminante",
        csv="gold_excedencias_mensual.csv",
        datasource="textscan.2",
        titulo="Excedencias por mes y contaminante",
        columnas=[("mes", "string", "dimension", "ordinal"),
                  ("contaminante", "string", "dimension", "ordinal"),
                  ("dias_excedencia", "integer", "measure", "quantitative")],
        rows="SUM([dias_excedencia])", cols="[mes]",
        mark="Bar", color="[contaminante]",
    ),
    dict(
        nombre="Estaciones: días de excedencia",
        csv="gold_estaciones_resumen.csv",
        datasource="textscan.3",
        titulo="Estaciones: días de excedencia",
        columnas=[("estacion", "string", "dimension", "ordinal"),
                  ("peor_contaminante", "string", "dimension", "ordinal"),
                  ("dias_excedencia_total", "integer", "measure", "quantitative")],
        rows="[estacion]", cols="SUM([dias_excedencia_total])",
        mark="Bar", color="[peor_contaminante]",
    ),
]

DASHBOARD = "Calidad del aire CDMX — tablero"


def dtype_a_tableau(dtype, col) -> str:
    """Tipo pandas -> datatype Tableau."""
    if col == "fecha":
        return "date"
    if pd.api.types.is_integer_dtype(dtype):
        return "integer"
    if pd.api.types.is_float_dtype(dtype):
        return "real"
    return "string"


def construir_datasource(nombre_ds: str, csv: str, directory: str) -> ET.Element:
    """<datasource> textscan con todas las columnas del CSV declaradas."""
    df = pd.read_csv(CLEAN / csv, nrows=200)
    ds = ET.Element("datasource", {
        "caption": csv.replace(".csv", "").replace("_", " ").title(),
        "inline": "true", "name": nombre_ds, "version": "18.1",
    })
    ET.SubElement(ds, "connection", {
        "class": "textscan", "directory": directory, "filename": csv,
    })
    for col in df.columns:
        dt = dtype_a_tableau(df[col].dtype, col)
        role = "measure" if dt in ("integer", "real") else "dimension"
        typ = "quantitative" if role == "measure" else "ordinal"
        ET.SubElement(ds, "column", {
            "datatype": dt, "name": f"[{col}]", "role": role, "type": typ,
        })
    # Columna generada estándar de Tableau.
    col = ET.SubElement(ds, "column", {
        "datatype": "integer", "name": "[Number of Records]",
        "role": "measure", "type": "quantitative",
    })
    ET.SubElement(col, "calculation", {"class": "tableau", "formula": "1"})
    return ds


def construir_worksheet(hoja: dict) -> ET.Element:
    ws = ET.Element("worksheet", {"name": hoja["nombre"]})
    table = ET.SubElement(ws, "table")
    view = ET.SubElement(table, "view")
    deps = ET.SubElement(view, "datasource-dependencies",
                         {"datasource": hoja["datasource"]})
    for col, dt, role, typ in hoja["columnas"]:
        ET.SubElement(deps, "column", {
            "datatype": dt, "name": f"[{col}]", "role": role, "type": typ,
        })
    ET.SubElement(view, "aggregation", {"value": "true"})
    style = ET.SubElement(table, "style")
    rule = ET.SubElement(style, "style-rule", {"element": "mark"})
    ET.SubElement(rule, "format", {"attr": "color", "value": "#4e79a7"})
    rows = ET.SubElement(table, "rows")
    rows.text = hoja["rows"]
    cols = ET.SubElement(table, "cols")
    cols.text = hoja["cols"]
    pane = ET.SubElement(table, "pane")
    ET.SubElement(pane, "mark", {"class": hoja["mark"]})
    enc = ET.SubElement(pane, "encodings")
    ET.SubElement(enc, "color", {"column": hoja["color"]})
    return ws


def construir_dashboard() -> ET.Element:
    dash = ET.Element("dashboard", {"name": DASHBOARD})
    style = ET.SubElement(dash, "style")
    rule = ET.SubElement(style, "style-rule", {"element": "dashboard"})
    ET.SubElement(rule, "format", {"attr": "color", "value": "#ffffff"})
    zones = ET.SubElement(dash, "zones")
    outer = ET.SubElement(zones, "zone", {
        "h": "100000", "id": "1", "type": "layout-basic",
        "w": "100000", "x": "0", "y": "0",
    })
    flow = ET.SubElement(outer, "zone", {
        "h": "100000", "id": "2", "type": "layout-flow",
        "w": "100000", "x": "0", "y": "0",
    })
    for i, hoja in enumerate(HOJAS, start=3):
        zone = ET.SubElement(flow, "zone", {
            "h": "33333", "id": str(i), "name": hoja["nombre"],
            "type": "layout-basic", "w": "100000", "x": "0", "y": "0",
        })
        ET.SubElement(zone, "view", {"name": hoja["nombre"]})
    return dash


def construir_workbook(directory: str) -> ET.Element:
    wb = ET.Element("workbook", {
        "version": "18.1", "source-platform": "win",
        "source-product": "Tableau Desktop", "source-version": "2018.1.0",
    })
    datasources = ET.SubElement(wb, "datasources")
    for hoja in HOJAS:
        datasources.append(
            construir_datasource(hoja["datasource"], hoja["csv"], directory))
    worksheets = ET.SubElement(wb, "worksheets")
    for hoja in HOJAS:
        worksheets.append(construir_worksheet(hoja))
    dashboards = ET.SubElement(wb, "dashboards")
    dashboards.append(construir_dashboard())
    windows = ET.SubElement(wb, "windows")
    for hoja in HOJAS:
        ET.SubElement(windows, "window", {
            "class": "worksheet", "h": "900", "maximized": "true",
            "name": hoja["nombre"], "w": "1400", "x": "0", "y": "0",
        })
    ET.SubElement(windows, "window", {
        "class": "dashboard", "h": "900", "maximized": "true",
        "name": DASHBOARD, "w": "1400", "x": "0", "y": "0",
    })
    return wb


def escribir_twb(wb: ET.Element, path: Path):
    ET.indent(wb, space="  ")
    tree = ET.ElementTree(wb)
    tree.write(path, encoding="utf-8", xml_declaration=True)


def main() -> int:
    TABLEAU.mkdir(parents=True, exist_ok=True)
    # .twb suelto: vive en tableau/ y referencia ../data/clean.
    twb = construir_workbook("../data/clean")
    escribir_twb(twb, TABLEAU / TWB_NAME)
    print(f"  -> {TABLEAU / TWB_NAME}")
    # .twbx: el .twb en la raíz del zip referencia Data/ y los CSV van ahí.
    twb_packed = construir_workbook("Data")
    tmp = TABLEAU / ("_" + TWB_NAME)
    escribir_twb(twb_packed, tmp)
    twbx_path = TABLEAU / TWBX_NAME
    with zipfile.ZipFile(twbx_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(tmp, arcname=TWB_NAME)
        for csv in sorted(CLEAN.glob("*.csv")):
            zf.write(csv, arcname=f"Data/{csv.name}")
    tmp.unlink()
    print(f"  -> {twbx_path}")
    with zipfile.ZipFile(twbx_path) as zf:
        for info in zf.infolist():
            print(f"     {info.filename} ({info.file_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
