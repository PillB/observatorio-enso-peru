// Los cortes de agua uno por uno: qué distrito, qué pasó, a cuántas conexiones toca y cuándo vuelve. Funciones puras.
//
// El contrato no tiene campos para la causa ni para la hora de reposición: el robot las escribe siempre igual en el nombre
// (``_uno`` en ext_sunass.py, ``agrega`` y ``_anunciado`` en ext_sunass_detalle.py) y aquí se leen. Un nombre que no se
// entiende no se adivina: ese corte queda en la tabla común.
import { colorPropio, sinColor } from './reciente.js';
import { fmtNumber } from '../lib/format.js';
import { DIA, diaLima, diaSemana, fechaCorta, HORA, ms, reloj, sumaDias } from './tiempo.js';

const FAMILIAS = new Set(['corte-imprevisto', 'corte-programado']);
/** Los conteos que la vista de cortes ya resume. */
const RESUMIDOS = new Set([...FAMILIAS, 'corte-anunciado', 'cortes-anunciados', 'agua-cortes', 'agua-imprevistos']);
export const COLORES = ['Verde', 'Amarillo', 'Naranja', 'Rojo'];
/** El rango de un corte del que falta un dato para decidir su color. */
export const SIN_COLOR = -1;

const TEXTO = /^Tipo: (\S+)\. Servicio: ([^.]+)\. Motivo: (.+?)\. (.+?)\. (?:Empieza: (\d\d\/\d\d \d\d:\d\d)\. )?Reposición prevista: (\d\d\/\d\d \d\d:\d\d)(?:\. Dirección: (.*))?$/;

/** «28/12 18:00», hora de Lima, es la primera que no es anterior a ``desde``: el texto no trae el año. */
function instante(texto, desde) {
  const [, dia, mes, hora] = /^(\d\d)\/(\d\d) (.+)$/.exec(texto), anio = Number(diaLima(desde).slice(0, 4));
  const en = (a) => ms(`${a}-${mes}-${dia}T${hora}:00-05:00`);
  return en(anio) >= desde ? en(anio) : en(anio + 1);
}

/** «Mala (Cañete, Lima)» son tres datos: distrito, provincia y departamento. */
function donde({ nivel, codigo, nombre }) {
  const [, distrito, dentro = ''] = /^(.*?)(?: \((.*)\))?$/.exec(nombre);
  return { codigo, distrito: nivel === 'departamento' ? 'Distrito por confirmar' : distrito, dentro: nivel === 'departamento' ? nombre : dentro, preciso: nivel !== 'departamento' };
}

/** Las horas seguidas llegan con un decimal. Si pasan de las del propio corte, suman las de otro de la misma zona. */
const REDONDEO = 0.1;
const HORAS = /^([\d,]+) horas seguidas(?:, del (\d\d\/\d\d \d\d:\d\d) al (\d\d\/\d\d \d\d:\d\d) en (\d+) registros)?$/;

/** Las horas seguidas y ``tramo``, de cuándo a cuándo van y cuántos registros juntan. Su inicio no es el retorno menos las horas: a este
 * corte lo puede seguir otro que vuelve después. Un documento anterior al 30 de diciembre de 2026 no trae el tramo: queda en ``null``. */
function duracion(texto, inicio, fin) {
  const [, cifra, del, al, registros] = HORAS.exec(texto) || [], seguidas = Number.parseFloat((cifra || '').replace(',', '.')) || 0;
  const juntado = seguidas - (fin - inicio) / HORA > REDONDEO, horas = cifra ? `${cifra} horas seguidas` : texto;
  if (!del) return { horas, seguidas, juntado, tramo: juntado ? null : { inicio, fin, registros: 1 } };
  return { horas, seguidas, juntado, tramo: { inicio: instante(del, inicio - 364 * DIA), fin: instante(al, inicio), registros: Number(registros) } };
}

/** Un indicador del robot como corte, o ``null`` si su texto no se entiende. */
export function corteDe(i) {
  const m = TEXTO.exec(i.nombre);
  if (!m) return null;
  const leido = ms(i.datosHasta), inicio = m[5] ? instante(m[5], leido) : leido, fin = instante(m[6], inicio);
  return {
    ...donde(i.ambito), id: i.id, tipo: m[1], servicio: m[2], causa: m[3], empresa: m[4], direccion: m[7] || '', conexiones: i.valor, inicio, fin,
    rango: sinColor(i) ? SIN_COLOR : colorPropio(i), ...duracion(i.nivel?.texto || '', inicio, fin), enlace: i.enlace,
  };
}

/** Lo que tienen igual dos registros de un mismo corte: la empresa, a veces, lo anota dos veces. */
const mismoCorte = (c) => [c.empresa, c.codigo, c.distrito, c.direccion.toLowerCase().replace(/[^\p{L}\p{N}]/gu, ''), c.causa, c.conexiones, c.inicio].join('|');

/** Las conexiones de una lista: ``null`` si ninguna trae cifra, y ``parcial`` si a alguna le falta. Un hueco no es un cero. Un
 * corte anotado dos veces cuenta las suyas una vez. */
function suma(l) {
  const con = [...new Map(l.filter((c) => c.conexiones !== null).map((c) => [c.direccion ? mismoCorte(c) : c.id, c])).values()];
  return { conexiones: con.length ? con.reduce((a, c) => a + c.conexiones, 0) : null, parcial: con.length > 0 && l.some((c) => c.conexiones === null) };
}
const primero = (l, campo) => l.reduce((a, c) => (c[campo] && (!a || c[campo] > a[campo]) ? c : a), null);

/** Lima junta 171 distritos: su provincia capital va aparte de las demás. Los otros departamentos van enteros. */
function zonaDe(c) {
  if (!c.codigo.startsWith('15')) return c.dentro.split(', ').at(-1) || c.distrito;
  if (!c.preciso) return 'Lima';
  return c.codigo.startsWith('1501') ? 'Lima Metropolitana' : c.dentro;
}

const agrupa = (lista, clave) => [...lista.reduce((m, c) => m.set(clave(c), [...(m.get(clave(c)) || []), c]), new Map())];
const peor = (l) => Math.max(...l.map((c) => c.rango));
const gravedad = (a, b) => b.rango - a.rango || b.conexiones - a.conexiones;

/** Los cortes de un mismo distrito en una línea: el peor color, las conexiones sumadas y la última hora de retorno. */
const lineas = (cortes) => agrupa(cortes, (c) => `${c.codigo}:${c.distrito}`).map(([, l]) => ({
  distrito: l[0].distrito, cuantos: l.length, rango: peor(l), ...suma(l), causas: [...new Set(l.map((c) => c.causa))], fin: Math.max(...l.map((c) => c.fin)),
})).sort(gravedad);

/** Lo más grave primero y, en un mismo color, lo más reciente. */
const porGravedad = (a, b) => b.rango - a.rango || b.inicio - a.inicio;

/** Un departamento cuya empresa dejó de anotar: no se sabe si tiene cortes, y en blanco se lee como que no hay. */
const calla = (i) => i.familia === 'agua-cortes' && i.estado === 'sin_dato' && i.ambito.nivel !== 'nacional';
const callados = (lista) => lista.filter(calla).map(({ ambito, motivo }) => ({ codigo: ambito.codigo, nombre: ambito.nombre, motivo: motivo || 'No llegó su registro' }));

/** Todo lo que muestra la vista, o ``null`` si hoy no se puede armar: faltó el registro o el detalle de sus cortes. */
export function cortesDeAgua(lista, ahora) {
  const vivos = lista.filter((i) => i.estado === 'vigente'), total = vivos.find((i) => i.familia === 'agua-cortes' && i.ambito.codigo === 'PE');
  const crudos = vivos.filter((i) => FAMILIAS.has(i.familia)), leidos = crudos.map(corteDe);
  if (!total || leidos.includes(null) || (total.valor > 0 && !leidos.length)) return null;
  const curso = leidos.filter((c) => c.fin > ahora).sort(porGravedad);
  const anunciados = vivos.filter((i) => i.familia === 'corte-anunciado').map(corteDe).filter((c) => c && c.inicio > ahora).sort((a, b) => b.conexiones - a.conexiones);
  return {
    curso, callan: callados(lista), anunciados, cuantosAnunciados: vivos.find((i) => i.familia === 'cortes-anunciados')?.valor ?? null, hora: total.datosHasta,
    rojos: curso.filter((c) => c.rango === 3).length, sinHoras: curso.filter((c) => c.rango === 3 && !c.horas).length, ...suma(curso), sinCifra: curso.filter((c) => c.conexiones === null).length,
    imprevistos: curso.filter((c) => c.tipo === 'imprevista').length, mayor: primero(curso, 'conexiones'), largo: primero(curso, 'seguidas'),
    zonas: agrupa(curso, zonaDe).map(([nombre, l]) => ({ nombre, cortes: l.length, ...suma(l), lineas: lineas(l) })).sort((a, b) => b.conexiones - a.conexiones || b.cortes - a.cortes),
  };
}

/** El total no se llama «Perú»: ya se sabe de qué país es. */
export const sinPeru = (lista) => lista.map((i) => (i.ambito.nivel === 'nacional' ? { ...i, ambito: { ...i.ambito, nombre: 'Todo el país' } } : i));

/** Lo que la vista de cortes no resume: lo anotado a mano, por ejemplo, los departamentos sin ningún corte y los que no se sabe. */
export const ademas = (lista) => sinPeru(lista.filter((i) => !RESUMIDOS.has(i.familia) || calla(i) || (i.familia === 'agua-cortes' && i.valor === 0 && i.ambito.nivel !== 'nacional')));

/** «hoy 22:00», «mañana 15:00», «mié 30 18:00» o «11 ene 18:00». */
export function momento(t, ahora) {
  const dia = diaLima(t), hoy = diaLima(ahora), hora = reloj(new Date(t).toISOString());
  const cerca = { [hoy]: 'hoy', [sumaDias(hoy, 1)]: 'mañana', [sumaDias(hoy, -1)]: 'ayer' }[dia];
  return `${cerca || (Math.abs(t - ahora) < 6 * DIA ? diaSemana(dia) : fechaCorta(dia))} ${hora}`;
}

const conHora = (t) => `${fechaCorta(diaLima(t))} ${reloj(new Date(t).toISOString())}`;
/** «del 1 dic 09:00 al 5 ene 18:00». */
export const deCuandoACuando = ({ inicio, fin }) => `del ${conHora(inicio)} al ${conHora(fin)}`;

/** Desde cuántas horas la duración se dice en días. */
const EN_DIAS = 48;
const enDias = (k) => `${fmtNumber(k)} ${k === 1 ? 'día' : 'días'}`;
const enHoras = (h) => `${fmtNumber(Math.max(h, 0.1), 1)} h`;
const redondo = (h) => Math.round(10 * h) / 10;
/** Una parte de un corte de varios días: en horas si no llega a un día. */
const parte = (h, dias) => (h < 24 ? enHoras(h) : enDias(dias));

/** Un corte que sigue, en cuatro textos: cuánto dura en total, de cuándo a cuándo, cuánto va y cuánto falta. Lo que falta es lo anunciado.
 * En días, van y faltan suman el total redondeado: 29,2 y 6,2 días se dicen 29 y 6, de 35. */
export function avance({ inicio, fin }, ahora) {
  const total = (fin - inicio) / HORA, van = (ahora - inicio) / HORA, faltan = total - van;
  if (total < EN_DIAS) return { total: enHoras(total), fechas: deCuandoACuando({ inicio, fin }), van: enHoras(van), faltan: enHoras(redondo(total) - redondo(van)) };
  const dias = Math.round(total / 24), idos = Math.round(van / 24);
  return { total: enDias(dias), fechas: `del ${fechaCorta(diaLima(inicio))} al ${fechaCorta(diaLima(fin))}`, van: parte(van, idos), faltan: parte(faltan, van < 24 ? Math.round(faltan / 24) : dias - idos) };
}
