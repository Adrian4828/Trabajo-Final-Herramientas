/**
 * Runner local para el Chatbot de Telegram - Clínica Dental Sonrisas & Salud
 * Utiliza exactamente la misma base de conocimiento y prompt configurados para n8n.
 * Usa long-polling nativo (no requiere webhooks ni puertos abiertos).
 */

const fs = require('fs');
const path = require('path');

// Cargar variables desde .env si existe (sin dependencias externas)
const envPath = path.join(__dirname, '.env');
if (fs.existsSync(envPath)) {
  const envLines = fs.readFileSync(envPath, 'utf-8').split(/\r?\n/);
  for (const line of envLines) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const eqIndex = trimmed.indexOf('=');
    if (eqIndex > 0) {
      const key = trimmed.slice(0, eqIndex).trim();
      const val = trimmed.slice(eqIndex + 1).trim();
      if (!process.env[key]) process.env[key] = val;
    }
  }
}

const TELEGRAM_TOKEN = process.env.TELEGRAM_TOKEN || '';
const GEMINI_API_KEY = process.env.GEMINI_API_KEY || '';
const PRODUCTS_FILE = path.join(__dirname, 'data', 'productos.json');

if (!TELEGRAM_TOKEN) {
  console.error('\n❌ ERROR: No se ha detectado TELEGRAM_TOKEN en el archivo .env o variables de entorno.');
  console.error('Configura TELEGRAM_TOKEN="TU_TOKEN_DE_TELEGRAM" en tu archivo .env antes de iniciar el bot.\n');
  process.exit(1);
}

if (!GEMINI_API_KEY) {
  console.log('\n======================================================');
  console.log('⚠️ AVISO: No se ha detectado GEMINI_API_KEY.');
  console.log('El bot responderá con respuestas de prueba (modo fallback).');
  console.log('Para activar la IA completa de Gemini:');
  console.log('   $env:GEMINI_API_KEY="TU_API_KEY"');
  console.log('   node bot_telegram_runner.js');
  console.log('======================================================\n');
}

// Cargar Base de Conocimiento
const kbContent = fs.readFileSync(path.join(__dirname, 'KNOWLEDGE_BASE.md'), 'utf-8');

/**
 * Lee el inventario compartido desde data/productos.json y calcula días restantes.
 */
function loadSharedInventory() {
  try {
    if (!fs.existsSync(PRODUCTS_FILE)) return [];
    const raw = fs.readFileSync(PRODUCTS_FILE, 'utf-8').trim();
    if (!raw) return [];
    const items = JSON.parse(raw);
    if (!Array.isArray(items)) return [];

    const today = new Date();
    today.setHours(0, 0, 0, 0);

    return items.map((item) => {
      const exp = new Date(`${item.fecha_vencimiento}T00:00:00`);
      const diasRestantes = Math.ceil((exp - today) / (1000 * 60 * 60 * 24));
      let estado = 'Vigente (>30 días)';
      if (diasRestantes < 0) estado = 'Vencido';
      else if (diasRestantes <= 7) estado = 'Crítico (0-7 días)';
      else if (diasRestantes <= 15) estado = 'Próximo (8-15 días)';
      else if (diasRestantes <= 30) estado = 'Preventivo (16-30 días)';
      return { ...item, diasRestantes, estado };
    }).sort((a, b) => a.diasRestantes - b.diasRestantes);
  } catch (err) {
    console.error('Error leyendo inventario compartido:', err.message);
    return [];
  }
}

function buildAlertsSummary() {
  const items = loadSharedInventory();
  if (items.length === 0) {
    return '📦 No hay productos registrados en el sistema de Tiendas Mass.';
  }
  const urgent = items.filter((p) => p.diasRestantes <= 15);
  if (urgent.length === 0) {
    return '✅ *¡Excelente!* No hay productos vencidos ni próximos a vencer en los próximos 15 días.';
  }
  const lines = ['🚨 *Alertas de Vencimiento - Tiendas Mass* (<= 15 días):\n'];
  for (const p of urgent.slice(0, 12)) {
    const icon = p.diasRestantes < 0 ? '🔴' : p.diasRestantes <= 7 ? '🟠' : '🟡';
    const valor = (Number(p.cantidad) * Number(p.precio_unitario || 0)).toFixed(2);
    lines.push(
      `${icon} *${p.nombre}* (${p.categoria})\n` +
      `   • Stock: ${p.cantidad} u. | Vence: ${p.fecha_vencimiento} (${p.diasRestantes} días)\n` +
      `   • Estado: ${p.estado} | Valor en riesgo: S/ ${valor}`
    );
  }
  if (urgent.length > 12) {
    lines.push(`\n_...y ${urgent.length - 12} producto(s) más en el dashboard de Streamlit._`);
  }
  return lines.join('\n');
}

function buildInventorySummary() {
  const items = loadSharedInventory();
  if (items.length === 0) {
    return '📦 No hay productos registrados en el inventario de Tiendas Mass.';
  }
  const totalUnidades = items.reduce((acc, p) => acc + Number(p.cantidad || 0), 0);
  const vencidos = items.filter((p) => p.diasRestantes < 0).length;
  const criticos = items.filter((p) => p.diasRestantes >= 0 && p.diasRestantes <= 7).length;
  const proximos = items.filter((p) => p.diasRestantes >= 8 && p.diasRestantes <= 15).length;

  const lines = [
    '🛒 *Resumen de Inventario - Tiendas Mass*\n',
    `• Productos registrados: *${items.length}*`,
    `• Unidades totales: *${totalUnidades}*`,
    `• 🔴 Vencidos: *${vencidos}* | 🟠 Críticos (0-7d): *${criticos}* | 🟡 Próximos (8-15d): *${proximos}*\n`,
    '*Primeros 8 productos por urgencia:*'
  ];
  for (const p of items.slice(0, 8)) {
    lines.push(`• ${p.nombre}: ${p.cantidad} u. — vence ${p.fecha_vencimiento} (${p.diasRestantes}d)`);
  }
  lines.push('\nUsa /alertas o /vencimientos para ver el detalle de productos en riesgo.');
  return lines.join('\n');
}

function formatSharedInventoryForPrompt() {
  const items = loadSharedInventory();
  if (items.length === 0) return 'Inventario vacío.';
  return items
    .slice(0, 30)
    .map(
      (p) =>
        `${p.id} | ${p.nombre} | ${p.categoria} | ${p.cantidad} u. | S/ ${Number(p.precio_unitario || 0).toFixed(2)} | Vence: ${p.fecha_vencimiento} (${p.diasRestantes} días) | ${p.estado}`
    )
    .join('\n');
}

const SYSTEM_PROMPT = `
Eres 'DentiBot', el asistente virtual inteligente y empático de la 'Clínica Dental Sonrisas & Salud'.
Tu función es atender a los pacientes por Telegram respondiendo sus consultas frecuentes de forma cordial, clara y profesional.

REGLAS DE OBLIGATORIO CUMPLIMIENTO:
1. CONSULTA RECONOCIDA:
   - Responde con base estricta en la BASE DE CONOCIMIENTO oficial.
   - Brinda detalles exactos de horarios, ubicación, servicios y precios en Soles (S/).
   - Usa un tono empático, cordial y añade viñetas y emojis odontológicos adecuados (🦷, ⏰, 📍, 💳, ✨).

2. CONSULTA NO RECONOCIDA / FUERA DE LA BASE DE CONOCIMIENTO (CONTROL DE ALUCINACIONES):
   - Si el usuario pregunta por algo que NO está en la base de conocimiento (ejemplo: tratamientos no dentales, medicamentos bajo receta, servicios no listados, etc.), RECONOCE AMABLEMENTE QUE NO POSEES ESA INFORMACIÓN.
   - NUNCA inventes información ni especules precios o servicios inexistentes.
   - Sugiere siempre comunicarse directamente con nuestra recepción al WhatsApp o teléfono +51 987 654 321 para que un odontólogo especialista lo evalúe.

3. CONTINUIDAD DE LA CONVERSACIÓN:
   - SIEMPRE finaliza tu respuesta con un mensaje de continuidad o invitación a realizar otra consulta o agendar una cita (ejemplo: '¿Deseas que te ayude a agendar una cita o tienes alguna otra duda sobre nuestros tratamientos?').

4. COMANDO /START O SALUDO INICIAL:
   - Saluda cordialmente por su nombre al paciente, dale la bienvenida a Clínica Dental Sonrisas & Salud y ofrece los temas en los que puedes ayudarlo (Horarios, Precios de tratamientos, Ubicación, o Agendar cita).
`;

async function callGemini(userText, userName, isStart) {
  if (!GEMINI_API_KEY) {
    if (isStart) {
      return `¡Hola ${userName}! 🦷✨ Bienvenido a la *Clínica Dental Sonrisas & Salud*.\nSoy tu asistente virtual DentiBot. ¿En qué te puedo ayudar hoy?\n\n• Consultar Horarios de atención ⏰\n• Ubicación y referencias 📍\n• Precios de tratamientos y limpiezas 💳\n• Agendar una cita médica 📅\n\n¿Tienes alguna duda sobre nuestros servicios?`;
    }
    const lower = userText.toLowerCase();
    if (lower.includes('horario') || lower.includes('hora') || lower.includes('abren')) {
      return `⏰ *Horarios de Atención - Clínica Dental Sonrisas & Salud:*\n\n• *Lunes a Viernes:* 08:30 a.m. a 07:30 p.m. (Corrido)\n• *Sábados:* 09:00 a.m. a 02:00 p.m.\n• *Domingos y Feriados:* Cerrado (Emergencias al WhatsApp +51 987 654 321).\n\n¿Deseas agendar tu cita en algún horario especial o tienes alguna otra consulta? 🦷`;
    }
    if (lower.includes('donde') || lower.includes('ubicacion') || lower.includes('direccion') || lower.includes('queda')) {
      return `📍 *Nuestra Ubicación:*\nAv. Javier Prado Este 2450, Piso 3, Of. 302, San Borja, Lima.\n\n• Referencia: Frente a la estación "La Cultura" del Metro de Lima.\n• Estacionamiento: Gratuito y vigilado para todos nuestros pacientes.\n\n¿Te gustaría que te ayude a programar una visita? ✨`;
    }
    if (lower.includes('precio') || lower.includes('cuesta') || lower.includes('limpieza') || lower.includes('cuanto')) {
      return `🦷 *Lista de Precios y Servicios Principales:*\n\n• *Consulta Diagnóstica:* S/ 30 (¡GRATIS si inicias tratamiento hoy!)\n• *Limpieza con Ultrasonido:* S/ 80\n• *Curaciones con Resina:* S/ 70 (simple) / S/ 90 (compuesta)\n• *Blanqueamiento LED (2 sesiones):* S/ 250\n• *Ortodoncia (Brackets):* Inicial S/ 500 y cuota mensual de S/ 150\n• *Extracción de Muela del Juicio:* S/ 200 a S/ 350\n\n¿Deseas más información sobre algún tratamiento o prefieres agendar una cita?`;
    }
    // Fallback no reconocido
    return `Estimado(a) ${userName}, no dispongo de información suficiente en nuestra base de datos para responder a esa consulta específica. 🦷 Para consultas particulares o tratamientos especiales, por favor comunícate directamente con nuestro equipo de recepción al WhatsApp o teléfono *+51 987 654 321*. ¿Puedo ayudarte con alguna otra pregunta sobre nuestros horarios o servicios habituales?`;
  }

  const inventoryContext = formatSharedInventoryForPrompt();
  const promptText = isStart 
    ? `El usuario ${userName} acaba de iniciar el chat con /start. Dale una bienvenida cordial e indícale que puedes orientarlo tanto sobre la Clínica Dental Sonrisas & Salud como sobre el inventario y alertas de vencimientos de Tiendas Mass (comandos /vencimientos, /alertas, /productos).`
    : `El usuario ${userName} consulta: ${userText}`;

  const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${GEMINI_API_KEY}`;
  
  const payload = {
    system_instruction: {
      parts: [
        {
          text: `${SYSTEM_PROMPT}\n\nBASE DE CONOCIMIENTO OFICIAL:\n${kbContent}\n\nINVENTARIO COMPARTIDO DE TIENDAS MASS (data/productos.json):\n${inventoryContext}\n\nREGLA ADICIONAL TIENDAS MASS:\nSi el usuario pregunta por productos, stock, fechas de vencimiento, mermas, alertas o Tiendas Mass, responde usando exclusivamente el INVENTARIO COMPARTIDO DE TIENDAS MASS.`
        }
      ]
    },
    contents: [
      {
        role: "user",
        parts: [{ text: promptText }]
      }
    ],
    generationConfig: {
      temperature: 0.2,
      maxOutputTokens: 800
    }
  };

  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });

  const data = await res.json();
  if (data.candidates && data.candidates[0]?.content?.parts[0]?.text) {
    return data.candidates[0].content.parts[0].text;
  } else {
    console.error('Error de respuesta Gemini:', data);
    return `¡Hola ${userName}! 🦷 Disculpa la molestia, en este momento estamos actualizando nuestro sistema dental. Por favor contáctanos al WhatsApp +51 987 654 321. ¿En qué más puedo orientarte?`;
  }
}

async function sendTelegramMessage(chatId, text) {
  const url = `https://api.telegram.org/bot${TELEGRAM_TOKEN}/sendMessage`;
  try {
    await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        chat_id: chatId,
        text: text,
        parse_mode: 'Markdown'
      })
    });
  } catch (err) {
    console.error('Error enviando mensaje a Telegram:', err);
  }
}

let offset = 0;

async function pollUpdates() {
  const url = `https://api.telegram.org/bot${TELEGRAM_TOKEN}/getUpdates?offset=${offset}&timeout=30`;
  try {
    const res = await fetch(url);
    const data = await res.json();

    if (data.ok && Array.isArray(data.result)) {
      for (const update of data.result) {
        offset = update.update_id + 1;
        const msg = update.message;
        if (!msg || !msg.text) continue;

        const chatId = msg.chat.id;
        const userName = msg.from.first_name || 'Paciente';
        const userText = msg.text.trim();
        const lowerCmd = userText.toLowerCase();
        const isStart = lowerCmd === '/start';

        console.log(`\n📩 Mensaje recibido de [${userName}] (Chat ID: ${chatId}): "${userText}"`);

        let botReply;
        if (lowerCmd === '/vencimientos' || lowerCmd === '/alertas') {
          botReply = buildAlertsSummary();
        } else if (lowerCmd === '/productos' || lowerCmd === '/inventario') {
          botReply = buildInventorySummary();
        } else {
          botReply = await callGemini(userText, userName, isStart);
        }
        console.log(`🤖 Respuesta enviada:\n${botReply}\n------------------------------------------`);

        await sendTelegramMessage(chatId, botReply);
      }
    }
  } catch (e) {
    // Error de red temporal
  }

  // Continuar el ciclo de escucha
  setTimeout(pollUpdates, 1000);
}

// Iniciar
console.log('========================================================');
console.log('🤖 DentiBot - Clínica Dental Sonrisas & Salud ACTIVO');
console.log(`📱 Conectado al Bot de Telegram (Token: ${TELEGRAM_TOKEN.substring(0, 10)}...)`);
console.log('Esperando mensajes en Telegram... Presiona Ctrl+C para salir.');
console.log('========================================================\n');

// Limpiar webhooks previos para permitir long polling
fetch(`https://api.telegram.org/bot${TELEGRAM_TOKEN}/deleteWebhook`).then(() => {
  pollUpdates();
});
