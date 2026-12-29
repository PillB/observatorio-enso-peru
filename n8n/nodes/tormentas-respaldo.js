// ¿Hay un pronóstico de tormentas al día? Falla, y «Avisar fallas» avisa, si el respaldo no anda, si es él quien está enviando porque Google
// se detuvo, o si lo publicado se quedó viejo aunque el respaldo diga que todo va bien.
//
// Corre cada 15 minutos y un problema puede durar horas. Avisa a la segunda vuelta que lo ve, porque uno suelto se arregla solo; a la tercera,
// por si n8n se saltó la segunda; y después cada 6 horas. Mientras tanto termina bien y lo dice en su salida. A mano falla siempre, que es
// como se prueba.
const cfg = $('Configuración').first().json;
const calculo = $('Calcular y enviar si hace falta');
const memoria = $getWorkflowStaticData('global');
const VUELTA = 15 * 60e3;
const SEIS_HORAS = 24; // vueltas
const CALMA = 4; // vueltas sin un problema para darlo por terminado: el que va y viene es uno solo, y no avisa de nuevo cada vez que vuelve
const TARDE = 45; // minutos. Google envía cada 15, y el respaldo, cuando a lo publicado le faltan 30
const ahora = Date.now();
const vueltasDesde = (hora) => Math.round((ahora - hora) / VUELTA);

const lima = (iso) => new Date(Date.parse(iso) - 5 * 3600e3).toISOString().replace(/^\d+-(\d+)-(\d+)T(\d+:\d+).*/, '$3 del $2/$1');
/** Lo que contestó, o un objeto vacío si no era JSON. */
const leido = (r) => { try { return JSON.parse(r.data) || {}; } catch (e) { return {}; } };
const porque = (r) => (r.error ? String(r.error.message || r.error.description || r.error.code || JSON.stringify(r.error)).slice(0, 200) : `HTTP ${r.statusCode}`);

/** Qué anda mal, por clase: {clase: lo que se dice}. */
function delRespaldo(r) {
  if (!r) return {};
  const x = leido(r), mal = {};
  if (!x.resultado) return { contenedor: `El respaldo no contesta en ${cfg.calcula}: ${porque(r)}` };
  if (x.fallas.length) mal.falla = `El respaldo falló: ${x.fallas.join('; ')}`;
  if (x.hizo === 'envio') mal.envio = `Google dejó de enviar el pronóstico y lo está enviando este respaldo${x.titular ? `. La última imagen que envió otro es la de las ${lima(x.titular)}` : ''}`;
  return mal;
}

function deLaPagina(r) {
  const x = leido(r);
  if (!('horasDesdeTormentas' in x)) return { sitio: `El sitio no dice cómo va el pronóstico: ${porque(r)}` };
  if (x.configurado === false) return { sitio: 'El sitio no puede decir cómo va el pronóstico: en Cloudflare falta TABLERO_INGESTA_TOKEN, TABLERO_USERS o la base' };
  if (typeof x.horasDesdeTormentas !== 'number') return { pagina: 'El sitio no tiene ningún pronóstico de tormentas' };
  const minutos = Math.round(x.horasDesdeTormentas * 60);
  return minutos <= TARDE ? {} : { pagina: `El último pronóstico publicado es de hace ${minutos} minutos: a los 90 minutos de su imagen la página deja de mostrarlo` };
}

/**
 * Desde cuándo está cada problema: {clase: {desde, buenas}}, con las vueltas seguidas en que no se lo vio. n8n lo guarda solo si la vuelta
 * termina bien, o sea en todas menos las que avisan: por eso la primera nunca avisa. Pasada una hora sin guardar, estuvo apagado y se
 * empieza de nuevo.
 */
function recuerda(clases) {
  const quedan = {};
  for (const [c, m] of Object.entries(vueltasDesde(memoria.guardado || 0) > CALMA ? {} : memoria.problemas)) {
    const buenas = clases.includes(c) ? 0 : m.buenas + 1;
    const suelto = buenas === 1 && vueltasDesde(m.desde) === 1;
    if (buenas < CALMA && !suelto) quedan[c] = { desde: m.desde, buenas };
  }
  for (const c of clases) quedan[c] = quedan[c] || { desde: ahora, buenas: 0 };
  return quedan;
}

const toca = (vueltas) => vueltas === 2 || vueltas % SEIS_HORAS === 1;

const pedido = calculo.isExecuted ? calculo.first().json : null;
const pagina = $input.first().json;
const problemas = { ...delRespaldo(pedido), ...deLaPagina(pagina) };
const clases = Object.keys(problemas), dice = Object.values(problemas).join('. ');
const estan = recuerda(clases);
if (clases.some((c) => $execution.mode === 'test' || toca(vueltasDesde(estan[c].desde)))) throw new Error(dice);
Object.assign(memoria, { problemas: estan, guardado: ahora });
return [{ json: {
  resultado: dice ? 'con problemas: avisa si sigue en la vuelta siguiente, y después cada 6 horas' : 'bien', dice,
  respaldo: pedido ? leido(pedido).resultado : 'sin respaldo', horas: leido(pagina).horasDesdeTormentas,
} }];
