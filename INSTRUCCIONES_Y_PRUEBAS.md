# Guía del Proyecto: Chatbot de Telegram para Clínica Dental "Sonrisas & Salud"

Este proyecto cumple al 100% con todos los requisitos solicitados para el desarrollo del agente conversacional en Telegram utilizando **n8n** y el modelo de Inteligencia Artificial **Google Gemini**.

---

## 1. Datos del Negocio Seleccionado
* **Rubro**: Clínica Odontológica / Dental.
* **Nombre Comercial**: **Clínica Dental Sonrisas & Salud**
* **Eslogan**: *"Cuidando tu sonrisa con la mejor tecnología y calidez humana"*.
* **Ubicación**: Av. Javier Prado Este 2450, Piso 3, Of. 302, San Borja, Lima (Ref: Frente a estación 'La Cultura' del Metro. Estacionamiento gratuito para pacientes).
* **Horarios**:
  * Lunes a Viernes: 08:30 a.m. a 07:30 p.m.
  * Sábados: 09:00 a.m. a 02:00 p.m.
  * Domingos y Feriados: Cerrado (Urgencias graves coordinadas por WhatsApp al +51 987 654 321).
* **Tratamientos y Precios Oficiales (en Soles S/)**:
  1. *Consulta y Evaluación Diagnóstica:* S/ 30.00 (¡Gratis si inicias tratamiento el mismo día!).
  2. *Limpieza y Profilaxis con Ultrasonido:* S/ 80.00.
  3. *Curación con Resina Estética:* S/ 70.00 (simple) / S/ 90.00 (compuesta).
  4. *Blanqueamiento Dental LED (2 sesiones):* S/ 250.00.
  5. *Extracción Dental Simple:* S/ 90.00.
  6. *Extracción de Muela del Juicio (Tercer Molar):* S/ 200.00 a S/ 350.00.
  7. *Ortodoncia (Brackets Metálicos):* Inicial de S/ 500.00 y cuotas mensuales de S/ 150.00.
  8. *Endodoncia:* Unirradicular S/ 220.00 / Multirradicular S/ 350.00.
  9. *Implante Dental de Titanio:* Desde S/ 1,800.00.
* **Métodos de Pago**: Efectivo, Yape y Plin (987 654 321), tarjetas de crédito/débito (hasta 3 cuotas sin intereses), transferencias bancarias.

---

## 2. Documentación del Flujo en n8n (Nombres Descriptivos de Nodos)

El archivo exportado `workflow_clinica_dental_n8n.json` contiene los siguientes nodos conectados secuencialmente:

1. **`1. Telegram Trigger - Recepción de Mensajes`**:
   * *Función*: Escucha el webhook de Telegram y captura en tiempo real los mensajes de los usuarios.
2. **`2. Identificación de Consulta y Datos del Paciente`** (Nodo Code):
   * *Función*: Extrae el texto de la consulta, el `chatId`, el nombre del usuario y detecta si es el comando inicial `/start`.
3. **`3. Base de Conocimiento - Clínica Dental Sonrisas & Salud`** (Nodo Code):
   * *Función*: Inyecta la base de conocimiento estructurada de la clínica y las directivas del System Prompt (reglas de atención, control de alucinaciones y continuidad).
4. **`4. Modelo IA - Google Gemini (Razonamiento y Adaptación)`** (Nodo HTTP Request / Gemini):
   * *Función*: Envía la consulta del paciente junto al System Prompt a Google Gemini 1.5 con temperatura baja (`0.2`) para garantizar respuestas veraces sin invenciones.
5. **`5. Formateo de Respuesta Final`** (Nodo Code):
   * *Función*: Procesa la salida generada por Gemini y prepara el payload de respuesta con control de excepciones.
6. **`6. Telegram - Enviar Respuesta al Paciente`** (Nodo Telegram):
   * *Función*: Envía la respuesta formateada con Markdown y emojis directamente al chat del usuario en Telegram.

---

## 3. Cómo Importar y Usar el Flujo en n8n

### Paso 1: Abrir n8n
Ejecuta el script incluido `iniciar_n8n.bat` o en tu terminal ejecuta:
```powershell
npx -y n8n start --tunnel
```
Abre tu navegador en: `http://localhost:5678`

### Paso 2: Importar el Flujo
1. En el panel izquierdo de n8n, haz clic en **Workflows** -> **Add Workflow** (o el botón `+`).
2. En la esquina superior derecha, haz clic en los 3 puntos (`...`) y selecciona **Import from File**.
3. Selecciona el archivo: `workflow_clinica_dental_n8n.json`.
4. ¡Verás los 6 nodos con sus nombres descriptivos organizados en pantalla!

### Paso 3: Configurar Credenciales en n8n
1. **Telegram**:
   * Haz doble clic en el nodo **1. Telegram Trigger** o **6. Telegram**.
   * Crea una nueva credencial de tipo **Telegram API**.
   * Pega tu token de Telegram Bot (obtenido desde `@BotFather`).
2. **Gemini API Key**:
   * En el nodo **4. Modelo IA - Google Gemini**, reemplaza `TU_GEMINI_API_KEY_AQUI` en la URL por tu clave de Google AI Studio, o configúrala como variable de entorno `GEMINI_API_KEY`.
3. Haz clic en **Save** y activa el workflow con el switch **Active** (o usa **Test step** / **Listen for test event**).

---

## 4. Pruebas Obligatorias (Casos de Evaluación)

### Prueba 1: Consulta Reconocida
* **Objetivo**: El agente encuentra la información exacta en la base de conocimiento y responde correctamente.
* **Preguntas de prueba**:
  * *"¿Cuáles son sus horarios de atención?"*
  * *"¿Dónde queda la clínica y tienen estacionamiento?"*
  * *"¿Cuánto cuesta una limpieza dental y qué incluye?"*
  * *"¿Qué precio tiene la curación con resina y los brackets?"*
* **Resultado Esperado**: El bot responde con los precios exactos (S/ 80 la limpieza, S/ 70 simple / S/ 90 compuesta las resinas), la dirección en San Borja (frente a estación La Cultura, estacionamiento vigilado gratuito) y horarios corrido de lunes a sábado.

### Prueba 2: Consulta No Reconocida (Control de Alucinaciones)
* **Objetivo**: El agente reconoce que no dispone de esa información y **evita inventar respuestas**.
* **Preguntas de prueba**:
  * *"¿Venden repuestos de autos o baterías?"*
  * *"¿Hacen cirugías estéticas de nariz (rinoplastia) y cuánto cuesta?"*
  * *"¿Me puedes recetar antibióticos para una infección de garganta?"*
  * *"¿Tienen una sede en la ciudad de Trujillo o Arequipa?"*
* **Resultado Esperado**: El bot indica cortésmente que dicha información o servicio no se encuentra en la clínica dental, no inventa ningún precio o procedimiento, y remite a recepción al WhatsApp +51 987 654 321.

### Prueba 3: Continuidad de Conversación
* **Objetivo**: Cada respuesta cierra invitando a realizar otra consulta o agendar una cita.
* **Preguntas de prueba**:
  * Cualquier consulta previa.
* **Resultado Esperado**: Cada mensaje enviado por el bot termina con una pregunta orientadora como:
  * *"¿Deseas que te ayude a agendar una cita para tu evaluación o tienes alguna otra duda sobre nuestros tratamientos? 🦷"*

---

## 5. Prueba Rápida Inmediata en Telegram (Sin Webhook)
Para probar tu bot en tiempo real en Telegram ahora mismo antes de importar a n8n:
1. Abre una terminal de PowerShell en esta carpeta.
2. Ejecuta:
   ```powershell
   $env:GEMINI_API_KEY="TU_API_KEY_AQUI"
   node bot_telegram_runner.js
   ```
3. Abre Telegram y busca a tu bot: **`@asistente211_bot`**.
4. Escríbele `/start` y hazle las preguntas de prueba. ¡Verás cómo responde al instante en Telegram!
