"""Aplicación principal Streamlit: Sistema de Gestión de Vencimientos - Tiendas Mass."""

from __future__ import annotations

from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from src.gemini_service import (
    analyze_expiring_products,
    answer_expiry_question,
    suggest_rotation_strategies,
)
from src.inventory import (
    CATEGORIES,
    STATUS_COLORS,
    STATUS_ORDER,
    add_product,
    delete_product,
    format_inventory_for_ai,
    get_inventory_dataframe,
    get_summary_metrics,
    update_product_quantity,
)

TELEGRAM_BOT_URL = "https://t.me/asistente211_bot"

NAV_PAGES = [
    "Panel Principal",
    "Registrar Producto",
    "Consultar Inventario",
    "Alertas y Seguimiento",
    "Análisis con IA",
]

st.set_page_config(
    page_title="Tiendas Mass | Gestión de Vencimientos",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _is_dark_theme() -> bool:
    """Detecta de forma segura si Streamlit está usando tema oscuro."""
    try:
        theme = getattr(st.context, "theme", None)
        if theme is not None:
            theme_type = getattr(theme, "type", None) or (
                theme.get("type") if isinstance(theme, dict) else None
            )
            if theme_type:
                return str(theme_type).lower() == "dark"
    except Exception:
        pass
    return False


def inject_custom_css() -> None:
    """Aplica estilos adaptables a modo claro/oscuro, menú estilo ChatGPT y botón SVG flotante."""
    is_dark = _is_dark_theme()
    chat_bg = "#161B22" if is_dark else "#FFFFFF"
    chat_header_bg = "#1F2937" if is_dark else "#F1F5F9"
    chat_text = "#F8FAFC" if is_dark else "#0F172A"
    chat_subtext = "#94A3B8" if is_dark else "#475569"
    chat_bot_bg = "#21262D" if is_dark else "#F8FAFC"
    chat_input_bg = "#0D1117" if is_dark else "#FFFFFF"
    chat_border = "#30363D" if is_dark else "#CBD5E1"

    chat_svg_data_uri = (
        "data:image/svg+xml;utf8,"
        "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
        "%3Cg id='Glyph_copy_2' fill='%23FFFFFF'%3E"
        "%3Cpath d='M60.313,29.152C60.313,13.052,47.261,0,31.16,0S2.008,13.052,2.008,29.152c0,16.1,13.052,29.152,29.152,29.152c3.138,0,6.154-0.509,8.986-1.427C44.345,63.385,56.105,64,60.398,64c1,0,1.594-0.033,1.594-0.033c-8.737-4.934-10.678-11.012-11.112-13.388C56.666,45.251,60.313,37.637,60.313,29.152z M17.454,33.819c-2.577,0-4.666-2.089-4.666-4.666c0-2.577,2.089-4.666,4.666-4.666c2.577,0,4.666,2.089,4.666,4.666C22.12,31.73,20.031,33.819,17.454,33.819z M31.16,33.819c-2.577,0-4.666-2.089-4.666-4.666c0-2.577,2.089-4.666,4.666-4.666c2.577,0,4.666,2.089,4.666,4.666C35.827,31.73,33.737,33.819,31.16,33.819z M44.869,33.819c-2.577,0-4.666-2.089-4.666-4.666c0-2.577,2.089-4.666,4.666-4.666c2.577,0,4.666,2.089,4.666,4.666C49.535,31.73,47.446,33.819,44.869,33.819z'/%3E"
        "%3C/g%3E%3C/svg%3E"
    )

    st.markdown(
        f"""
        <style>
        :root {{
            --mass-chat-bg: {chat_bg};
            --mass-chat-header-bg: {chat_header_bg};
            --mass-chat-text: {chat_text};
            --mass-chat-subtext: {chat_subtext};
            --mass-chat-bot-bg: {chat_bot_bg};
            --mass-chat-input-bg: {chat_input_bg};
            --mass-chat-border: {chat_border};
        }}

        /* Tipografía general respetando el tema activo de Streamlit (Light / Dark / System) */
        .stApp {{
            font-family: "Inter", "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
        }}

        /* Encabezado principal adaptable al tema */
        .main-header {{
            background-color: var(--secondary-background-color, var(--mass-chat-header-bg));
            padding: 1.25rem 1.6rem;
            border-radius: 10px;
            border: 1px solid color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 12%, transparent);
            border-left: 5px solid #F59E0B;
            margin-bottom: 1.25rem;
        }}
        .main-header h1 {{
            margin: 0;
            font-size: 1.45rem;
            font-weight: 700;
            color: var(--text-color, var(--mass-chat-text));
            letter-spacing: -0.01em;
        }}
        .main-header p {{
            margin: 0.3rem 0 0 0;
            color: color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 75%, transparent);
            font-size: 0.92rem;
        }}

        /* Tarjetas KPI adaptables al tema */
        .kpi-card {{
            background-color: var(--secondary-background-color, var(--mass-chat-header-bg));
            border: 1px solid color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 12%, transparent);
            border-radius: 10px;
            padding: 1rem 1.15rem;
        }}
        .kpi-label {{
            font-size: 0.76rem;
            font-weight: 600;
            color: color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 65%, transparent);
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .kpi-value {{
            font-size: 1.65rem;
            font-weight: 700;
            color: var(--text-color, var(--mass-chat-text));
            margin-top: 0.25rem;
        }}
        .kpi-sub {{
            font-size: 0.8rem;
            color: color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 65%, transparent);
            margin-top: 0.15rem;
        }}

        /* Panel lateral izquierdo: distribución vertical con Telegram anclado al final */
        section[data-testid="stSidebar"] {{
            background-color: var(--secondary-background-color, var(--mass-chat-header-bg)) !important;
            border-right: 1px solid color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 14%, transparent) !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {{
            height: 1.5rem !important;
            min-height: 1.5rem !important;
            padding-top: 0.3rem !important;
            padding-bottom: 0 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{
            display: flex !important;
            flex-direction: column !important;
            min-height: calc(100dvh - 2rem) !important;
            padding: 0.4rem 1rem 0.9rem 1rem !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] > div {{
            flex: 1 1 auto !important;
            display: flex !important;
            flex-direction: column !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {{
            flex: 1 1 auto !important;
            display: flex !important;
            flex-direction: column !important;
            gap: 0.45rem !important;
        }}
        .sidebar-brand {{
            padding: 0.15rem 0.2rem 0.75rem 0.2rem;
            margin-bottom: 0.55rem;
            border-bottom: 2px solid #F59E0B;
        }}
        .sidebar-brand-title {{
            font-family: "Georgia", "Times New Roman", serif;
            font-size: 1.38rem;
            font-weight: 700;
            letter-spacing: 0.1em;
            color: var(--text-color, var(--mass-chat-text));
            line-height: 1.15;
            margin: 0;
        }}
        .sidebar-brand-sub {{
            font-size: 0.74rem;
            font-weight: 500;
            color: color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 65%, transparent);
            text-transform: uppercase;
            letter-spacing: 0.06em;
            margin-top: 0.25rem;
        }}
        .sidebar-nav-label {{
            font-size: 0.7rem;
            font-weight: 700;
            color: color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 55%, transparent);
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin-bottom: 0.2rem;
            padding-left: 0.35rem;
        }}

        /* Menú lateral estilo ChatGPT: limpio por defecto, resaltado suave al seleccionar */
        section[data-testid="stSidebar"] .stButton {{
            margin-bottom: 0.08rem;
        }}
        section[data-testid="stSidebar"] .stButton > button {{
            width: 100%;
            min-height: 2.3rem !important;
            border-radius: 8px;
            padding: 0.48rem 0.85rem;
            justify-content: flex-start;
            text-align: left;
            font-size: 0.9rem;
            border: none !important;
            box-shadow: none !important;
            transition: background-color 0.16s ease, color 0.16s ease;
        }}
        section[data-testid="stSidebar"] .stButton > button[kind="secondary"] {{
            background-color: transparent !important;
            color: color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 82%, transparent) !important;
            font-weight: 400;
        }}
        section[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {{
            background-color: color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 8%, transparent) !important;
            color: var(--text-color, var(--mass-chat-text)) !important;
        }}
        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {{
            background-color: color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 14%, transparent) !important;
            color: var(--text-color, var(--mass-chat-text)) !important;
            font-weight: 600;
            box-shadow: inset 3px 0 0 #F59E0B !important;
        }}
        section[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {{
            background-color: color-mix(in srgb, var(--text-color, var(--mass-chat-text)) 18%, transparent) !important;
        }}

        /* Bloque inferior de Telegram siempre anclado al final del sidebar */
        .st-key-sidebar_telegram_box {{
            margin-top: auto !important;
            padding: 0.78rem 0.85rem;
            background-color: var(--mass-chat-bg);
            border: 1px solid var(--mass-chat-border);
            border-radius: 10px;
        }}
        .sidebar-telegram-title {{
            font-size: 0.71rem;
            font-weight: 700;
            color: var(--mass-chat-text);
            letter-spacing: 0.04em;
            line-height: 1.3;
            margin-bottom: 0.3rem;
        }}

        /* Adaptación moderada para pantallas con menor altura */
        @media (max-height: 720px) {{
            section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{
                padding: 0.25rem 0.9rem 0.65rem 0.9rem !important;
            }}
            section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {{
                gap: 0.25rem !important;
            }}
            .sidebar-brand {{
                padding: 0.05rem 0.2rem 0.45rem 0.2rem;
                margin-bottom: 0.3rem;
            }}
            section[data-testid="stSidebar"] .stButton > button {{
                min-height: 2rem !important;
                padding: 0.35rem 0.75rem;
            }}
            .st-key-sidebar_telegram_box {{
                padding: 0.6rem 0.75rem;
            }}
        }}

        /* Botón circular flotante del Asistente IA con SVG */
        .st-key-floating_chat_toggle {{
            position: fixed !important;
            bottom: 24px !important;
            right: 24px !important;
            width: 58px !important;
            height: 58px !important;
            z-index: 9999 !important;
        }}
        .st-key-floating_chat_toggle button {{
            width: 58px !important;
            height: 58px !important;
            min-height: 58px !important;
            border-radius: 50% !important;
            background-color: #0F172A !important;
            background-image: url("{chat_svg_data_uri}") !important;
            background-repeat: no-repeat !important;
            background-position: center center !important;
            background-size: 28px 28px !important;
            border: 2px solid #F59E0B !important;
            box-shadow: 0 6px 18px rgba(0, 0, 0, 0.25) !important;
            padding: 0 !important;
            transition: transform 0.16s ease, background-color 0.16s ease, box-shadow 0.16s ease;
        }}
        .st-key-floating_chat_toggle button:hover {{
            background-color: #1E293B !important;
            transform: translateY(-2px);
            box-shadow: 0 8px 22px rgba(0, 0, 0, 0.32) !important;
        }}

        /* Ventana flotante de chat con fondo 100% sólido y adaptable al tema */
        .st-key-floating_chat_panel {{
            position: fixed !important;
            bottom: 94px !important;
            right: 24px !important;
            width: 390px !important;
            max-width: calc(100vw - 32px) !important;
            z-index: 9998 !important;
            background-color: var(--mass-chat-bg) !important;
            opacity: 1 !important;
            border: 1px solid var(--mass-chat-border) !important;
            border-radius: 14px !important;
            padding: 0 !important;
            overflow: hidden !important;
            box-shadow: 0 16px 40px rgba(0, 0, 0, 0.28) !important;
        }}
        .st-key-floating_chat_panel > div {{
            background-color: var(--mass-chat-bg) !important;
            gap: 0.4rem !important;
        }}
        .st-key-floating_chat_header {{
            background-color: var(--mass-chat-header-bg) !important;
            border-bottom: 1px solid var(--mass-chat-border) !important;
            padding: 0.75rem 0.95rem 0.65rem 0.95rem !important;
        }}
        .st-key-floating_chat_body {{
            background-color: var(--mass-chat-bg) !important;
            padding: 0.45rem 0.85rem 0.85rem 0.85rem !important;
        }}
        .st-key-floating_chat_panel [data-testid="stForm"] {{
            background-color: var(--mass-chat-bg) !important;
            border: none !important;
            padding: 0.25rem 0 0 0 !important;
        }}
        .st-key-floating_chat_panel input {{
            background-color: var(--mass-chat-input-bg) !important;
            color: var(--mass-chat-text) !important;
            border: 1px solid var(--mass-chat-border) !important;
            border-radius: 8px !important;
        }}
        .st-key-floating_chat_panel [data-testid="stFormSubmitButton"] button {{
            background-color: #0F172A !important;
            color: #FFFFFF !important;
            border: 1px solid #F59E0B !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
        }}
        .st-key-floating_chat_panel [data-testid="stFormSubmitButton"] button:hover {{
            background-color: #1E293B !important;
        }}
        .chat-header-title {{
            font-size: 0.98rem;
            font-weight: 700;
            color: var(--mass-chat-text);
            margin: 0;
        }}
        .chat-header-sub {{
            font-size: 0.75rem;
            color: var(--mass-chat-subtext);
            margin: 0.1rem 0 0 0;
        }}
        .chat-msg-user {{
            background-color: #0F172A;
            color: #F8FAFC;
            border: 1px solid #1E293B;
            padding: 0.55rem 0.8rem;
            border-radius: 10px 10px 2px 10px;
            margin: 0.35rem 0 0.35rem 2.2rem;
            font-size: 0.86rem;
            line-height: 1.4;
        }}
        .chat-msg-bot {{
            background-color: var(--mass-chat-bot-bg);
            color: var(--mass-chat-text);
            border: 1px solid var(--mass-chat-border);
            padding: 0.6rem 0.8rem;
            border-radius: 10px 10px 10px 2px;
            margin: 0.35rem 1.2rem 0.35rem 0;
            font-size: 0.86rem;
            line-height: 1.45;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_status_column(val: str) -> str:
    """Devuelve estilo CSS de color diferenciado según el estado de vencimiento."""
    color = STATUS_COLORS.get(val, "#64748B")
    return f"background-color: {color}1A; color: {color}; font-weight: 600;"


def format_display_table(df: pd.DataFrame) -> pd.DataFrame:
    """Prepara las columnas legibles para mostrar en tablas de Streamlit."""
    cols = [
        "id",
        "nombre",
        "categoria",
        "cantidad",
        "precio_unitario",
        "valor_total",
        "fecha_vencimiento",
        "dias_restantes",
        "estado",
        "prioridad",
        "lote",
        "tienda",
    ]
    return df[cols].rename(
        columns={
            "id": "ID",
            "nombre": "Producto",
            "categoria": "Categoría",
            "cantidad": "Stock",
            "precio_unitario": "Precio (S/)",
            "valor_total": "Valor Total (S/)",
            "fecha_vencimiento": "Vencimiento",
            "dias_restantes": "Días Rest.",
            "estado": "Estado",
            "prioridad": "Prioridad / Acción",
            "lote": "Lote",
            "tienda": "Ubicación",
        }
    )


def render_header() -> None:
    st.markdown(
        """
        <div class="main-header">
            <h1>Sistema de Gestión de Vencimientos — Tiendas Mass</h1>
            <p>Control centralizado de inventario, seguimiento preventivo de fechas de vencimiento y análisis con inteligencia artificial.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_dashboard(df: pd.DataFrame, metrics: dict) -> None:
    st.subheader("Panel Principal de Vencimientos")

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.markdown(
            f"""<div class="kpi-card">
                <div class="kpi-label">Productos Registrados</div>
                <div class="kpi-value">{metrics['total_productos']}</div>
                <div class="kpi-sub">{metrics['total_unidades']} unidades totales</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""<div class="kpi-card" style="border-top: 3px solid #EF4444;">
                <div class="kpi-label">Vencidos</div>
                <div class="kpi-value" style="color:#EF4444;">{metrics['vencidos']}</div>
                <div class="kpi-sub">Retiro inmediato</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"""<div class="kpi-card" style="border-top: 3px solid #F97316;">
                <div class="kpi-label">Críticos (0-7 días)</div>
                <div class="kpi-value" style="color:#F97316;">{metrics['criticos']}</div>
                <div class="kpi-sub">Liquidación urgente</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""<div class="kpi-card" style="border-top: 3px solid #EAB308;">
                <div class="kpi-label">Próximos (8-15 días)</div>
                <div class="kpi-value" style="color:#D97706;">{metrics['proximos']}</div>
                <div class="kpi-sub">Promoción / FEFO</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with c5:
        st.markdown(
            f"""<div class="kpi-card" style="border-top: 3px solid #0F172A;">
                <div class="kpi-label">Valor en Riesgo (≤15d)</div>
                <div class="kpi-value">S/ {metrics['valor_en_riesgo']:,.2f}</div>
                <div class="kpi-sub">De S/ {metrics['valor_total_inventario']:,.2f} total</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.write("")

    urgent_count = metrics["vencidos"] + metrics["criticos"]
    if urgent_count > 0:
        st.error(
            f"Atención prioritaria: existen {metrics['vencidos']} producto(s) vencido(s) y "
            f"{metrics['criticos']} producto(s) en estado crítico (0-7 días) que requieren acción inmediata."
        )
    elif metrics["proximos"] > 0:
        st.warning(
            f"Seguimiento preventivo: hay {metrics['proximos']} producto(s) con vencimiento entre 8 y 15 días."
        )
    else:
        st.success("Todo el inventario se encuentra fuera de la zona de riesgo inmediato.")

    if df.empty:
        st.info("No hay productos registrados. Dirígete a Registrar Producto para agregar el primer lote.")
        return

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("#### Distribución por Estado de Vencimiento")
        status_counts = (
            df.groupby("estado", as_index=False)
            .agg(productos=("id", "count"), unidades=("cantidad", "sum"))
        )
        status_counts["orden"] = status_counts["estado"].map(STATUS_ORDER)
        status_counts = status_counts.sort_values("orden")

        color_scale = alt.Scale(
            domain=list(STATUS_COLORS.keys()),
            range=list(STATUS_COLORS.values()),
        )
        bar_status = (
            alt.Chart(status_counts)
            .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
            .encode(
                x=alt.X("estado:N", sort=list(STATUS_ORDER.keys()), title="Estado"),
                y=alt.Y("productos:Q", title="Cantidad de Productos"),
                color=alt.Color("estado:N", scale=color_scale, legend=None),
                tooltip=["estado", "productos", "unidades"],
            )
            .properties(height=300)
        )
        st.altair_chart(bar_status, width="stretch")

    with chart_col2:
        st.markdown("#### Valor Económico en Riesgo (≤15 días) por Categoría")
        risk_df = df[df["dias_restantes"] <= 15]
        if risk_df.empty:
            st.info("Sin productos en riesgo (≤15 días) para graficar.")
        else:
            cat_risk = (
                risk_df.groupby("categoria", as_index=False)["valor_total"]
                .sum()
                .sort_values("valor_total", ascending=False)
            )
            bar_cat = (
                alt.Chart(cat_risk)
                .mark_bar(cornerRadiusTopRight=5, cornerRadiusBottomRight=5, color="#F59E0B")
                .encode(
                    x=alt.X("valor_total:Q", title="Valor en Riesgo (S/)"),
                    y=alt.Y("categoria:N", sort="-x", title="Categoría"),
                    tooltip=["categoria", alt.Tooltip("valor_total:Q", format=",.2f", title="Valor S/")],
                )
                .properties(height=300)
            )
            st.altair_chart(bar_cat, width="stretch")

    st.markdown("#### Productos que Requieren Atención Inmediata (≤15 días)")
    priority_df = df[df["dias_restantes"] <= 15]
    if priority_df.empty:
        st.success("No hay productos vencidos ni próximos a vencer en los próximos 15 días.")
    else:
        display_df = format_display_table(priority_df)
        styled = display_df.style.map(style_status_column, subset=["Estado"]).format(
            {"Precio (S/)": "S/ {:.2f}", "Valor Total (S/)": "S/ {:.2f}"}
        )
        st.dataframe(styled, width="stretch", hide_index=True)


def render_register_page() -> None:
    st.subheader("Registrar Nuevo Producto")
    st.write("Ingresa los datos del lote para centralizar su fecha de vencimiento en el inventario compartido.")

    with st.form("register_product_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            nombre = st.text_input("Nombre del producto *", placeholder="Ej: Leche Evaporada Gloria 400g")
            categoria = st.selectbox("Categoría *", CATEGORIES)
            cantidad = st.number_input("Cantidad disponible (unidades) *", min_value=1, step=1, value=12)
            precio_unitario = st.number_input("Precio unitario (S/) *", min_value=0.10, step=0.10, value=4.50, format="%.2f")
        with col2:
            fecha_vencimiento = st.date_input(
                "Fecha de vencimiento *",
                value=date.today() + timedelta(days=10),
            )
            codigo_barras = st.text_input("Código de barras / SKU", placeholder="Ej: 7750105001012")
            lote = st.text_input("Código de lote", placeholder="Ej: LOT-LAC-2611A")
            tienda = st.text_input("Tienda / Pasillo", value="Mass Lima Centro - Pasillo 1")

        submitted = st.form_submit_button("Guardar Producto en Inventario", type="primary")
        if submitted:
            if not nombre.strip():
                st.error("El nombre del producto es obligatorio.")
            else:
                created = add_product(
                    nombre=nombre,
                    categoria=categoria,
                    cantidad=int(cantidad),
                    precio_unitario=float(precio_unitario),
                    fecha_vencimiento=fecha_vencimiento,
                    codigo_barras=codigo_barras,
                    lote=lote,
                    tienda=tienda,
                )
                st.success(
                    f"Producto {created['nombre']} registrado correctamente con ID {created['id']} "
                    f"(vencimiento: {created['fecha_vencimiento']})."
                )


def render_consult_page(df: pd.DataFrame) -> None:
    st.subheader("Consultar y Gestionar Productos Registrados")

    if df.empty:
        st.info("No hay productos registrados todavía.")
        return

    f1, f2, f3 = st.columns([2, 1.2, 1.2])
    with f1:
        search = st.text_input("Buscar por nombre, ID, código o lote", placeholder="Ej: Yogurt, MASS-001, LOT-...")
    with f2:
        cat_filter = st.multiselect("Filtrar por categoría", options=sorted(df["categoria"].unique()))
    with f3:
        status_filter = st.multiselect("Filtrar por estado", options=list(STATUS_ORDER.keys()))

    filtered = df.copy()
    if search.strip():
        q = search.strip().lower()
        mask = (
            filtered["nombre"].str.lower().str.contains(q, na=False)
            | filtered["id"].str.lower().str.contains(q, na=False)
            | filtered["codigo_barras"].str.lower().str.contains(q, na=False)
            | filtered["lote"].str.lower().str.contains(q, na=False)
        )
        filtered = filtered[mask]
    if cat_filter:
        filtered = filtered[filtered["categoria"].isin(cat_filter)]
    if status_filter:
        filtered = filtered[filtered["estado"].isin(status_filter)]

    st.caption(f"Mostrando {len(filtered)} de {len(df)} productos registrados.")
    display_df = format_display_table(filtered)
    styled = display_df.style.map(style_status_column, subset=["Estado"]).format(
        {"Precio (S/)": "S/ {:.2f}", "Valor Total (S/)": "S/ {:.2f}"}
    )
    st.dataframe(styled, width="stretch", hide_index=True)

    csv_bytes = display_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Exportar consulta a CSV",
        data=csv_bytes,
        file_name="inventario_vencimientos_mass.csv",
        mime="text/csv",
    )

    st.divider()
    st.markdown("#### Actualizar Stock o Eliminar Registro")
    action_col1, action_col2 = st.columns(2)
    product_options = {
        f"{row['id']} — {row['nombre']} (Stock: {row['cantidad']})": row["id"]
        for _, row in df.iterrows()
    }

    with action_col1:
        selected_label = st.selectbox("Selecciona un producto", list(product_options.keys()))
        selected_id = product_options[selected_label]
        current_qty = int(df.loc[df["id"] == selected_id, "cantidad"].iloc[0])
        new_qty = st.number_input("Nuevo stock disponible", min_value=0, value=current_qty, step=1)
        if st.button("Actualizar Stock"):
            if update_product_quantity(selected_id, int(new_qty)):
                st.success(f"Stock actualizado a {int(new_qty)} unidades para {selected_id}.")
                st.rerun()

    with action_col2:
        st.write("")
        st.write("")
        st.warning("Utiliza esta opción únicamente si el lote fue retirado definitivamente o registrado por error.")
        if st.button("Eliminar Producto Seleccionado", type="secondary"):
            if delete_product(selected_id):
                st.success(f"Producto {selected_id} eliminado del inventario.")
                st.rerun()


def render_alerts_page(df: pd.DataFrame) -> None:
    st.subheader("Centro de Alertas y Seguimiento de Vencimientos")

    if df.empty:
        st.info("No hay productos registrados para evaluar alertas.")
        return

    vencidos = df[df["estado"] == "Vencido"]
    criticos = df[df["estado"] == "Crítico (0-7 días)"]
    proximos = df[df["estado"] == "Próximo (8-15 días)"]

    tab1, tab2, tab3 = st.tabs(
        [
            f"Vencidos ({len(vencidos)})",
            f"Críticos 0-7 días ({len(criticos)})",
            f"Próximos 8-15 días ({len(proximos)})",
        ]
    )

    with tab1:
        if vencidos.empty:
            st.success("No hay productos vencidos.")
        else:
            st.error("Retirar inmediatamente de góndola y registrar merma según el protocolo de Tiendas Mass.")
            st.dataframe(format_display_table(vencidos), width="stretch", hide_index=True)

    with tab2:
        if criticos.empty:
            st.success("No hay productos en estado crítico (0-7 días).")
        else:
            st.warning("Aplicar descuento de liquidación rápida (30% - 50%) o exhibición prioritaria en zona de cajas.")
            st.dataframe(format_display_table(criticos), width="stretch", hide_index=True)

    with tab3:
        if proximos.empty:
            st.success("No hay productos próximos a vencer entre 8 y 15 días.")
        else:
            st.info("Priorizar rotación FEFO (primero en vencer, primero en salir) y evaluar combos promocionales.")
            st.dataframe(format_display_table(proximos), width="stretch", hide_index=True)


def render_ai_page(df: pd.DataFrame, metrics: dict) -> None:
    st.subheader("Análisis y Recomendaciones con Inteligencia Artificial")

    inventory_text = format_inventory_for_ai(df)

    tab_exec, tab_rot = st.tabs(
        [
            "Diagnóstico y Plan Preventivo",
            "Estrategias de Rotación",
        ]
    )

    with tab_exec:
        st.write(
            "Genera un diagnóstico ejecutivo analizando los productos vencidos, críticos y próximos a vencer, "
            "junto con un plan de acción preventivo para las próximas 48 horas."
        )
        if st.button("Analizar Productos Próximos a Vencer", type="primary"):
            with st.spinner("Generando análisis preventivo..."):
                try:
                    result = analyze_expiring_products(inventory_text, metrics)
                    st.session_state["ai_exec_report"] = result
                except Exception as exc:
                    st.error(f"No se pudo completar el análisis con Gemini: {exc}")

        if "ai_exec_report" in st.session_state:
            st.markdown(st.session_state["ai_exec_report"])

    with tab_rot:
        cat_choice = st.selectbox("Selecciona una categoría para optimizar rotación", ["Todas"] + CATEGORIES)
        if st.button("Generar Estrategias de Rotación", type="primary"):
            with st.spinner("Diseñando recomendaciones comerciales..."):
                try:
                    subset_df = df if cat_choice == "Todas" else df[df["categoria"] == cat_choice]
                    subset_text = format_inventory_for_ai(subset_df)
                    result = suggest_rotation_strategies(subset_text, category=cat_choice)
                    st.session_state["ai_rotation_report"] = result
                except Exception as exc:
                    st.error(f"No se pudo generar la estrategia con Gemini: {exc}")

        if "ai_rotation_report" in st.session_state:
            st.markdown(st.session_state["ai_rotation_report"])


def render_floating_ai_chat(df: pd.DataFrame) -> None:
    """Renderiza el botón circular flotante y la ventana de chat persistente con Gemini."""
    if "chat_open" not in st.session_state:
        st.session_state["chat_open"] = False
    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = [
            {
                "role": "assistant",
                "content": (
                    "Hola. Estoy conectado al inventario actual de Tiendas Mass. "
                    "Puedes consultarme sobre productos próximos a vencer, promociones o reducción de mermas."
                ),
            }
        ]

    with st.container(key="floating_chat_toggle"):
        if st.button("", key="floating_chat_btn", help="Consultar asistente"):
            st.session_state["chat_open"] = not st.session_state["chat_open"]
            st.rerun()

    if not st.session_state["chat_open"]:
        return

    with st.container(key="floating_chat_panel"):
        with st.container(key="floating_chat_header"):
            head_col1, head_col2 = st.columns([3.2, 1])
            with head_col1:
                st.markdown('<div class="chat-header-title">Asistente IA</div>', unsafe_allow_html=True)
                st.markdown(
                    '<div class="chat-header-sub">Consultas sobre vencimientos e inventario</div>',
                    unsafe_allow_html=True,
                )
            with head_col2:
                if st.button("Cerrar", key="close_floating_chat", width="stretch"):
                    st.session_state["chat_open"] = False
                    st.rerun()

        with st.container(key="floating_chat_body"):
            messages_box = st.container(height=255)
            with messages_box:
                for msg in st.session_state["chat_history"]:
                    if msg["role"] == "user":
                        st.markdown(
                            f'<div class="chat-msg-user">{msg["content"]}</div>',
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            f'<div class="chat-msg-bot">{msg["content"]}</div>',
                            unsafe_allow_html=True,
                        )

            with st.form("floating_chat_form", clear_on_submit=True):
                q_col, btn_col = st.columns([3.2, 1.1])
                with q_col:
                    user_query = st.text_input(
                        "Consulta",
                        placeholder="Escribe tu consulta...",
                        label_visibility="collapsed",
                    )
                with btn_col:
                    submitted = st.form_submit_button("Enviar", type="primary", width="stretch")

        if submitted and user_query.strip():
            clean_query = user_query.strip()
            prior_history = list(st.session_state["chat_history"])
            st.session_state["chat_history"].append({"role": "user", "content": clean_query})

            inventory_text = format_inventory_for_ai(df)
            try:
                reply = answer_expiry_question(
                    clean_query,
                    inventory_text,
                    chat_history=prior_history,
                )
            except Exception as exc:
                reply = f"No se pudo obtener respuesta en este momento: {exc}"

            st.session_state["chat_history"].append({"role": "assistant", "content": reply})
            st.rerun()


def main() -> None:
    inject_custom_css()
    render_header()

    if "current_page" not in st.session_state or st.session_state["current_page"] not in NAV_PAGES:
        st.session_state["current_page"] = NAV_PAGES[0]

    df = get_inventory_dataframe()
    metrics = get_summary_metrics(df)

    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <div class="sidebar-brand-title">TIENDAS MASS</div>
                <div class="sidebar-brand-sub">Gestión de Vencimientos</div>
            </div>
            <div class="sidebar-nav-label">Menú Principal</div>
            """,
            unsafe_allow_html=True,
        )

        for page_name in NAV_PAGES:
            is_selected = st.session_state["current_page"] == page_name
            if st.button(
                page_name,
                key=f"nav_{page_name}",
                type="primary" if is_selected else "secondary",
                width="stretch",
            ):
                st.session_state["current_page"] = page_name
                st.rerun()

        with st.container(key="sidebar_telegram_box"):
            st.markdown(
                '<div class="sidebar-telegram-title">COMUNÍQUESE CON EL BOT DE TELEGRAM</div>',
                unsafe_allow_html=True,
            )
            st.link_button(
                "Abrir Telegram",
                TELEGRAM_BOT_URL,
                width="stretch",
            )

    current_page = st.session_state["current_page"]
    if current_page == "Panel Principal":
        render_dashboard(df, metrics)
    elif current_page == "Registrar Producto":
        render_register_page()
    elif current_page == "Consultar Inventario":
        render_consult_page(df)
    elif current_page == "Alertas y Seguimiento":
        render_alerts_page(df)
    elif current_page == "Análisis con IA":
        render_ai_page(df, metrics)

    render_floating_ai_chat(df)


if __name__ == "__main__":
    main()
