#!/usr/bin/env bash
# run_all.sh — Reconstruye todo el proyecto desde los datos crudos.
# Orden: catálogo (00) -> Silver (01) -> contingencias (03) -> Gold (02)
# -> workbook (04) -> pruebas. El 03 va antes del 02 porque Gold deriva
# los días de Doble Hoy No Circula de la tabla de contingencias.
# /tmp es un tmpfs de 512 MB: pytest usa .pytest-tmp dentro del proyecto.
set -euo pipefail
cd "$(dirname "$0")/.."
export TMPDIR="$PWD/.pytest-tmp"
mkdir -p .pytest-tmp
PY="$HOME/workspace/lc-venv/bin/python"
"$PY" scripts/00_catalogo_estaciones.py
"$PY" scripts/01_bronze_to_silver.py
"$PY" scripts/03_parse_contingencias.py
"$PY" scripts/02_silver_to_gold.py
"$PY" scripts/04_build_twb.py
"$PY" -m pytest tests/ --basetemp="$PWD/.pytest-tmp" -q
echo "OK: pipeline completo y pruebas en verde."
