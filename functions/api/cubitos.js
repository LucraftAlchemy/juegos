// Avance de «Arma con Cubitos» por jugador, para que salga igual en la tablet, el celular o la computadora.
//
//   POST /api/cubitos  {jugador, crear?, planes?: {<plan>: {paso, hechos, cambios, mesa, listo, t}}}
//   responde           {existe, id, nombre, planes, ahora}
//   GET /api/cubitos   {funciona: true} si todo está en orden
//
// Guarda lo que llega y regresa todo lo del jugador. De cada plan gana lo más reciente (t), y lo ya terminado (listo)
// nunca se borra. Si el jugador no existe y no viene `crear`, solo contesta existe: false.
// No hay contraseñas ni lista de jugadores: solo se guarda un nombre corto y qué ha armado.
// Base D1 «juegos-db», enlazada como JUEGOS_DB en Cloudflare Pages. Las tablas se crean solas.

const TOPE = {cuerpo: 300000, plan: 12000, planes: 80, jugadores: 60, nombre: 20};
const TABLAS = [
  'CREATE TABLE IF NOT EXISTS jugadores (id TEXT PRIMARY KEY, nombre TEXT NOT NULL, creado INTEGER NOT NULL)',
  'CREATE TABLE IF NOT EXISTS cubitos (jugador TEXT NOT NULL, plan TEXT NOT NULL, datos TEXT NOT NULL, listo INTEGER NOT NULL DEFAULT 0, t INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (jugador, plan))'
];

const responde = (datos, status = 200) => new Response(JSON.stringify(datos), {
  status, headers: {'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store'}
});
const limpia = t => String(t ?? '').normalize('NFC').replace(/[^\p{L}\p{N} ]/gu, ' ').replace(/\s+/g, ' ').trim().slice(0, TOPE.nombre).trim()
  .replace(/(^| )\p{Ll}/gu, m => m.toUpperCase());
const clave = t => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();  // «JOSÉ» y «jose» son el mismo jugador
const pieza = t => typeof t === 'string' && /^\p{Lu}\p{Ll}$/u.test(t);

/* Deja pasar solo lo que la página usa, con el tamaño que debe tener */
function revisa(d, ahora) {
  if (!d || typeof d !== 'object') return null;
  const hechos = {};
  for (const [z, q] of Object.entries(d.hechos || {})) {
    if (/^\d{1,2}$/.test(z) && Array.isArray(q)) hechos[z] = q.filter(c => typeof c === 'string' && /^\d{1,2},\d{1,2}$/.test(c)).slice(0, 700);
  }
  const cambios = (Array.isArray(d.cambios) ? d.cambios : [])
    .filter(m => Array.isArray(m) && Number.isInteger(m[0]) && m[0] >= 0 && m[0] < 100 && pieza(m[1]) && pieza(m[2])).slice(0, 60).map(m => m.slice(0, 3));
  const paso = Math.max(0, Math.min(99, Math.trunc(Number(d.paso)) || 0));
  const t = Math.max(0, Math.min(ahora, Math.trunc(Number(d.t)) || 0));
  const datos = JSON.stringify({paso, hechos, cambios, mesa: !!d.mesa});
  return datos.length > TOPE.plan ? null : {datos, listo: d.listo ? 1 : 0, t};
}

async function atiende(db, p, ahora) {
  const nombre = limpia(p.jugador), id = clave(nombre);
  if (!id) return responde({error: 'Falta el nombre'}, 400);
  let j = await db.prepare('SELECT nombre FROM jugadores WHERE id = ?').bind(id).first();
  if (!j) {
    if (!p.crear) return responde({existe: false, id, nombre, planes: {}, ahora});
    const {n} = await db.prepare('SELECT COUNT(*) AS n FROM jugadores').first();
    if (n >= TOPE.jugadores) return responde({error: 'Ya no caben más jugadores'}, 409);
    await db.prepare('INSERT OR IGNORE INTO jugadores (id, nombre, creado) VALUES (?, ?, ?)').bind(id, nombre, ahora).run();
    j = {nombre};
  }
  const llegan = Object.entries(p.planes && typeof p.planes === 'object' ? p.planes : {})
    .filter(([k]) => /^[a-z0-9-]{1,60}$/.test(k)).slice(0, TOPE.planes).map(([k, d]) => [k, revisa(d, ahora)]).filter(q => q[1]);
  if (llegan.length) {
    await db.batch(llegan.map(([k, d]) => db.prepare(
      `INSERT INTO cubitos (jugador, plan, datos, listo, t) VALUES (?1, ?2, ?3, ?4, ?5)
       ON CONFLICT (jugador, plan) DO UPDATE SET
         datos = CASE WHEN excluded.t >= t THEN excluded.datos ELSE datos END,
         listo = MAX(listo, excluded.listo),
         t = MAX(t, excluded.t)`).bind(id, k, d.datos, d.listo, d.t)));
  }
  const {results} = await db.prepare('SELECT plan, datos, listo, t FROM cubitos WHERE jugador = ?').bind(id).all();
  return responde({existe: true, id, nombre: j.nombre, ahora,
    planes: Object.fromEntries(results.map(f => [f.plan, {...JSON.parse(f.datos), listo: !!f.listo, t: f.t}]))});
}

/* Hace algo con la base; si las tablas todavía no existen, las crea y lo intenta otra vez */
async function conTablas(db, haz) {
  try {
    return await haz();
  } catch (e) {
    if (!/no such table/i.test(String(e))) throw e;
    await db.batch(TABLAS.map(s => db.prepare(s)));
    return haz();
  }
}

export async function onRequestPost({request, env}) {
  const origen = request.headers.get('origin'), db = env.JUEGOS_DB;
  if (origen && origen !== new URL(request.url).origin) return responde({error: 'Solo desde la página de los juegos'}, 403);
  if (!db) return responde({error: 'Falta enlazar la base JUEGOS_DB'}, 503);
  const texto = await request.text();
  if (texto.length > TOPE.cuerpo) return responde({error: 'Demasiado grande'}, 413);
  let p;
  try { p = JSON.parse(texto); } catch { p = null; }
  if (!p || typeof p !== 'object') return responde({error: 'No entendí el mensaje'}, 400);
  try {
    return await conTablas(db, () => atiende(db, p, Date.now()));
  } catch (e) {
    console.error(e);
    return responde({error: 'No se pudo guardar'}, 500);
  }
}

/* Al abrir /api/cubitos en el navegador dice si la función y la base están bien, sin mostrar nada de los jugadores */
export async function onRequestGet({env}) {
  try {
    await conTablas(env.JUEGOS_DB, () => env.JUEGOS_DB.prepare('SELECT 1 FROM jugadores LIMIT 1').first());
    return responde({funciona: true});
  } catch (e) {
    console.error(e);
    return responde({funciona: false}, 503);
  }
}
