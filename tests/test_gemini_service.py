from pathlib import Path
from types import SimpleNamespace
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import gemini_service as g


def test_cliente_usa_api_v1beta(monkeypatch):
    """system_instruction solo funciona en v1beta; google-genai 3.x usa v1 por defecto."""
    captured = {}
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(g, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(g.genai, "Client", lambda **kwargs: captured.update(kwargs) or "cliente")

    assert g._get_client() == "cliente"
    assert captured["http_options"].api_version == "v1beta"


def test_generacion_sin_thinking_y_con_instruccion(monkeypatch):
    """Sin thinking_budget=0, gemini-2.5-flash agotaba max_output_tokens y cortaba la respuesta."""
    captured = {}

    def generate_content(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(text=" respuesta ")

    fake = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    monkeypatch.setattr(g, "_get_client", lambda: fake)

    assert g._generate("prompt", temperature=0.2) == "respuesta"
    config = captured["config"]
    assert config.thinking_config.thinking_budget == 0
    assert config.system_instruction == g.SYSTEM_INSTRUCTION
    assert config.temperature == 0.2
