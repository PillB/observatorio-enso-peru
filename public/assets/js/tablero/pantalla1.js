// Pantalla 1, «Cómo amaneció»: los cinco temas, el mapa y lo de adentro. Solo dibuja; qué dice cada cosa lo deciden temas.js,
// capas.js y modelo1.js.
import { caeEn } from './zoom-niveles.js';
import { conMapa, deFila, SIN_LUGAR } from './zoom-ventana.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { botonDichos } from './declaraciones-vista.js';
import { conCifras, deTira, sinCifras, vistaDirecto } from './directos.js';
import { DISENOS } from './disenos.js';
import { loDelMapa } from './donde.js';
import { barraCompara } from './elegir.js';
import { esAnotado, seccionAnotados } from './anotados.js';
import { cambioNivel, cifra, deBoletin, deModelo, nombreDe, PALABRA } from './cifras.js';
import { CAPAS, n } from './capas.js';
import { vistaPrecios } from './combustibles.js';
import { ademas, cortesDeAgua, sinPeru } from './cortes.js';
import { vistaCortes } from './cortes-vista.js';
import { leyenda } from './leyenda.js';
import { leyendaMapa } from './mapa.js';
import { medidaDe } from './medidas.js';
import { mirar } from './mirar.js';
import { sinMedida } from './modelo1.js';
import { loTapado, palabraDe } from './nivel-tema.js';
import { DISPOSICION, paneles, quitado, SIN_INTERNO, vencidos } from './paneles.js';
import { chip, chipResultado, enlace, hora, luz } from './piezas.js';
import { colorPropio, esEvento, esProvisional, ordena, temaDe } from './reciente.js';
import { senalGlp } from './senal-glp.js';
import { DE_BASE_TEXTO } from './texto-nivel.js';
import { claveSemaforo, panelMapa, resumenMapa, tarjeta, tiraMapa } from './temas-vista.js';
import { sinCierres, sinProvincias, sinVias, viasDe } from './vias.js';
import { vistaVias } from './vias-vista.js';

export const evidencias = (x, ahora) => html`<dl class="tb-evid">${x.evidencias.map((e) => html`<div><dt>${e.lado}</dt><dd>${e.texto} <span class="tb-fuente">${e.fuente}${e.hora ? html`, ${hora(e.hora, ahora)}` : ''}</span></dd></div>`)}</dl>`;

const bloque = (b, ahora) => (b.directos ? vistaDirecto(b, ahora) : html`<li><button type="button" class="tb-bloque${b.nada ? ' tb-bloque-nada' : ''}" data-bloque="${b.id}">
  <span class="tb-bloque-cab"><strong>${b.titulo}</strong>${b.vencidos ? chip('vencido', vencidos(b.vencidos)) : ''}${b.nada || b.vencidos ? '' : hora(b.hora, ahora)}</span>
  <span class="tb-bloque-num"><b>${b.grande}</b> <span>${b.texto}</span></span>
  ${b.ayer && b.ayer !== 'Igual que ayer' ? html`<span class="tb-linea tb-cifra">${b.ayer}</span>` : ''}${b.vias ? html`<span class="tb-linea tb-vias-ag">${b.vias}</span>` : ''}${b.extra ? html`<span class="tb-linea tb-extra-ag">${b.extra}</span>` : ''}</button></li>`);

/** Lo que dice «Frente interno» plegada: todos sus bloques, también los que la persona quitó. Plegada y sin ellos, un cierre no se vería en ninguna parte. */
const tiraAdentro = (bloques) => (!bloques.length ? SIN_INTERNO : bloques.flatMap((b) => (b.directos ? deTira(b) : [[b.grande, `${b.titulo}${b.vencidos ? `, ${vencidos(b.vencidos)}` : ''}`, b.vencidos > 0]])));

const peorPrimero = (temas) => [...temas].sort((a, b) => (b.color.rango ?? -1) - (a.color.rango ?? -1));
/** Lo que dice «Frente externo» plegada: el color de cada tema, el peor primero, lo que ese color no refleja y lo que no es de ninguno, como el estado de El Niño. */
const tiraAfuera = (temas, sueltas) => [
  ...peorPrimero(temas).map((t) => [luz(t.color.rango, `${t.color.palabra}:`, t.color.equipo), `${t.titulo}${t.color.rango === null ? `: ${t.color.palabra.toLowerCase()}` : ''}${loTapado(t.color) ? `. ${loTapado(t.color)}` : ''}`, false]),
  ...sueltas.map((f) => [f.titulo, f.texto, false]),
];
const cuantosTemas = (n) => `${n} ${n === 1 ? 'tema' : 'temas'}`;
const nota = (texto) => html`<span class="tb-peor-n">${texto}</span>`;
/** Las frases de una tira angosta van separadas: juntas se leían «1 temaFalta dato». */
const enTira = (frases, clase = '') => { const son = frases.filter(Boolean); return son.length ? html`<span class="tb-peor${clase}">${son.map((x, k) => html`${k ? ' · ' : ''}${x}`)}</span>` : ''; };
/** Cuántos temas tapan algo peor que su color, por el color de lo peor que tapan. */
const sinReflejar = (temas) => [3, 2, 1].map((rango) => {
  const n = temas.filter((t) => t.color.tapados[0]?.rango === rango).length;
  return n ? nota(`${palabraDe({ rango })} sin reflejar: ${cuantosTemas(n)}`) : '';
});
/** Lo que cabe en una tira angosta: el peor color y en cuántos temas; qué no se refleja; cuántos temas no se saben, para que callar no parezca calma; y el estado de El Niño. */
function peorDe(temas, sueltas) {
  const [peor] = peorPrimero(temas), rango = peor?.color.rango, conChip = (...chips) => temas.filter((t) => chips.includes(t.color.chip)).length;
  const faltan = conChip('sin_dato', 'atrasado'), sinColor = conChip('conteo');
  return enTira([Number.isInteger(rango) && html`${luz(rango, `${peor.color.palabra}:`, peor.color.equipo)} ${nota(cuantosTemas(temas.filter((t) => t.color.rango === rango).length))}`,
    ...sinReflejar(temas), faltan && nota(`Falta dato: ${cuantosTemas(faltan)}`), sinColor && nota(`Sin color: ${cuantosTemas(sinColor)}`),
    ...sueltas.map((f) => html`<span class="tb-peor-n tb-peor-suelta">${f.titulo}: ${f.texto.replace(/ \(.*$/, '')}</span>`)]);
}
/** Lo de una tira que solo hace falta con dos plegadas: con una, su lista ya lo dice. */
const SOLO_ANGOSTA = ' tb-peor-solo';
function conVencidos(bloques) {
  if (!bloques) return enTira([nota('s/d: sin datos internos')], SOLO_ANGOSTA);
  const n = bloques.reduce((t, b) => t + b.vencidos, 0);
  return enTira([n && chip('vencido', vencidos(n))]);
}
const peorDelMapa = (mapa) => enTira(resumenMapa(mapa).map(({ rango, texto }) => (rango ? html`${luz(rango, 'En rojo:', true)} ${nota(texto)}` : nota(texto))), SOLO_ANGOSTA);

const agravante = ({ titulo, i }) => `${titulo}: ${[i.nombre, cifra(i)].filter(Boolean).join(', ')}`;
/** Lo que no es de ninguno de los cinco: el estado de El Niño, un tema que esta página no conoce y lo que viene de antes. */
/** «Alerta de El Niño Costero (comunicado N.° 22-2026)»: de lejos basta el estado; el número del comunicado es para buscarlo. */
const sinComunicado = (texto) => { const [, dice, cual, sigue] = /^(.*?)( \(comunicado [^)]*\))(.*)$/.exec(texto) || [null, texto, '', '']; return html`${dice}${cual ? html`<span class="tb-de-cerca">${cual}</span>` : ''}${sigue}`; };
const alPie = (sueltas, viejos, dichos, fuera) => html`<div class="tb-contexto">${sueltas.map((f) => html`<button type="button" class="tb-corta" data-dimension="${f.id}">${/^r[1-3]$/.test(f.chip) ? chip(f.chip, f.palabra) : ''} <strong>${f.titulo}</strong> ${sinComunicado(f.texto)}</button>`)}${botonDichos(dichos)}
  ${viejos.length ? html`<span class="tb-agravan"><strong>Agravantes</strong> <span class="tb-nota">de antes</span> <a href="#/viene" title="${viejos.map(agravante).join('. ')}">${[...new Set(viejos.map((v) => v.titulo))].join(', ')}</a></span>` : ''}${fuera ? html`<ul class="tb-filas tb-fuera">${fuera}</ul>` : ''}</div>`;

/** Lo que el color de un tema no dice solo: que no lo tiene, que hay algo peor que no cuenta o que falta un dato. Sin esto, un tema escondido salía en verde con un rojo adentro. */
const salvedad = ({ rango, palabra, ...c }) => [rango === null && palabra.toLowerCase(), loTapado(c), c.parcial && 'falta otro dato'].filter(Boolean).join('; ');

/** Los temas que quedaron fuera de la lista, el peor primero. Salen todos: enseguida, fuera-de-vista.js esconde los que sí se ven. Al revés, cada dato nuevo le quitaba el foco al botón. */
const saltos = (temas, enFila) => html`<p class="tb-saltos">Fuera de la vista: ${peorPrimero(temas).map((t) => html`<button type="button" data-salta="${t.id}">${t.color.rango === null ? '' : html`${luz(t.color.rango, `${t.color.palabra}:`, t.color.equipo)} `}<span>${[t.titulo, salvedad(t.color)].filter(Boolean).join(': ')}</span> <span class="tb-hacia" aria-hidden="true"></span></button> `)}<span class="tb-sobra-abajo" hidden>el final de ${enFila ? 'un tema' : temas.at(-1)?.titulo} ↓</span></p>`;

/** El doble control entre lo de afuera y lo de adentro: no ocupa la pantalla, pero está a un clic. */
function porVerificar(contraste) {
  const n = contraste && !contraste.sinInterno ? contraste.lineas.flatMap((x) => x.incluye).length : 0;
  return n ? html`<button type="button" class="tb-verificar" data-todas title="Lo que no cuadra entre el frente externo y el interno, o falta comprobar">Por verificar <b>${fmtNumber(n)}</b></button>` : '';
}

/** El botón que prende y apaga los departamentos: solo en los dos diseños que cambia, y no donde la vista no es de nadie. */
const botonDesglose = (desglose, { pliega }, diseno, compara) => (pliega && !compara && ['temas', 'desglose'].includes(diseno.id)
  ? html`<button type="button" class="tb-link tb-desglosa" data-desglose aria-pressed="${String(Boolean(desglose))}">${desglose ? 'Quitar departamentos' : 'Ver departamentos'}</button>` : '');
/** Las capas que no son una foto de hoy: las que ya dicen de qué semana, de qué año o de cuántos días son. */
const CON_SU_FECHA = new Set(['enfermedades']), CON_SU_PLAZO = new Set(['medicinas']);
/** En un periodo, el mapa de un aviso o de lo que está abierto sigue siendo el de ahora, y lo dice. */
const deCuandoEs = ({ capa, periodo = 'hoy' }) => (periodo === 'hoy' || CON_SU_FECHA.has(CAPAS[capa.id]?.tema) || CON_SU_PLAZO.has(capa.id) ? '' : ', hoy');
/** Una tasa se dice al lado del título: en un teléfono la leyenda queda fuera de la pantalla, y 40 se leería como 40 casos. */
const porGente = ({ unidad }) => (/por 100\s000 habitantes/.test(unidad) ? ', por 100\u00a0000 habitantes' : '');
const queMira = ({ capa, depto, numero, periodo }) => html`<span class="tb-nota tb-clave">${numero ? loDelMapa(numero) : `${capa.titulo}${porGente(capa)}${deCuandoEs({ capa, periodo })}`}${depto ? `, ${DEP_NAMES[depto]}` : ''}</span>`;
const deAdentro = (bloques, fuera, ahora) => (bloques ? html`<ul class="tb-bloques">${conCifras(bloques).map((b) => bloque(b, ahora))}${sinCifras(bloques)}${quitado(fuera, 'bloques')}</ul>` : html`<p class="tb-vacio">Sin datos internos. Ingrese para verlos.</p>`);

/** En una vista propia, lo que no entra se corre dentro de su sección y la página no crece (T710). La sala y el papel no llevan ninguna. */
const seCorre = (diseno, { pliega, propia }) => pliega && (propia || diseno.id !== DISENOS[0].id);
/** Las clases de la pantalla: de ellas dependen los tamaños (tablero.css). */
function clasesDe(temas, diseno, disposicion, desglose) {
  const alguno = (que) => temas.some((t) => t.numeros.some((x) => x[que])), conAnchos = !diseno.fijo && (Object.keys(disposicion.anchos || {}).length > 0 || disposicion.plegadas.includes('afuera'));
  return ['tb-p1', `tb-d-${diseno.id}`, conAnchos && 'tb-anchos', seCorre(diseno, disposicion) && 'tb-cabe', desglose && 'tb-con-desglose', alguno('elegido') && 'tb-con-propios', alguno('semaforo') && 'tb-con-sem'].filter(Boolean).join(' ');
}
/** Si la persona eligió números o cuánto texto. La vista de siempre no lleva ninguna. */
const clasesSuyas = (suyos, texto) => `${suyos ? ' tb-con-suyos' : ''}${texto === DE_BASE_TEXTO ? '' : ` tb-texto-${texto}`}`;
/** ``diseno``: uno de disenos.js. ``compara``: el que se está probando, si la persona los compara. Sin vista de nadie, el de siempre. */
const DE_NADIE = { sueltas: [], agravantes: [], dichos: [], desglose: null, diseno: DISENOS[0], compara: null, caben: {}, quitado: {}, disposicion: DISPOSICION, selector: '', texto: DE_BASE_TEXTO, suyos: false, sinInterno: false, sinProyeccion: false, novedades: '' };
export function pantalla1(vista, ahora) {
  const { temas, sueltas, agravantes, dichos, mapa: del, bloques, contraste, proximo, demo, desglose, diseno, compara, caben, quitado: fuera, disposicion, selector, texto, suyos, sinInterno, sinProyeccion, novedades } = { ...DE_NADIE, ...vista };
  const mapa = { ...del, numero: (del.donde && temas.flatMap((t) => [...t.numeros, ...t.despues]).find((x) => x.id === del.kpi)) || null };
  const deAfuera = [...temas, ...(fuera.temas?.fuera || [])]; // plegada, lo que la persona quitó no se vería en ninguna parte
  const son = {
    afuera: { resumen: () => tiraAfuera(deAfuera, sueltas), peor: peorDe(deAfuera, sueltas), junto: html`${claveSemaforo(temas)}${botonDesglose(desglose, disposicion, diseno, compara)}${selector}`, demo: { externo: demo.externo },
      cuerpo: html`<ul class="tb-temas tb-con-barra">${temas.map((t) => tarjeta(t, ahora, { filas: desglose, partido: diseno.partido, puesto: mapa.kpi, texto }))}</ul>${saltos(temas, ['tira', 'matriz'].includes(diseno.id))}${alPie(sueltas, agravantes, dichos, quitado(fuera.temas, 'tarjetas'))}` },
    mapa: { junto: queMira(mapa), demo: { externo: demo.externo }, peor: peorDelMapa(mapa), resumen: () => tiraMapa(mapa),
      cuerpo: panelMapa(mapa, leyendaMapa(mapa.capa, mapa.numero, Boolean(deCuandoEs(mapa))), ahora, { caben: diseno.caben || caben.lugares, lista: diseno.lista }) },
    ...(sinInterno ? {} : { adentro: { junto: '', demo: { interno: demo.interno }, peor: conVencidos(bloques), resumen: () => tiraAdentro([...(bloques || []), ...(fuera.bloques?.fuera || [])]), cuerpo: deAdentro(bloques, fuera.bloques, ahora) } }),
  };
  const clases = `${clasesDe(temas, diseno, disposicion, desglose)}${clasesSuyas(suyos, texto)}`;
  return html`<div class="${clases}">${paneles(son, disposicion, 'amanecio')}
    ${compara ? barraCompara(compara) : novedades || alPieDe(proximo, contraste, sinProyeccion)}
  </div>`;
}
const alPieDe = (proximo, contraste, sinProyeccion) => html`<div class="tb-abajo">${sinProyeccion ? '' : loProximo(proximo)}${porVerificar(contraste)}</div>`;
const loProximo = (proximo) => html`<a class="tb-banda" href="#/viene"><strong>Lo próximo</strong><span>${proximo ? `${proximo.texto} (modelo)` : 'Sin proyección de lluvia vigente'}</span><span aria-hidden="true">Ver lo que viene →</span></a>`;

// --- Detalle ------------------------------------------------------------------------------------------------------

const ESTADO = { atrasado: 'Atrasado', sin_dato: 'Sin dato' };

/** Lambayeque es un departamento y una provincia: la fila dice cuál. */
const CLASE = { provincia: 'provincia', distrito: 'distrito' };

const HECHO = { protesta: 'Protesta', 'agua-nota': 'Nota oficial', 'corte-programado': 'Programado', 'corte-desague': 'Desagüe', 'medicina-falta': 'Faltante', 'ayuda-alimento': 'Ayuda', 'luz-otro': 'Sin nivel' };

function etiqueta(i) {
  if (i.estado !== 'vigente') return chip(i.estado, ESTADO[i.estado]);
  if (colorPropio(i)) return chip(`r${colorPropio(i)}`, PALABRA[colorPropio(i)]);
  return i.rango === null ? chip('conteo', HECHO[i.familia] || 'Conteo') : chip(`r${i.rango}`, PALABRA[i.rango]);
}

/** «Talara (Piura)»: un distrito o una provincia siempre va con su departamento. */
function conDepartamento({ nombre, nivel, codigo }) {
  const depto = CLASE[nivel] && DEP_NAMES[codigo.slice(0, 2)];
  return depto && !nombre.endsWith(')') ? `${nombre} (${depto})` : nombre;
}

/** Lo que el lector de pantalla oye antes de la hora: un hecho empezó ahí; una nota solo se publicó. */
const desde = (i) => (esEvento(i) ? html`<span class="visually-hidden">${i.familia === 'agua-nota' ? 'Publicada' : 'Desde'} </span>` : '');

function lugar(i, ahora) {
  const nivel = etiqueta(i);
  const nivelDicho = i.nivel ? `${i.estado === 'atrasado' ? 'Lo último: ' : ''}${i.nivel.texto}` : '';
  const texto = [nivelDicho, cambioNivel([i], ahora).texto, cifra(i), esProvisional(i) && 'Corte provisional del equipo', i.motivo].filter(Boolean).join('. ');
  return html`<tr data-id="${i.id}" data-cae="${caeEn(i.ambito)}"><td>${nivel}</td><th scope="row">${conDepartamento(i.ambito)}${CLASE[i.ambito.nivel] ? html` <span class="tb-fuente">${CLASE[i.ambito.nivel]}</span>` : ''}</th><td>${deModelo(nombreDe(i), i.clase === 'modelo')}. ${texto}</td><td>${desde(i)}${hora(i.datosHasta, ahora, deBoletin(i) && !esEvento(i) && i.familia !== 'medicinas')}</td><td>${enlace(i.enlace, i.institucion) || i.institucion}</td></tr>`;
}

/** Cuántas filas se ven de entrada: un aviso de lluvia nacional trae más de setecientos lugares. */
const PRIMERAS = 40;
const FINURA = ['nacional', 'departamento', 'provincia'];
const finura = (i) => (FINURA.includes(i.ambito.nivel) ? FINURA.indexOf(i.ambito.nivel) : FINURA.length);

/** Primero los niveles, del más alto al más bajo; después los totales del país, aunque falten: plegado entre cien lugares,
 * un boletín que no llegó no se vería. Al final los demás lugares sin nivel, los atrasados y los que no tienen dato. */
const peso = (i) => {
  if (i.estado === 'vigente' && i.rango !== null) return 10 + i.rango;
  if (i.ambito.nivel === 'nacional') return 9;
  if (i.estado === 'atrasado') return i.rango >= 2 ? 9.1 + i.rango / 10 : 1; // lo último que se supo de ahí era naranja o rojo
  return i.estado === 'vigente' ? 8 : 0;
};

const tablaLugares = (lista, ahora) => html`<table class="tb-tabla tb-lugares-t"><thead><tr><th scope="col">Nivel</th><th scope="col">Lugar</th><th scope="col">Qué dice</th><th scope="col">Hora</th><th scope="col">Fuente</th></tr></thead><tbody>${lista.map((i) => lugar(i, ahora))}</tbody></table>`;

/** Qué hay en lo plegado, por nivel: «20 en rojo, 5 sin dato». Sin esto, un rojo escondido se lee como «lo demás no importa». */
function plegado(resto) {
  const palabra = (i) => (i.estado === 'sin_dato' ? 'sin dato' : i.estado === 'atrasado' ? 'atrasados' : i.rango === null && !colorPropio(i) ? 'sin nivel' : i.rango === 0 ? 'sin peligro' : `en ${PALABRA[i.rango ?? colorPropio(i)].toLowerCase()}`);
  const cuenta = new Map();
  for (const p of resto.map(palabra)) cuenta.set(p, (cuenta.get(p) || 0) + 1);
  const estaban = resto.filter((i) => i.estado === 'atrasado' && i.rango === 3).length;
  const nota = (p) => (p === 'atrasados' && estaban ? ` (${fmtNumber(estaban)} ${estaban === 1 ? 'estaba' : 'estaban'} en rojo)` : '');
  return [...cuenta].map(([p, n]) => `${fmtNumber(n)} ${p}${nota(p)}`).join(', ');
}

const SEMANA = html`<p class="tb-nota" data-desde="3">«SE 49» es la semana epidemiológica 49 del año, de domingo a sábado: así cuentan los casos el CDC y la OMS. «Corte» es hasta dónde llega la edición.</p>`;

/** Dentro de un mismo día: el nivel más alto, el lugar más amplio, la cifra mayor. */
const enElDia = (a, b) => peso(b) - peso(a) || finura(a) - finura(b) || (a.rango === null && b.rango === null ? (b.valor ?? 0) - (a.valor ?? 0) : 0) || a.ambito.nombre.localeCompare(b.ambito.nombre, 'es');

const ACUERDO = { rios: 'el caudal máximo en 24 horas del Chira en Sullana, desde 2500 m³/s; en naranja, desde 1800. Es un corte provisional', luz: 'todo corte imprevisto aún sin retorno que afecta a 50 000 usuarios o más, o que pasa de 8 horas y cuyo retorno previsto no ha llegado; en naranja, los demás. Con un retorno anunciado que no ha llegado, el color sigue aunque pasen las 24 horas; sin hora de retorno, dura 24', agua: 'todo corte de más de 8 horas seguidas, y todo imprevisto del que no se sepan las horas', transporte: 'toda vía nacional cerrada. En naranja, si se pasa por un carril, por horas o por un puente dañado; en amarillo, las demás restringidas', combustible: 'toda emergencia de suministro que declaró el MINEM: el suministro está en riesgo y se prioriza a los hogares' };

/** «Agua» se lee por corte y no por departamento. Si hoy no se puede, la tabla común. */
function detalleAgua(fila, ahora, vista) {
  const cortes = cortesDeAgua(fila.lista, ahora), otros = (cortes ? ademas : sinPeru)(fila.lista);
  if (!cortes) return comun({ ...fila, lista: otros }, ahora);
  return html`${vistaCortes(cortes, ahora, vista)}${comun({ ...fila, lista: otros }, ahora, true)}`;
}

/** «Transporte» se lee por ruta. Una vía limitada hace meses es un agravante en «Lo que viene», pero hoy sigue limitada: aquí va. */
function detalleVias(fila, ahora, vista) {
  const antes = fila.antiguos || [], vias = viasDe([...fila.lista, ...antes], ahora);
  if (!vias) return comun({ ...fila, lista: sinPeru(sinProvincias(fila.lista)) }, ahora);
  const lista = sinPeru([...sinVias(fila.lista), ...sinCierres(fila.lista)]);
  return html`${vistaVias({ ...vias, notas: fila.notas }, ahora, vista)}${comun({ ...fila, lista, antiguos: sinVias(antes) }, ahora, true)}`;
}

/** Cada corte de luz ya se lista con su lugar: las cuentas por departamento lo repetirían. Quedan si la lista no llegó. */
function detalleLuz(fila, ahora) {
  const uno = (i) => /^luz-(sin-retorno|otro)$/.test(i.familia), cuentas = (i) => /^luz-(cortes|abiertos)$/.test(i.familia);
  const copia = fila.lista.find((i) => cuentas(i) && i.estado === 'atrasado')?.motivo;
  return html`${copia ? html`<p class="tb-nota" data-desde="1"><strong>${copia}.</strong></p>` : ''}${comun(fila.lista.some(uno) ? { ...fila, lista: fila.lista.filter((i) => !cuentas(i)) } : { ...fila, lista: sinPeru(fila.lista) }, ahora)}`;
}

const conLeyenda = (fila, ahora) => html`${leyenda(fila.id)}${comun(fila, ahora)}`;
/** Las lagunas en verde van plegadas, pero cuántas se leyeron y cuáles faltan se ve siempre. */
function detalleLagunas(fila, ahora) {
  const suyas = fila.lista.filter((i) => i.familia === 'laguna'), leidas = suyas.filter((i) => i.estado === 'vigente').length; // si nunca respondió, hay una sola fila, de la fuente
  return html`<p class="tb-nota" data-desde="1"><strong>${leidas ? `${fmtNumber(leidas)} de ${n(suyas.length, 'laguna leída', 'lagunas leídas')}` : 'No se leyó ninguna laguna'}.</strong> <span data-desde="3">El color es el del INAIGEM. Un nivel crítico no es un desborde.</span></p>${comun(fila, ahora)}`;
}

/** La señal de GLP, a prueba, y los precios de los grifos van después de las emergencias y antes de «Para mirar», también cuando no hay ninguna emergencia. Quien no los pidió no los lleva. */
export const susPrecios = (id, ahora, vista) => (id === 'combustible' ? html`${'glp' in vista ? senalGlp(vista.glp, ahora) : ''}${'precios' in vista ? vistaPrecios(vista.precios, ahora) : ''}` : '');
const detalleCombustible = (fila, ahora, vista) => comun(fila, ahora, false, susPrecios(fila.id, ahora, vista));

const PROPIOS = { combustible: detalleCombustible, agua: detalleAgua, transporte: detalleVias, quebradas: conLeyenda, lagunas: detalleLagunas, luz: detalleLuz };
/** De una dimensión a sus lugares, su fuente y su enlace. ``vista``: la pestaña abierta y los límites del mapa. */
const deSuVista = (fila, ahora, vista) => (PROPIOS[fila.id] ? PROPIOS[fila.id](fila, ahora, vista) : comun(fila, ahora));
/** ``mapa``: con qué nombre va su mapa, que se acerca; sin él, solo el texto. Lo que anotó el equipo va arriba y aparte; el resto, como si no estuviera. ``deAfuera``: todo lo oficial, para decir si algo ya está ahí. */
export function detalleDimension(fila, ahora, vista = {}) {
  if (!vista.mapa) return sinSuMapa(fila, ahora, vista);
  const son = deFila(fila), enPestana = vista.pestana === 'mapa';
  if (!son.length) return html`${SIN_LUGAR}${sinSuMapa(fila, ahora, vista)}`;
  return enPestana ? sinSuMapa(fila, ahora, { ...vista, zoom: conMapa(vista.mapa, son, '') }) : conMapa(vista.mapa, son, sinSuMapa(fila, ahora, vista));
}
function sinSuMapa(fila, ahora, vista) {
  const mios = fila.lista.filter(esAnotado), lista = fila.lista.filter((i) => !esAnotado(i));
  if (!mios.length) return deSuVista(fila, ahora, vista);
  const nada = !lista.length && !fila.antiguos?.length;
  return html`${seccionAnotados(mios, ahora, vista.deAfuera || lista, vista.faltan)}<h3>Lo oficial</h3>${nada ? html`<p>No llegó nada oficial de este tema.</p>${susPrecios(fila.id, ahora, vista)}${mirar(fila.id)}` : deSuVista({ ...fila, lista }, ahora, vista)}`;
}

/** Un lugar en cero o sin aviso: no pide nada, y su fila tapa a los que sí. Lo que falta, el total del país y lo escrito a mano se
 * ven siempre; un cambio de 0 % no es un cero. Tampoco un corte de luz sin color: ya tiene su retorno anotado, era programado o es de hace más de un día. */
const enCalma = (i) => i.familia === 'luz-otro' || i.estado === 'vigente' && i.ambito.nivel !== 'nacional' && i.clase !== 'manual' && !colorPropio(i)
  && (i.rango === 0 || (i.rango === null && i.valor === 0 && !i.unidad.includes('%')));
const CALMA = { agua: 'sin cortes ni alertas', transporte: 'sin vías cerradas ni alertas' };

const pliegue = (dice, lista, ahora) => html`<details class="tb-resto tb-calma"><summary>${dice}</summary>${tablaLugares(ordena(lista, enElDia), ahora)}</details>`;

/** «3 en verde: 1 con su nivel y 2 sin nivel publicado». */
const enVerde = (l) => { const sin = l.filter(sinMedida).length; return `${fmtNumber(l.length)} en verde: ${[l.length - sin && `${fmtNumber(l.length - sin)} con su nivel`, sin && `${fmtNumber(sin)} sin nivel publicado`].filter(Boolean).join(' y ')}`; };

/** Los que están en calma, plegados en una línea que dice cuántos son. */
function calmados(id, lista, visibles, ahora) {
  if (!lista.length) return '';
  const cortes = new Set(lista.map((i) => i.id.replace(/-\d+$/, ''))).size; // uno va una vez por departamento
  if (id === 'luz') return pliegue(`${fmtNumber(cortes)} ${cortes === 1 ? 'corte' : 'cortes'} con retorno anotado, programados o de hace más de un día`, lista, ahora);
  if (id === 'lagunas') return pliegue(enVerde(lista), lista, ahora);
  const arriba = new Set(visibles.map((i) => i.ambito.codigo)), n = new Set(lista.map((i) => i.ambito.codigo).filter((c) => !arriba.has(c))).size;
  const dice = n ? `${fmtNumber(n)} ${n === 1 ? 'lugar' : 'lugares'} ${CALMA[id] || 'sin alertas ni casos'}` : `${fmtNumber(lista.length)} ${lista.length === 1 ? 'dato' : 'datos'} en cero o sin aviso`;
  return pliegue(dice, lista, ahora);
}

/** Lo que solo es una parte de lo que pasa, por familia: dónde está escrito qué le falta. */
const PARCIAL = { 'inundado-ha': ['Tierra inundada', 'inundado-ha'], 'ayuda-alimentos': ['Ayuda en alimentos', 'ayuda-alimentos'], 'ayuda-alimento': ['Ayuda en alimentos', 'ayuda-alimentos'] };
/** Una nota por cada señal parcial de la lista, aunque sus filas estén plegadas. */
const parciales = (lista) => [...new Map(lista.filter((i) => PARCIAL[i.familia]).map((i) => PARCIAL[i.familia]))].map(([titulo, id]) => html`<p class="tb-nota" data-desde="2"><strong>${titulo}.</strong> ${medidaDe(id).nota}</p>`);

/** La tabla de un tema. ``debajo``: va después de una vista propia, y entonces solo agrega lo que esa vista no dice. ``alFinal``: lo que va antes de «Para mirar». */
function comun(fila, ahora, debajo = false, alFinal) {
  const todos = [...fila.lista, ...(fila.antiguos || [])], calma = todos.filter(enCalma), visibles = todos.filter((i) => !enCalma(i));
  const suyos = (l = []) => l.filter((i) => !enCalma(i));
  if (!todos.length && !debajo) return html`<p>${fila.texto}. Se puede registrar a mano en la consola de carga.</p>${alFinal}${mirar(fila.id)}`;
  return html`${debajo && visibles.length ? html`<h3>Además</h3>` : ''}${parciales(todos)}${visibles.length ? lugares({ ...fila, lista: suyos(fila.lista), antiguos: suyos(fila.antiguos) }, ahora) : ''}
    ${visibles.length || debajo ? '' : html`<p>Ningún lugar con alertas ni casos.</p>`}${calmados(fila.id, calma, visibles, ahora)}${alFinal}${mirar(fila.id)}`;
}

function lugares(fila, ahora) {
  const { antiguos } = fila, lista = ordena(fila.lista, enElDia), ausente = (i) => i.estado === 'sin_dato' && i.ambito.nivel === 'nacional';
  const faltan = lista.filter(ausente), hay = lista.filter((i) => !ausente(i)), resto = hay.slice(PRIMERAS);
  return html`${lista.some((i) => /\bSE \d/.test(i.nombre)) ? SEMANA : ''}${lista.some(colorPropio) ? html`<p class="tb-nota" data-desde="1">Color del equipo, no oficial. <span data-desde="3">En rojo, ${ACUERDO[fila.id] || ACUERDO[temaDe(lista.find(colorPropio))]}.</span></p>` : ''}
    ${lista.length ? tablaLugares([...hay.slice(0, PRIMERAS), ...faltan], ahora) : html`<p>Sin dato nuevo.</p>`}
    ${resto.length ? html`<details class="tb-resto"><summary>Ver ${resto.length === 1 ? 'un dato más' : `los otros ${fmtNumber(resto.length)} datos`}: ${plegado(resto)}</summary>${tablaLugares(resto, ahora)}</details>` : ''}
    ${antiguos.length ? html`<h3>Agravantes: información anterior</h3>${tablaLugares(ordena(antiguos, enElDia), ahora)}` : ''}`;
}

export const detalleGrupo = (lista, ahora) => html`<ol class="tb-tarjetas tb-suelta">${lista.map((x) => html`<li class="tb-tarjeta tb-t-${x.resultado}" data-cae="${x.lugar || ''}"><h3>${chipResultado(x.resultado)} <span>${x.titulo}</span></h3>${evidencias(x, ahora)}<p class="tb-accion">${x.accion}</p></li>`)}</ol>`;
