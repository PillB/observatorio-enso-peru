// ¿Hay un pronóstico de tormentas al día? Falla, y «Avisar fallas» avisa, si el respaldo no anda, si es él quien está enviando porque Google
// se detuvo, o si lo publicado pasa de una hora aunque el respaldo diga que todo va bien.
//
// Corre cada 15 minutos y un problema puede durar horas: avisa al empezar y otra vez cada 6 horas. Mientras tanto termina bien y lo dice en
// su salida. A mano falla siempre, que es como se prueba.
const cfg = $('Configuración').first().json;
const calculo = $('Calcular y enviar si hace falta');
const pedido = calculo.isExecuted ? calculo.first().json : null;
const pagina = $input.first().json;
const VUELTAS = 24; // las que entran en 6 horas
const UNA = 0.27; // horas entre una vuelta y la siguiente, y un minuto más por si se demora
const TARDE = 1; // horas
const ahora = new Date();
/** Para lo que no dice desde cuándo pasa: en la primera vuelta de las 1, las 7, las 13 y las 19 de Lima. */
const enPunto = ahora.getUTCHours() % 6 === 0 && ahora.getUTCMinutes() < 15;

const lima = (iso) => new Date(Date.parse(iso) - 5 * 3600e3).toISOString().replace(/^\d+-(\d+)-(\d+)T(\d+:\d+).*/, '$3 del $2/$1');
/** Lo que contestó, o un objeto vacío si no era JSON. */
const leido = (r) => { try { return JSON.parse(r.data) || {}; } catch (e) { return {}; } };
const porque = (r) => (r.error ? String(r.error.message || r.error.description || r.error.code || JSON.stringify(r.error)).slice(0, 200) : `HTTP ${r.statusCode}`);

const DEL_RESPALDO = {
  falla: (x) => `El respaldo falló: ${x.fallas.join('; ')}`,
  envio: (x) => `Google dejó de enviar el pronóstico y lo está enviando este respaldo${x.titular ? `. La última imagen que envió otro es la de las ${lima(x.titular)}` : ''}`,
};
/** El primer aviso sale a la segunda vuelta seguida: una suelta se arregla sola. */
function delRespaldo(r) {
  if (!r) return [];
  const x = leido(r);
  if (!x.resultado) return [{ dice: `El respaldo no contesta en ${cfg.calcula}: ${porque(r)}`, toca: enPunto }];
  const dice = DEL_RESPALDO[x.resultado];
  return dice ? [{ dice: dice(x), toca: x.seguidas % VUELTAS === 2 }] : [];
}

function deLaPagina(r) {
  const x = leido(r);
  if (!('horasDesdeTormentas' in x)) return [{ dice: `El sitio no dice cómo va el pronóstico: ${porque(r)}`, toca: enPunto }];
  const h = x.horasDesdeTormentas;
  if (typeof h !== 'number') return [{ dice: 'El sitio no tiene ningún pronóstico de tormentas', toca: enPunto }];
  if (h <= TARDE) return [];
  return [{ dice: `El último pronóstico publicado es de hace ${Math.round(h * 60)} minutos: a los 90 minutos de su imagen la página deja de mostrarlo`, toca: (h - TARDE) % 6 < UNA }];
}

/** A mano, siempre que haya un problema. */
const falla = (l) => l.some((p) => p.toca || $execution.mode === 'test');

const problemas = [...delRespaldo(pedido), ...deLaPagina(pagina)];
const dice = problemas.map((p) => p.dice).join('. ');
if (falla(problemas)) throw new Error(dice);
return [{ json: {
  resultado: dice ? 'con problemas; el aviso sale al empezar y cada 6 horas' : 'bien', dice,
  respaldo: pedido ? leido(pedido).resultado : 'sin respaldo', horas: leido(pagina).horasDesdeTormentas,
} }];
