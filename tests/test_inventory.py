from datetime import date
from pathlib import Path
import json
import sys
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.inventory import classify_expiry, get_summary_metrics


def test_classify_expiry_states():
    ref = date(2026, 11, 29)

    estado_vencido, _, dias_v, _ = classify_expiry("2026-11-25", reference_date=ref)
    assert estado_vencido == "Vencido"
    assert dias_v == -4

    estado_critico, _, dias_c, _ = classify_expiry("2026-12-03", reference_date=ref)
    assert estado_critico == "Crítico (0-7 días)"
    assert dias_c == 4

    estado_proximo, _, dias_p, _ = classify_expiry("2026-12-10", reference_date=ref)
    assert estado_proximo == "Próximo (8-15 días)"
    assert dias_p == 11

    estado_vigente, _, dias_ok, _ = classify_expiry("2027-01-15", reference_date=ref)
    assert estado_vigente == "Vigente (>30 días)"
    assert dias_ok > 30


def test_summary_metrics_calculation():
    df = pd.DataFrame([
        {"cantidad": 10, "estado": "Vencido", "dias_restantes": -2, "valor_total": 50.0},
        {"cantidad": 20, "estado": "Crítico (0-7 días)", "dias_restantes": 3, "valor_total": 100.0},
        {"cantidad": 15, "estado": "Vigente (>30 días)", "dias_restantes": 45, "valor_total": 75.0},
    ])
    metrics = get_summary_metrics(df)
    assert metrics["total_productos"] == 3
    assert metrics["total_unidades"] == 45
    assert metrics["vencidos"] == 1
    assert metrics["criticos"] == 1
    assert metrics["valor_en_riesgo"] == 150.0
    assert metrics["valor_total_inventario"] == 225.0


def test_productos_json_schema():
    data_path = Path(__file__).resolve().parent.parent / "data" / "productos.json"
    assert data_path.exists(), "El archivo data/productos.json debe existir"
    items = json.loads(data_path.read_text(encoding="utf-8"))
    assert isinstance(items, list)
    for item in items:
        for field in ("id", "nombre", "categoria", "cantidad", "precio_unitario", "fecha_vencimiento"):
            assert field in item