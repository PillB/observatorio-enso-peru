// Los cortes de agua uno por uno: qué distrito, qué pasó, a cuántas conexiones toca y cuándo vuelve. Funciones puras.
//
// El contrato no tiene campos para la causa ni para la hora de reposición: el robot las escribe siempre igual en el nombre
// (``_uno`` en ext_sunass.py, ``agrega`` y ``_anunciado`` en ext_sunass_detalle.py) y aquí se leen. Un nombre que no se
// entiende no se adivina: ese corte queda en la tabla común.
import { colorPropio, sinColor } from './reciente.js';
import { DIA, diaLima, diaSemana, fechaCorta, ms, reloj, sumaDias } from './tiempo.js';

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
const HORA = DIA / 24, REDONDEO = 0.1;

/** Un indicador del robot como corte, o ``null`` si su texto no se entiende. */
export function corteDe(i) {
  const m = TEXTO.exec(i.nombre);
  if (!m) return null;
  const leido = ms(i.datosHasta), inicio = m[5] ? instante(m[5], leido) : leido, fin = instante(m[6], inicio);
  const horas = i.nivel?.texto || '', seguidas = Number.parseFloat(horas.replace(',', '.')) || 0;
  return {
    ...donde(i.ambito), id: i.id, tipo: m[1], servicio: m[2], causa: m[3], empresa: m[4], direccion: m[7] || '', conexiones: i.valor, inicio, fin,
    rango: sinColor(i) ? SIN_COLOR : colorPropio(i), horas, seguidas, juntado: seguidas - (fin - inicio) / HORA > REDONDEO, enlace: i.enlace,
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
