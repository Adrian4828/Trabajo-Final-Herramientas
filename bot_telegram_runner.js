/**
 * Runner local para el Chatbot de Telegram - Tiendas Mass (Gestión de Vencimientos)
 * Conectado al inventario compartido en data/productos.json y potenciado con Google Gemini.
 * Envía alertas automáticas de productos críticos/vencidos y responde consultas en tiempo real.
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
const SUBSCRIBERS_FILE = path.join(__dirname, 'data', 'telegram_subscribers.json');
const ALERT_CHECK_INTERVAL_MS = Number(process.env.ALERT_CHECK_INTERVAL_MS || 60000);

if (!TELEGRAM_TOKEN) {
  console.error('\n❌ ERROR: No se ha detectado TELEGRAM_TOKEN en el archivo .env o variables de entorno.');
  console.error('Configura TELEGRAM_TOKEN="TU_TOKEN_DE_TELEGRAM" en tu archivo .env antes de iniciar el bot.\n');
  process.exit(1);
}

if (!GEMINI_API_KEY) {
  console.log('\n======================================================');
  console.log('⚠️ AVISO: No se ha detectado GEMINI_API_KEY.');
  console.log('El bot responderá usando consultas directas al inventario.');
  console.log('Para activar las respuestas con IA de Gemini, configúrala en .env.');
  console.log('======================================================\n');
}

function escapeMarkdown(text) {
  return String(text || '').replace(/([_*`\[])/g, '\\$1');
}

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

    return items
      .map((item) => {
        const exp = new Date(`${item.fecha_vencimiento}T00:00:00`);
        const diasRestantes = Math.ceil((exp - today) / (1000 * 60 * 60 * 24));
        let estado = 'Vigente (>30 días)';
        if (diasRestantes < 0) estado = 'Vencido';
        else if (diasRestantes <= 7) estado = 'Crítico (0-7 días)';
        else if (diasRestantes <= 15) estado = 'Próximo (8-15 días)';
        else if (diasRestantes <= 30) estado = 'Preventivo (16-30 días)';

        const cantidad = Number(item.cantidad || 0);
        const precio = Number(item.precio_unitario || 0);
        const valorTotal = Number((cantidad * precio).toFixed(2));
        return { ...item, cantidad, precio_unitario: precio, valorTotal, diasRestantes, estado };
      })
      .sort((a, b) => a.diasRestantes - b.diasRestantes);
  } catch (err) {
    console.error('Error leyendo inventario compartido:', err.message);
    return [];
  }
}

function getInventoryMetrics(items) {
  const totalUnidades = items.reduce((acc, p) => acc + p.cantidad, 0);
  const vencidos = items.filter((p) => p.diasRestantes < 0);
  const criticos = items.filter((p) => p.diasRestantes >= 0 && p.diasRestantes <= 7);
  const proximos = items.filter((p) => p.diasRestantes >= 8 && p.diasRestantes <= 15);
  const valorTotal = items.reduce((acc, p) => acc + p.valorTotal, 0);
  const valorEnRiesgo = items
    .filter((p) => p.diasRestantes <= 15)
    .reduce((acc, p) => acc + p.valorTotal, 0);

  return {
    totalProductos: items.length,
    totalUnidades,
    vencidos: vencidos.length,
    criticos: criticos.length,
    proximos: proximos.length,
    valorTotal: valorTotal.toFixed(2),
    valorEnRiesgo: valorEnRiesgo.toFixed(2),
  };
}

function buildCriticalAlertsMessage(isAutomatic = false) {
  const items = loadSharedInventory();
  const critical = items.filter((p) => p.diasRestantes <= 7);
  if (critical.length === 0) {
    return '✅ *Sin alertas críticas:* No hay productos vencidos ni por vencer en los próximos 7 días.';
  }

  const header = isAutomatic
    ? '🔔 *ALERTA AUTOMÁTICA CRÍTICA - Tiendas Mass*\nSe detectaron productos vencidos o por vencer en ≤ 7 días:\n'
    : '🚨 *Alertas Más Críticas - Tiendas Mass* (Vencidos y ≤ 7 días):\n';

  const lines = [header];
  let totalRiesgoCritico = 0;

  for (const p of critical.slice(0, 12)) {
    totalRiesgoCritico += p.valorTotal;
    const icon = p.diasRestantes < 0 ? '🔴' : '🟠';
    const detalleDias =
      p.diasRestantes < 0
        ? `vencido hace ${Math.abs(p.diasRestantes)} día(s)`
        : p.diasRestantes === 0
          ? 'vence HOY'
          : `vence en ${p.diasRestantes} día(s)`;

    lines.push(
      `${icon} *${escapeMarkdown(p.nombre)}* (${escapeMarkdown(p.categoria)})\n` +
      `   • Stock: ${p.cantidad} u. | Fecha: ${p.fecha_vencimiento} (${detalleDias})\n` +
      `   • Valor en riesgo: S/ ${p.valorTotal.toFixed(2)}`
    );
  }

  for (const p of critical.slice(12)) {
    totalRiesgoCritico += p.valorTotal;
  }

  if (critical.length > 12) {
    lines.push(`\n_...y ${critical.length - 12} producto(s) crítico(s) más en el panel de Streamlit._`);
  }

  lines.push(`\n💰 *Valor total en riesgo crítico:* S/ ${totalRiesgoCritico.toFixed(2)}`);
  lines.push('💡 *Acción FEFO sugerida:* Retirar los vencidos de góndola y aplicar descuento rápido o exhibición en caja a los críticos.');
  return lines.join('\n');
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
  const lines = ['🚨 *Alertas de Vencimiento - Tiendas Mass* (≤ 15 días):\n'];
  for (const p of urgent.slice(0, 12)) {
    const icon = p.diasRestantes < 0 ? '🔴' : p.diasRestantes <= 7 ? '🟠' : '🟡';
    lines.push(
      `${icon} *${escapeMarkdown(p.nombre)}* (${escapeMarkdown(p.categoria)})\n` +
      `   • Stock: ${p.cantidad} u. | Vence: ${p.fecha_vencimiento} (${p.diasRestantes} días)\n` +
      `   • Estado: ${p.estado} | Valor en riesgo: S/ ${p.valorTotal.toFixed(2)}`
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
  const m = getInventoryMetrics(items);

  const lines = [
    '🛒 *Resumen de Inventario - Tiendas Mass*\n',
    `• Productos registrados: *${m.totalProductos}*`,
    `• Unidades totales: *${m.totalUnidades}*`,
    `• Valor total inventario: *S/ ${m.valorTotal}*`,
    `• Valor en riesgo (≤ 15d): *S/ ${m.valorEnRiesgo}*`,
    `• 🔴 Vencidos: *${m.vencidos}* | 🟠 Críticos (0-7d): *${m.criticos}* | 🟡 Próximos (8-15d): *${m.proximos}*\n`,
    '*Primeros 8 productos por urgencia:*',
  ];
  for (const p of items.slice(0, 8)) {
    lines.push(`• ${escapeMarkdown(p.nombre)}: ${p.cantidad} u. — vence ${p.fecha_vencimiento} (${p.diasRestantes}d)`);
  }
  lines.push('\nUsa /criticos para ver las alertas más urgentes o escribe cualquier consulta.');
  return lines.join('\n');
}

function searchInventory(query) {
  const items = loadSharedInventory();
  const term = query.trim().toLowerCase();
  if (!term) {
    return '🔎 Escribe el nombre o categoría a buscar. Ejemplo: `/buscar leche`';
  }
  const matches = items.filter(
    (p) =>
      p.nombre.toLowerCase().includes(term) ||
      p.categoria.toLowerCase().includes(term) ||
      String(p.id || '').toLowerCase().includes(term)
  );
  if (matches.length === 0) {
    return `🔎 No encontré productos que coincidan con *"${escapeMarkdown(query)}"* en el inventario.`;
  }
  const lines = [`🔎 *Resultados para "${escapeMarkdown(query)}"* (${matches.length}):\n`];
  for (const p of matches.slice(0, 10)) {
    const icon = p.diasRestantes < 0 ? '🔴' : p.diasRestantes <= 7 ? '🟠' : p.diasRestantes <= 15 ? '🟡' : '🟢';
    lines.push(
      `${icon} *${escapeMarkdown(p.nombre)}* (${escapeMarkdown(p.categoria)})\n` +
      `   • Stock: ${p.cantidad} u. | Precio: S/ ${p.precio_unitario.toFixed(2)} | Vence: ${p.fecha_vencimiento} (${p.diasRestantes}d)`
    );
  }
  return lines.join('\n');
}

function buildWelcomeMessage(userName) {
  return (
    `¡Hola *${escapeMarkdown(userName)}*! 🛒📦\n` +
    `Soy el *Asistente de Gestión de Vencimientos de Tiendas Mass*.\n\n` +
    `Aquí recibirás *alertas automáticas* de los productos más críticos (vencidos o por vencer en ≤ 7 días) y puedes consultarme en cualquier momento:\n\n` +
    `*Comandos disponibles:*\n` +
    `• /criticos — Ver productos vencidos y críticos (≤ 7 días)\n` +
    `• /alertas — Ver todas las alertas (≤ 15 días)\n` +
    `• /inventario — Resumen general del inventario y valor en riesgo\n` +
    `• /buscar \`producto\` — Buscar un producto o categoría\n` +
    `• /silenciar — Pausar alertas automáticas\n` +
    `• /activar — Reactivar alertas automáticas\n\n` +
    `También puedes escribirme preguntas libres como:\n` +
    `_"¿Qué lácteos vencen esta semana?"_ o _"¿Cuánto dinero tenemos en riesgo?"_`
  );
}

function formatSharedInventoryForPrompt() {
  const items = loadSharedInventory();
  if (items.length === 0) return 'Inventario vacío.';
  const m = getInventoryMetrics(items);
  const summary =
    `RESUMEN: ${m.totalProductos} productos, ${m.totalUnidades} unidades, ` +
    `Valor total S/ ${m.valorTotal}, Valor en riesgo (<=15d) S/ ${m.valorEnRiesgo}, ` +
    `Vencidos: ${m.vencidos}, Críticos (0-7d): ${m.criticos}, Próximos (8-15d): ${m.proximos}.\n`;

  const rows = items
    .slice(0, 40)
    .map(
      (p) =>
        `${p.id} | ${p.nombre} | ${p.categoria} | ${p.cantidad} u. | S/ ${p.precio_unitario.toFixed(2)} | Total S/ ${p.valorTotal.toFixed(2)} | Vence: ${p.fecha_vencimiento} (${p.diasRestantes} días) | ${p.estado}`
    )
    .join('\n');

  return summary + rows;
}

const SYSTEM_PROMPT = `
Eres el Asistente Virtual de Gestión de Inventarios y Prevención de Mermas de 'Tiendas Mass' (formato hard discount en Perú).
Tu función es ayudar al equipo de tienda por Telegram a consultar fechas de vencimiento, alertas críticas, stock, valor en riesgo y acciones FEFO (First Expired, First Out).

REGLAS DE OBLIGATORIO CUMPLIMIENTO:
1. BÁSATE ESTRICTAMENTE EN EL INVENTARIO REAL:
   - Responde usando únicamente los datos del INVENTARIO COMPARTIDO DE TIENDAS MASS proporcionado.
   - Usa montos en Soles (S/), fechas exactas, cantidades y días restantes reales.
   - Nunca inventes productos, precios, fechas ni cifras.
2. ACCIONES PRÁCTICAS (FEFO):
   - Para productos vencidos (< 0 días): indicar retiro inmediato de góndola y registro de merma.
   - Para productos críticos (0-7 días): sugerir descuento rápido, exhibición en caja/cabecera o traslado entre tiendas.
3. CONTROL DE ALUCINACIONES:
   - Si preguntan por algo que no está en el inventario o fuera del alcance del sistema, indícalo con claridad y sugiere revisar el panel web de Streamlit.
4. FORMATO TELEGRAM:
   - Responde de forma concisa, clara y ordenada con viñetas y emojis (🔴, 🟠, 🟡, 🟢, 📦, 💰).
   - Cierra siempre preguntando si desea revisar otro producto, categoría o alerta.
`;

function buildLocalFallbackReply(userText, userName) {
  const lower = userText.toLowerCase();
  if (lower.includes('critic') || lower.includes('urgen') || lower.includes('vence') || lower.includes('alerta')) {
    return buildCriticalAlertsMessage(false);
  }
  if (lower.includes('inventario') || lower.includes('resumen') || lower.includes('stock') || lower.includes('dinero') || lower.includes('riesgo') || lower.includes('valor')) {
    return buildInventorySummary();
  }

  const items = loadSharedInventory();
  const matched = items.filter(
    (p) =>
      lower.includes(p.nombre.toLowerCase()) ||
      lower.includes(p.categoria.toLowerCase()) ||
      p.nombre.toLowerCase().split(/\s+/).some((w) => w.length > 3 && lower.includes(w))
  );
  if (matched.length > 0) {
    return searchInventory(matched[0].nombre.split(/\s+/)[0]);
  }

  return (
    `Hola *${escapeMarkdown(userName)}*, actualmente estoy operando en modo consulta directa (sin Gemini API).\n\n` +
    `Puedo ayudarte de inmediato con:\n` +
    `• /criticos — Ver alertas más críticas\n` +
    `• /alertas — Ver próximos a vencer (≤ 15 días)\n` +
    `• /inventario — Resumen general y valor en riesgo\n` +
    `• /buscar \`nombre\` — Buscar un producto específico`
  );
}

async function callGemini(userText, userName) {
  if (!GEMINI_API_KEY) {
    return buildLocalFallbackReply(userText, userName);
  }

  const inventoryContext = formatSharedInventoryForPrompt();
  const promptText = `El usuario ${userName} consulta desde Telegram: ${userText}`;
  const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${GEMINI_API_KEY}`;

  const payload = {
    system_instruction: {
      parts: [
        {
          text: `${SYSTEM_PROMPT}\n\nINVENTARIO COMPARTIDO DE TIENDAS MASS (data/productos.json):\n${inventoryContext}`,
        },
      ],
    },
    contents: [
      {
        role: 'user',
        parts: [{ text: promptText }],
      },
    ],
    generationConfig: {
      temperature: 0.2,
      maxOutputTokens: 800,
    },
  };

  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    const data = await res.json();
    if (data.candidates && data.candidates[0]?.content?.parts[0]?.text) {
      return data.candidates[0].content.parts[0].text;
    }
    console.error('Error de respuesta Gemini:', data);
  } catch (err) {
    console.error('Error llamando a Gemini:', err.message);
  }

  return buildLocalFallbackReply(userText, userName);
}

// --- Gestión de suscriptores y alertas automáticas ---

function loadSubscribers() {
  try {
    const initial = new Set();
    if (process.env.TELEGRAM_ADMIN_CHAT_ID) {
      initial.add(Number(process.env.TELEGRAM_ADMIN_CHAT_ID));
    }
    if (!fs.existsSync(SUBSCRIBERS_FILE)) return Array.from(initial);
    const raw = fs.readFileSync(SUBSCRIBERS_FILE, 'utf-8').trim();
    if (!raw) return Array.from(initial);
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) {
      for (const id of parsed) initial.add(Number(id));
    }
    return Array.from(initial).filter((id) => !Number.isNaN(id));
  } catch (err) {
    console.error('Error cargando suscriptores:', err.message);
    return [];
  }
}

function saveSubscribers(ids) {
  try {
    fs.writeFileSync(SUBSCRIBERS_FILE, JSON.stringify(ids, null, 2), 'utf-8');
  } catch (err) {
    console.error('Error guardando suscriptores:', err.message);
  }
}

function registerSubscriber(chatId) {
  const subs = loadSubscribers();
  if (!subs.includes(chatId)) {
    subs.push(chatId);
    saveSubscribers(subs);
  }
}

function removeSubscriber(chatId) {
  const subs = loadSubscribers().filter((id) => id !== chatId);
  saveSubscribers(subs);
}

function getCriticalFingerprint() {
  const critical = loadSharedInventory().filter((p) => p.diasRestantes <= 7);
  if (critical.length === 0) return '';
  return critical
    .map((p) => `${p.id}:${p.cantidad}:${p.fecha_vencimiento}:${p.diasRestantes}`)
    .join('|');
}

let lastCriticalFingerprint = '';

async function checkAndBroadcastCriticalAlerts() {
  const fingerprint = getCriticalFingerprint();
  if (!fingerprint || fingerprint === lastCriticalFingerprint) {
    return;
  }
  const subs = loadSubscribers();
  if (subs.length === 0) {
    lastCriticalFingerprint = fingerprint;
    return;
  }

  const alertMsg = buildCriticalAlertsMessage(true);
  for (const chatId of subs) {
    await sendTelegramMessage(chatId, alertMsg);
  }
  lastCriticalFingerprint = fingerprint;
  console.log(`🔔 Alerta crítica automática enviada a ${subs.length} chat(s).`);
}

async function sendTelegramMessage(chatId, text) {
  const url = `https://api.telegram.org/bot${TELEGRAM_TOKEN}/sendMessage`;
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        chat_id: chatId,
        text: text,
        parse_mode: 'Markdown',
      }),
    });
    const data = await res.json();
    if (!data.ok) {
      // Reintentar en texto plano si algún carácter rompió el Markdown
      await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          chat_id: chatId,
          text: text,
        }),
      });
    }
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
        const userName = msg.from?.first_name || 'Usuario';
        const userText = msg.text.trim();
        const lowerCmd = userText.toLowerCase();

        console.log(`\n📩 Mensaje recibido de [${userName}] (Chat ID: ${chatId}): "${userText}"`);

        let botReply;
        if (lowerCmd === '/start' || lowerCmd === '/ayuda' || lowerCmd === '/help') {
          registerSubscriber(chatId);
          botReply = buildWelcomeMessage(userName);
          await sendTelegramMessage(chatId, botReply);
          const critical = loadSharedInventory().filter((p) => p.diasRestantes <= 7);
          if (critical.length > 0) {
            await sendTelegramMessage(chatId, buildCriticalAlertsMessage(true));
          }
          continue;
        } else if (lowerCmd === '/silenciar') {
          removeSubscriber(chatId);
          botReply = '🔕 Alertas automáticas pausadas para este chat. Puedes reactivarlas cuando quieras con /activar.';
        } else if (lowerCmd === '/activar') {
          registerSubscriber(chatId);
          botReply = '🔔 Alertas automáticas críticas activadas para este chat.';
        } else if (lowerCmd === '/criticos') {
          registerSubscriber(chatId);
          botReply = buildCriticalAlertsMessage(false);
        } else if (lowerCmd === '/vencimientos' || lowerCmd === '/alertas') {
          registerSubscriber(chatId);
          botReply = buildAlertsSummary();
        } else if (lowerCmd === '/productos' || lowerCmd === '/inventario') {
          registerSubscriber(chatId);
          botReply = buildInventorySummary();
        } else if (lowerCmd.startsWith('/buscar')) {
          registerSubscriber(chatId);
          const query = userText.slice('/buscar'.length).trim();
          botReply = searchInventory(query);
        } else {
          registerSubscriber(chatId);
          botReply = await callGemini(userText, userName);
        }

        console.log(`🤖 Respuesta enviada:\n${botReply}\n------------------------------------------`);
        await sendTelegramMessage(chatId, botReply);
      }
    }
  } catch (e) {
    // Error de red temporal
  }

  setTimeout(pollUpdates, 1000);
}

// Iniciar solo cuando se ejecuta directamente (permite importar funciones en pruebas)
if (require.main === module) {
  console.log('========================================================');
  console.log('🛒 Tiendas Mass - Bot de Gestión de Vencimientos ACTIVO');
  console.log(`📱 Conectado al Bot de Telegram (Token: ${TELEGRAM_TOKEN.substring(0, 10)}...)`);
  console.log(`🔔 Revisión automática de alertas críticas cada ${Math.round(ALERT_CHECK_INTERVAL_MS / 1000)}s`);
  console.log('Esperando mensajes en Telegram... Presiona Ctrl+C para salir.');
  console.log('========================================================\n');

  fetch(`https://api.telegram.org/bot${TELEGRAM_TOKEN}/deleteWebhook`)
    .then(() => {
      checkAndBroadcastCriticalAlerts();
      setInterval(checkAndBroadcastCriticalAlerts, ALERT_CHECK_INTERVAL_MS);
      pollUpdates();
    })
    .catch(() => {
      pollUpdates();
    });
}

module.exports = {
  loadSharedInventory,
  getInventoryMetrics,
  buildCriticalAlertsMessage,
  buildAlertsSummary,
  buildInventorySummary,
  searchInventory,
};
