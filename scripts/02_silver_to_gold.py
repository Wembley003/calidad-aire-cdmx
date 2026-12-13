#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
02_silver_to_gold.py — De la serie horaria a las tablas diarias para Tableau.

La física que manda aquí: el ozono no se emite, se FABRICA en el aire.
El NO2 del tráfico se rompe con la luz UV (NO2 + hv -> NO + O) y el oxígeno
libre se pega a una molécula de O2: O3. Por eso el ozono sube a mediodía,
cuando la radiación es máxima, y por eso su métrica es el máximo horario y
el promedio móvil de 8 h: lo que importa es el pico de la tarde, no el
promedio del día. Las partículas, en cambio, se acumulan: su métrica es el
promedio de 24 h. Cada contaminante se resume con la estadística que su
propia química exige, y cada una se compara con su NOM vigente ese año.

Límites NOM (valores límite de la NOM-020/021/022/023/025-SSA1, según el
Informe Anual de la Calidad del Aire 2023, SEDEMA, Tabla 1.1, y el
calendario de endurecimiento de la NOM-025 y NOM-020 publicado por el
INECC/SINAICA):
  O3   1h 90 ppb; 8h 65 ppb (2022-23), 60 ppb (2024-25), 51 ppb (2026-)
  PM10 24h 70 µg/m³ (2022-23), 60 (2024-25), 50 (2026-)
  PM2.5 24h 41 µg/m³ (2022-23), 33 (2024-25), 25 (2026-)
  SO2  1h 75 ppb; 24h 40 ppb
  NO2  1h 106 ppb
  CO   1h 26 ppm; 8h 9 ppm
Categorías del Índice de Calidad del Aire y Riesgos a la Salud (NOM-172-
SEMARNAT-2019, tabla del INECC/SEMARNAT): Buena, Aceptable, Mala, Muy
mala, Extremadamente mala, con los puntos de corte por contaminante.
Suficiencia: un día vale si tiene >= 18 h válidas (75 %, criterio NOM).

Salidas (data/clean/): gold_serie_diaria.csv, gold_serie_zmvm_o3_pm25.csv,
gold_excedencias_mensual.csv, gold_estaciones_resumen.csv,
gold_dias_doble_hnc.csv, dim_programa_hnc.csv.
"""
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SILVER = ROOT / "data" / "silver"
CLEAN = ROOT / "data" / "clean"

ANIOS = [2024, 2025, 2026]
HORAS_SUFICIENTES = 18  # 75 % del día

# Límites NOM por año (ver docstring). O3 8h, PM10 y PM2.5 se endurecen.
LIMITES = {
    "O3":   {"max_1h": 90, "max_8h": {2024: 60, 2025: 60, 2026: 51}},
    "PM10": {"media_24h": {2024: 60, 2025: 60, 2026: 50}},
    "PM25": {"media_24h": {2024: 33, 2025: 33, 2026: 25}},
    "SO2":  {"max_1h": 75, "media_24h": 40},
    "NO2":  {"max_1h": 106},
    "CO":   {"max_1h": 26, "max_8h": 9},
}
# Puntos de corte NOM-172 (Buena/Aceptable/Mala/Muy mala/Ext. mala).
# O3 y CO usan ppm; PM en µg/m³; SO2 y NO2 en ppm.
CORTES_NOM172 = {
    "O3_1h": [0.051, 0.095, 0.135, 0.175],
    "O3_8h": [0.051, 0.070, 0.092, 0.114],
    "NO2_1h": [0.107, 0.210, 0.230, 0.250],
    "SO2_24h": [0.008, 0.110, 0.165, 0.220],
    "CO_8h": [8.75, 11.00, 13.30, 15.50],
    "PM10_24h": [50, 75, 155, 235],
    "PM25_24h": [25, 45, 79, 147],
}
CATEGORIAS = ["Buena", "Aceptable", "Mala", "Muy mala", "Extremadamente mala"]


def categoria(valor, cortes):
    """Índice de un valor en la escala NOM-172 (0 Buena .. 4 Ext. mala)."""
    if valor is None or (isinstance(valor, float) and np.isnan(valor)):
        return None
    for i, c in enumerate(cortes):
        if valor <= c:
            return i
    return 4


def cargar_anio(anio: int) -> pd.DataFrame:
    """Lee Silver del año entero, una sola vez, con dtypes ajustados.

    La VM tiene poca RAM libre: solo 4 columnas, estación y contaminante
    como categoría, valor en float32. La fecha se deriva de fecha_hora.
    """
    path = SILVER / f"silver_horario_{anio}.csv"
    return pd.read_csv(
        path, usecols=["fecha_hora", "estacion", "contaminante", "valor"],
        parse_dates=["fecha_hora"],
        dtype={"estacion": "category", "contaminante": "category",
               "valor": "float32"},
    )


def diario_estacion(df: pd.DataFrame, anio: int, cont: str) -> pd.DataFrame:
    """Agregado diario por estación para un contaminante y año."""
    df = df.sort_values(["estacion", "fecha_hora"])
    filas = []
    for est, g in df.groupby("estacion", sort=True):
        g = g.set_index("fecha_hora")["valor"].sort_index()
        # Promedio móvil de 8 h: el ozono y el CO se evalúan así porque el
        # cuerpo no responde a un pico de un minuto sino a horas respirando.
        # Se exigen 6 de 8 horas válidas en la ventana.
        m8 = g.rolling("8h", min_periods=6).mean() if cont in ("O3", "CO") else None
        diario = pd.DataFrame({
            "n_horas": g.resample("D").count(),
            "media_24h": g.resample("D").mean(),
            "max_1h": g.resample("D").max(),
        })
        diario["max_8h"] = (m8.resample("D").max() if m8 is not None
                            else np.nan)
        diario["estacion"] = est
        diario["contaminante"] = cont
        diario["anio"] = anio
        diario["fecha"] = diario.index.date
        filas.append(diario.reset_index(drop=True))
    out = pd.concat(filas, ignore_index=True)
    # El resample genera filas con n_horas=0 para los días sin medición
    # (estación que aún no operaba o contaminante no medido): son relleno,
    # no datos. Se descartan para que Gold cuadre exacto con Silver.
    out = out[out["n_horas"] > 0]
    out["valido"] = (out["n_horas"] >= HORAS_SUFICIENTES).astype(int)
    # Categoría NOM-172 con la métrica que corresponde a cada contaminante.
    cats, excede = [], []
    for _, r in out.iterrows():
        cat = None
        ex = 0
        if r["valido"]:
            if cont == "O3":
                c1 = categoria(r["max_1h"] / 1000, CORTES_NOM172["O3_1h"])
                c8 = categoria(r["max_8h"] / 1000, CORTES_NOM172["O3_8h"])
                cat = max([c for c in (c1, c8) if c is not None])
                ex = int(r["max_1h"] > LIMITES["O3"]["max_1h"]
                         or r["max_8h"] > LIMITES["O3"]["max_8h"][anio])
            elif cont == "NO2":
                cat = categoria(r["max_1h"] / 1000, CORTES_NOM172["NO2_1h"])
                ex = int(r["max_1h"] > LIMITES["NO2"]["max_1h"])
            elif cont == "SO2":
                cat = categoria(r["media_24h"] / 1000, CORTES_NOM172["SO2_24h"])
                ex = int(r["max_1h"] > LIMITES["SO2"]["max_1h"]
                         or r["media_24h"] > LIMITES["SO2"]["media_24h"])
            elif cont == "CO":
                cat = categoria(r["max_8h"], CORTES_NOM172["CO_8h"])
                ex = int(r["max_1h"] > LIMITES["CO"]["max_1h"]
                         or r["max_8h"] > LIMITES["CO"]["max_8h"])
            elif cont == "PM10":
                cat = categoria(r["media_24h"], CORTES_NOM172["PM10_24h"])
                ex = int(r["media_24h"] > LIMITES["PM10"]["media_24h"][anio])
            elif cont == "PM25":
                cat = categoria(r["media_24h"], CORTES_NOM172["PM25_24h"])
                ex = int(r["media_24h"] > LIMITES["PM25"]["media_24h"][anio])
        cats.append(CATEGORIAS[cat] if cat is not None else "")
        excede.append(ex)
    out["categoria_aire_salud"] = cats
    out["excede_nom"] = excede
    return out[["fecha", "anio", "estacion", "contaminante", "n_horas",
                "valido", "media_24h", "max_1h", "max_8h",
                "categoria_aire_salud", "excede_nom"]]


def dias_doble_hnc() -> pd.DataFrame:
    """Días con Doble Hoy No Circula derivados de las contingencias.

    Regla operativa (documentada, aproximada): los días entre la activación
    y la desactivación, ambos incluidos, salvo el día de activación cuando
    la activación fue a las 13:00 o después — los boletines de la tarde
    anuncian las medidas para el día siguiente, no para el mismo día.
    Las filas sin fecha de desactivación (la regional del 01/01/2025, que
    "se convierte" en Fase I para toda la ZMVM) no generan días propios.
    """
    cont = pd.read_csv(CLEAN / "gold_contingencias.csv", dtype=str).fillna("")
    cont = cont[cont["anio"].astype(int) >= 2024]
    filas = []
    for _, r in cont.iterrows():
        if not r["fecha_desactivacion"]:
            continue
        f_act = pd.to_datetime(r["fecha_activacion"], dayfirst=True)
        f_des = pd.to_datetime(r["fecha_desactivacion"], dayfirst=True)
        hora = int(r["hora_activacion"].split(":")[0]) if r["hora_activacion"] else 0
        inicio = f_act if hora < 13 else f_act + timedelta(days=1)
        d = inicio
        while d <= f_des:
            filas.append(dict(
                fecha=d.strftime("%Y-%m-%d"),
                contaminante=r["contaminante"], fase=r["fase"],
                fuente=r["fuente"]))
            d += timedelta(days=1)
    df = pd.DataFrame(filas)
    agg = (df.groupby("fecha")
             .agg(contaminante=("contaminante", lambda s: "; ".join(sorted(set(s)))),
                  fase=("fase", lambda s: "; ".join(sorted(set(s)))),
                  n_contingencias_activas=("fuente", "size"),
                  fuentes=("fuente", lambda s: "; ".join(sorted(set(s)))))
             .reset_index())
    return agg


def programa_hnc() -> pd.DataFrame:
    """Tabla del programa Hoy No Circula vigente (SEDEMA/CAMe).

    Verificado 05/12/2026 contra los boletines CAMe 49/2026 y 53/2026 y el
    portal oficial del Edomex (sseguridad.edomex.gob.mx/hoy-no-circula):
    lunes amarillo 5-6, martes rosa 7-8, miércoles rojo 3-4, jueves verde
    1-2, viernes azul 9-0; sábado sabatino por paridad; domingo libre.
    Aplica a hologramas 1 y 2 y foráneos, de 05:00 a 22:00, en las 16
    alcaldías de la CDMX y 18 municipios conurbados del Edomex.
    """
    return pd.DataFrame([
        dict(dia_semana="Lunes", engomado="amarillo", terminaciones="5 y 6",
             hologramas="1 y 2; foráneos", horario="05:00-22:00", aplica="Sí"),
        dict(dia_semana="Martes", engomado="rosa", terminaciones="7 y 8",
             hologramas="1 y 2; foráneos", horario="05:00-22:00", aplica="Sí"),
        dict(dia_semana="Miércoles", engomado="rojo", terminaciones="3 y 4",
             hologramas="1 y 2; foráneos", horario="05:00-22:00", aplica="Sí"),
        dict(dia_semana="Jueves", engomado="verde", terminaciones="1 y 2",
             hologramas="1 y 2; foráneos", horario="05:00-22:00", aplica="Sí"),
        dict(dia_semana="Viernes", engomado="azul", terminaciones="9 y 0",
             hologramas="1 y 2; foráneos", horario="05:00-22:00", aplica="Sí"),
        dict(dia_semana="Sábado", engomado="sabatino",
             terminaciones=("H1 impares 1er/3er sábado, pares 2º/4º; "
                            "H2 y foráneos todos"),
             hologramas="1 y 2; foráneos", horario="05:00-22:00", aplica="Sí"),
        dict(dia_semana="Domingo", engomado="no aplica",
             terminaciones="circulan todos", hologramas="—",
             horario="—", aplica="No"),
    ])


def main() -> int:
    CLEAN.mkdir(parents=True, exist_ok=True)
    unidades = {"O3": "ppb", "NO2": "ppb", "NOX": "ppb", "NO": "ppb",
                "SO2": "ppb", "CO": "ppm", "PM10": "µg/m³", "PM25": "µg/m³",
                "PMCO": "µg/m³"}
    diarios = []
    for anio in ANIOS:
        df_anio = cargar_anio(anio)
        for cont in unidades:
            df = df_anio[df_anio["contaminante"] == cont]
            if df.empty:
                print(f"  !! {anio} {cont}: sin datos en Silver")
                continue
            d = diario_estacion(df, anio, cont)
            d["unidad"] = unidades[cont]
            diarios.append(d)
            print(f"  {anio} {cont:5s} {len(d):>7,} estación-días, "
                  f"excedencias NOM: {int(d['excede_nom'].sum()):>5,}")
    serie = pd.concat(diarios, ignore_index=True)
    serie = serie.sort_values(["fecha", "contaminante", "estacion"])
    serie.to_csv(CLEAN / "gold_serie_diaria.csv", index=False)
    print(f"  -> gold_serie_diaria.csv: {len(serie):,} filas")

    # Serie ZMVM diaria de O3 y PM2.5 (hoja 1 del workbook).
    zmvm = serie[serie["contaminante"].isin(["O3", "PM25"]) & (serie["valido"] == 1)]
    g = (zmvm.groupby(["fecha", "contaminante", "unidad"])
             .agg(media_zmvm=("media_24h", "mean"),
                  max_zmvm=("max_1h", "max"),
                  n_estaciones=("estacion", "nunique"),
                  estaciones_exceden=("excede_nom", "sum"))
             .reset_index())
    g.to_csv(CLEAN / "gold_serie_zmvm_o3_pm25.csv", index=False)
    print(f"  -> gold_serie_zmvm_o3_pm25.csv: {len(g):,} filas")

    # Excedencias por mes y contaminante (hoja 2).
    v = serie[(serie["valido"] == 1)]
    v = v.assign(mes=pd.to_datetime(v["fecha"]).dt.strftime("%Y-%m"))
    ex = (v.groupby(["mes", "contaminante", "unidad"])
            .agg(dias_excedencia=("fecha", lambda s: s[v.loc[s.index, "excede_nom"] == 1].nunique()),
                 estacion_dias_excedencia=("excede_nom", "sum"),
                 estaciones_distintas=("estacion", lambda s: s[v.loc[s.index, "excede_nom"] == 1].nunique()),
                 max_1h_maximo=("max_1h", "max"),
                 media_24h_maxima=("media_24h", "max"))
            .reset_index())
    ex.to_csv(CLEAN / "gold_excedencias_mensual.csv", index=False)
    print(f"  -> gold_excedencias_mensual.csv: {len(ex):,} filas")

    # Resumen por estación (hoja 3): qué estación y qué contaminante peores.
    cat = pd.read_csv(CLEAN / "dim_estaciones.csv", dtype=str)
    s = serie[serie["valido"] == 1]
    res = []
    for est, g in s.groupby("estacion"):
        ex_tot = int(g["excede_nom"].sum())
        por_cont = g.groupby("contaminante")["excede_nom"].sum()
        peor = por_cont.idxmax() if ex_tot > 0 else ""
        pm25 = g[g["contaminante"] == "PM25"]["media_24h"]
        pm10 = g[g["contaminante"] == "PM10"]["media_24h"]
        o3 = g[g["contaminante"] == "O3"]["max_1h"]
        res.append(dict(
            estacion=est,
            dias_totales=int(g["fecha"].nunique()),
            pct_completitud=round(100 * g["fecha"].nunique() / 1004, 1),
            dias_excedencia_total=ex_tot,
            dias_excedencia_o3=int(por_cont.get("O3", 0)),
            dias_excedencia_pm25=int(por_cont.get("PM25", 0)),
            dias_excedencia_pm10=int(por_cont.get("PM10", 0)),
            dias_excedencia_no2=int(por_cont.get("NO2", 0)),
            dias_excedencia_so2=int(por_cont.get("SO2", 0)),
            dias_excedencia_co=int(por_cont.get("CO", 0)),
            peor_contaminante=peor,
            media_pm25=round(float(pm25.mean()), 2) if len(pm25) else None,
            media_pm10=round(float(pm10.mean()), 2) if len(pm10) else None,
            max_o3_1h=round(float(o3.max()), 1) if len(o3) else None,
        ))
    resumen = pd.DataFrame(res).merge(cat, on="estacion", how="left")
    resumen = resumen.sort_values("dias_excedencia_total", ascending=False)
    resumen.to_csv(CLEAN / "gold_estaciones_resumen.csv", index=False)
    print(f"  -> gold_estaciones_resumen.csv: {len(resumen):,} filas")

    doble = dias_doble_hnc()
    doble.to_csv(CLEAN / "gold_dias_doble_hnc.csv", index=False)
    print(f"  -> gold_dias_doble_hnc.csv: {len(doble)} días con Doble HNC")

    programa_hnc().to_csv(CLEAN / "dim_programa_hnc.csv", index=False)
    print("  -> dim_programa_hnc.csv: 7 filas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
