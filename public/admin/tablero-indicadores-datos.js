// Los indicadores del frente interno, sin pantalla: cuáles se pueden elegir en cada tema, cómo se arma lo que se guarda y cómo se leen varios pegados.
import { TEMAS_INTERNOS, enSuOrden } from '../assets/js/tablero/indicadores-base.js';
import { validar } from './tablero-form.js';
import { leerTabla, llano } from './tablero-pegar.js';
import { aUtc, numeroDe } from './tablero-piezas.js';

export const DEL_VALOR = { id: 'valor', tipo: 'numero' };
export const claveDe = (r) => r.id.slice('indicador:'.length);
export const temaDe = (id) => TEMAS_INTERNOS.find((t) => t.id === id);

/** Los que se pueden elegir en un tema: los guardados y los de la lista que todavía no tienen valor. {clave, nombre, vigente} */
export function opcionesDe(tema, registros) {
  const hay = enSuOrden(registros.filter((r) => r.tema === tema)).map((r) => ({ clave: claveDe(r), nombre: r.nombre, vigente: r }));
  const claves = new Set(registros.map(claveDe));
  return [...hay, ...temaDe(tema).base.filter(([clave]) => !claves.has(clave)).map(([clave, nombre]) => ({ clave, nombre, vigente: null }))];
}
export const porNombre = (opciones, nombre) => opciones.find((o) => llano(o.nombre) === llano(nombre));

const oNada = (s) => (String(s ?? '').trim() || null);
/** El registro que se envía. Lo que el formulario no pregunta de un indicador que ya existe queda como estaba. */
export function registroDe({ tema, nombre, valor, unidad, corte, comentario, sentido }, vigente) {
  return {
    tema, nombre: vigente?.nombre ?? String(nombre).trim(), valor: oNada(valor) === null ? null : numeroDe(valor, DEL_VALOR), unidad: oNada(unidad),
    sentido: vigente?.sentido ?? sentido ?? 'peor', comentario: oNada(comentario), visible: true, nota: '', corte,
  };
}

/** Las fallas de un valor que se escribe. Sin número no se guarda: quitar un valor se pide aparte. */
export function fallasDe(r, ahora) {
  const fallas = validar('indicador', r);
  if (r.valor === null) fallas.push({ campo: 'valor', mensaje: 'Escriba el valor. Si no hay ninguno, escriba 0.' });
  return r.corte > ahora && !fallas.some((f) => f.campo === 'corte') ? [...fallas, { campo: 'corte', mensaje: 'La fecha y la hora no pueden ser futuras.' }] : fallas;
}

// --- Varios a la vez ------------------------------------------------------------------------------------------------

const DIA_PRIMERO = /^(\d{1,2})[/-](\d{1,2})[/-](\d{4})[ ,T]+(\d{1,2}):(\d\d)$/, ANO_PRIMERO = /^(\d{4})-(\d\d)-(\d\d)[ T]+(\d{1,2}):(\d\d)$/;
const dos = (x) => String(x).padStart(2, '0');
/** «31/12/2026 14:30» o «2026-12-31 14:30», en hora de Lima. Vacía es ahora; si no se entiende, queda como texto y se marca. */
export function horaDe(texto, ahora) {
  const s = texto.trim();
  if (!s) return ahora;
  const [, d, m, a, h, min] = DIA_PRIMERO.exec(s) || [], [, a2, m2, d2, h2, min2] = ANO_PRIMERO.exec(s) || [];
  if (!a && !a2) return s;
  const local = a ? `${a}-${dos(m)}-${dos(d)}T${dos(h)}:${min}` : `${a2}-${m2}-${d2}T${dos(h2)}:${min2}`;
  const t = Date.parse(`${local}:00Z`); // el 31 de febrero se leería como 3 de marzo
  return Number.isNaN(t) || new Date(t).toISOString().slice(0, 16) !== local ? s : aUtc(local);
}

const SIN_TEMA = `Escriba uno de estos temas: ${TEMAS_INTERNOS.map((t) => t.nombre).join(', ')}.`;
/** Un indicador que ya existe, el de la lista que aún no tiene valor o uno que se crea. */
function cualEs(tema, nombre, registros, nueva) {
  const o = porNombre(opcionesDe(tema, registros), nombre);
  return o ? { ...o, crea: false } : { clave: nueva(tema, nombre), nombre, vigente: null, crea: true };
}
const SENTIDOS = { empeora: 'peor', peor: 'peor', mejora: 'mejor', mejor: 'mejor', neutro: 'neutro' };
/** null si no lo dice; undefined si no se entiende. */
const sentidoDe = (texto) => (oNada(texto) === null ? null : SENTIDOS[llano(texto)]);
function leeFila(celdas, linea, { registros, ahora, nueva }) {
  const [deTema, nombre, valor, unidad, hora, comentario, siSube] = Array.from({ length: 7 }, (_, i) => celdas[i] ?? '');
  const tema = TEMAS_INTERNOS.find((t) => llano(t.nombre) === llano(deTema));
  if (!tema) return { linea, nombre, fallas: [{ campo: 'tema', mensaje: SIN_TEMA }] };
  const { clave, nombre: suyo, vigente, crea } = cualEs(tema.id, nombre, registros, nueva);
  const registro = registroDe({ tema: tema.id, nombre: suyo, valor, unidad: unidad || vigente?.unidad, corte: horaDe(hora, ahora), comentario }, vigente);
  const sentido = sentidoDe(siSube), fallas = fallasDe(registro, ahora);
  if (sentido) registro.sentido = sentido;
  return { linea, nombre: registro.nombre, clave, vigente, registro, crea, fallas: sentido === undefined ? [...fallas, { campo: 'sentido', mensaje: 'En «Si sube» escriba empeora, mejora o neutro, o déjela vacía.' }] : fallas };
}

/** Lo pegado, una fila por valor: tema, indicador, valor, unidad, fecha y hora, comentario y si subir empeora o mejora. La fila de títulos es opcional. No guarda nada. */
export function leerVarios(texto, { registros, ahora, claveNueva, claves = new Map() }) {
  // dos filas del mismo indicador nuevo son el mismo indicador
  const nueva = (tema, nombre) => { const k = `${tema}|${llano(nombre)}`; if (!claves.has(k)) claves.set(k, claveNueva()); return claves.get(k); };
  const filas = leerTabla(texto).map((celdas, i) => ({ celdas, linea: i + 1 })).filter(({ celdas }) => llano(celdas[0]) !== 'tema');
  return filas.map(({ celdas, linea }) => leeFila(celdas, linea, { registros, ahora, nueva }));
}

/** En tandas, del más viejo al más nuevo: el servidor recibe cada indicador una vez por envío. */
export function enTandas(filas) {
  const tandas = [], van = new Map();
  for (const f of [...filas].sort((a, b) => (a.registro.corte < b.registro.corte ? -1 : 1))) {
    const k = van.get(f.clave) ?? 0;
    van.set(f.clave, k + 1);
    (tandas[k] ??= []).push(f);
  }
  return tandas;
}
