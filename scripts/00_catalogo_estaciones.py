#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
00_catalogo_estaciones.py — Catálogo de estaciones RAMA (dim_estaciones.csv).

Fuente de claves/nombres/entidad/alcaldía: Informe Anual de la Calidad del
Aire 2023, SEDEMA, Tabla A1.1 "Estaciones que integran la RAMA en la CDMX y
el EDOMEX" (Anexo I, p. 183). Dos claves no aparecen en esa tabla porque
dejaron de operar antes de 2023 pero siguen en los .xls de 2024: COY
(Coyoacán) y SJA (San Juan de Aragón), tomadas de la Tabla 62 de la tesis
doctoral sobre la RAMA (eumed.net) y del reporte de auditoría SIMAT 2006
(aire.cdmx.gob.mx), ambos con clave y nombre.

Coordenadas: la SEDEMA no publica lat/lon en sus bases abiertas, así que se
geocodifican los nombres con Nominatim (OpenStreetMap). Son APROXIMADAS
(punto del barrio/instalación, no la caseta): en el mapa de Tableau sirven
para ubicar la estación en su zona, no para medir distancias. El campo
fuente_coordenadas lo dice en cada fila y el informe de validación lo
advierte. Si alguna consulta falla, se reintenta con la alcaldía/municipio.

Uso: python3 scripts/00_catalogo_estaciones.py
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "clean" / "dim_estaciones.csv"

# (clave, estación, entidad, alcaldía o municipio, consulta de geocodificación)
ESTACIONES = [
    ("ACO", "Acolman", "EDOMEX", "Acolman", "Acolman, Estado de México"),
    ("AJM", "Ajusco Medio", "CDMX", "Tlalpan", "Picacho Ajusco, Tlalpan, Ciudad de México"),
    ("AJU", "Ajusco", "CDMX", "Tlalpan", "Ajusco, Tlalpan, Ciudad de México"),
    ("ATI", "Atizapán", "EDOMEX", "Atizapán de Zaragoza", "Atizapán de Zaragoza, Estado de México"),
    ("BJU", "Benito Juárez", "CDMX", "Benito Juárez", "Parque de los Venados, Benito Juárez, Ciudad de México"),
    ("CAM", "Camarones", "CDMX", "Azcapotzalco", "Camarones, Azcapotzalco, Ciudad de México"),
    ("CCA", "Centro de Ciencias de la Atmósfera", "CDMX", "Coyoacán", "Ciudad Universitaria UNAM"),
    ("CHO", "Chalco", "EDOMEX", "Chalco", "Chalco, Estado de México"),
    ("COY", "Coyoacán", "CDMX", "Coyoacán", "Coyoacán, Ciudad de México"),
    ("CUA", "Cuajimalpa", "CDMX", "Cuajimalpa", "Cuajimalpa, Ciudad de México"),
    ("CUT", "Cuautitlán", "EDOMEX", "Tepotzotlán", "Cuautitlán, Estado de México"),
    ("FAC", "FES Acatlán", "EDOMEX", "Naucalpan", "FES Acatlán, Naucalpan, Estado de México"),
    ("FAR", "FES Aragón", "EDOMEX", "Nezahualcóyotl", "FES Aragón, Nezahualcóyotl, Estado de México"),
    ("GAM", "Gustavo A. Madero", "CDMX", "Gustavo A. Madero", "Gustavo A. Madero, Ciudad de México"),
    ("HGM", "Hospital General de México", "CDMX", "Cuauhtémoc", "Hospital General de México, Ciudad de México"),
    ("INN", "Instituto de Investigaciones Nucleares", "EDOMEX", "Ocoyoacac", "Instituto Nacional de Investigaciones Nucleares, Ocoyoacac, Estado de México"),
    ("IZT", "Iztacalco", "CDMX", "Iztacalco", "Iztacalco, Ciudad de México"),
    ("LLA", "Los Laureles", "EDOMEX", "Ecatepec", "Los Laureles, Ecatepec, Estado de México"),
    ("LPR", "La Presa", "EDOMEX", "Tlalnepantla", "La Presa, Tlalnepantla, Estado de México"),
    ("MER", "Merced", "CDMX", "Venustiano Carranza", "La Merced, Venustiano Carranza, Ciudad de México"),
    ("MGH", "Miguel Hidalgo", "CDMX", "Miguel Hidalgo", "Miguel Hidalgo, Ciudad de México"),
    ("MON", "Montecillo", "EDOMEX", "Texcoco", "Montecillo, Texcoco, Estado de México"),
    ("MPA", "Milpa Alta", "CDMX", "Milpa Alta", "Milpa Alta, Ciudad de México"),
    ("NEZ", "Nezahualcóyotl", "EDOMEX", "Nezahualcóyotl", "Nezahualcóyotl, Estado de México"),
    ("PED", "Pedregal", "CDMX", "Álvaro Obregón", "Pedregal de San Ángel, Álvaro Obregón, Ciudad de México"),
    ("SAC", "Santiago Acahualtepec", "CDMX", "Iztapalapa", "Santiago Acahualtepec, Iztapalapa, Ciudad de México"),
    ("SAG", "San Agustín", "EDOMEX", "Ecatepec", "San Agustín, Ecatepec, Estado de México"),
    ("SFE", "Santa Fe", "CDMX", "Cuajimalpa", "Santa Fe, Cuajimalpa, Ciudad de México"),
    ("SJA", "San Juan de Aragón", "CDMX", "Gustavo A. Madero", "San Juan de Aragón, Gustavo A. Madero, Ciudad de México"),
    ("TAH", "Tláhuac", "CDMX", "Xochimilco", "Tláhuac, Ciudad de México"),
    ("TLA", "Tlalnepantla", "EDOMEX", "Tlalnepantla", "Tlalnepantla, Estado de México"),
    ("TLI", "Tultitlán", "EDOMEX", "Tultitlán", "Tultitlán, Estado de México"),
    ("UAX", "UAM Xochimilco", "CDMX", "Coyoacán", "UAM Xochimilco, Coyoacán, Ciudad de México"),
    ("UIZ", "UAM Iztapalapa", "CDMX", "Iztapalapa", "UAM Iztapalapa, Ciudad de México"),
    ("VIF", "Villa de las Flores", "EDOMEX", "Coacalco", "Villa de las Flores, Coacalco, Estado de México"),
    ("XAL", "Xalostoc", "EDOMEX", "Ecatepec", "Xalostoc, Ecatepec, Estado de México"),
]

# La cuenca: si un punto cae fuera, la geocodificación se equivocó de lugar.
LAT_MIN, LAT_MAX = 19.0, 19.85
LON_MIN, LON_MAX = -99.45, -98.80
UA = "calidad-aire-cdmx-portfolio/1.0 (contacto: wembleibarra@gmail.com)"


def geocode(query: str):
    """Un resultado de Nominatim o None. Respeta 1 petición/segundo."""
    url = ("https://nominatim.openstreetmap.org/search?format=json&limit=1&q="
           + urllib.parse.quote(query))
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.load(resp)
    except Exception as exc:  # noqa: BLE001 - red con fallos, se reintenta abajo
        print(f"  !! error Nominatim '{query}': {exc}")
        return None
    if not data:
        return None
    d = data[0]
    return float(d["lat"]), float(d["lon"]), d["display_name"]


def main() -> int:
    filas = []
    for clave, nombre, entidad, alcaldia, query in ESTACIONES:
        res = geocode(query)
        time.sleep(1.1)  # política de uso de Nominatim
        if res is None or not (LAT_MIN <= res[0] <= LAT_MAX and LON_MIN <= res[1] <= LON_MAX):
            # Reintento con la alcaldía/municipio: mejor un centroide de la
            # demarcación que una estación en otro estado.
            res2 = geocode(f"{alcaldia}, {entidad}")
            time.sleep(1.1)
            if res2 is not None:
                res = res2
        if res is None:
            print(f"  !! sin coordenadas para {clave} ({nombre})")
            lat, lon, lugar = None, None, ""
        else:
            lat, lon, lugar = res
        filas.append(dict(
            estacion=clave, estacion_nombre=nombre, entidad=entidad,
            alcaldia_municipio=alcaldia, latitud=lat, longitud=lon,
            lugar_geocodificado=lugar,
            fuente_coordenadas="Nominatim/OpenStreetMap (aproximada)",
        ))
        print(f"  {clave:4s} {lat} {lon}  {lugar[:80]}")
    df = pd.DataFrame(filas)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"estaciones: {len(df)} | sin coordenadas: {df['latitud'].isna().sum()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
