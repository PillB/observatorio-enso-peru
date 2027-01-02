// ¿Qué avisos vigentes del SENAMHI no están en el sitio publicado? Los meteorológicos y los hidrológicos, por su número.
//
// Del 23 al 30 de diciembre de 2026, sin contar las publicaciones por cambios de código, 88 avisos esperaron la siguiente
// publicación 6 horas de mediana y hasta 25. Aquí solo se compara: qué hacer lo decide pronostico-turno.cjs, en cada vuelta del tablero.
//
// Solo se mira si falta, no si sobra: un aviso que el SENAMHI ya retiró sigue en el sitio hasta la publicación que viene.
//
// Las pruebas (python/tests/js/avisos-faltan.test.mjs) le pasan un `fetch` de mentira con respuestas archivadas.
'use strict';

const GEO = 'https://idesep.senamhi.gob.pe/geoserver';
const PIDE = 'service=WFS&version=1.0.0&request=GetFeature&outputFormat=application/json';
/** Los publicados. La misma capa que lee enso/news.py. */
const RIOS = `${GEO}/ows?${PIDE}&typeName=g_dbphisis:aviso_hidro_pub&propertyName=num_aviso,nivel,fecha_hora`;
/** El mapa del día `k` de un aviso meteorológico. La misma capa y el mismo filtro que enso/senamhi_idesep.py. */
const mapa = (num, k, anio) => `${GEO}/g_aviso/ows?${PIDE}&typeName=g_aviso:view_aviso&viewparams=qry:${num}_${k}_${anio}`
  + '&propertyName=nro_aviso,nro_mapa,nivel,fech_fin,pub&cql_filter=cod_even%3C%3E13';
const DE_RIOS = 'news-senamhi-hidrologicos';
/** Escalas del SENAMHI (enso/severity.py): los de ríos van de 1 a 3, con 2 = naranja; los meteorológicos, de 1 a 4, con 3 = naranja. */
const NARANJA_RIOS = 2, NARANJA = 3;
/** `pub`: 4, cancelado; 5, reemplazado. Uno que no se conoce cuenta como publicado. */
const CERRADOS = new Set(['4', '5']);
/** Un aviso meteorológico tiene un mapa por día, hasta siete. */
const MAX_MAPAS = 7;
/** Después del último número conocido se miran hasta MAX_NUEVOS, y se para tras HUECO seguidos sin mapa (enso/avisos_mapas.py). */
const HUECO = 3, MAX_NUEVOS = 20;
const LIMA_MS = 5 * 3_600_000;
/** La capa de ríos responde a veces sin ningún aviso y, segundos después, con todos: 11 de 36 lecturas el 31-12-2026 de 14:45 a 15:00
 *  de Lima, hasta dos seguidas. Vacía se vuelve a pedir, como en enso/news.py; si sigue vacía se cree, que fuera de lluvias lo está. */
const VACIA_VECES = 5, VACIA_PAUSA_MS = 10_000;
const pausa = (ms) => new Promise((sigue) => { setTimeout(sigue, ms); });

async function filas(fetch, url) {
  const r = await fetch(url, { signal: AbortSignal.timeout(30_000) });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const { features } = await r.json();
  if (!Array.isArray(features)) throw new Error('la respuesta no trae la lista de avisos');
  return features.map((f) => f.properties);
}

const numero = (nivel) => Number(/\d+/.exec(String(nivel))?.[0]);
/** Un nivel que no se entiende cuenta como fuerte: el error ruidoso. */
const fuerte = (nivel, desde) => !(numero(nivel) < desde);

async function listaDeRios(fetch, espera) {
  let suyos = await filas(fetch, RIOS);
  for (let i = 0; i < VACIA_VECES && !suyos.length; i += 1) {
    await espera(VACIA_PAUSA_MS);
    suyos = await filas(fetch, RIOS);
  }
  return suyos;
}

async function rios(fetch, alertas, espera) {
  const hay = new Set(alertas.filter((a) => a.source === DE_RIOS).map((a) => /N° 0*(\d+)/.exec(a.title)?.[1]));
  const suyos = await listaDeRios(fetch, espera);
  if (suyos.some((p) => !Number.isInteger(p.num_aviso))) throw new Error('un aviso llegó sin número: ¿cambió la capa?');
  return suyos.filter((p) => !hay.has(String(p.num_aviso)))
    .map((p) => ({ clave: `H${p.num_aviso}`, nombre: `aviso hidrológico N° ${p.num_aviso}`, fuerte: fuerte(p.nivel, NARANJA_RIOS) }));
}

/** Los mapas de un aviso que no están cerrados, y si el número existe. */
async function delAviso(fetch, num, anio) {
  const abiertos = [];
  for (let k = 1; k <= MAX_MAPAS; k += 1) {
    const suyas = await filas(fetch, mapa(num, k, anio));
    if (!suyas.length) return { existe: k > 1, abiertos };
    abiertos.push(...suyas.filter((p) => !CERRADOS.has(String(p.pub))));
  }
  return { existe: true, abiertos };
}

/** Con «Nivel 1» en todo el mapa no hay aviso, y el sitio no lo muestra. */
const sigue = (mapas, ahora) => mapas.some((p) => numero(p.nivel) !== 1 && !(Date.parse(p.fech_fin) < ahora));

/** Los vigentes o por empezar con número mayor que `desde`. */
async function siguientes(fetch, anio, desde, ahora) {
  const out = [];
  for (let num = desde + 1, vacios = 0; vacios < HUECO && num <= desde + MAX_NUEVOS; num += 1) {
    const { existe, abiertos } = await delAviso(fetch, num, anio);
    vacios = existe ? 0 : vacios + 1;
    if (sigue(abiertos, ahora)) {
      out.push({ clave: `M${anio}-${num}`, nombre: `aviso meteorológico N° ${num} de ${anio}`, fuerte: abiertos.some((p) => fuerte(p.nivel, NARANJA)) });
    }
  }
  return out;
}

/** El último aviso meteorológico que el sitio conoce, o null si no tiene ninguno. En enero la numeración empieza de nuevo. */
function ultimo(alertas) {
  const suyos = alertas.map((a) => a.aviso).filter((v) => v?.num && v.year);
  return suyos.length ? suyos.reduce((a, b) => (b.year - a.year || b.num - a.num) > 0 ? b : a) : null;
}

/** Los años que hay que mirar y desde qué número: el del último conocido y, si ya empezó otro, también ese desde el 1. */
function porMirar(alertas, ahora) {
  const visto = ultimo(alertas), hoy = new Date(ahora - LIMA_MS).getUTCFullYear();
  if (!visto) return [];
  return visto.year < hoy ? [[visto.year, visto.num], [hoy, 0]] : [[visto.year, visto.num]];
}

/** {faltan: [{clave, nombre, fuerte}], entero}. Una capa que no responde no tapa a las otras: se avisa, y `entero` dice que no se miró todo. */
async function compara({ fetch, core, alertas, ahora = Date.now(), espera = pausa }) {
  const anios = porMirar(alertas, ahora), out = { faltan: [], entero: anios.length > 0 };
  const lecturas = [['avisos hidrológicos', () => rios(fetch, alertas, espera)],
    ...anios.map(([anio, desde]) => [`avisos meteorológicos de ${anio}`, () => siguientes(fetch, anio, desde, ahora)])];
  if (!anios.length) core.warning('avisos meteorológicos: el sitio no tiene ninguno, y no se sabe por qué número seguir');
  for (const [que, lee] of lecturas) {
    try { out.faltan.push(...await lee()); } catch (e) {
      out.entero = false;
      core.warning(`${que}: no se pudo comparar con el sitio (${e.message})`);
    }
  }
  return out;
}

module.exports = { compara };
