"""Integración con Google Gemini API para análisis de vencimientos y prevención de mermas."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_NAME = "gemini-2.5-flash"

SYSTEM_INSTRUCTION = (
    "Eres un especialista senior en gestión de inventarios retail y prevención de mermas "
    "para Tiendas Mass (Supermercados Peruanos S.A., formato hard discount en Perú). "
    "Respondes en español claro, estructurado y accionable, usando montos en Soles (S/) "
    "y priorizando la metodología FEFO (First Expired, First Out), promociones rápidas, "
    "exhibición en cabecera/caja y redistribución entre tiendas. "
    "Básate estrictamente en los datos reales del inventario proporcionado; no inventes productos ni cifras."
)


def _get_client() -> genai.Client:
    """Obtiene un cliente de Google Gemini leyendo GEMINI_API_KEY desde el entorno."""
    load_dotenv(BASE_DIR / ".env")
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "No se encontró la variable de entorno GEMINI_API_KEY. "
            "Configúrala en el archivo .env o en las variables de entorno del sistema."
        )
    # system_instruction solo está disponible en v1beta; desde google-genai 3.x el SDK usa v1 por defecto.
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta"))


def is_gemini_configured() -> bool:
    """Verifica si GEMINI_API_KEY está configurada en el entorno."""
    load_dotenv(BASE_DIR / ".env")
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def _generate(prompt: str, temperature: float = 0.25) -> str:
    """Ejecuta una generación de contenido con Gemini 2.5 Flash."""
    client = _get_client()
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=temperature,
            max_output_tokens=1600,
            # Sin "thinking": en gemini-2.5-flash consumía casi todo max_output_tokens y cortaba la respuesta.
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    )
    return (response.text or "").strip()


def analyze_expiring_products(inventory_text: str, metrics: dict) -> str:
    """Analiza los productos próximos a vencer y genera un plan preventivo de mermas."""
    prompt = f"""
Analiza el estado actual del inventario de Tiendas Mass y elabora un reporte ejecutivo de prevención de mermas.

RESUMEN DE INDICADORES:
- Total de productos registrados: {metrics.get('total_productos', 0)}
- Total de unidades en stock: {metrics.get('total_unidades', 0)}
- Productos vencidos: {metrics.get('vencidos', 0)}
- Productos en estado Crítico (0-7 días): {metrics.get('criticos', 0)}
- Productos Próximos a vencer (8-15 días): {metrics.get('proximos', 0)}
- Valor económico en riesgo (<=15 días): S/ {metrics.get('valor_en_riesgo', 0.0):.2f}

INVENTARIO ACTUAL:
{inventory_text}

Entrega tu análisis con exactamente estas 4 secciones en Markdown:
1. **Diagnóstico Rápido de Riesgo**: Evaluación breve de la situación actual y el impacto económico potencial en S/.
2. **Productos de Atención Prioritaria (Top Urgentes)**: Lista ordenada de los productos que requieren acción inmediata (vencidos para retiro y críticos para liquidación), indicando stock, días restantes y valor en riesgo.
3. **Plan de Acción Preventivo (Próximas 48 horas)**: Acciones concretas para jefe y personal de tienda (descuentos escalonados, combos en caja, señalética "Precio Mass / Liquidación", retiro de vencidos).
4. **Recomendaciones para Mejorar la Rotación**: Sugerencias de reposición, FEFO y ajuste de pedidos a logística/abastecimiento.
"""
    return _generate(prompt, temperature=0.2)


def suggest_rotation_strategies(inventory_text: str, category: str = "Todas") -> str:
    """Genera estrategias específicas de rotación y promociones para una categoría o todo el inventario."""
    prompt = f"""
Como especialista en formato hard discount (Tiendas Mass), diseña estrategias comerciales y operativas
para acelerar la rotación de inventario y reducir mermas, enfocándote en la categoría: **{category}**.

DATOS DEL INVENTARIO:
{inventory_text}

Incluye:
- **Promociones tácticas recomendadas** (2x1, descuentos por volumen, combos complementarios entre categorías del inventario).
- **Ubicación estratégica en tienda** (cabeceras, zona de cajas, exhibición FEFO).
- **Criterios de alerta para reposición futura** dirigidos al área de logística y abastecimiento.
Sé específico con los nombres reales de los productos presentes en el inventario.
"""
    return _generate(prompt, temperature=0.3)


def answer_expiry_question(
    question: str,
    inventory_text: str,
    chat_history: list[dict[str, str]] | None = None,
) -> str:
    """Responde una consulta puntual del usuario basándose en el inventario registrado y el historial."""
    history_block = ""
    if chat_history:
        recent = chat_history[-6:]
        formatted = []
        for msg in recent:
            role_label = "Usuario" if msg.get("role") == "user" else "Asistente IA"
            formatted.append(f"{role_label}: {msg.get('content', '')}")
        history_block = "\nHISTORIAL RECIENTE DE CONVERSACIÓN:\n" + "\n".join(formatted) + "\n"

    prompt = f"""
Un colaborador de Tiendas Mass realiza la siguiente consulta sobre la gestión de vencimientos e inventario:
{history_block}
CONSULTA ACTUAL: "{question}"

INVENTARIO ACTUAL REGISTRADO:
{inventory_text}

Responde de forma clara, directa y práctica, citando los productos, cantidades, fechas de vencimiento
y valores en S/ del inventario cuando sea relevante. Si la consulta pide algo que no está en los datos,
indícalo con transparencia sin inventar cifras.
"""
    return _generate(prompt, temperature=0.25)
