// La forma mínima de los documentos de los robots. No los interpreta: comprueba lo que, si falta, deja la pantalla vacía
// o con un color que no existe mientras parece estar al día. El esquema completo lo valida cada robot antes de enviar.
//
// En `tormentas`, una lista de tormentas vacía es una respuesta («no se ve ninguna») y por eso se acepta. Lo que no puede
// faltar son las ventanas: sin ellas, «no hay tormentas» y «no hay dato» se verían igual. Y tiene que decir cuándo vence, y que
// sea pronto: sin esa hora, la página seguiría mostrando como vigente una proyección de hace una semana.

import { ARCHIVOS } from './alimentos-archivos.js';
import { horaValida } from './tablero-base.js';
import { noEsPublico } from './tablero-publico.js';

const ESTADOS = { fuentes: ['ok', 'atrasado', 'sin_dato', 'error'], corridas: ['ok', 'atrasado', 'sin_dato', 'error'], indicadores: ['vigente', 'atrasado', 'sin_dato'] };
/** Las listas de cada documento y si pueden venir vacías. Sin fuentes, corridas o indicadores no hay nada que mostrar. */
const LISTAS = {
  externo: { fuentes: false, indicadores: false },
  publico: { fuentes: false, indicadores: false },
  prospectiva: { corridas: false, pronosticos: true, expuestos: true, verificacion: true },
  tormentas: { ventanas: false, tormentas: true, distritos: true },
  alimentos: {},  // sin listas: cada archivo tiene su formato
  radar: { radares: true },  // vacía, solo con lo que pide `diceAlgo`
};
const CON_NIVEL = new Set(['indicadores', 'pronosticos']);

const esObjeto = (x) => x !== null && typeof x === 'object' && !Array.isArray(x);
const rangoValido = (r) => r === null || (Number.isInteger(r) && r >= 0 && r <= 3);
const nivelValido = (n) => n === null || (esObjeto(n) && rangoValido(n.rango));

/** ``corto``: en `tablero-externo/2` un campo vacío no se escribe, y uno sin nivel es uno que no lo tiene. */
function fallaDeFila(lista, x, corto) {
  if (!esObjeto(x)) return 'no es un objeto';
  if (ESTADOS[lista] && !ESTADOS[lista].includes(x.estado)) return 'estado desconocido';
  return CON_NIVEL.has(lista) && !nivelValido(corto ? x.nivel ?? null : x.nivel) ? 'nivel sin un rango de 0 a 3 o null' : null;
}

function fallaDeLista(lista, filas, vacia, corto) {
  if (!Array.isArray(filas)) return `${lista}: falta la lista.`;
  if (!filas.length && !vacia) return `${lista}: la lista está vacía.`;
  const i = filas.findIndex((x) => fallaDeFila(lista, x, corto));
  return i < 0 ? null : `${lista}[${i}]: ${fallaDeFila(lista, filas[i], corto)}.`;
}

/** Lo más que puede valer una proyección de tormentas desde que se calculó. El motor le da 90 minutos desde la imagen. */
const VALE_MS = 2 * 3600e3;

function fallaDeHoras(doc) {
  if (!horaValida(doc.imagen?.hora)) return 'imagen.hora: debe ser una hora UTC con segundos y Z.';
  if (!horaValida(doc.venceEn)) return 'venceEn: debe ser una hora UTC con segundos y Z.';
  const vale = Date.parse(doc.venceEn) - Date.parse(doc.generadoEn);
  return vale > 0 && vale <= VALE_MS ? null : 'venceEn: debe ser posterior a generadoEn, por dos horas como mucho.';
}

/** Cada radar con su hora y su vencimiento: el motor le da 2 horas y cuarto desde la imagen. */
const RADAR_MS = 2.25 * 3600e3;
const RADARES = new Set(['PIU', 'ICA', 'LIM']);

/**
 * Sin ningún pronóstico, el documento todavía dice algo si trae la hora de la última imagen de un radar al que no se le puede creer: así se sabe
 * que ese sigue vivo cuando el otro se calla. Sin eso no hay nada que mostrar.
 */
const diceAlgo = ({ sinComprobar, ultimas }, generado) => Array.isArray(sinComprobar) && sinComprobar.some((k) => RADARES.has(k) && horaValida(ultimas?.[k]) && Date.parse(ultimas[k]) <= generado);

function fallaDeRadares(doc) {
  const { radares, ventanas, generadoEn } = doc;
  if (!Array.isArray(ventanas) || !ventanas.length) return 'ventanas: falta la lista.';
  if (!radares.length && !diceAlgo(doc, Date.parse(generadoEn))) return 'radares: la lista está vacía y no dice de cuándo es la última imagen de un radar sin comprobar.';
  const generado = Date.parse(generadoEn);
  const vigente = ({ imagen, venceEn }) => horaValida(imagen) && horaValida(venceEn) && Date.parse(imagen) <= generado && generado < Date.parse(venceEn) && Date.parse(venceEn) - Date.parse(imagen) <= RADAR_MS;
  const i = radares.findIndex((r) => !RADARES.has(r.clave) || !vigente(r));
  return i < 0 ? null : `radares[${i}]: debe ser PIU, ICA o LIM, con la imagen anterior a generadoEn y vencer después, a 2 horas y cuarto de la imagen como mucho.`;
}

/** Los archivos de «Alimentos», cada uno con su formato. Sin el estado no se sabe cuándo se revisó cada fuente: no se recibe. */
function fallaDeArchivos({ archivos }) {
  if (!esObjeto(archivos)) return 'archivos: faltan.';
  const malo = Object.keys(archivos).find((n) => !Object.hasOwn(ARCHIVOS, n) || archivos[n]?.schema !== ARCHIVOS[n]);
  if (malo !== undefined) return `archivos: ${Object.hasOwn(ARCHIVOS, malo) ? `${malo} con otro formato` : 'uno que la página no usa'}.`;
  return horaValida(archivos['estado.json']?.revisado) ? null : 'archivos: estado.json no dice cuándo se revisó.';
}

/** Lo que solo se le pide a un tipo de documento. */
const PROPIAS = { alimentos: fallaDeArchivos, tormentas: fallaDeHoras, radar: fallaDeRadares, publico: noEsPublico };

/** Qué le falta al documento para poder mostrarse, o null. El mensaje nombra el lugar, no el valor. */
export function fallaDeForma(tipo, doc) {
  for (const [lista, vacia] of Object.entries(LISTAS[tipo])) {
    const f = fallaDeLista(lista, doc[lista], vacia, doc.schema === 'tablero-externo/2');
    if (f) return f;
  }
  return PROPIAS[tipo]?.(doc) ?? null;
}
