"""Caja Chica – Corporación La Sirena
Registro de gastos por mes, dashboard con segmentadores y rendición.
Estilo visual tomado del "Tablero de gestión de inventarios" de La Sirena.

Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

import base64
import io
import tempfile
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import datos as D

# Colores del tablero La Sirena
AZUL, AZUL_OSC, AMARILLO = "#0C66B1", "#083D6B", "#FEC800"
VERDE, ROJO, AMBAR, GRIS = "#2E7D32", "#C62828", "#E59400", "#6B7B88"
TEXTO, TEXTO2, BORDE, FONDO = "#14202B", "#566673", "#D6DEE4", "#F3F6FA"
PALETA = [AZUL, AMARILLO, VERDE, ROJO, "#5B9BD5", AMBAR, "#7E57C2", GRIS, "#26A69A", "#8D6E63"]
TODOS = "Todos los meses"

_ICONO = Path(__file__).with_name("icono.png")
st.set_page_config(page_title="Caja Chica · La Sirena", page_icon=str(_ICONO) if _ICONO.exists() else "💰", layout="wide",
                   initial_sidebar_state="collapsed")

st.markdown(f"""
<style>
  [data-testid="stSidebar"], [data-testid="collapsedControl"] {{display:none}}
  header[data-testid="stHeader"] {{background: transparent; height: 0}}
  .block-container {{padding-top: 1rem; padding-bottom: 3rem; max-width: 1280px}}
  html, body, [class*="css"] {{font-size: 15px}}
  .cab {{background:{AZUL}; color:white; border-radius:12px; padding:18px 24px 16px; margin-bottom:6px;
        border-bottom:6px solid {AMARILLO}; display:flex; justify-content:space-between; align-items:flex-end;
        flex-wrap:wrap; gap:8px 24px}}
  .cab h1 {{color:white; font-size:1.7rem; margin:0; padding:0; font-weight:700; line-height:1.2}}
  .cab p {{margin:4px 0 0; opacity:.92; font-size:.95rem}}
  .cab .izq {{display:flex; align-items:center; gap:18px; flex:1 1 420px; min-width:0}}
  .cab .der {{font-size:.85rem; opacity:.9; text-align:right; flex:0 0 auto}}
  .cab .logo {{background:white; border-radius:10px; padding:8px 12px; flex:none; line-height:0}}
  .cab .logo img {{height:52px; width:auto}}
  .cab .logo .txt {{display:block; line-height:1.05; color:{AZUL}; font-weight:800; font-size:1.25rem; padding:6px 4px}}
  .cab .logo .txt small {{display:block; font-size:.62rem; letter-spacing:.25em; color:{AZUL}; font-weight:700}}
  @media (max-width: 640px) {{ .cab .logo img {{height:38px}} .cab .izq {{flex-direction:column; align-items:flex-start; gap:10px}} .cab .der {{text-align:left}} }}
  div[role="tablist"] {{gap:6px; flex-wrap:wrap; position:sticky; top:0; z-index:50;
        background:{FONDO}; padding:8px 0 10px; border-bottom:1px solid {BORDE}}}
  div[data-testid="stTab"] {{border-radius:8px; padding:8px 14px !important; height:auto;
        background:white; border:1px solid {BORDE}}}
  div[data-testid="stTab"] p {{font-size:.92rem !important; font-weight:600; color:{TEXTO}}}
  div[data-testid="stTab"][aria-selected="true"] {{background:{AZUL}; border-color:{AZUL}}}
  div[data-testid="stTab"][aria-selected="true"] p {{color:white}}
  div[data-testid="stTab"]:hover {{border-color:{AZUL}}}
  .card {{background:white; border:1px solid {BORDE}; border-radius:10px; padding:14px 16px; height:100%}}
  .et {{font-size:.74rem; text-transform:uppercase; letter-spacing:.05em; color:{TEXTO2}; font-weight:600}}
  .va {{font-size:1.65rem; font-weight:700; color:{TEXTO}; line-height:1.15; margin-top:2px}}
  .sub {{font-size:.85rem; color:{TEXTO2}; margin-top:2px}}
  .pill {{display:inline-block; font-size:.75rem; font-weight:700; padding:2px 10px; border-radius:99px;
          color:white; margin-top:6px}}
  .titulo {{display:flex; gap:16px; align-items:center; margin:6px 0 10px}}
  .titulo svg {{flex:none; width:60px; height:60px}}
  .titulo .t2 {{margin:0; font-size:1.45rem; font-weight:700; color:{AZUL_OSC}; line-height:1.25}}
  .titulo .t3 {{margin:3px 0 0; color:{TEXTO2}; font-size:.95rem}}
  .ficha {{background:white; border:1px solid {BORDE}; border-left:4px solid {AZUL}; border-radius:8px;
           padding:10px 14px; height:100%}}
  .ficha .va2 {{font-size:.98rem; margin-top:3px; color:{TEXTO}}}
  .leer {{background:#EAF2FB; border-left:4px solid {AZUL}; border-radius:6px; padding:9px 13px;
          font-size:.9rem; color:{TEXTO}; margin:10px 0 14px}}
  .leer b {{color:{AZUL_OSC}}}
  .aviso {{background:#FFF8E1; border-left:4px solid {AMARILLO}; border-radius:6px; padding:9px 13px;
           font-size:.9rem; color:{TEXTO}; margin:4px 0 12px}}
  .sec {{font-size:1.15rem; font-weight:700; color:{AZUL_OSC}; margin:18px 0 6px}}
  .nota {{font-size:.8rem; color:{TEXTO2}}}
  @media (max-width: 640px) {{ .va {{font-size:1.35rem}} .cab h1 {{font-size:1.3rem}} }}
</style>""", unsafe_allow_html=True)


# ================================================================ utilidades
def soles(x: float) -> str:
    return f"S/ {x:,.2f}"


def pill(texto: str, color: str) -> str:
    return f"<span class='pill' style='background:{color}'>{texto}</span>"


def tarjeta(etiqueta: str, valor: str, sub: str = "", estado: str = "") -> str:
    return (f"<div class='card'><div class='et'>{etiqueta}</div><div class='va'>{valor}</div>"
            f"<div class='sub'>{sub}</div>{estado}</div>")


def fila_tarjetas(tarjetas: list[str]) -> None:
    for col, html in zip(st.columns(len(tarjetas)), tarjetas):
        col.markdown(html, unsafe_allow_html=True)


def titulo(icono: str, t2: str, t3: str) -> None:
    st.markdown(f"<div class='titulo'>{icono}<div><p class='t2'>{t2}</p><p class='t3'>{t3}</p></div></div>",
                unsafe_allow_html=True)


ICONO_CAJA = f"""<svg viewBox="0 0 64 64"><rect x="4" y="4" width="56" height="56" rx="10" fill="white" stroke="{AZUL}" stroke-width="3"/>
<rect x="14" y="24" width="36" height="24" rx="3" fill="{AZUL}"/><rect x="20" y="16" width="24" height="10" rx="2" fill="{AMARILLO}"/>
<circle cx="32" cy="36" r="5" fill="white"/></svg>"""
ICONO_BARRAS = f"""<svg viewBox="0 0 64 64"><rect x="4" y="4" width="56" height="56" rx="10" fill="white" stroke="{AZUL}" stroke-width="3"/>
<rect x="14" y="34" width="8" height="16" fill="{AZUL}"/><rect x="28" y="24" width="8" height="26" fill="{AMARILLO}"/>
<rect x="42" y="16" width="8" height="34" fill="{VERDE}"/></svg>"""
ICONO_LAPIZ = f"""<svg viewBox="0 0 64 64"><rect x="4" y="4" width="56" height="56" rx="10" fill="white" stroke="{AZUL}" stroke-width="3"/>
<rect x="16" y="14" width="28" height="36" rx="3" fill="none" stroke="{AZUL}" stroke-width="3"/>
<line x1="22" y1="24" x2="38" y2="24" stroke="{AZUL}" stroke-width="3"/><line x1="22" y1="32" x2="38" y2="32" stroke="{AZUL}" stroke-width="3"/>
<circle cx="44" cy="44" r="9" fill="{AMARILLO}"/><path d="M40 44h8M44 40v8" stroke="{AZUL_OSC}" stroke-width="3"/></svg>"""
ICONO_DOC = f"""<svg viewBox="0 0 64 64"><rect x="4" y="4" width="56" height="56" rx="10" fill="white" stroke="{AZUL}" stroke-width="3"/>
<path d="M18 12h20l10 10v30H18z" fill="{AZUL}"/><path d="M38 12v10h10" fill="{AMARILLO}"/>
<path d="M24 36l6 6 12-12" stroke="white" stroke-width="4" fill="none"/></svg>"""
ICONO_TABLA = f"""<svg viewBox="0 0 64 64"><rect x="4" y="4" width="56" height="56" rx="10" fill="white" stroke="{AZUL}" stroke-width="3"/>
<rect x="12" y="16" width="40" height="32" rx="3" fill="none" stroke="{AZUL}" stroke-width="3"/>
<rect x="12" y="16" width="40" height="8" fill="{AZUL}"/><line x1="12" y1="34" x2="52" y2="34" stroke="{AZUL}" stroke-width="2"/>
<line x1="28" y1="24" x2="28" y2="48" stroke="{AZUL}" stroke-width="2"/></svg>"""
ICONO_CONF = f"""<svg viewBox="0 0 64 64"><rect x="4" y="4" width="56" height="56" rx="10" fill="white" stroke="{AZUL}" stroke-width="3"/>
<circle cx="32" cy="32" r="13" fill="none" stroke="{AZUL}" stroke-width="6" stroke-dasharray="6 4"/>
<circle cx="32" cy="32" r="6" fill="{AMARILLO}"/></svg>"""


def estilo(fig: go.Figure, alto: int = 340, titulo_: str | None = None) -> go.Figure:
    fig.update_layout(template="plotly_white", height=alto, margin=dict(l=10, r=20, t=40 if titulo_ else 10, b=10),
                      font=dict(family="Source Sans Pro, sans-serif", color=TEXTO, size=13),
                      title=dict(text=titulo_, font=dict(size=15, color=TEXTO)) if titulo_ else None,
                      legend=dict(orientation="h", y=-0.15), plot_bgcolor="white", paper_bgcolor="white")
    return fig


def barras(df: pd.DataFrame, eje: str, color: str, alto_min: int = 260) -> go.Figure:
    fig = px.bar(df, x="Total", y=eje, orientation="h", text="Total", color_discrete_sequence=[color],
                 hover_data={"Gastos": True})
    fig.update_traces(texttemplate="S/ %{x:,.2f}", textposition="outside", cliponaxis=False)
    fig.update_layout(yaxis={"categoryorder": "total ascending", "title": ""}, xaxis_title="")
    fig.update_xaxes(range=[0, float(df["Total"].max()) * 1.35], showgrid=True, gridcolor="#EEF2F5")
    return estilo(fig, max(alto_min, 32 * len(df) + 60))


def logo_html() -> str:
    for nombre in ("logo.png", "logo.jpg", "logo_lasirena.png"):
        ruta = Path(__file__).with_name(nombre)
        if ruta.exists():
            tipo = "jpeg" if ruta.suffix == ".jpg" else "png"
            return f"<img src='data:image/{tipo};base64,{base64.b64encode(ruta.read_bytes()).decode()}'/>"
    return "<span class='txt'><small>CORPORACIÓN</small>LA SIRENA</span>"


# ================================================================ datos
@st.cache_data(show_spinner="Cargando datos…", ttl=120)
def _cargar(clave: float) -> dict:
    return D.cargar()


def cargar() -> dict:
    # En la nube (Google Sheets) se recarga cada 2 minutos o al guardar; en local, cuando cambia el Excel.
    return _cargar(0.0 if D.usa_google_sheets() else D.ARCHIVO.stat().st_mtime)


def guardar(d: dict) -> None:
    D.guardar(d)
    st.cache_data.clear()


def estado_saldo(r: dict) -> str:
    if not r["confirmado"]:
        return pill("Monto por confirmar", GRIS)
    if r["saldo"] < 0:
        return pill("Saldo negativo", ROJO)
    if r["fondo"] and r["saldo"] / r["fondo"] < D.LIMITE_ALERTA:
        return pill("Pedir reposición", AMBAR)
    return pill("Saldo disponible", VERDE)


# ================================================================ cabecera y controles
def cabecera(d: dict, periodo: str | None) -> None:
    fuente = "Google Sheets" if D.usa_google_sheets() else "Excel local"
    mes = D.etiqueta(periodo) if periodo else TODOS
    st.markdown(f"""
<div class='cab'>
  <div class='izq'><div class='logo'>{logo_html()}</div>
    <div><h1>Control de caja chica</h1>
    <p>{d['config'].get('empresa', 'Corporación La Sirena S.A.C.')} · RUC {d['config'].get('ruc', '')}<br>
    Fondo fijo de caja chica · Periodo: <b>{mes}</b></p></div></div>
  <div class='der'>Elaboración: <b>Alexander De La Cruz</b><br>Administración y Finanzas · Fuente: {fuente}</div>
</div>""", unsafe_allow_html=True)


def selector_periodo(d: dict) -> str | None:
    meses = list(d["periodos"]["Periodo"])
    opciones = meses[::-1] + [TODOS]
    actual = D.periodo_actual(d)
    if "periodo" not in st.session_state or st.session_state["periodo"] not in opciones:
        st.session_state["periodo"] = actual
    elegido = st.selectbox("Periodo de caja", opciones, key="periodo",
                           format_func=lambda p: p if p == TODOS else
                           f"{D.etiqueta(p)} · {d['periodos'].set_index('Periodo').loc[p, 'Estado'].lower()}")
    return None if elegido == TODOS else elegido


def ajustar_monto(d: dict, periodo: str) -> None:
    p = D.fila_periodo(d, periodo)
    with st.popover("✏️ Monto del mes", width="stretch"):
        st.markdown(f"**{p['Mes']}**")
        monto = st.number_input("Monto inicial (S/)", min_value=0.0, step=100.0, format="%.2f",
                                value=float(p["Monto inicial"]) if p["Confirmado"] else None,
                                placeholder="Aún no confirmado", key=f"monto_{periodo}")
        arr = st.radio(f"¿Sumar el saldo del mes anterior ({soles(p['Saldo anterior'])})?", D.ARRASTRE,
                       index=D.ARRASTRE.index(p["Arrastre"]), horizontal=True, key=f"arr_{periodo}")
        if st.button("Guardar", type="primary", key=f"gm_{periodo}"):
            D.guardar_periodo(d, periodo, monto=float("nan") if monto is None else monto, arrastre=arr)
            guardar(d)
            st.rerun()


def filtros(g: pd.DataFrame) -> pd.DataFrame:
    with st.expander("Segmentadores (filtros)", icon=":material/filter_alt:"):
        c = st.columns(4)
        f = {
            "CECO": c[0].multiselect("Centro de costo", sorted(g["CECO"].unique()), placeholder="Todos"),
            "Categoria": c[1].multiselect("Categoría", sorted(g["Categoria"].unique()), placeholder="Todas"),
            "Tipo": c[2].multiselect("Tipo de sustento", sorted(g["Tipo"].unique()), placeholder="Todos"),
            "Responsable": c[3].multiselect("Responsable", sorted(x for x in g["Responsable"].unique() if x),
                                            placeholder="Todos"),
        }
        st.caption("Vacío = todos. Puedes elegir varios. Afectan a «Resumen del mes».")
    for col, val in f.items():
        if val:
            g = g[g[col].isin(val)]
    return g


# ================================================================ pestañas
def tab_resumen(d: dict, periodo: str | None, sel: pd.DataFrame) -> None:
    r = D.resumen(d, sel, periodo)
    p = r["periodo"]
    todos = D.gastos_de(d, periodo)
    filtrado = len(sel) != len(todos)
    nombre = p["Mes"] if periodo else "todos los meses"
    titulo(ICONO_CAJA, f"Caja chica · {nombre}",
           "Cuánto se asignó, cuánto se gastó y en qué, con el saldo que queda en caja.")

    if periodo and not p["Confirmado"]:
        st.markdown(f"<div class='aviso'><b>Monto de {p['Mes']} por confirmar.</b> Ponlo con el botón "
                    f"«✏️ Monto del mes» de arriba. Saldo de {D.etiqueta(D.periodo_anterior(d, periodo)) if D.periodo_anterior(d, periodo) else 'mes anterior'}: "
                    f"{soles(p['Saldo anterior'])} — ¿se suma? <b>{p['Arrastre']}</b>.</div>", unsafe_allow_html=True)

    partes = [f"Inicial {soles(p['Monto inicial'])}"]
    if p.get("Reposiciones"):
        partes.append(f"+ reposición {soles(p['Reposiciones'])}")
    if p.get("Arrastre aplicado"):
        partes.append(f"+ saldo anterior {soles(p['Arrastre aplicado'])}")
    fila_tarjetas([
        tarjeta("Fondo del periodo", soles(r["fondo"]) if r["confirmado"] or not periodo else "Por confirmar",
                " ".join(partes) if periodo else "Suma de los montos iniciales y reposiciones",
                pill("Confirmado", AZUL) if r["confirmado"] else pill("Por confirmar", GRIS)),
        tarjeta("Gastado", soles(r["gastado_total"]),
                f"{len(todos)} gastos · {r['usado']:.1%} del fondo" if r["fondo"] else f"{len(todos)} gastos"),
        tarjeta("Saldo en caja", soles(r["saldo"]), f"Límite para reponer: {soles(r['fondo'] * D.LIMITE_ALERTA)}",
                estado_saldo(r)),
        tarjeta("Sin comprobante formal", soles(r["sin_comprobante_sel"]),
                f"{r['n_sin_comprobante_sel']} gastos por formalizar en la rendición",
                pill("Revisar", AMBAR) if r["n_sin_comprobante_sel"] else pill("Todo con sustento", VERDE)),
    ])
    if filtrado:
        st.markdown(f"<div class='leer'><b>Con los filtros:</b> {soles(r['gastado_sel'])} en {r['n_sel']} gastos "
                    f"({r['gastado_sel'] / r['gastado_total']:.0%} de lo gastado en {nombre}). "
                    f"IGV de facturas: {soles(r['igv_sel'])}.</div>" if r["gastado_total"] else "",
                    unsafe_allow_html=True)

    if sel.empty:
        st.info("Aún no hay gastos en este periodo." if not filtrado else "Ningún gasto cumple los filtros elegidos.")
        return

    a, b = st.columns(2)
    a.markdown("<div class='sec'>Gasto por centro de costo</div>", unsafe_allow_html=True)
    a.plotly_chart(barras(D.agrupar(sel, "CECO"), "CECO", AZUL), width="stretch")
    b.markdown("<div class='sec'>Gasto por categoría</div>", unsafe_allow_html=True)
    b.plotly_chart(barras(D.agrupar(sel, "Categoria"), "Categoria", VERDE), width="stretch")

    a, b = st.columns(2)
    a.markdown("<div class='sec'>Tipo de sustento</div>", unsafe_allow_html=True)
    tipo = D.agrupar(sel, "Tipo")
    fig = go.Figure(go.Pie(labels=tipo["Tipo"], values=tipo["Total"], hole=.58, marker_colors=PALETA, sort=False,
                           hovertemplate="%{label}<br>S/ %{value:,.2f} (%{percent})<extra></extra>"))
    fig.update_layout(annotations=[dict(text=f"<b>{soles(tipo['Total'].sum())}</b>", showarrow=False, font_size=15)])
    a.plotly_chart(estilo(fig, 360), width="stretch")
    b.markdown("<div class='sec'>A quién se pagó más (top 8)</div>", unsafe_allow_html=True)
    b.plotly_chart(barras(D.agrupar(sel, "Proveedor").head(8), "Proveedor", AMARILLO, 360), width="stretch")

    if periodo and r["fondo"]:
        st.markdown(f"<div class='sec'>Cómo bajó el saldo en {p['Mes']}</div>", unsafe_allow_html=True)
        g = D.con_saldo(d, periodo)
        fig = go.Figure(go.Scatter(x=g["Ítem"], y=g["Saldo"], mode="lines+markers", line=dict(color=AZUL, width=3),
                                   marker=dict(size=6), customdata=g[["Proveedor", "Importe"]],
                                   hovertemplate="Gasto %{x}: %{customdata[0]}<br>S/ %{customdata[1]:,.2f}"
                                                 "<br>Saldo S/ %{y:,.2f}<extra></extra>"))
        fig.add_hline(y=r["fondo"] * D.LIMITE_ALERTA, line_dash="dash", line_color=ROJO,
                      annotation_text="Límite para pedir reposición (20 %)", annotation_font_color=ROJO)
        fig.update_layout(xaxis_title="N° de gasto en el mes", yaxis_title="Saldo (S/)")
        st.plotly_chart(estilo(fig, 320), width="stretch")

    st.markdown("<div class='sec'>Detalle</div>", unsafe_allow_html=True)
    st.dataframe(sel.sort_values("N", ascending=False)[
        ["N", "Periodo", "Fecha", "CECO", "Responsable", "Proveedor", "Concepto", "Categoria", "Tipo", "Importe"]],
        hide_index=True, width="stretch",
        column_config={"Periodo": st.column_config.TextColumn(width="small"),
                       "Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
                       "Importe": st.column_config.NumberColumn(format="S/ %.2f")})


def tab_comparar(d: dict) -> None:
    titulo(ICONO_BARRAS, "Comparación entre meses",
           "Fondo, gasto y saldo de cada periodo de caja, y en qué se fue el dinero mes a mes.")
    e = D.estado_periodos(d)
    tarjetas = []
    for _, p in e.iloc[::-1].head(4).iloc[::-1].iterrows():
        est = pill("Cerrado", GRIS) if p["Estado"] == "Cerrado" else pill("Abierto", VERDE)
        fondo = soles(p["Fondo"]) if p["Confirmado"] else "por confirmar"
        tarjetas.append(f"<div class='ficha'><div class='et'>{p['Mes']}</div>"
                        f"<div class='va'>{soles(p['Gastado'])}</div>"
                        f"<div class='sub'>{p['Gastos']} gastos · fondo {fondo}<br>Saldo {soles(p['Saldo'])}</div>{est}</div>")
    fila_tarjetas(tarjetas)

    tabla = e[["Mes", "Estado", "Monto inicial", "Saldo anterior", "Arrastre", "Reposiciones", "Fondo",
               "Gastado", "Saldo", "Usado", "Gastos", "Sin comprobante"]].copy()
    tabla.loc[~e["Confirmado"], "Monto inicial"] = None
    st.markdown("<div class='sec'>Resumen por mes</div>", unsafe_allow_html=True)
    dinero = st.column_config.NumberColumn(format="S/ %.2f")
    st.dataframe(tabla, hide_index=True, width="stretch", column_config={
        "Monto inicial": st.column_config.NumberColumn(format="S/ %.2f", help="Vacío = por confirmar"),
        "Saldo anterior": dinero, "Reposiciones": dinero, "Fondo": dinero, "Gastado": dinero, "Saldo": dinero,
        "Sin comprobante": dinero, "Arrastre": st.column_config.TextColumn("¿Suma saldo anterior?"),
        "Usado": st.column_config.ProgressColumn("% usado", format="percent", min_value=0, max_value=1)})

    g = d["gastos"].copy()
    con_gastos = e.loc[e["Gastos"] > 0, "Periodo"].tolist()
    if len(con_gastos) < 2:
        st.markdown("<div class='leer'><b>Aún hay un solo mes con gastos.</b> Cuando registres los de diciembre "
                    "aquí verás los meses lado a lado por categoría y por centro de costo.</div>", unsafe_allow_html=True)
    g["Mes"] = g["Periodo"].map(D.etiqueta)
    orden = [D.etiqueta(p) for p in con_gastos]
    a, b = st.columns(2)
    a.markdown("<div class='sec'>Gasto por mes y categoría</div>", unsafe_allow_html=True)
    cm = g.groupby(["Mes", "Categoria"], as_index=False)["Importe"].sum()
    fig = px.bar(cm, x="Mes", y="Importe", color="Categoria", category_orders={"Mes": orden},
                 color_discrete_sequence=PALETA)
    fig.update_layout(yaxis_title="S/", xaxis_title="", legend_title="")
    a.plotly_chart(estilo(fig, 420), width="stretch")

    b.markdown("<div class='sec'>Gasto por mes y centro de costo (top 8)</div>", unsafe_allow_html=True)
    top = D.agrupar(g, "CECO").head(8)["CECO"]
    cc = g[g["CECO"].isin(top)].groupby(["CECO", "Mes"], as_index=False)["Importe"].sum()
    fig = px.bar(cc, y="CECO", x="Importe", color="Mes", orientation="h", barmode="group",
                 category_orders={"Mes": orden}, color_discrete_sequence=[AZUL, AMARILLO, VERDE, GRIS, ROJO])
    fig.update_layout(xaxis_title="S/", yaxis_title="", legend_title="", yaxis={"categoryorder": "total ascending"})
    b.plotly_chart(estilo(fig, 420), width="stretch")


def tab_registrar(d: dict, periodo_vista: str | None) -> None:
    titulo(ICONO_LAPIZ, "Registrar un gasto", "El N° es automático. Elige a qué caja (mes) pertenece el gasto.")
    abiertos = d["periodos"].loc[d["periodos"]["Estado"] == "Abierto", "Periodo"].tolist()[::-1]
    if not abiertos:
        st.warning("No hay ningún mes abierto. Abre uno en la pestaña Configuración.")
        return
    defecto = periodo_vista if periodo_vista in abiertos else abiertos[0]
    per = st.selectbox("Caja del mes", abiertos, index=abiertos.index(defecto), format_func=D.etiqueta, key="reg_per")
    r = D.resumen(d, periodo=per)
    fila_tarjetas([
        tarjeta("Será el gasto N°", str(D.siguiente_numero(d)), f"Ítem {len(D.gastos_de(d, per)) + 1} de {D.etiqueta(per)}"),
        tarjeta("Saldo actual del mes", soles(r["saldo"]), "", estado_saldo(r)),
    ])
    personas = sorted({x for x in d["gastos"]["Responsable"].tolist() + d["gastos"]["Autorizado"].tolist() if x})
    with st.form("nuevo", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        fecha = c1.date_input("Fecha de emisión", value=date.today(), format="DD/MM/YYYY")
        importe = c2.number_input("Importe (S/)", min_value=0.0, step=0.10, format="%.2f")
        tipo = c3.selectbox("Tipo de comprobante", d["tipos"])
        c1, c2 = st.columns(2)
        ceco = c1.selectbox("Centro de costo", d["cecos"], index=None, placeholder="Elige el CECO")
        categoria = c2.selectbox("Categoría", d["categorias"], index=None, placeholder="Elige la categoría")
        proveedor = st.text_input("Proveedor / persona a quien se pagó")
        concepto = st.text_input("Concepto")
        c1, c2, c3 = st.columns(3)
        serie = c1.text_input("Serie - N° / N° de operación")
        ruc = c2.text_input("RUC / DNI")
        calc_igv = c3.checkbox("Calcular IGV (18 %)", value=True, help="Solo para facturas o boletas gravadas")
        c1, c2 = st.columns(2)
        responsable = c1.selectbox("Responsable", personas, index=None, accept_new_options=True,
                                   placeholder="Elige o escribe un nombre")
        autorizado = c2.selectbox("Autorizado por", personas, index=None, accept_new_options=True,
                                  placeholder="Elige o escribe un nombre")
        obs = st.text_area("Observaciones", height=70)
        ok = st.form_submit_button("Guardar gasto", type="primary")

    if ok:
        faltan = [n for n, v in (("importe", importe), ("CECO", ceco), ("categoría", categoria),
                                  ("proveedor", proveedor), ("concepto", concepto)) if not v]
        if faltan:
            st.error("Falta completar: " + ", ".join(faltan))
            return
        base = igv = None
        if calc_igv and tipo in ("Factura", "Boleta"):
            base, igv = D.separar_igv(importe)
        n = D.agregar_gasto(d, dict(Periodo=per, Fecha=fecha, CECO=ceco, Responsable=responsable or "",
                                    Autorizado=autorizado or "", Proveedor=proveedor, Concepto=concepto,
                                    Categoria=categoria, Tipo=tipo, Importe=round(importe, 2), Serie=serie, RUC=ruc,
                                    Base=base, IGV=igv, Observaciones=obs))
        guardar(d)
        nuevo = D.resumen(d, periodo=per)
        st.success(f"Gasto N° {n} guardado en {D.etiqueta(per)}: {soles(importe)}. "
                   + (f"Nuevo saldo del mes: {soles(nuevo['saldo'])}." if nuevo["confirmado"]
                      else f"Gastado en el mes: {soles(nuevo['gastado_total'])} (monto del mes aún por confirmar)."))
        if nuevo["confirmado"] and nuevo["saldo"] < 0:
            st.warning("El saldo del mes quedó en negativo: este gasto supera lo disponible en la caja.")
        if tipo not in D.CON_COMPROBANTE:
            st.info("Para la rendición: "
                    f"{D.accion_sustento(pd.Series(dict(Tipo=tipo, Proveedor=proveedor, Categoria=categoria)))}.")


def tab_gastos(d: dict, periodo: str | None) -> None:
    nombre = D.etiqueta(periodo) if periodo else "todos los meses"
    titulo(ICONO_TABLA, f"Gastos registrados · {nombre}",
           "Corrige cualquier celda y presiona «Guardar cambios». Para borrar, selecciona la fila y usa la papelera.")
    g = D.con_saldo(d, periodo)
    meses = list(d["periodos"]["Periodo"])
    editado = st.data_editor(
        g, hide_index=True, width="stretch", num_rows="dynamic", key=f"editor_{periodo}",
        disabled=["N", "Ítem", "Saldo"],
        column_config={
            "Periodo": st.column_config.SelectboxColumn(options=meses, help="Mes de caja al que pertenece"),
            "Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "CECO": st.column_config.SelectboxColumn(options=d["cecos"], width="medium"),
            "Categoria": st.column_config.SelectboxColumn(options=d["categorias"]),
            "Tipo": st.column_config.SelectboxColumn(options=d["tipos"]),
            "Importe": st.column_config.NumberColumn(format="S/ %.2f", min_value=0),
            "Saldo": st.column_config.NumberColumn(format="S/ %.2f"),
            "Base": st.column_config.NumberColumn(format="S/ %.2f"),
            "IGV": st.column_config.NumberColumn(format="S/ %.2f"),
        })
    c1, c2 = st.columns([1, 4])
    if c1.button("Guardar cambios", type="primary", key=f"guardar_{periodo}"):
        e = editado.drop(columns=["Saldo", "Ítem"]).copy()
        e["Periodo"] = e["Periodo"].fillna(periodo or D.periodo_actual(d)).replace("", periodo or D.periodo_actual(d))
        resto = d["gastos"][~d["gastos"]["N"].isin(g["N"])]   # gastos de otros meses, sin tocar
        nuevos = e["N"].isna()
        if nuevos.any():
            inicio = int(pd.concat([resto["N"], e["N"]]).max()) + 1
            e.loc[nuevos, "N"] = range(inicio, inicio + int(nuevos.sum()))
        e["N"] = e["N"].astype(int)
        d["gastos"] = pd.concat([resto, e[D.COLUMNAS]], ignore_index=True).sort_values("N").reset_index(drop=True)
        guardar(d)
        st.success("Cambios guardados.")
        st.rerun()
    c2.download_button("Descargar tabla en Excel", data=_excel_bytes(g),
                       file_name=f"caja_chica_{periodo or 'todos'}.xlsx")


def _excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    return buf.getvalue()


def tab_rendicion(d: dict, periodo: str | None) -> None:
    if not periodo:
        meses = list(d["periodos"]["Periodo"])[::-1]
        periodo = st.selectbox("La rendición es por mes. Elige cuál:", meses, format_func=D.etiqueta, key="rend_per")
    p = D.fila_periodo(d, periodo)
    titulo(ICONO_DOC, f"Rendición · {p['Mes']}",
           "Qué se entrega en físico: comprobantes, planillas de movilidad y lo que falta formalizar.")
    g = D.gastos_de(d, periodo).copy()
    if g.empty:
        st.info("Este mes aún no tiene gastos.")
        return
    g["Grupo"] = g["Tipo"].map(D.grupo_rendicion)
    rg = D.agrupar(g, "Grupo").set_index("Grupo")
    def grupo(n):
        return (float(rg.loc[n, "Total"]), int(rg.loc[n, "Gastos"])) if n in rg.index else (0.0, 0)
    t1, t2, t3 = grupo("1. Con factura o boleta"), grupo("2. Planilla de movilidad"), grupo("3. Sin comprobante formal")
    fila_tarjetas([
        tarjeta("Total a rendir", soles(p["Gastado"]), f"{p['Gastos']} gastos · saldo {soles(p['Saldo'])}"),
        tarjeta("Con factura o boleta", soles(t1[0]), f"{t1[1]} comprobantes", pill("Adjuntar originales", AZUL)),
        tarjeta("Planillas de movilidad", soles(t2[0]), f"{t2[1]} gastos", pill("Firmar planillas", AMBAR)),
        tarjeta("Sin comprobante formal", soles(t3[0]), f"{t3[1]} gastos",
                pill("Formalizar", ROJO) if t3[1] else pill("Nada pendiente", VERDE)),
    ])

    st.markdown("<div class='sec'>Pendientes para la rendición física</div>", unsafe_allow_html=True)
    pend = D.con_saldo(d, periodo)
    pend = pend[pend["Tipo"].map(D.grupo_rendicion) == "3. Sin comprobante formal"].copy()
    if len(pend):
        pend["Qué entregar"] = pend.apply(D.accion_sustento, axis=1)
    st.dataframe(pend[["Ítem", "Fecha", "Proveedor", "Concepto", "CECO", "Importe", "Qué entregar"]]
                 if len(pend) else pend, hide_index=True, width="stretch",
                 column_config={"Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                "Importe": st.column_config.NumberColumn(format="S/ %.2f")})

    st.markdown("<div class='sec'>Gasto por centro de costo y categoría</div>", unsafe_allow_html=True)
    piv = pd.pivot_table(g, index="CECO", columns="Categoria", values="Importe", aggfunc="sum",
                         fill_value=0, margins=True, margins_name="Total")
    st.dataframe(piv.style.format(lambda v: "-" if v == 0 else f"S/ {v:,.2f}"), width="stretch")

    with tempfile.TemporaryDirectory() as tmp:
        ruta = D.exportar_rendicion(d, Path(tmp) / "rendicion.xlsx", periodo)
        st.download_button(f"Descargar Excel de rendición de {p['Mes']}", data=ruta.read_bytes(),
                           file_name=f"Rendicion_Caja_Chica_{periodo}.xlsx", type="primary")


def tab_config(d: dict) -> None:
    titulo(ICONO_CONF, "Configuración", "Meses de caja y su monto inicial, reposiciones y catálogo de centros de costo.")

    st.markdown("<div class='sec'>Periodos de caja (meses)</div>", unsafe_allow_html=True)
    st.caption("Escribe el monto inicial de cada mes (déjalo vacío si aún no está confirmado). "
               "«¿Suma saldo anterior?»: Sí = el saldo del mes anterior se agrega al fondo; "
               "Pendiente = se muestra pero no se suma hasta decidirlo.")
    per = d["periodos"].copy()
    ed = st.data_editor(per, hide_index=True, width="stretch", key="ed_periodos", disabled=["Periodo"],
                        column_config={
                            "Periodo": st.column_config.TextColumn("Periodo (AAAA-MM)"),
                            "Monto inicial": st.column_config.NumberColumn(format="S/ %.2f", min_value=0),
                            "Arrastre": st.column_config.SelectboxColumn("¿Suma saldo anterior?", options=D.ARRASTRE,
                                                                         required=True),
                            "Estado": st.column_config.SelectboxColumn(options=D.ESTADOS, required=True,
                                                                       help="Cerrado = ya no se registran gastos"),
                            "Notas": st.column_config.TextColumn(width="large")})
    if st.button("Guardar periodos", type="primary"):
        d["periodos"] = ed
        D._ordenar_periodos(d)
        guardar(d)
        st.success("Periodos guardados.")
        st.rerun()

    with st.form("nuevo_mes", clear_on_submit=True):
        st.markdown("**Abrir un mes nuevo**")
        ultimo = d["periodos"]["Periodo"].iloc[-1] if len(d["periodos"]) else D.periodo_de(date.today())
        sig = D.periodo_siguiente(ultimo)
        c1, c2, c3 = st.columns(3)
        f = c1.date_input("Mes", value=pd.Period(sig, "M").to_timestamp().date(), format="DD/MM/YYYY",
                          help="Cualquier día del mes")
        m = c2.number_input("Monto inicial (S/)", min_value=0.0, value=None, step=100.0, placeholder="Por confirmar")
        a = c3.selectbox("¿Sumar saldo del mes anterior?", D.ARRASTRE)
        cerrar = st.checkbox(f"Cerrar {D.etiqueta(ultimo)} al abrir el nuevo mes", value=True)
        if st.form_submit_button("Abrir mes"):
            nuevo = D.periodo_de(f)
            if nuevo in set(d["periodos"]["Periodo"]):
                st.error(f"{D.etiqueta(nuevo)} ya existe.")
            else:
                if cerrar:
                    D.guardar_periodo(d, ultimo, estado="Cerrado")
                D.guardar_periodo(d, nuevo, monto=float("nan") if m is None else m, arrastre=a, estado="Abierto")
                guardar(d)
                st.session_state.pop("periodo", None)
                st.success(f"{D.etiqueta(nuevo)} abierto.")
                st.rerun()

    st.markdown("<div class='sec'>Reposiciones</div>", unsafe_allow_html=True)
    abiertos = d["periodos"]["Periodo"].tolist()[::-1]
    with st.form("repo", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        rp = c1.selectbox("Mes", abiertos, format_func=D.etiqueta)
        fr = c2.date_input("Fecha", value=date.today(), format="DD/MM/YYYY")
        mr = c3.number_input("Monto repuesto (S/)", min_value=0.0, step=10.0)
        det = st.text_input("Detalle", value="Reposición de caja chica")
        if st.form_submit_button("Registrar reposición") and mr > 0:
            nueva = pd.DataFrame([{"Periodo": rp, "Fecha": pd.Timestamp(fr), "Monto": mr, "Detalle": det}])
            d["reposiciones"] = pd.concat([d["reposiciones"], nueva], ignore_index=True)
            guardar(d)
            st.success(f"Reposición de {soles(mr)} registrada en {D.etiqueta(rp)}.")
            st.rerun()
    if len(d["reposiciones"]):
        st.dataframe(d["reposiciones"], hide_index=True,
                     column_config={"Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                    "Monto": st.column_config.NumberColumn(format="S/ %.2f")})

    st.markdown("<div class='sec'>Catálogo de centros de costo</div>", unsafe_allow_html=True)
    texto = st.text_area("Un CECO por línea (código - nombre)", "\n".join(d["cecos"]), height=220)
    if st.button("Guardar catálogo"):
        d["cecos"] = [x.strip() for x in texto.splitlines() if x.strip()]
        guardar(d)
        st.success("Catálogo guardado.")


# ================================================================ main
def main() -> None:
    if not D.usa_google_sheets() and not D.ARCHIVO.exists():
        st.error(f"No encuentro el archivo de datos: {D.ARCHIVO.name}. Ponlo en la misma carpeta que app.py.")
        return
    d = cargar()
    periodo = st.session_state.get("periodo")
    periodo = None if periodo in (None, TODOS) or periodo not in set(d["periodos"]["Periodo"]) else periodo
    cab = st.container()

    with st.expander("Cómo usar este tablero"):
        st.markdown(
            "- **Periodo de caja**: cada mes es una caja con su propio monto inicial y saldo. Elige el mes arriba "
            "(o *Todos los meses*).\n"
            "- **✏️ Monto del mes**: pon o corrige el monto inicial y decide si se suma el saldo del mes anterior.\n"
            "- **Segmentadores**: filtran el resumen por CECO, categoría, sustento y responsable.\n"
            "- **Registrar gasto** guarda en la caja del mes que elijas; **Gastos** permite corregir; "
            "**Rendición** arma el Excel del mes; **Configuración** abre meses nuevos y registra reposiciones.")

    c1, c2, c3 = st.columns([2, 1, 3], vertical_alignment="bottom")
    with c1:
        periodo = selector_periodo(d)
    with c2:
        if periodo:
            ajustar_monto(d, periodo)
    with c3:
        sel = filtros(D.gastos_de(d, periodo).copy())
    with cab:
        cabecera(d, periodo)

    tabs = st.tabs(["Resumen del mes", "Comparar meses", "Registrar gasto", "Gastos", "Rendición", "Configuración"])
    with tabs[0]:
        tab_resumen(d, periodo, sel)
    with tabs[1]:
        tab_comparar(d)
    with tabs[2]:
        tab_registrar(d, periodo)
    with tabs[3]:
        tab_gastos(d, periodo)
    with tabs[4]:
        tab_rendicion(d, periodo)
    with tabs[5]:
        tab_config(d)


main()
