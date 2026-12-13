"""Pruebas del proyecto calidad-aire-cdmx.

Reglas que se verifican:
  * Datos reales y físicamente posibles (concentraciones >= 0, fechas en
    rango, estaciones conocidas, sin duplicados).
  * Gold cuadra con Silver (conteos y agregados recomputados).
  * El .twb es XML bien formado y todas las columnas que referencia
    existen en los CSV limpios; el .twbx es un zip válido.
  * Las contingencias cuadran con el PDF oficial y el Doble Hoy No
    Circula de diciembre 2026 es exactamente 3 y 4 de diciembre.
  * El programa Hoy No Circula es el vigente (SEDEMA/CAMe).

Corre con: TMPDIR=$PWD/.pytest-tmp pytest tests/ --basetemp=$PWD/.pytest-tmp -q
"""
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
SILVER = ROOT / "data" / "silver"
TABLEAU = ROOT / "tableau"

CONTAMINANTES = {"O3", "NO2", "NOX", "NO", "SO2", "CO", "PM10", "PM25", "PMCO"}
ANIOS = [2024, 2025, 2026]


@pytest.fixture(scope="module")
def catalogo():
    return pd.read_csv(CLEAN / "dim_estaciones.csv", dtype=str)


@pytest.fixture(scope="module")
def serie():
    return pd.read_csv(CLEAN / "gold_serie_diaria.csv",
                       parse_dates=["fecha"])


@pytest.fixture(scope="module")
def contingencias():
    return pd.read_csv(CLEAN / "gold_contingencias.csv", dtype=str).fillna("")


# ---------------------------------------------------------------- Silver
@pytest.mark.parametrize("anio", ANIOS)
def test_silver_sin_negativos_ni_nulos(anio):
    df = pd.read_csv(SILVER / f"silver_horario_{anio}.csv",
                     usecols=["valor", "contaminante"])
    # Una concentración negativa no existe: el -99 ya se descartó en 01.
    assert (df["valor"] >= 0).all()
    assert df["valor"].notna().all()
    assert set(df["contaminante"].unique()) <= CONTAMINANTES


@pytest.mark.parametrize("anio", ANIOS)
def test_silver_fechas_y_estaciones(anio, catalogo):
    df = pd.read_csv(SILVER / f"silver_horario_{anio}.csv",
                     usecols=["fecha_hora", "estacion", "contaminante"])
    fechas = pd.to_datetime(df["fecha_hora"])
    assert fechas.min() >= pd.Timestamp("2024-01-01")
    assert fechas.max() <= pd.Timestamp("2026-09-30 23:00")
    assert set(df["estacion"].unique()) <= set(catalogo["estacion"])
    assert not df.duplicated(
        subset=["fecha_hora", "estacion", "contaminante"]).any()


def test_silver_sin_co_2026():
    # El ZIP 2026 de SEDEMA no trae CO: se registra la ausencia, no se
    # inventa el archivo.
    df = pd.read_csv(SILVER / "silver_horario_2026.csv",
                     usecols=["contaminante"])
    assert "CO" not in set(df["contaminante"].unique())
    assert (SILVER / "silver_horario_2026.csv").exists()


# ---------------------------------------------------------------- Gold
def test_gold_cuadra_con_silver_conteos():
    """Cada fila Gold es un (día, estación, contaminante) con >= 1 hora
    válida en Silver, y no falta ni sobra ninguna."""
    gold = pd.read_csv(CLEAN / "gold_serie_diaria.csv",
                       usecols=["fecha", "estacion", "contaminante"])
    claves_gold = set(map(tuple, gold.values))
    claves_silver = set()
    for anio in ANIOS:
        df = pd.read_csv(SILVER / f"silver_horario_{anio}.csv",
                         usecols=["fecha", "estacion", "contaminante"])
        claves_silver |= set(map(tuple, df.drop_duplicates().values))
    assert claves_gold == claves_silver


def test_gold_agregados_recomputados():
    """Muestra: el máximo horario y la media de Gold coinciden con Silver."""
    silver = pd.read_csv(SILVER / "silver_horario_2024.csv")
    gold = pd.read_csv(CLEAN / "gold_serie_diaria.csv")
    casos = [("2024-05-13", "UIZ", "O3"), ("2024-05-14", "CUT", "O3"),
             ("2024-01-15", "MER", "PM10"), ("2024-07-04", "PED", "NO2")]
    for fecha, est, cont in casos:
        s = silver[(silver["fecha"] == fecha)
                   & (silver["estacion"] == est)
                   & (silver["contaminante"] == cont)]
        g = gold[(gold["fecha"] == fecha)
                 & (gold["estacion"] == est)
                 & (gold["contaminante"] == cont)]
        assert len(g) == 1
        assert int(g["n_horas"].iloc[0]) == len(s)
        assert abs(float(g["max_1h"].iloc[0]) - s["valor"].max()) < 1e-6
        assert abs(float(g["media_24h"].iloc[0]) - s["valor"].mean()) < 1e-6


def test_gold_cruce_pdf_contingencias():
    """Los máximos de Gold reproducen los valores del Histórico del PCAA."""
    gold = pd.read_csv(CLEAN / "gold_serie_diaria.csv")
    # Activación 13/05/2024: 156 ppb en UAM-Iztapalapa; máximo 181 en
    # Cuautitlán el 14/05. Activación 25/04/2026: 163 ppb en FES-Acatlán.
    for fecha, est, esperado in [("2024-05-13", "UIZ", 156),
                                 ("2024-05-14", "CUT", 181),
                                 ("2026-04-25", "FAC", 163)]:
        g = gold[(gold["fecha"] == fecha) & (gold["estacion"] == est)
                 & (gold["contaminante"] == "O3")]
        assert abs(float(g["max_1h"].iloc[0]) - esperado) < 1e-6


def test_gold_excedencias_mensual_cuadra(serie):
    mensual = pd.read_csv(CLEAN / "gold_excedencias_mensual.csv")
    v = serie[serie["valido"] == 1].copy()
    v["mes"] = pd.to_datetime(v["fecha"]).dt.strftime("%Y-%m")
    for _, r in mensual.iterrows():
        sub = v[(v["mes"] == r["mes"])
                & (v["contaminante"] == r["contaminante"])]
        dias = sub.loc[sub["excede_nom"] == 1, "fecha"].nunique()
        assert dias == r["dias_excedencia"], (r["mes"], r["contaminante"])
        assert int(sub["excede_nom"].sum()) == r["estacion_dias_excedencia"]


def test_gold_estaciones_resumen_cuadra(serie):
    resumen = pd.read_csv(CLEAN / "gold_estaciones_resumen.csv")
    v = serie[serie["valido"] == 1]
    for _, r in resumen.iterrows():
        sub = v[v["estacion"] == r["estacion"]]
        assert int(sub["excede_nom"].sum()) == r["dias_excedencia_total"]
        assert r["peor_contaminante"] in CONTAMINANTES | {""}
    # Tres estaciones no tienen ni un registro válido en 2024-2026
    # (columnas todo -99): no aparecen, y el catálogo las conserva.
    assert set(resumen["estacion"]) <= set(
        pd.read_csv(CLEAN / "dim_estaciones.csv")["estacion"])
    assert len(resumen) == 33


def test_gold_sin_excedencias_co():
    # Coherente con el Informe Anual 2023: el CO cumple todas las normas.
    serie = pd.read_csv(CLEAN / "gold_serie_diaria.csv")
    assert int(serie.loc[serie["contaminante"] == "CO", "excede_nom"].sum()) == 0


# ---------------------------------------------------------------- Contingencias
def test_contingencias_conteos_por_anio(contingencias):
    n = contingencias.groupby(contingencias["anio"].astype(int)).size()
    assert n[2024] == 12
    assert n[2025] == 7
    assert n[2026] == 8  # 7 del PDF + addendum 02/12/2026
    assert len(contingencias) == 111  # 110 del PDF + 1 addendum


def test_contingencias_fechas_coherentes(contingencias):
    c = contingencias[contingencias["fecha_desactivacion"] != ""]
    act = pd.to_datetime(c["fecha_activacion"], dayfirst=True)
    des = pd.to_datetime(c["fecha_desactivacion"], dayfirst=True)
    assert (des >= act).all()
    assert not contingencias.duplicated(
        subset=["fecha_activacion", "contaminante", "zona"]).any()


def test_doble_hnc_diciembre_2026():
    doble = pd.read_csv(CLEAN / "gold_dias_doble_hnc.csv")
    dic = doble[doble["fecha"].str.startswith("2026-12")]["fecha"].tolist()
    assert dic == ["2026-12-03", "2026-12-04"]
    ene25 = doble[doble["fecha"].str.startswith("2025-01")]["fecha"].tolist()
    assert ene25 == ["2025-01-01"]
    assert len(doble) == 33


def test_programa_hnc():
    hnc = pd.read_csv(CLEAN / "dim_programa_hnc.csv", dtype=str)
    assert len(hnc) == 7
    esperado = {"Lunes": "5 y 6", "Martes": "7 y 8", "Miércoles": "3 y 4",
                "Jueves": "1 y 2", "Viernes": "9 y 0"}
    for dia, term in esperado.items():
        assert hnc.loc[hnc["dia_semana"] == dia, "terminaciones"].iloc[0] == term
    assert hnc.loc[hnc["dia_semana"] == "Domingo", "aplica"].iloc[0] == "No"


# ---------------------------------------------------------------- Catálogo
def test_catalogo_completo(catalogo):
    assert len(catalogo) == 36
    assert catalogo["latitud"].notna().all()
    assert catalogo["longitud"].notna().all()
    assert ((catalogo["latitud"].astype(float) >= 19.0)
            & (catalogo["latitud"].astype(float) <= 19.85)).all()
    assert ((catalogo["longitud"].astype(float) >= -99.45)
            & (catalogo["longitud"].astype(float) <= -98.80)).all()
    assert set(catalogo["entidad"].unique()) <= {"CDMX", "EDOMEX"}


# ---------------------------------------------------------------- Tableau
def _twb_root():
    return ET.parse(TABLEAU / "Calidad_Aire_CDMX.twb").getroot()


def test_twb_xml_bien_formado_y_estructura():
    root = _twb_root()
    assert root.tag == "workbook"
    assert root.get("version") == "18.1"
    assert len(root.find("datasources")) == 3
    assert len(root.find("worksheets")) == 3
    assert len(root.find("dashboards")) == 1


def test_twb_datasources_apuntan_a_csv_reales():
    root = _twb_root()
    for ds in root.find("datasources"):
        conn = ds.find("connection")
        assert conn.get("class") == "textscan"
        path = (TABLEAU / conn.get("directory") / conn.get("filename")).resolve()
        assert path.exists(), f"falta {path}"
        assert path.suffix == ".csv"


def test_twb_columnas_referenciadas_existen_en_csv():
    root = _twb_root()
    csv_por_ds = {}
    for ds in root.find("datasources"):
        conn = ds.find("connection")
        csv_por_ds[ds.get("name")] = pd.read_csv(
            (TABLEAU / conn.get("directory") / conn.get("filename")).resolve(),
            nrows=0).columns.tolist()
    for ws in root.find("worksheets"):
        for deps in ws.iter("datasource-dependencies"):
            cols_csv = csv_por_ds[deps.get("datasource")]
            for col in deps.findall("column"):
                nombre = col.get("name").strip("[]")
                assert nombre in cols_csv, (ws.get("name"), nombre)
        # Las expresiones de filas/columnas solo usan campos declarados.
        texto = "".join(e.text or "" for e in
                        (ws.find("table/rows"), ws.find("table/cols")))
        for campo in re.findall(r"\[([^\]]+)\]", texto):
            assert campo in csv_por_ds[
                ws.find("table/view/datasource-dependencies").get("datasource")]


def test_twb_dashboard_referencia_hojas_existentes():
    root = _twb_root()
    hojas = {w.get("name") for w in root.find("worksheets")}
    for dash in root.find("dashboards"):
        vistas = {v.get("name") for v in dash.iter("view")}
        assert vistas <= hojas
        assert len(vistas) == 3


def test_twbx_zip_valido():
    path = TABLEAU / "Calidad_Aire_CDMX.twbx"
    assert path.exists()
    with zipfile.ZipFile(path) as zf:
        assert zf.testzip() is None
        nombres = zf.namelist()
        assert "Calidad_Aire_CDMX.twb" in nombres
        assert "Data/gold_serie_zmvm_o3_pm25.csv" in nombres
        assert "Data/gold_excedencias_mensual.csv" in nombres
        assert "Data/gold_estaciones_resumen.csv" in nombres
        # El .twb empaquetado apunta a Data/, no a ../data/clean.
        twb = ET.fromstring(zf.read("Calidad_Aire_CDMX.twb"))
        dirs = {c.get("directory") for c in twb.iter("connection")}
        assert dirs == {"Data"}
