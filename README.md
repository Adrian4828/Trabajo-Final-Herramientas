# Tiendas Mass - Sistema Inteligente de Gestión de Vencimientos

Sistema de gestión de inventario y control de vencimientos con prevención de mermas mediante **Streamlit**, **Google Gemini** y un **Bot de Telegram**, empaquetado con **Docker** y validado con **GitHub Actions**.

## Requisitos previos

- **Python 3.11+**
- **Node.js 20+** (para el bot de Telegram local)
- **Docker** y **Docker Compose** (opcional, para ejecución en contenedores)
- Clave de API de **Google Gemini** (`GEMINI_API_KEY`)
- Token de Bot de **Telegram** (`TELEGRAM_TOKEN`, obtenido con `@BotFather`, opcional si solo usas la app web)

## Configuración inicial

1. Clona el repositorio:
   ```bash
   git clone <URL_DEL_REPOSITORIO>
   cd "PROYECTO HT"
   ```

2. Crea tu archivo `.env` a partir de la plantilla `.env.example`:
   ```powershell
   copy .env.example .env
   ```
   Edita `.env` y completa tus credenciales:
   ```env
   GEMINI_API_KEY=tu_clave_de_gemini
   TELEGRAM_TOKEN=tu_token_de_telegram
   ```

3. Instala las dependencias de Python:
   ```bash
   pip install -r requirements.txt
   ```

## Ejecución

### Opción 1: Aplicación Web (Streamlit)
```bash
streamlit run app.py
```
Disponible en `http://localhost:8501`.

### Opción 2: Bot de Telegram (Node.js)
```bash
node bot_telegram_runner.js
```

### Opción 3: Sistema completo en Windows
Ejecuta `iniciar_sistema.bat` para iniciar el bot de Telegram y la aplicación web Streamlit al mismo tiempo.

### Opción 4: Docker Compose
```bash
docker compose up --build
```

## Pruebas

```bash
python -m py_compile app.py src/inventory.py src/gemini_service.py
node --check bot_telegram_runner.js
pytest -v
```
