"""Sube por única vez los datos del Excel local (caja_chica_datos.xlsx) a tu Google Sheet.

Uso (en tu computadora, con .streamlit/secrets.toml ya configurado):
    python subir_a_google_sheets.py
"""
import tomllib
from pathlib import Path

import gspread
import pandas as pd

import datos as D

secretos = tomllib.loads(Path(".streamlit/secrets.toml").read_text(encoding="utf-8"))
gc = gspread.service_account_from_dict(secretos["gcp_service_account"])
libro = gc.open_by_url(secretos["gsheets"]["spreadsheet_url"])
hojas = pd.read_excel(D.ARCHIVO, sheet_name=None, dtype={"RUC": str, "Serie": str, "Periodo": str})
existentes = {w.title for w in libro.worksheets()}
for nombre in D.HOJAS:
    if nombre not in hojas:
        continue
    ws = libro.worksheet(nombre) if nombre in existentes else libro.add_worksheet(nombre, rows=1000, cols=20)
    ws.clear()
    ws.update(D._a_valores(hojas[nombre]), "A1", value_input_option="RAW")
    print(f"{nombre}: {len(hojas[nombre])} filas subidas")
print("Listo. Ya puedes abrir la app en Streamlit Cloud.")
