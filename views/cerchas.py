"""Vista de Fase 2 con la misma salida que sm/Entrega2_Estesi_final.sm.

Muestra:
1. Datos de entrada
2. Diagnóstico de isostaticidad
3. TablaBarras y TablaReacciones
4. Gráfico de la cercha
"""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from core.cerchas import parse_cercha_txt
from core.cerchas_estatica import (
    ESTADO_IMPROPIO,
    MENSAJE_INESTABLE,
    MENSAJE_NO_ISO,
    estado_texto,
    resolver_estatica,
)
from ui import card_title, error_card

BASE_DIR = Path(__file__).resolve().parents[1]
DATOS = BASE_DIR / "datos"


def _fmt(valor: float) -> str:
    texto = f"{float(valor):.4f}".rstrip("0").rstrip(".")
    if texto in ("", "-0"):
        return "0"
    return texto


def _tabla_nodos(cercha) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "Nodo": n.id,
            "X": _fmt(n.x),
            "Y": _fmt(n.y),
            "Fx": _fmt(n.cx),
            "Fy": _fmt(n.cy),
            "Apoyo_X": n.apoyo_x,
            "Apoyo_Y": n.apoyo_y,
        }
        for n in cercha.nodos
    ])


def _tabla_barras_entrada(cercha) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "Barra": b.id,
            "Nodo_Inicial": b.n1,
            "Nodo_Final": b.n2,
        }
        for b in cercha.barras
    ])


def _tabla_barras_resultado(cercha, resultado) -> pd.DataFrame:
    filas = []
    for i, barra in enumerate(cercha.barras):
        valor = float(resultado.N[i])
        if abs(valor) <= 1e-9:
            tipo = "Cero (0)"
        elif valor > 0:
            tipo = "Tracción (+)"
        else:
            tipo = "Compresión (-)"
        filas.append({
            "Barra": barra.id,
            "Nodo_i": barra.n1,
            "Nodo_f": barra.n2,
            "Esfuerzo_N": _fmt(valor),
            "Tipo": tipo,
        })
    return pd.DataFrame(filas)


def _tabla_reacciones(cercha, resultado) -> pd.DataFrame:
    filas = []
    for nodo in cercha.nodos:
        if nodo.apoyo_x:
            filas.append({
                "Nodo": nodo.id,
                "Reacción": "Rx",
                "Valor": _fmt(resultado.R.get(f"{nodo.id}x", 0.0)),
            })
        if nodo.apoyo_y:
            filas.append({
                "Nodo": nodo.id,
                "Reacción": "Ry",
                "Valor": _fmt(resultado.R.get(f"{nodo.id}y", 0.0)),
            })
    return pd.DataFrame(filas)


def _estado_smath(cercha) -> str:
    if cercha.gh > 0:
        return "CERCHA HIPERESTÁTICA (GH > 0) — No se resuelve en este programa"
    if cercha.gh < 0:
        return "MECANISMO / HIPOSTÁTICA (GH < 0) — No se resuelve en este programa"
    return "CERCHA ISOSTÁTICA (GH = 0) — Cálculo completado"


def _mensaje_no_calculado(cercha) -> str:
    if cercha.gh != 0:
        return "No calculado: La estructura NO es isostática."
    return "No calculado: Configuración geométrica inestable."


def _grafico_interactivo(cercha, resultado):
    """Gráfico Altair con zoom, desplazamiento y tooltips por barra."""
    filas = []
    for i, barra in enumerate(cercha.barras):
        a = cercha.nodo(barra.n1)
        b = cercha.nodo(barra.n2)
        if resultado is None:
            valor = None
            tipo = "Sin calcular"
        else:
            valor = float(resultado.N[i])
            if abs(valor) <= 1e-9:
                tipo = "Cero (0)"
            elif valor > 0:
                tipo = "Tracción (+)"
            else:
                tipo = "Compresión (-)"
        for orden, nodo in ((1, a), (2, b)):
            filas.append({
                "barra": barra.id,
                "Nodo_i": barra.n1,
                "Nodo_f": barra.n2,
                "x": nodo.x,
                "y": nodo.y,
                "orden": orden,
                "Tipo": tipo,
                "N": "—" if valor is None else _fmt(valor),
            })

    nodos = pd.DataFrame([
        {"Nodo": n.id, "x": n.x, "y": n.y}
        for n in cercha.nodos
    ])

    escala = alt.Scale(
        domain=["Tracción (+)", "Compresión (-)", "Cero (0)", "Sin calcular"],
        range=["#38bdf8", "#f87171", "#64748b", "#94a3b8"],
    )

    barras = (
        alt.Chart(pd.DataFrame(filas))
        .mark_line(strokeWidth=3.5, strokeCap="round")
        .encode(
            x=alt.X("x:Q", title="x"),
            y=alt.Y("y:Q", title="y"),
            detail=alt.Detail("barra:N"),
            order=alt.Order("orden:Q"),
            color=alt.Color("Tipo:N", scale=escala, title="Tipo"),
            tooltip=[
                alt.Tooltip("barra:N", title="Barra"),
                alt.Tooltip("Nodo_i:N", title="Nodo i"),
                alt.Tooltip("Nodo_f:N", title="Nodo f"),
                alt.Tooltip("N:N", title="N"),
                alt.Tooltip("Tipo:N", title="Tipo"),
            ],
        )
        .interactive()
    )

    puntos = (
        alt.Chart(nodos)
        .mark_circle(size=90, color="#f8fafc", stroke="#3b82f6", strokeWidth=2)
        .encode(
            x="x:Q",
            y="y:Q",
            tooltip=[alt.Tooltip("Nodo:N", title="Nudo"), alt.Tooltip("x:Q"), alt.Tooltip("y:Q")],
        )
    )

    etiquetas = (
        alt.Chart(nodos)
        .mark_text(dy=-12, color="#cbd5e1", fontSize=10, fontWeight="bold")
        .encode(x="x:Q", y="y:Q", text="Nodo:N")
    )

    return (
        (barras + puntos + etiquetas)
        .properties(height=430)
        .configure(background="#0b1120")
        .configure_axis(
            gridColor="#1e293b",
            domainColor="#334155",
            labelColor="#cbd5e1",
            titleColor="#94a3b8",
        )
        .configure_view(strokeWidth=0)
        .configure_legend(labelColor="#cbd5e1", titleColor="#94a3b8")
    )


def render() -> None:
    st.markdown("## ENTREGA 2 — CERCHA GENÉRICA")

    with st.container(border=True):
        card_title("📁", "Cargar archivo de entrada")
        col_upload, col_ejemplo1, col_ejemplo2, col_ejemplo3 = st.columns([2.4, 1, 1, 1], gap="medium")
        with col_upload:
            archivo = st.file_uploader(
                "Archivo cercha.txt",
                type=["txt"],
                key="cercha_uploader_smath",
                label_visibility="collapsed",
            )
        with col_ejemplo1:
            st.download_button(
                "⬇️ cercha.txt",
                data=(DATOS / "cercha.txt").read_text(encoding="utf-8"),
                file_name="cercha.txt",
                mime="text/plain",
                width="stretch",
                key="cercha_smath_download",
            )
        with col_ejemplo2:
            st.download_button(
                "⬇️ cruzada",
                data=(DATOS / "cercha_cruzada.txt").read_text(encoding="utf-8"),
                file_name="cercha_cruzada.txt",
                mime="text/plain",
                width="stretch",
                key="cercha_smath_cruzada_download",
            )
        with col_ejemplo3:
            st.download_button(
                "⬇️ hiperestática",
                data=(DATOS / "cercha_hiperestatica.txt").read_text(encoding="utf-8"),
                file_name="cercha_hiperestatica.txt",
                mime="text/plain",
                width="stretch",
                key="cercha_smath_hiperestatica_download",
            )

    if archivo is None:
        st.info("Sube un archivo `cercha.txt` compatible para comenzar.")
        return

    try:
        texto = archivo.getvalue().decode("utf-8-sig")
        cercha = parse_cercha_txt(texto)
    except UnicodeDecodeError:
        error_card("Codificación inválida", "El archivo no está codificado en UTF-8.")
        return
    except ValueError as exc:
        error_card("Contrato de datos inválido", str(exc))
        return

    # 1. DATOS DE ENTRADA
    st.markdown("### 1. DATOS DE ENTRADA DE LA CERCHA")
    st.markdown(
        'Matriz **"nodos"** (j × 7): '
        '`[ Nodo | X | Y | Fx | Fy | Apoyo_X (1/0) | Apoyo_Y (1/0) ]`'
    )
    st.dataframe(_tabla_nodos(cercha), width="stretch", hide_index=True)
    st.markdown(
        'Matriz **"barras"** (m × 3): '
        '`[ Barra | Nodo_Inicial | Nodo_Final ]`'
    )
    st.dataframe(_tabla_barras_entrada(cercha), width="stretch", hide_index=True)

    resultado = None
    estado = estado_texto(cercha)
    mensaje_no_calculado = MENSAJE_NO_ISO
    if cercha.gh == 0:
        try:
            resultado = resolver_estatica(cercha)
        except ValueError:
            resultado = None
            estado = ESTADO_IMPROPIO
            mensaje_no_calculado = MENSAJE_INESTABLE

    # 2. DIAGNÓSTICO
    st.markdown("### 2. DIAGNÓSTICO DE ISOSTATICIDAD")
    st.dataframe(
        pd.DataFrame([
            {"Parámetro": "j", "Valor": str(cercha.j)},
            {"Parámetro": "m", "Valor": str(cercha.m)},
            {"Parámetro": "r", "Valor": str(cercha.r)},
            {"Parámetro": "GH", "Valor": str(cercha.gh)},
            {"Parámetro": "Estado", "Valor": estado},
        ]),
        width="stretch",
        hide_index=True,
    )

    if cercha.gh > 0:
        st.warning(estado)
    elif cercha.gh < 0:
        st.warning(estado)
    elif resultado is None:
        st.error(estado)

    # 3. RESULTADOS
    st.markdown("### 3. RESULTADOS ESTRUCTURALES")
    if resultado is not None:
        st.markdown("**Esfuerzos Internos en Barras:**")
        st.dataframe(_tabla_barras_resultado(cercha, resultado),
                     width="stretch", hide_index=True)
        st.markdown("**Reacciones en Apoyos:**")
        st.dataframe(_tabla_reacciones(cercha, resultado),
                     width="stretch", hide_index=True)
    else:
        st.markdown("**Esfuerzos Internos en Barras:**")
        st.info(mensaje_no_calculado)
        st.markdown("**Reacciones en Apoyos:**")
        st.info(mensaje_no_calculado)

    # 4. GRÁFICO (solo si es isostática y se resolvió)
    if resultado is not None:
        st.markdown("### 4. GRÁFICO DE LA CERCHA")
        st.altair_chart(_grafico_interactivo(cercha, resultado), width="stretch")
