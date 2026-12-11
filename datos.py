"""Lectura, escritura y cálculos de la caja chica (sin interfaz).

Todos los datos viven en un solo archivo Excel (caja_chica_datos.xlsx) con las hojas:
Gastos, Config, Catalogos y Reposiciones.
"""
from __future__ import annotations

from pathlib import Path
import shutil
from datetime import datetime

import pandas as pd

ARCHIVO = Path(__file__).with_name("caja_chica_datos.xlsx")
COLUMNAS = ["N", "Periodo", "Fecha", "CECO", "Responsable", "Autorizado", "Proveedor", "Concepto",
            "Categoria", "Tipo", "Importe", "Serie", "RUC", "Base", "IGV", "Observaciones"]
CON_COMPROBANTE = {"Factura", "Boleta", "Recibo por honorarios"}
LIMITE_ALERTA = 0.20  # avisar cuando el saldo baja del 20 % de lo asignado
HOJAS = ["Gastos", "Periodos", "Config", "Catalogos", "Reposiciones"]
PERIODO_COLS = ["Periodo", "Monto inicial", "Arrastre", "Estado", "Notas"]
ARRASTRE = ["Pendiente", "Sí", "No"]   # ¿se suma el saldo del mes anterior?
ESTADOS = ["Abierto", "Cerrado"]
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Setiembre",
         "Octubre", "Noviembre", "Diciembre"]


def etiqueta(periodo: str) -> str:
    """'2026-12' -> 'Diciembre 2026'."""
    try:
        y, m = str(periodo).split("-")
        return f"{MESES[int(m) - 1]} {y}"
    except Exception:
        return str(periodo)


def periodo_de(fecha) -> str:
    return pd.Timestamp(fecha).strftime("%Y-%m")


def periodo_siguiente(periodo: str) -> str:
    return (pd.Period(periodo, "M") + 1).strftime("%Y-%m")


# ---------------------------------------------------------------- dónde se guardan los datos
def _secretos():
    try:
        import streamlit as st
        return st.secrets
    except Exception:
        return {}


def usa_google_sheets() -> bool:
    """True cuando hay credenciales de Google en los Secrets (versión en la nube)."""
    s = _secretos()
    try:
        return "gcp_service_account" in s and "gsheets" in s
    except Exception:
        return False


def _libro():
    import gspread
    s = _secretos()
    gc = gspread.service_account_from_dict(dict(s["gcp_service_account"]))
    return gc.open_by_url(s["gsheets"]["spreadsheet_url"])


def _a_valores(df: pd.DataFrame) -> list[list]:
    """DataFrame -> filas de texto/número para Google Sheets (fechas como AAAA-MM-DD)."""
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[c]):
            out[c] = out[c].dt.strftime("%Y-%m-%d")
    out = out.astype(object).where(out.notna(), "")
    return [list(out.columns)] + out.values.tolist()


def _leer_sheets() -> dict[str, pd.DataFrame]:
    libro = _libro()
    hojas = {}
    existentes = {w.title for w in libro.worksheets()}
    for nombre in HOJAS:
        if nombre not in existentes:
            continue
        filas = libro.worksheet(nombre).get_all_values()
        hojas[nombre] = pd.DataFrame(filas[1:], columns=filas[0]) if filas else pd.DataFrame()
    g = hojas["Gastos"]
    for c in ("N", "Importe", "Base", "IGV"):
        if c in g:
            g[c] = pd.to_numeric(g[c].astype(str).str.replace(",", ""), errors="coerce")
    return hojas


def _escribir_sheets(hojas: dict[str, pd.DataFrame]) -> None:
    libro = _libro()
    existentes = {w.title for w in libro.worksheets()}
    for nombre, df in hojas.items():
        ws = libro.worksheet(nombre) if nombre in existentes else libro.add_worksheet(nombre, rows=1000, cols=20)
        ws.clear()
        ws.update(_a_valores(df), "A1", value_input_option="RAW")


# ---------------------------------------------------------------- lectura
def cargar(archivo: Path = ARCHIVO) -> dict:
    if usa_google_sheets():
        hojas = _leer_sheets()
    else:
        hojas = pd.read_excel(archivo, sheet_name=None, dtype={"RUC": str, "Serie": str, "Periodo": str})
    g = hojas["Gastos"].reindex(columns=COLUMNAS)
    g["Fecha"] = pd.to_datetime(g["Fecha"])
    for c in ("Importe", "Base", "IGV"):
        g[c] = pd.to_numeric(g[c], errors="coerce")
    for c in ("Periodo", "CECO", "Responsable", "Autorizado", "Proveedor", "Concepto", "Categoria", "Tipo",
              "Serie", "RUC", "Observaciones"):
        g[c] = g[c].fillna("").astype(str).replace("nan", "")
    g = g[g["N"].notna()]
    g["N"] = g["N"].astype(int)
    sin_periodo = g["Periodo"] == ""
    g.loc[sin_periodo, "Periodo"] = g.loc[sin_periodo, "Fecha"].dt.strftime("%Y-%m")
    g = g.sort_values("N").reset_index(drop=True)
    cfg = dict(zip(hojas["Config"]["Clave"], hojas["Config"]["Valor"].astype(str)))
    cat = hojas["Catalogos"]

    rep = hojas.get("Reposiciones", pd.DataFrame(columns=["Fecha", "Monto", "Detalle"]))
    rep = rep.reindex(columns=["Periodo", "Fecha", "Monto", "Detalle"])
    rep["Monto"] = pd.to_numeric(rep["Monto"], errors="coerce").fillna(0)
    rep["Fecha"] = pd.to_datetime(rep["Fecha"], errors="coerce")
    rep["Periodo"] = rep["Periodo"].fillna("").astype(str).replace("nan", "")
    falta = (rep["Periodo"] == "") & rep["Fecha"].notna()
    rep.loc[falta, "Periodo"] = rep.loc[falta, "Fecha"].dt.strftime("%Y-%m")

    per = hojas.get("Periodos")
    if per is None or per.empty:
        # archivo antiguo sin meses: el fondo inicial pasa al primer mes con gastos
        meses = sorted(g["Periodo"].unique()) or [periodo_de(datetime.now())]
        per = pd.DataFrame({"Periodo": meses, "Monto inicial": [cfg.get("fondo_inicial", "")] + [""] * (len(meses) - 1),
                            "Arrastre": ["No"] + ["Pendiente"] * (len(meses) - 1),
                            "Estado": "Abierto", "Notas": ""})
    per = per.reindex(columns=PERIODO_COLS)
    d = {
        "gastos": g,
        "config": cfg,
        "cecos": [x for x in cat["CECO"].dropna().astype(str) if x],
        "categorias": [x for x in cat["Categoria"].dropna().astype(str) if x],
        "tipos": [x for x in cat["Tipo"].dropna().astype(str) if x],
        "reposiciones": rep,
        "periodos": per,
    }
    _ordenar_periodos(d)
    return d


def _ordenar_periodos(d: dict) -> None:
    """Limpia la tabla de periodos y agrega los meses que tengan gastos pero no estén en ella."""
    per = d["periodos"].copy()
    per["Periodo"] = per["Periodo"].fillna("").astype(str).str.strip()
    per = per[per["Periodo"].str.match(r"^\d{4}-\d{2}$")]
    per["Monto inicial"] = pd.to_numeric(per["Monto inicial"].astype(str).str.replace(",", ""), errors="coerce")
    per["Arrastre"] = per["Arrastre"].where(per["Arrastre"].isin(ARRASTRE), "Pendiente")
    per["Estado"] = per["Estado"].where(per["Estado"].isin(ESTADOS), "Abierto")
    per["Notas"] = per["Notas"].fillna("").astype(str).replace("nan", "")
    faltan = sorted(set(d["gastos"]["Periodo"]) - set(per["Periodo"]))
    if faltan:
        per = pd.concat([per, pd.DataFrame({"Periodo": faltan, "Monto inicial": float("nan"),
                                            "Arrastre": "Pendiente", "Estado": "Abierto", "Notas": ""})])
    d["periodos"] = per.drop_duplicates("Periodo", keep="first").sort_values("Periodo").reset_index(drop=True)


def _a_hojas(d: dict) -> dict[str, pd.DataFrame]:
    n = max(len(d["cecos"]), len(d["categorias"]), len(d["tipos"]))
    pad = lambda xs: list(xs) + [""] * (n - len(xs))
    return {
        "Gastos": d["gastos"][COLUMNAS],
        "Periodos": d["periodos"][PERIODO_COLS],
        "Config": pd.DataFrame({"Clave": list(d["config"]), "Valor": list(d["config"].values())}),
        "Catalogos": pd.DataFrame({"CECO": pad(d["cecos"]), "Categoria": pad(d["categorias"]), "Tipo": pad(d["tipos"])}),
        "Reposiciones": d["reposiciones"][["Periodo", "Fecha", "Monto", "Detalle"]],
    }


def guardar(d: dict, archivo: Path = ARCHIVO) -> None:
    """Guarda todo en Google Sheets (nube) o en el Excel local, dejando un respaldo del Excel anterior."""
    hojas = _a_hojas(d)
    if usa_google_sheets():
        _escribir_sheets(hojas)
        return
    if archivo.exists():
        shutil.copy2(archivo, archivo.with_name(f"respaldo_{archivo.stem}.xlsx"))
    with pd.ExcelWriter(archivo, engine="openpyxl") as w:
        for nombre, df in hojas.items():
            df.to_excel(w, sheet_name=nombre, index=False)


# ---------------------------------------------------------------- cálculos por mes
def sin_formal(g: pd.DataFrame) -> pd.Series:
    """Gastos sin factura/boleta ni planilla de movilidad (grupo 3 de la rendición)."""
    return ~g["Tipo"].isin(CON_COMPROBANTE | {"Planilla de movilidad"})


def estado_periodos(d: dict) -> pd.DataFrame:
    """Una fila por mes: monto, arrastre, reposiciones, gastado y saldo.

    Fondo del mes = monto inicial + reposiciones del mes + saldo del mes anterior (solo si Arrastre = "Sí").
    Con Arrastre "Pendiente" el saldo anterior se muestra pero no se suma, hasta que se decida.
    """
    g, rep = d["gastos"], d["reposiciones"]
    filas, saldo_ant = [], 0.0
    for _, p in d["periodos"].iterrows():
        per = p["Periodo"]
        monto = p["Monto inicial"]
        confirmado = pd.notna(monto)
        monto = float(monto) if confirmado else 0.0
        repo = float(rep.loc[rep["Periodo"] == per, "Monto"].sum())
        arrastre = saldo_ant if p["Arrastre"] == "Sí" else 0.0
        fondo = monto + repo + arrastre
        gm = g[g["Periodo"] == per]
        gastado = float(gm["Importe"].sum())
        saldo = fondo - gastado
        filas.append({
            "Periodo": per, "Mes": etiqueta(per), "Estado": p["Estado"], "Monto inicial": monto,
            "Confirmado": confirmado, "Saldo anterior": saldo_ant, "Arrastre": p["Arrastre"],
            "Arrastre aplicado": arrastre, "Reposiciones": repo, "Fondo": fondo, "Gastado": gastado,
            "Saldo": saldo, "Usado": gastado / fondo if fondo else 0.0, "Gastos": int(len(gm)),
            "Sin comprobante": float(gm.loc[sin_formal(gm), "Importe"].sum()),
            "Notas": p["Notas"],
        })
        saldo_ant = saldo
    return pd.DataFrame(filas)


def periodo_actual(d: dict) -> str:
    """El último mes abierto; si no hay ninguno, el último mes registrado."""
    per = d["periodos"]
    abiertos = per.loc[per["Estado"] == "Abierto", "Periodo"]
    if len(abiertos):
        return abiertos.iloc[-1]
    return per["Periodo"].iloc[-1] if len(per) else periodo_de(datetime.now())


def fila_periodo(d: dict, periodo: str | None) -> dict:
    """Datos del mes (o la suma de todos si periodo es None)."""
    e = estado_periodos(d)
    if periodo:
        f = e[e["Periodo"] == periodo]
        return f.iloc[0].to_dict() if len(f) else {}
    fondo = float(e["Monto inicial"].sum() + e["Reposiciones"].sum())   # sin arrastres para no contar doble
    gastado = float(e["Gastado"].sum())
    return {"Periodo": None, "Mes": "Todos los meses", "Fondo": fondo, "Gastado": gastado,
            "Saldo": fondo - gastado, "Usado": gastado / fondo if fondo else 0.0,
            "Confirmado": bool(e["Confirmado"].all()), "Gastos": int(e["Gastos"].sum()),
            "Monto inicial": float(e["Monto inicial"].sum()), "Reposiciones": float(e["Reposiciones"].sum()),
            "Arrastre aplicado": 0.0, "Saldo anterior": 0.0, "Arrastre": "No", "Estado": ""}


def periodo_anterior(d: dict, periodo: str) -> str | None:
    meses = list(d["periodos"]["Periodo"])
    i = meses.index(periodo) if periodo in meses else 0
    return meses[i - 1] if i > 0 else None


def gastos_de(d: dict, periodo: str | None) -> pd.DataFrame:
    g = d["gastos"]
    return g if not periodo else g[g["Periodo"] == periodo]


def fondo_total(d: dict, periodo: str | None = None) -> float:
    return float(fila_periodo(d, periodo).get("Fondo", 0.0))


def con_saldo(d: dict, periodo: str | None = None) -> pd.DataFrame:
    """Gastos del mes en orden de registro, con Ítem (1, 2, 3… dentro del mes) y saldo acumulado.
    Sin periodo: todos los meses, cada uno con su propio saldo."""
    partes = []
    meses = [periodo] if periodo else list(d["periodos"]["Periodo"])
    for per in meses:
        g = gastos_de(d, per).sort_values("N").copy()
        if g.empty:
            continue
        g.insert(1, "Ítem", range(1, len(g) + 1))
        g["Saldo"] = fondo_total(d, per) - g["Importe"].cumsum()
        partes.append(g)
    if not partes:
        return d["gastos"].head(0).assign(**{"Ítem": pd.Series(dtype=int), "Saldo": pd.Series(dtype=float)})
    return pd.concat(partes, ignore_index=True)


def resumen(d: dict, g: pd.DataFrame | None = None, periodo: str | None = None) -> dict:
    p = fila_periodo(d, periodo)
    todos = gastos_de(d, periodo)
    g = todos if g is None else g
    return {
        "fondo": p.get("Fondo", 0.0),
        "gastado_total": float(todos["Importe"].sum()),
        "saldo": p.get("Saldo", 0.0),
        "usado": p.get("Usado", 0.0),
        "confirmado": p.get("Confirmado", True),
        "gastado_sel": float(g["Importe"].sum()),
        "n_sel": int(len(g)),
        "igv_sel": float(g["IGV"].fillna(0).sum()),
        "sin_comprobante_sel": float(g.loc[sin_formal(g), "Importe"].sum()),
        "n_sin_comprobante_sel": int(sin_formal(g).sum()),
        "periodo": p,
    }


def guardar_periodo(d: dict, periodo: str, monto=None, arrastre=None, estado=None, notas=None) -> None:
    """Crea o actualiza un mes. monto=None deja el monto como esté; usa float('nan') para 'por confirmar'."""
    per = d["periodos"]
    if periodo not in set(per["Periodo"]):
        per = pd.concat([per, pd.DataFrame([{"Periodo": periodo, "Monto inicial": float("nan"),
                                             "Arrastre": "Pendiente", "Estado": "Abierto", "Notas": ""}])])
    per = per.set_index("Periodo")
    for col, val in (("Monto inicial", monto), ("Arrastre", arrastre), ("Estado", estado), ("Notas", notas)):
        if val is not None:
            per.loc[periodo, col] = val
    d["periodos"] = per.reset_index()
    _ordenar_periodos(d)


def agrupar(g: pd.DataFrame, columna: str) -> pd.DataFrame:
    return (g.groupby(columna, dropna=False)["Importe"].agg(Total="sum", Gastos="count")
              .reset_index().sort_values("Total", ascending=False))


def siguiente_numero(d: dict) -> int:
    g = d["gastos"]
    return int(g["N"].max()) + 1 if len(g) else 1


def agregar_gasto(d: dict, gasto: dict) -> int:
    gasto = {**{c: "" for c in COLUMNAS}, **gasto}
    gasto["N"] = siguiente_numero(d)
    gasto["Fecha"] = pd.Timestamp(gasto["Fecha"])
    if not gasto.get("Periodo"):
        gasto["Periodo"] = periodo_de(gasto["Fecha"])
    d["gastos"] = pd.concat([d["gastos"], pd.DataFrame([gasto])[COLUMNAS]], ignore_index=True)
    _ordenar_periodos(d)
    return gasto["N"]


def separar_igv(importe: float, tasa: float = 0.18) -> tuple[float, float]:
    base = round(importe / (1 + tasa), 2)
    return base, round(importe - base, 2)


# ---------------------------------------------------------------- rendición
def accion_sustento(fila) -> str:
    """Qué documento falta para formalizar un gasto en la rendición física."""
    t, p, cat = fila["Tipo"], str(fila["Proveedor"]).lower(), fila["Categoria"]
    if t in CON_COMPROBANTE:
        return "Adjuntar comprobante original"
    if t == "Planilla de movilidad":
        return "Planilla firmada + capturas de viajes"
    if any(k in p for k in ("sunarp", "poder judicial", "inpe", "págalo", "pagalo")):
        return "Imprimir constancia de pago"
    if "meta" in p or "facebook" in p:
        return "Descargar factura de Meta"
    if "experian" in p:
        return "Pedir factura al proveedor"
    if cat in ("Movilidad", "Pasajes interprovinciales"):
        return "Planilla de movilidad + captura del pago"
    return "Declaración jurada + captura del pago"


def grupo_rendicion(tipo: str) -> str:
    if tipo in CON_COMPROBANTE:
        return "1. Con factura o boleta"
    if tipo == "Planilla de movilidad":
        return "2. Planilla de movilidad"
    return "3. Sin comprobante formal"


def exportar_rendicion(d: dict, destino: Path, periodo: str | None = None) -> Path:
    """Crea un Excel de rendición del mes: resumen, por CECO, tres grupos y detalle."""
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    g = con_saldo(d, periodo)
    g["Grupo"] = g["Tipo"].map(grupo_rendicion)
    g["Qué entregar"] = g.apply(accion_sustento, axis=1) if len(g) else ""
    p = fila_periodo(d, periodo)
    res = pd.DataFrame({
        "Concepto": [f"Periodo: {p['Mes']}", "Monto inicial" + ("" if p.get("Confirmado", True) else " (por confirmar)"),
                     "Saldo del mes anterior sumado", "Reposiciones", "Fondo del mes", "Total rendido",
                     "Saldo en caja", "N° de gastos"],
        "Valor": [None, p["Monto inicial"], p["Arrastre aplicado"], p["Reposiciones"], p["Fondo"],
                  p["Gastado"], p["Saldo"], len(g)],
    })
    por_grupo = agrupar(g, "Grupo").sort_values("Grupo")
    por_ceco = agrupar(g, "CECO")
    piv = pd.pivot_table(g, index="CECO", columns="Categoria", values="Importe", aggfunc="sum",
                         fill_value=0, margins=True, margins_name="Total")
    cols = ["Ítem", "Fecha", "CECO", "Responsable", "Proveedor", "Concepto", "Tipo", "Serie", "Importe", "Qué entregar"]
    with pd.ExcelWriter(destino, engine="openpyxl") as w:
        res.to_excel(w, sheet_name="Resumen", index=False)
        por_grupo.to_excel(w, sheet_name="Resumen", index=False, startrow=10)
        por_ceco.to_excel(w, sheet_name="Por CECO", index=False)
        piv.to_excel(w, sheet_name="CECO x Categoria")
        for nombre, hoja in (("1. Con factura o boleta", "1 Con factura"),
                             ("2. Planilla de movilidad", "2 Planillas"),
                             ("3. Sin comprobante formal", "3 Sin comprobante")):
            sub = g[g["Grupo"] == nombre][cols].copy()
            sub.insert(0, "Entregado", "☐")
            sub.to_excel(w, sheet_name=hoja, index=False)
        g[["Ítem", "N", "Periodo", "Fecha", "CECO", "Responsable", "Autorizado", "Proveedor", "Concepto", "Categoria", "Tipo",
           "Serie", "RUC", "Importe", "Saldo", "Base", "IGV", "Observaciones"]].to_excel(w, sheet_name="Detalle", index=False)

    # formato
    wb = load_workbook(destino)
    navy = PatternFill("solid", fgColor="1D2B4F")
    money = '"S/ "#,##0.00'
    for ws in wb.worksheets:
        hdr_rows = [1, 11] if ws.title == "Resumen" else [1]
        for r_ in hdr_rows:
            for c in ws[r_]:
                if c.value is not None:
                    c.font = Font(name="Arial", bold=True, color="FFFFFF"); c.fill = navy
        for col in ws.iter_cols(min_row=1, max_row=ws.max_row):
            head = str(col[0].value or "")
            w_ = max(len(str(c.value or "")) for c in col[:60])
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(10, w_ + 2), 60)
            for c in col[1:]:
                c.font = Font(name="Arial", size=10)
                if isinstance(c.value, (int, float)) and head not in ("N", "Ítem", "Gastos"):
                    c.number_format = money
                if hasattr(c.value, "year"):
                    c.number_format = "dd/mm/yyyy"
        ws.freeze_panes = "A2"
    ws = wb["Resumen"]
    ws["B9"].number_format = "0"
    ws["A2"].font = Font(name="Arial", bold=True, size=11)
    ws["D1"] = "Elaborado por:"
    ws["E1"] = "Alexander De La Cruz"
    ws["D1"].font = Font(name="Arial", bold=True, size=10)
    ws["E1"].font = Font(name="Arial", size=10)
    ws.column_dimensions["D"].width = 16
    ws.column_dimensions["E"].width = 24
    wb.save(destino)
    return destino


def importar_desde_excel_control(ruta: Path) -> pd.DataFrame:
    """Lee el Excel 'Caja_Chica_Control.xlsx' (tabla desde la fila 7) y lo convierte al formato del programa."""
    t = pd.read_excel(ruta, header=6, dtype={"RUC / DNI": str, "Serie - N°": str})
    mapa = {"N°": "N", "Centro de costo": "CECO", "Autorizado por": "Autorizado", "Categoría": "Categoria",
            "Tipo comprobante": "Tipo", "Importe (S/)": "Importe", "Serie - N°": "Serie", "RUC / DNI": "RUC",
            "Base imponible": "Base"}
    t = t.rename(columns=mapa)
    t = t[t["N"].notna()]
    return t.reindex(columns=COLUMNAS)


def marca_tiempo() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M")
