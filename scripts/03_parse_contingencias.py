#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
03_parse_contingencias.py — Del PDF histórico del PCAA a gold_contingencias.csv.

El PDF "Histórico del PCAA" de la SEDEMA (aire.cdmx.gob.mx) trae, en una tabla
impresa, TODAS las activaciones de contingencia en la ZMVM desde 1988. El texto
no viene como tabla: hay que reconstruir las filas a partir de las posiciones
de las palabras (pdftotext -bbox). El ozono no avisa: sube con la radiación
solar del mediodía y el tráfico de la mañana, así que la tabla registra la
hora exacta de activación; eso es lo que permite cruzar contingencia con día
de la semana y con el Doble Hoy No Circula.

Columnas por posición x (puntos PDF, calibradas en la pág. 1):
  contaminante 118-160 | zona 164-185 | valor activación 195-230 |
  estación activación 230-298 (puede partirse en 2-3 renglones) |
  día semana 300-330 | fecha activación 331-360 | hora 371-395 |
  fase 404-435 | valor máximo 440-480 | estación máximo 480-545 |
  fecha máximo 547-575 | hora 586-610 | fecha desactivación 619-650 |
  hora 664-690 | valor desactivación 693-730

Uso:
  pdftotext -bbox pcaa-historico-contingencias.pdf contingencias-bbox.html
  python3 scripts/03_parse_contingencias.py
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
BBOX = ROOT / "data" / "interim" / "contingencias-bbox.html"
PDF = ROOT / "docs" / "pcaa-historico-contingencias.pdf"
OUT = ROOT / "data" / "clean" / "gold_contingencias.csv"


def asegurar_bbox():
    """Regenera el bbox con pdftotext si el artefacto no está (por
    ejemplo, tras clonar el repo: los intermedios no van a GitHub)."""
    if BBOX.exists():
        return
    if not PDF.exists():
        raise SystemExit(f"falta {PDF} y no hay bbox: no se puede parsear")
    if shutil.which("pdftotext") is None:
        raise SystemExit(
            "falta data/interim/contingencias-bbox.html y no hay pdftotext "
            "para regenerarlo; genera el bbox en Linux con: pdftotext -bbox "
            "docs/pcaa-historico-contingencias.pdf "
            "data/interim/contingencias-bbox.html")
    BBOX.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftotext", "-bbox", str(PDF), str(BBOX)],
                   check=True)
    print(f"  bbox regenerado desde {PDF.name}")

FECHA_RE = re.compile(r"^\d{2}/\d{2}/\d{4}$")
HORA_RE = re.compile(r"^\d{2}:\d{2}$")
ANIO_RE = re.compile(r"^(19|20)\d{2}$")

# Rango x de cada columna (xMin de la palabra).
COLS = {
    "contaminante": (110, 162),
    "zona": (163, 190),
    "valor_activacion": (192, 232),
    "estacion_activacion": (225, 298),
    "dia_semana": (299, 330),
    "fecha_activacion": (331, 368),
    "hora_activacion": (369, 400),
    "fase": (401, 438),
    "valor_maximo": (439, 482),
    "estacion_maximo": (475, 545),
    "fecha_maximo": (545, 583),
    "hora_maximo": (584, 615),
    "fecha_desactivacion": (616, 655),
    "hora_desactivacion": (656, 690),
    "valor_desactivacion": (691, 735),
}


def parse_bbox(path: Path):
    """Devuelve lista de (n_pagina, [(x, y, palabra)]) agrupada por renglón."""
    html = path.read_text(encoding="utf-8")
    pages = re.split(r"<page[^>]*>", html)[1:]
    out = []
    for i, page in enumerate(pages, start=1):
        words = re.findall(
            r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]+)</word>',
            page,
        )
        # (x, y, texto); y con tolerancia de 2 pt para agrupar renglones.
        rows = {}
        for x0, y0, x1, y1, w in words:
            y = float(y0)
            key = None
            for k in rows:
                if abs(k - y) <= 2.0:
                    key = k
                    break
            if key is None:
                key = y
                rows[key] = []
            rows[key].append((float(x0), w))
        lines = [(y, sorted(ws)) for y, ws in sorted(rows.items())]
        out.append((i, lines))
    return out


def words_in(lines, y_center, x_range, dy=7.0):
    """Palabras dentro del rango x en renglones a +-dy del renglón ancla."""
    lo, hi = x_range
    got = []
    for y, ws in lines:
        if abs(y - y_center) <= dy:
            for x, w in ws:
                if lo <= x < hi:
                    got.append((y, x, w))
    got.sort()
    return " ".join(w for _, _, w in got)


def main() -> int:
    asegurar_bbox()
    pages = parse_bbox(BBOX)
    registros = []
    anio = None
    for n_pag, lines in pages:
        for y, ws in lines:
            # Encabezado de año de la sección ("2026", "2025", ...).
            for x, w in ws:
                if ANIO_RE.match(w) and 400 <= x <= 430:
                    anio = int(w)
            # Renglón ancla: tiene fecha de activación en su columna.
            fecha_act = None
            for x, w in ws:
                if COLS["fecha_activacion"][0] <= x < COLS["fecha_activacion"][1] and FECHA_RE.match(w):
                    fecha_act = w
            if fecha_act is None:
                continue
            # El año sale de la propia fecha (DD/MM/AAAA): el encabezado de
            # sección no aparece en todas las páginas del PDF.
            anio = int(fecha_act.split("/")[2])
            # Contaminante: "Ozono" en el renglón, "PM" + "2.5"/"10" partido.
            cont = words_in(lines, y, COLS["contaminante"], dy=3.0)
            if cont.startswith("PM"):
                extra = words_in(lines, y, (130, 160), dy=6.0)
                m = re.search(r"(2\.5|10)", extra)
                cont = "PM" + (m.group(1) if m else "")
            zona = words_in(lines, y, COLS["zona"], dy=2.0)
            valor_act = words_in(lines, y, COLS["valor_activacion"], dy=2.0)
            est_act = words_in(lines, y, COLS["estacion_activacion"], dy=7.0)
            dia = words_in(lines, y, COLS["dia_semana"], dy=2.0)
            hora_act = words_in(lines, y, COLS["hora_activacion"], dy=2.0)
            fase = words_in(lines, y, COLS["fase"], dy=2.0)
            valor_max = words_in(lines, y, COLS["valor_maximo"], dy=2.0)
            est_max = words_in(lines, y, COLS["estacion_maximo"], dy=7.0)
            fecha_max = words_in(lines, y, COLS["fecha_maximo"], dy=2.0)
            hora_max = words_in(lines, y, COLS["hora_maximo"], dy=2.0)
            fecha_des = words_in(lines, y, COLS["fecha_desactivacion"], dy=2.0)
            hora_des = words_in(lines, y, COLS["hora_desactivacion"], dy=2.0)
            valor_des = words_in(lines, y, COLS["valor_desactivacion"], dy=2.0)
            # Notas: cuando no hay fecha de desactivación, el PDF pone texto
            # ("Se convierte en Fase I para toda la ZMVM", "Continua Fase II")
            # en esa zona de la fila: se recoge todo lo que haya a partir de
            # x=616 en el renglón ancla.
            # Notas: cuando no hay fecha de desactivación, el PDF pone texto
            # ("Se convierte en Fase I para toda la ZMVM", "Continua Fase II")
            # en esa zona de la fila, a veces en dos renglones: se recoge todo
            # lo que haya a partir de x=616 cerca del renglón ancla y se
            # limpian los fragmentos que cayeron en hora/valor.
            notas = ""
            if not (fecha_des and FECHA_RE.match(fecha_des)):
                nota_txt = words_in(lines, y, (616, 900), dy=8.0)
                if nota_txt:
                    notas = nota_txt
                    fecha_des, hora_des, valor_des = "", "", ""
            # El PDF marca con un "1" volado (nota al pie) los valores de
            # desactivación de PM2.5: "147.8/26 1" -> "147.8/26".
            m_foot = re.match(r"^([\d.]+(?:/[\d.]+)?)\s+\d$", valor_des)
            if m_foot:
                valor_des = m_foot.group(1)
            # El valor de desactivación a veces viene como "147.8/26"
            # (concentración / índice AIRE Y SALUD): se guarda tal cual.
            registros.append(
                dict(
                    anio=anio,
                    fecha_activacion=fecha_act,
                    dia_semana=dia,
                    hora_activacion=hora_act,
                    contaminante=cont,
                    zona=zona,
                    estacion_activacion=est_act,
                    valor_activacion=valor_act,
                    fase=fase,
                    valor_maximo=valor_max,
                    estacion_maximo=est_max,
                    fecha_maximo=fecha_max,
                    hora_maximo=hora_max,
                    fecha_desactivacion=fecha_des,
                    hora_desactivacion=hora_des,
                    valor_desactivacion=valor_des,
                    notas=notas,
                    fuente="Histórico del PCAA (SEDEMA)",
                    pagina_pdf=n_pag,
                )
            )
    df = pd.DataFrame(registros)
    # ADDENDUM 2-4 DIC 2026. El Histórico del PCAA descargado el 05/12/2026
    # cierra el 12/09/2026: la contingencia de diciembre NO está en el PDF.
    # Se agrega desde los comunicados oficiales de la CAMe (PDF descargados
    # en docs/): activación Comunicado 49/2026 (02/12/2026 15:00, O3 167 ppb
    # en CCA, 164 en BJU, 157 en Pedregal); máximo 188 ppb en CCA el 03/12 a
    # las 16:00 (SIMAT, vía Reporte Índigo 02/12/2026); suspensión el 04/12 a
    # las 20:00 (boletín CAMe, vía El Financiero/Milenio 04/12/2026).
    # Doble Hoy No Circula: 3 y 4 de diciembre de 2026.
    addendum = pd.DataFrame([dict(
        anio=2026, fecha_activacion="02/12/2026", dia_semana="Miércoles",
        hora_activacion="15:00", contaminante="Ozono", zona="CE y SO",
        estacion_activacion="Centro de Ciencias de la Atmósfera",
        valor_activacion="167", fase="I", valor_maximo="188",
        estacion_maximo="Centro de Ciencias de la Atmósfera",
        fecha_maximo="03/12/2026", hora_maximo="16:00",
        fecha_desactivacion="04/12/2026", hora_desactivacion="20:00",
        valor_desactivacion="", valor_desactivacion_conc="",
        valor_desactivacion_indice="",
        notas=("No incluida en el Histórico del PCAA descargado el 05/12/2026 "
               "(cierra 12/09/2026); agregada desde comunicados CAMe."),
        fuente="Comunicado CAMe 49/2026 + suspensión CAMe 04/12/2026 20:00 h",
        pagina_pdf="",
    )])
    df = pd.concat([df, addendum], ignore_index=True)
    # Limpieza: la fila "Continua Fase II" de 1992 no trae desactivación y
    # quedó con la fase pegada a texto; se deja como nota.
    df = df[df["contaminante"].isin(["Ozono", "PM2.5", "PM10"])]
    # Erratas evidentes del PDF original: "Pedegal" por "Pedregal", y la
    # desactivación de la contingencia de PM10 del 06/01/2017 que imprime
    # "07/01/2016" (un año antes de la activación: imposible; es 2017).
    m_err = (df["fecha_activacion"] == "06/01/2017") & (df["fecha_desactivacion"] == "07/01/2016")
    df.loc[m_err, "fecha_desactivacion"] = "07/01/2017"
    df["estacion_maximo"] = df["estacion_maximo"].str.replace("Pedegal", "Pedregal")
    df["estacion_activacion"] = df["estacion_activacion"].str.replace("Pedegal", "Pedregal")
    # El valor de desactivación a veces viene como "147.8/26": concentración
    # (promedio ponderado 12 h) / índice AIRE Y SALUD. Se separa en dos.
    split = df["valor_desactivacion"].str.extract(r"^(?P<c>[\d.]+)/(?P<i>\d+)$")
    df["valor_desactivacion_conc"] = split["c"]
    df["valor_desactivacion_indice"] = split["i"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"filas parseadas: {len(df)}")
    print(df.groupby("anio").size().to_string())
    print(df[df["anio"] >= 2024][
        ["anio", "fecha_activacion", "contaminante", "zona", "fase", "valor_activacion"]
    ].to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
