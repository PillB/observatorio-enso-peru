// La pestaña «Indicadores»: todo lo que el tablero sabe, en una lista, con su clase (alerta, riesgo, desempeño o métrica), su
// ventana de detalle y la página donde se ve completo. No calcula ningún nivel: junta lo que ya dicen las filas, los
// bloques, los pronósticos propios y los documentos del sitio, para que nada quede solo en una subpestaña.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { acierto } from './acierto.js';
import { indicadores } from './afuera.js';
import { filasDeCiudades, filasDeRadar, SIN_LEER } from './ciudades.js';
import { cifra, deBoletin, nombreDe, PALABRA } from './cifras.js';
import { dePrecios } from './combustibles.js';
import { deDesbordes, dePluviometros } from './indicadores-estaciones.js';
import { deMemoria, delBoletin, deSeries } from './indicadores-sitio.js';
import { fuentesAlDia, vencidos } from './modelo1.js';
import { detalleOficiales, TEMA } from './oficiales.js';
import { detalleDimension } from './pantalla1.js';
import { deAvisos as mapaDeAvisos, deFamilias } from './zoom-ventana.js';
import { dicePico, enSuPeriodo, picosDe } from './periodo-filas.js';
import { esEvento, temaDe } from './reciente.js';
import { SUBPESTANAS } from './subpestanas.js';

export const CLASES = [
  ['alerta', 'Alertas', 'Avisos y estados que dio una institución'],
  ['riesgo', 'Riesgos (KRI)', 'Lo que puede empeorar: conteos, modelos y criterios del equipo. No son avisos oficiales'],
  ['desempeno', 'Desempeño (KPI)', 'Cómo está lo propio y qué tan al día llegan los datos'],
  ['metrica', 'Métricas', 'Cada medida que se lee, sin juzgarla. La que no tiene historia muestra lo último, también si se elige un periodo'],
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
    id: `aviso-${m.motivo}`, clase: 'alerta', titulo: m.motivo, chip: chipOficial(m.rango),
    texto: `${son(m.avisos, 'aviso', 'avisos')}${m.donde.length ? `: ${m.donde.join(', ')}` : ''}${o.estado === 'viejo' ? '. Lectura atrasada' : ''}`, hora: o.leido, origen: 'Aviso oficial', ir: MAPA,
    mapa: () => mapaDeAvisos(o.filas.filter((f) => f.motivo === m.motivo)), cuerpo: () => detalleOficiales(o, t, m.motivo),
  });
  return [todos, ...[...(o?.motivos || [])].sort((a, b) => b.rango - a.rango).map(uno)];
}

// --- Frente externo -------------------------------------------------------------------------------------------------------

/** Los temas cuyo nivel lo da una institución. Los demás cuentan o anticipan. */
const DE_ALERTA = ['lluvia', 'rios', 'quebradas', 'lagunas', 'enfen'];

/** La página de cada tema en «Datos públicos». Sin ella, o si se retira, la fila lleva a su «Detalle». */
const PAGINA = { agua: 'agua', transporte: 'vias', combustible: 'combustible', medicinas: 'medicinas', alimentos: 'precios', social: 'protestas' };
const irDe = (id) => (SUBPESTANAS.some((s) => s.id === PAGINA[id]) ? { href: `#/publico/${PAGINA[id]}`, texto: 'Página pública' } : { href: `#/detalle/${id}`, texto: 'Detalle' });

const deTema = (demo) => (f) => ({
  id: `tema-${f.id}`, clase: DE_ALERTA.includes(f.id) ? 'alerta' : 'riesgo', titulo: f.titulo, chip: [f.chip, f.palabra], hora: f.hora, boletin: f.boletin, ejemplo: demo.externo && 'externo', origen: f.modelo ? 'Modelo' : f.propio ? 'Criterio del tablero' : '',
  texto: [f.texto, f.cifra, f.falta && `sin dato: ${f.falta}`].filter(Boolean).join('; '), ir: irDe(f.id), abre: ['dimension', f.id],
});

const rangoDe = (chip) => (/^r\d$/.test(chip[0]) ? Number(chip[0][1]) : -1);
const algunos = (l) => (l.length > 4 ? `${l.slice(0, 3).join(', ')} y ${fmtNumber(l.length - 3)} más` : l.join(', '));

const chipOficial = (rango) => (rango ? [`r${rango}`, PALABRA[rango]] : ['conteo', 'Sin nivel']);
/** ¿El aviso dice más que la fila? Uno sin nivel legible (rango 0) también: «Sin aviso» o «Sin dato» lo taparían. */
const diceMas = (m, f) => m.rango > Math.max(rangoDe(f.chip), 0) || (!m.rango && rangoDe(f.chip) <= 0);

/** La fila de un tema con los avisos oficiales del mismo peligro. Son dos lecturas, cada una con su hora: manda el nivel más
 * alto, con la hora de quien lo dice, y la ventana trae las dos. */
function conAvisos(f, fila, m, o, t) {
  return {
    ...f, ...(diceMas(m, f) ? { chip: chipOficial(m.rango), hora: o.leido, boletin: false } : {}), abre: null,
    texto: `${f.texto}. ${son(m.avisos, 'aviso oficial', 'avisos oficiales')}${m.donde.length ? `: ${algunos(m.donde)}` : ''}${o.estado === 'viejo' ? ' (lectura atrasada)' : ''}`,
    cuerpo: () => html`${detalleDimension(fila, t)}<h3>Avisos oficiales vigentes</h3>${detalleOficiales(o, t, m.motivo)}`,
  };
}

/** Avisos y temas, un peligro por fila, primero el nivel más alto. Con datos de ejemplo no se juntan: un aviso de verdad no se
 * mezcla con una fila inventada. */
function peligros({ oficiales: o, filas, demo, t }) {
  const [todos, ...avisos] = deAvisos(o, t), suyo = (f) => !demo.externo && o?.motivos.find((m) => TEMA[m.motivo] === f.id);
  const juntos = new Set(filas.map((f) => suyo(f)?.motivo).filter(Boolean).map((m) => `aviso-${m}`));
  const temas = filas.map((f) => (suyo(f) ? conAvisos(deTema(demo)(f), f, suyo(f), o, t) : deTema(demo)(f)));
  const sueltos = [...avisos.filter((a) => !juntos.has(a.id)), ...temas.filter((f) => f.clase === 'alerta')];
  return [todos, ...sueltos.sort((a, b) => rangoDe(b.chip) - rangoDe(a.chip)), ...temas.filter((f) => f.clase !== 'alerta')];
}

const ESTADO = { atrasado: 'Atrasado', sin_dato: 'Sin dato' };
/** El que representa a su familia: vigente, del nivel más alto, del país antes que de un lugar y con el número mayor. */
const mejor = (a, b) => (b.estado === 'vigente') - (a.estado === 'vigente') || (b.rango ?? -1) - (a.rango ?? -1) || (b.ambito.nivel === 'nacional') - (a.ambito.nivel === 'nacional') || (b.valor ?? 0) - (a.valor ?? 0);

function chipDe(i) {
  if (i.estado !== 'vigente') return [i.estado, ESTADO[i.estado]];
  return i.rango === null ? ['conteo', 'Conteo'] : [`r${i.rango}`, PALABRA[i.rango]];
}

/** Familias donde cada indicador se llama como un solo hecho o lugar: su fila lleva el nombre del conjunto. */
const CONJUNTO = {
  'agua-nota': 'Notas oficiales sobre el agua, una por una',
  'corte-imprevisto': 'Cortes de agua imprevistos, uno por uno', 'corte-programado': 'Cortes de agua programados, uno por uno', 'corte-anunciado': 'Cortes de agua anunciados, uno por uno', 'corte-desague': 'Cortes de desagüe, uno por uno',
  tramo: 'Vías cerradas, una por una', 'via-limitada': 'Vías con paso restringido, una por una', 'via-demora': 'Vías con demora, una por una', protesta: 'Protestas, una por una',
  'luz-sin-retorno': 'Cortes de luz sin hora de retorno, uno por uno', 'luz-otro': 'Otros cortes de luz, uno por uno',
  'emergencia-suministro': 'Emergencias de suministro, una por una', 'emergencia-anunciada': 'Emergencias de suministro que aún no empiezan, una por una', 'medicina-falta': 'Notas sobre faltantes de medicinas, una por una', 'ayuda-alimento': 'Lugares a donde va la ayuda en alimentos, uno por uno', 'umbral-estacion': 'Lluvia acumulada en estaciones sobre su umbral',
};

/** De una lista de hechos: los que siguen vigentes, primero el último. Vacía si es una medida o si ninguno rige. */
const hechos = (lista) => lista.filter((i) => esEvento(i) && CONJUNTO[i.familia] && i.estado === 'vigente').sort((a, b) => (b.datosHasta || '').localeCompare(a.datosHasta || ''));
const dichoHechos = (vivos) => vivos.length > 0 && `${fmtNumber(vivos.length)} en la lista; ${vivos.length === 1 ? 'en' : 'lo último, en'} ${vivos[0].ambito.nombre}`;

const EN_SUS_DIAS = / en \d+ días$/;
/** El nombre y lo del periodo. Con una cifra del periodo, el «en 30 días» del nombre pasa a lo último, que es de lo que habla. */
function enSuTitulo(nombre, suyo) {
  const [dias = ''] = suyo ? nombre.match(EN_SUS_DIAS) || [] : [];
  return { titulo: nombre.replace(dias, ''), ultimo: `. Lo último${dias && `,${dias}`}: ` };
}

/** De cada estación, su mayor del periodo. Lo de hoy va debajo. */
const losPicos = (picos) => (picos.length ? html`<h3>El mayor de cada estación en el periodo</h3><ul>${picos.map((x) => html`<li><strong>${x.i.ambito.nombre}</strong>: ${dicePico(x)}</li>`)}</ul>` : '');

/** Lugares, y no filas: una familia puede traer varias del mismo lugar. */
function cuantosLugares(lista) {
  const son = new Set(lista.map((i) => i.ambito.codigo || i.ambito.nombre)).size;
  return son > 1 && `${fmtNumber(son)} lugares`;
}
function deFamilia(lista, grupo, { demo, t, filas, periodo }) {
  const vivos = hechos(lista), i = vivos[0] || [...lista].sort(mejor)[0], modelo = i.clase === 'modelo' ? ' (modelo)' : '';
  const suyo = enSuPeriodo(lista, filas, periodo), { titulo, ultimo } = enSuTitulo(CONJUNTO[i.familia] || nombreDe(i), suyo);
  return {
    id: `familia-${i.familia}`, clase: 'metrica', grupo, titulo: `${titulo}${modelo}`, chip: chipDe(i), hora: i.datosHasta, boletin: deBoletin(i), ejemplo: demo.externo && 'externo', origen: i.institucion,
    texto: [suyo, dichoHechos(vivos) || [`${i.ambito.nombre}${cifra(i) ? `: ${cifra(i)}` : ''}`, i.estado !== 'atrasado' && i.motivo, cuantosLugares(lista)].filter(Boolean).join('; ')].filter(Boolean).join(ultimo), ir: { href: `#/detalle/${temaDe(i)}`, texto: 'Detalle' },
    mapa: () => deFamilias(titulo, lista), cuerpo: () => html`${losPicos(picosDe(lista, periodo))}${detalleDimension({ id: 'familia', lista, texto: '' }, t)}`,
  };
}

/** Lo que ninguna fuente llena (``ext_manual``): existe para que la consola lo ofrezca, y lo que ahí se anota sale como un hecho aparte. En la lista eran cinco
 * «Sin dato» fijos, junto a las mismas cifras del COEN con su número. */
const sinLector = (i) => i.clase === 'manual' && !i.anotado && i.valor === null;
/** Una métrica por cada cosa que mide un lector: la de un lector nuevo aparece sola, sin tocar este archivo. */
function familias({ docs, filas, demo, t, periodo = 'hoy' }) {
  const por = new Map();
  for (const i of indicadores(docs, t).filter((x) => !sinLector(x))) por.set(`${temaDe(i)}:${i.familia}`, [...(por.get(`${temaDe(i)}:${i.familia}`) || []), i]);
  const orden = new Map(filas.map((f, k) => [f.id, [k, f.titulo]]));
  const lugar = (l) => orden.get(temaDe(l[0])) || [orden.size, 'Otros temas'];
  return [...por.values()].sort((a, b) => lugar(a)[0] - lugar(b)[0]).map((l) => deFamilia(l, lugar(l)[1], { demo, t, filas, periodo }));
}

// --- Modelos propios y lo que no cuadra ----------------------------------------------------------------------------

const VIENE = { href: '#/viene', texto: 'Lo que viene' };

const deAvance = (a) => ({
  id: `avance-${a.id}`, clase: 'riesgo', titulo: a.titulo, chip: a.hay ? ['conteo', 'Modelo'] : ['sin_dato', 'Sin señal'], texto: a.texto, hora: null, origen: 'Modelo propio', ir: a.enlace ? { href: a.enlace, texto: 'Ver el mapa' } : VIENE,
  cuerpo: () => html`<p>${a.texto}</p><p>Es un pronóstico de este tablero, no un aviso oficial. <span data-desde="2">«Sin señal»: el modelo no marca nada o no hay dato.</span></p>${a.enlace ? html`<p><a href="${a.enlace}">Abrir la página completa</a></p>` : ''}`,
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
  if (v.sinInterno) return [];
  if (!v.hayInterno) return [{ id: 'interno', clase: 'desempeno', titulo: 'Datos internos', chip: ['sin_dato', 'Sin dato'], texto: 'Ingrese para verlos', hora: null, origen: '', cuerpo: () => html`<p>Sin datos internos en esta sesión.</p>` }];
  const n = vencidos(v.bloques);
  return [...v.bloques.map(deBloque(v.demo)), deMedidas(v),
    { id: 'vencidos', clase: 'desempeno', titulo: 'Datos internos vencidos', chip: ['conteo', 'Conteo'], texto: n ? `${fmtNumber(n)} por actualizar` : 'Ninguno', hora: null, origen: 'Datos internos', ejemplo: v.demo.interno && 'interno', abre: ['vencidos', ''] }];
};

function deAcierto({ docs, demo, sinProyeccion }) {
  if (sinProyeccion) return [];
  const { medido, texto } = acierto(docs.prospectiva);
  return [{ id: 'acierto', clase: 'desempeno', titulo: 'Acierto del pronóstico de lluvia', chip: medido ? ['conteo', 'Medido'] : ['sin_dato', 'Sin dato'], texto, hora: null, origen: medido ? 'ECMWF contra pluviómetros del SENAMHI' : '', ejemplo: demo.prospectiva && 'prospectiva', ir: VIENE, abre: ['verificacion', ''] }];
}

function deCalidad({ docs, demo, t }) {
  const f = fuentesAlDia(docs.externo, t);
  return [
    { id: 'fuentes', clase: 'desempeno', titulo: 'Fuentes externas al día', chip: f ? ['conteo', 'Conteo'] : ['sin_dato', 'Sin dato'], texto: f ? `${f.bien} de ${f.total}` : 'No llegó el corte externo', hora: docs.externo?.corte || null, origen: 'Tablero', ejemplo: demo.externo && 'externo', ...(f ? { abre: ['fuentes', ''] } : { cuerpo: () => html`<p data-desde="1">No llegó el corte externo.</p>` }) },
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

/** Todas las filas, en el orden en que salen. ``sitio``: {boletin, series, memoria, radar, pluviometros, desbordes, precios}, los documentos públicos leídos. */
export function reune(v, sitio) {
  const filas = [
    ...seguro(filasDeRadar, sitio.radar, v.t, SIN_LEER), ...seguro(filasDeCiudades, v.tormentas, v.t), ...peligros(v), ...familias(v), ...seguro(dePrecios, sitio.precios, v.t), ...seguro(deSeries, sitio.series, v.t),
    ...(v.sinProyeccion ? [] : [deLluvia(v)]), ...v.avances.map(deAvance), ...seguro(delBoletin, sitio.boletin, v.t), ...seguro(deDesbordes, sitio.desbordes), ...(v.sinInterno ? [] : [deContraste(v)]),
    ...interno(v), ...deCalidad(v), ...deAcierto(v), ...seguro(dePluviometros, sitio.pluviometros, v.t), ...seguro(deMemoria, sitio.memoria),
  ];
  return filas.map((f) => ({ ...f, abre: f.abre || ['indicador', f.id] }));
}
