"""Módulo de gestión de inventario y seguimiento de vencimientos para Tiendas Mass."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "productos.json"

CATEGORIES = [
    "Abarrotes",
    "Lácteos",
    "Bebidas",
    "Alimentos",
    "Embutidos",
    "Limpieza",
    "Cuidado Personal",
]

STATUS_ORDER = {
    "Vencido": 0,
    "Crítico (0-7 días)": 1,
    "Próximo (8-15 días)": 2,
    "Preventivo (16-30 días)": 3,
    "Vigente (>30 días)": 4,
}

STATUS_COLORS = {
    "Vencido": "#EF4444",
    "Crítico (0-7 días)": "#F97316",
    "Próximo (8-15 días)": "#EAB308",
    "Preventivo (16-30 días)": "#3B82F6",
    "Vigente (>30 días)": "#22C55E",
}


def ensure_data_file() -> None:
    """Garantiza que exista el archivo JSON compartido de productos."""
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        DATA_FILE.write_text("[]", encoding="utf-8")


def load_products() -> list[dict[str, Any]]:
    """Carga la lista de productos desde el archivo JSON compartido."""
    ensure_data_file()
    raw = DATA_FILE.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    data = json.loads(raw)
    return data if isinstance(data, list) else []


def save_products(products: list[dict[str, Any]]) -> None:
    """Guarda la lista de productos en el archivo JSON compartido."""
    ensure_data_file()
    DATA_FILE.write_text(
        json.dumps(products, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def generate_next_id(products: list[dict[str, Any]]) -> str:
    """Genera el siguiente identificador único tipo MASS-XXX."""
    max_num = 0
    for item in products:
        pid = str(item.get("id", ""))
        if pid.startswith("MASS-"):
            suffix = pid.split("-", 1)[1]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"MASS-{max_num + 1:03d}"


def add_product(
    nombre: str,
    categoria: str,
    cantidad: int,
    precio_unitario: float,
    fecha_vencimiento: date | str,
    codigo_barras: str = "",
    lote: str = "",
    tienda: str = "Mass Lima Centro",
) -> dict[str, Any]:
    """Registra un nuevo producto en el inventario compartido."""
    products = load_products()
    expiry_str = (
        fecha_vencimiento.isoformat()
        if isinstance(fecha_vencimiento, date)
        else str(fecha_vencimiento)
    )
    new_item = {
        "id": generate_next_id(products),
        "codigo_barras": codigo_barras.strip() or "SIN-SKU",
        "nombre": nombre.strip(),
        "categoria": categoria.strip(),
        "cantidad": int(cantidad),
        "precio_unitario": round(float(precio_unitario), 2),
        "fecha_vencimiento": expiry_str,
        "lote": lote.strip() or "LOT-GENERAL",
        "tienda": tienda.strip() or "Mass Lima Centro",
        "fecha_registro": datetime.now().isoformat(timespec="seconds"),
    }
    products.append(new_item)
    save_products(products)
    return new_item


def update_product_quantity(product_id: str, new_quantity: int) -> bool:
    """Actualiza el stock disponible de un producto existente."""
    products = load_products()
    for item in products:
        if item.get("id") == product_id:
            item["cantidad"] = max(0, int(new_quantity))
            save_products(products)
            return True
    return False


def delete_product(product_id: str) -> bool:
    """Elimina un producto del inventario por su ID."""
    products = load_products()
    filtered = [item for item in products if item.get("id") != product_id]
    if len(filtered) == len(products):
        return False
    save_products(filtered)
    return True


def classify_expiry(
    fecha_vencimiento: str | date,
    reference_date: date | None = None,
) -> tuple[str, str, int, str]:
    """Clasifica un producto según los días restantes para su vencimiento."""
    ref = reference_date or date.today()
    exp_date = (
        fecha_vencimiento
        if isinstance(fecha_vencimiento, date)
        else date.fromisoformat(str(fecha_vencimiento))
    )
    days_left = (exp_date - ref).days

    if days_left < 0:
        return "Vencido", "Alta - Retirar de góndola", days_left, STATUS_COLORS["Vencido"]
    if days_left <= 7:
        return "Crítico (0-7 días)", "Alta - Liquidar urgente", days_left, STATUS_COLORS["Crítico (0-7 días)"]
    if days_left <= 15:
        return "Próximo (8-15 días)", "Media - Promoción / FEFO", days_left, STATUS_COLORS["Próximo (8-15 días)"]
    if days_left <= 30:
        return "Preventivo (16-30 días)", "Baja - Monitorear rotación", days_left, STATUS_COLORS["Preventivo (16-30 días)"]
    return "Vigente (>30 días)", "Normal", days_left, STATUS_COLORS["Vigente (>30 días)"]


def get_inventory_dataframe(reference_date: date | None = None) -> pd.DataFrame:
    """Devuelve un DataFrame enriquecido y ordenado por urgencia de vencimiento."""
    products = load_products()
    if not products:
        return pd.DataFrame(
            columns=[
                "id",
                "codigo_barras",
                "nombre",
                "categoria",
                "cantidad",
                "precio_unitario",
                "fecha_vencimiento",
                "lote",
                "tienda",
                "dias_restantes",
                "estado",
                "prioridad",
                "color",
                "valor_total",
                "orden_estado",
            ]
        )

    rows = []
    for item in products:
        estado, prioridad, dias_restantes, color = classify_expiry(
            item["fecha_vencimiento"], reference_date=reference_date
        )
        cantidad = int(item.get("cantidad", 0))
        precio = float(item.get("precio_unitario", 0.0))
        rows.append(
            {
                **item,
                "dias_restantes": dias_restantes,
                "estado": estado,
                "prioridad": prioridad,
                "color": color,
                "valor_total": round(cantidad * precio, 2),
                "orden_estado": STATUS_ORDER.get(estado, 99),
            }
        )

    df = pd.DataFrame(rows)
    df = df.sort_values(by=["dias_restantes", "valor_total"], ascending=[True, False]).reset_index(drop=True)
    return df


def get_summary_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Calcula indicadores clave para el dashboard principal."""
    if df.empty:
        return {
            "total_productos": 0,
            "total_unidades": 0,
            "vencidos": 0,
            "criticos": 0,
            "proximos": 0,
            "preventivos": 0,
            "vigentes": 0,
            "valor_en_riesgo": 0.0,
            "valor_total_inventario": 0.0,
        }

    en_riesgo = df[df["dias_restantes"] <= 15]
    return {
        "total_productos": int(len(df)),
        "total_unidades": int(df["cantidad"].sum()),
        "vencidos": int((df["estado"] == "Vencido").sum()),
        "criticos": int((df["estado"] == "Crítico (0-7 días)").sum()),
        "proximos": int((df["estado"] == "Próximo (8-15 días)").sum()),
        "preventivos": int((df["estado"] == "Preventivo (16-30 días)").sum()),
        "vigentes": int((df["estado"] == "Vigente (>30 días)").sum()),
        "valor_en_riesgo": round(float(en_riesgo["valor_total"].sum()), 2),
        "valor_total_inventario": round(float(df["valor_total"].sum()), 2),
    }


def format_inventory_for_ai(df: pd.DataFrame, max_rows: int = 35) -> str:
    """Formatea el inventario actual en texto estructurado para prompts de Gemini."""
    if df.empty:
        return "No hay productos registrados en el inventario."

    subset = df.head(max_rows)
    lines = [
        "ID | Producto | Categoría | Stock | Precio (S/) | Valor (S/) | Vencimiento | Días Restantes | Estado | Lote | Ubicación"
    ]
    for _, row in subset.iterrows():
        lines.append(
            f"{row['id']} | {row['nombre']} | {row['categoria']} | {row['cantidad']} u. | "
            f"S/ {row['precio_unitario']:.2f} | S/ {row['valor_total']:.2f} | "
            f"{row['fecha_vencimiento']} | {row['dias_restantes']} días | {row['estado']} | "
            f"{row['lote']} | {row['tienda']}"
        )
    return "\n".join(lines)
