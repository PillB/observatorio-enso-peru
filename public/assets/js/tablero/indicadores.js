// La pestaña «Indicadores»: todo lo que el tablero sabe, en una lista, con su clase (alerta, riesgo, desempeño o métrica), su
// ventana de detalle y la página donde se ve completo. No calcula ningún nivel: junta lo que ya dicen las filas, los
// bloques, los pronósticos propios y los documentos del sitio, para que nada quede solo en una subpestaña.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { acierto } from './acierto.js';
import { indicadores } from './afuera.js';
import { filasDeCiudades, filasDeRadar, SIN_LEER } from './ciudades.js';
import { cifra, deBoletin, nombreDe, PALABRA } from './cifras.js';
import { deMemoria, delBoletin, deSeries } from './indicadores-sitio.js';
import { fuentesAlDia, vencidos } from './modelo1.js';
import { detalleOficiales } from './oficiales.js';
import { detalleDimension } from './pantalla1.js';
import { temaDe } from './reciente.js';

export const CLASES = [
  ['alerta', 'Alertas', 'Avisos y estados que dio una institución'],
  ['riesgo', 'Riesgos (KRI)', 'Lo que puede empeorar: conteos, modelos y criterios del equipo. No son avisos oficiales'],
  ['desempeno', 'Desempeño (KPI)', 'Cómo está lo propio y qué tan al día llegan los datos'],
  ['metrica', 'Métricas', 'Cada medida que se lee, sin juzgarla'],
];

// --- Avisos oficiales ---------------------------------------------------------------------------------------------

const MAPA = { href: '../#/noticias', texto: 'Mapa' };
const son = (n, uno, varios) => `${fmtNumber(n)} ${n === 1 ? uno : varios}`;

function dichoOficiales(o) {
  if (!o) return ['sin_dato', 'Leyendo…'];
  if (o.estado === 'sin_dato') return ['sin_dato', 'No se pudieron leer: no se sabe si hay alguno'];
  const cuantos = `${son(o.filas.length, 'vigente', 'vigentes')}; en rojo, ${son(o.enRojo, 'departamento', 'departamentos')}`;
  if (o.estado === 'viejo') return ['atrasado', `Lo último que se leyó: ${cuantos}`];
  return ['conteo', `${cuantos}${o.dudas.length ? '. Puede haber más' : ''}`];
}

const PALABRA_CHIP = { sin_dato: 'Sin dato', atrasado: 'Atrasado', conteo: 'Conteo' };

function deAvisos(o, t) {
  const [tipo, texto] = dichoOficiales(o);
  const todos = { id: 'oficiales', clase: 'alerta', titulo: 'Avisos oficiales, todos los peligros', chip: [tipo, PALABRA_CHIP[tipo]], texto, hora: o?.leido || null, origen: 'SENAMHI, INDECI, DHN, IGP y otros', ir: MAPA, abre: ['oficiales', ''] };
  const uno = (m) => ({
    id: `aviso-${m.motivo}`, clase: 'alerta', titulo: m.motivo, chip: m.rango ? [`r${m.rango}`, PALABRA[m.rango]] : ['conteo', 'Sin nivel'],
    texto: `${son(m.avisos, 'aviso', 'avisos')}${m.donde.length ? `: ${m.donde.join(', ')}` : ''}${o.estado === 'viejo' ? '. Lectura atrasada' : ''}`, hora: o.leido, origen: 'Aviso oficial', ir: MAPA,
    cuerpo: () => detalleOficiales(o, t, m.motivo),
  });
  return [todos, ...[...(o?.motivos || [])].sort((a, b) => b.rango - a.rango).map(uno)];
}

// --- Frente externo -------------------------------------------------------------------------------------------------------

/** Los temas cuyo nivel lo da una institución. Los demás cuentan o anticipan. */
const DE_ALERTA = ['lluvia', 'rios', 'quebradas', 'enfen'];

const deTema = (demo) => (f) => ({
  id: `tema-${f.id}`, clase: DE_ALERTA.includes(f.id) ? 'alerta' : 'riesgo', titulo: f.titulo, chip: [f.chip, f.palabra], hora: f.hora, boletin: f.boletin, ejemplo: demo.externo && 'externo', origen: f.modelo ? 'Modelo' : f.propio ? 'Criterio del tablero' : '',
  texto: [f.texto, f.cifra, f.falta && `sin dato: ${f.falta}`].filter(Boolean).join('; '), ir: { href: `#/detalle/${f.id}`, texto: 'Detalle' }, abre: ['dimension', f.id],
});

const ESTADO = { atrasado: 'Atrasado', sin_dato: 'Sin dato' };
/** El que representa a su familia: vigente, del nivel más alto, del país antes que de un lugar y con el número mayor. */
const mejor = (a, b) => (b.estado === 'vigente') - (a.estado === 'vigente') || (b.rango ?? -1) - (a.rango ?? -1) || (b.ambito.nivel === 'nacional') - (a.ambito.nivel === 'nacional') || (b.valor ?? 0) - (a.valor ?? 0);

function chipDe(i) {
  if (i.estado !== 'vigente') return [i.estado, ESTADO[i.estado]];
  return i.rango === null ? ['conteo', 'Conteo'] : [`r${i.rango}`, PALABRA[i.rango]];
}

function deFamilia(lista, grupo, demo, t) {
  const [i] = [...lista].sort(mejor), modelo = i.clase === 'modelo' ? ' (modelo)' : '';
  return {
    id: `familia-${i.familia}`, clase: 'metrica', grupo, titulo: `${nombreDe(i)}${modelo}`, chip: chipDe(i), hora: i.datosHasta, boletin: deBoletin(i), ejemplo: demo.externo && 'externo', origen: i.institucion,
    texto: [`${i.ambito.nombre}${cifra(i) ? `: ${cifra(i)}` : ''}`, i.estado !== 'atrasado' && i.motivo, lista.length > 1 && `${fmtNumber(lista.length)} lugares`].filter(Boolean).join('; '), ir: { href: `#/detalle/${temaDe(i)}`, texto: 'Detalle' },
    cuerpo: () => detalleDimension({ id: 'familia', lista, texto: '' }, t),
  };
}

/** Una métrica por cada cosa que mide un lector: la de un lector nuevo aparece sola, sin tocar este archivo. */
function familias({ docs, filas, demo, t }) {
  const por = new Map();
  for (const i of indicadores(docs, t)) por.set(`${temaDe(i)}:${i.familia}`, [...(por.get(`${temaDe(i)}:${i.familia}`) || []), i]);
  const orden = new Map(filas.map((f, k) => [f.id, [k, f.titulo]]));
  const lugar = (l) => orden.get(temaDe(l[0])) || [orden.size, 'Otros temas'];
  return [...por.values()].sort((a, b) => lugar(a)[0] - lugar(b)[0]).map((l) => deFamilia(l, lugar(l)[1], demo, t));
}

// --- Modelos propios y lo que no cuadra ----------------------------------------------------------------------------

const VIENE = { href: '#/viene', texto: 'Lo que viene' };

const deAvance = (a) => ({
  id: `avance-${a.id}`, clase: 'riesgo', titulo: a.titulo, chip: a.hay ? ['conteo', 'Modelo'] : ['sin_dato', 'Sin señal'], texto: a.texto, hora: null, origen: 'Modelo propio', ir: a.enlace ? { href: a.enlace, texto: 'Ver el mapa' } : VIENE,
  cuerpo: () => html`<p>${a.texto}</p><p>Es un pronóstico de este tablero, no un aviso oficial: los avisos los emite el SENAMHI. «Sin señal» quiere decir que el modelo no marca nada o que no hay dato; el texto dice cuál de los dos.</p>${a.enlace ? html`<p><a href="${a.enlace}">Abrir la página completa</a></p>` : ''}`,
});

const deLluvia = ({ proximo, demo }) => ({
  id: 'lluvia-prevista', clase: 'riesgo', titulo: 'Lluvia fuerte prevista', chip: proximo ? ['conteo', 'Modelo'] : ['sin_dato', 'Sin dato'], texto: proximo ? proximo.titular : 'Sin proyección de lluvia vigente', hora: null, origen: 'ECMWF', ejemplo: demo.prospectiva && 'prospectiva', ir: VIENE, abre: ['tabla', ''],
});

function deContraste({ contraste: c, demo }) {
  const nada = c.sinInterno, texto = nada ? 'Sin datos internos no hay con qué comparar' : `${son(c.noCuadran, 'no cuadra', 'no cuadran')}, ${son(c.cuadran, 'cuadra', 'cuadran')} y ${son(c.faltan, 'comparación sin dato', 'comparaciones sin dato')}`;
  return { id: 'contraste', clase: 'riesgo', titulo: 'Lo que no cuadra', chip: nada ? ['sin_dato', 'Sin dato'] : ['conteo', 'Conteo'], texto, hora: null, origen: 'Frente externo contra frente interno', ejemplo: demo.interno && 'interno', ir: { href: '#/', texto: 'Cómo amaneció' }, abre: ['todas', ''] };
}

// --- Frente interno y desempeño -------------------------------------------------------------------------------------------

const deBloque = (demo) => (b) => ({
  id: `bloque-${b.id}`, clase: 'desempeno', titulo: b.titulo, chip: b.vencidos ? ['vencido', son(b.vencidos, 'vencido', 'vencidos')] : ['conteo', 'Al día'], texto: html`<b>${b.grande}</b> ${b.texto}`, hora: b.hora, origen: 'Datos internos', ejemplo: demo.interno && 'interno', ir: { href: `#/detalle/${b.id}`, texto: 'Detalle' }, abre: ['bloque', b.id],
});

function deMedidas({ medidas, demo }) {
  const vencidas = medidas.filter((m) => m.vencida).length;
  return { id: 'medidas', clase: 'desempeno', titulo: 'Medidas en marcha', chip: vencidas ? ['vencido', son(vencidas, 'vencida', 'vencidas')] : ['conteo', 'Conteo'], texto: son(medidas.length, 'medida viva', 'medidas vivas'), hora: null, origen: 'Datos internos', ejemplo: demo.interno && 'interno', ir: { href: '#/detalle/medida', texto: 'Detalle' }, abre: ['medidas', ''] };
}

const interno = (v) => {
  if (!v.hayInterno) return [{ id: 'interno', clase: 'desempeno', titulo: 'Datos internos', chip: ['sin_dato', 'Sin dato'], texto: 'Ingrese para verlos', hora: null, origen: '', cuerpo: () => html`<p>Sin datos internos en esta sesión.</p>` }];
  const n = vencidos(v.bloques);
  return [...v.bloques.map(deBloque(v.demo)), deMedidas(v),
    { id: 'vencidos', clase: 'desempeno', titulo: 'Datos internos vencidos', chip: ['conteo', 'Conteo'], texto: n ? `${fmtNumber(n)} por actualizar` : 'Ninguno', hora: null, origen: 'Datos internos', ejemplo: v.demo.interno && 'interno', abre: ['vencidos', ''] }];
};

function deCalidad({ docs, demo, t }) {
  const f = fuentesAlDia(docs.externo, t), { medido, texto } = acierto(docs.prospectiva);
  return [
    { id: 'fuentes', clase: 'desempeno', titulo: 'Fuentes externas al día', chip: f ? ['conteo', 'Conteo'] : ['sin_dato', 'Sin dato'], texto: f ? `${f.bien} de ${f.total}` : 'No llegó el corte externo', hora: docs.externo?.corte || null, origen: 'Tablero', ejemplo: demo.externo && 'externo', ...(f ? { abre: ['fuentes', ''] } : { cuerpo: () => html`<p>No llegó el corte externo: no se sabe qué fuentes están al día.</p>` }) },
    { id: 'acierto', clase: 'desempeno', titulo: 'Acierto del pronóstico de lluvia', chip: medido ? ['conteo', 'Medido'] : ['sin_dato', 'Sin comprobar'], texto, hora: null, origen: medido ? 'ECMWF contra pluviómetros del SENAMHI' : '', ejemplo: demo.prospectiva && 'prospectiva', ir: VIENE, abre: ['verificacion', ''] },
  ];
}

/** Un documento del sitio con otra forma cuesta sus filas, no la pestaña: salen como si no hubiera llegado. */
function seguro(filasDe, doc, t, enSuLugar = null) {
  try {
    return filasDe(doc, t);
  } catch (x) {
    console.error('Tablero, indicadores:', x);
    return filasDe(enSuLugar, t);
  }
}

/** Todas las filas, en el orden en que salen. ``sitio``: {boletin, series, memoria, radar}, los documentos públicos leídos. */
export function reune(v, sitio) {
  const filas = [
    ...seguro(filasDeRadar, sitio.radar, v.t, SIN_LEER), ...seguro(filasDeCiudades, v.tormentas, v.t), ...deAvisos(v.oficiales, v.t), ...v.filas.map(deTema(v.demo)), ...familias(v), ...seguro(deSeries, sitio.series, v.t),
    deLluvia(v), ...v.avances.map(deAvance), ...seguro(delBoletin, sitio.boletin, v.t), deContraste(v),
    ...interno(v), ...deCalidad(v), ...seguro(deMemoria, sitio.memoria),
  ];
  return filas.map((f) => ({ ...f, abre: f.abre || ['indicador', f.id] }));
}
