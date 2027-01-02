// Los mismos números de cada dibujo, en una tabla: para leerlos sin ver el dibujo, copiarlos o revisarlos.
import { html, raw } from '../../lib/dom.js';
import { coma, miles, signo } from '../visores/base.js';
import { CAPAS, CIUDADES, CORTES, D, GEO, HIS, LIMITES, Nom, RED, REG, RIOS, SENALES, VARI, estado, fecha, fuera, pct, soles, valor } from '../visores/datos.js';
import { tipo } from '../visores/v05-red.js';

const SD = 's/d';
/** Un dato que falta se escribe «s/d»: nunca cero ni un hueco. */
const o = (x, escribe = miles) => (x === null || x === undefined || !Number.isFinite(x) ? SD : escribe(x));
const porciento = (x) => `${signo(x)} %`;
const grados = (x) => `${coma(x, 1)} °C`;
const horas = (x) => `${coma(x, 1)} h`;
const entre = ([a, b]) => (Number.isFinite(a) && Number.isFinite(b) ? `${grados(a)} y ${grados(b)}` : SD);
const MARCA = { si: 'Firme', debil: 'Débil', logica: 'Supuesto' };
const FUERA = { 1: 'Por encima', '-1': 'Por debajo', 0: 'Dentro' };

const motor = () => {
  const j = HIS.junta, caso = (n, v, i) => [n, o(v), o(j.casos?.[i])];
  return [{
    titulo: `De cada 100 semanas, cuántas terminaron más de ${j.umbral.sube} % arriba, ${j.umbral.semanas} semanas después`,
    columnas: ['Qué pasaba esa semana', 'De cada 100', 'Semanas contadas'],
    filas: [caso('Ninguna de las dos cosas', j.nada, 0), caso('Barato para su año', j.barato, 1), caso('Llega menos', j.bajan, 2), caso('Las dos a la vez', j.juntas, 3), ['Lo usual, en cualquier semana', o(j.usual), SD]],
  }];
};
const rios = () => [{
  titulo: `Toneladas ${D.alimento.g === 'f' ? 'de la' : 'del'} ${D.alimento.n} que entraron a Lima en cuatro semanas, por provincia de origen`,
  columnas: ['Provincia', 'Departamento', `Hasta el ${fecha(RIOS.aa)}`, `Hasta el ${fecha(RIOS.a)}`, 'Horas de viaje'],
  filas: RIOS.r.map((r) => [r.n, r.d, o(r.t[0]), o(r.t[1]), o(r.h, horas)]),
}, {
  titulo: 'Tramos que se pueden cerrar, y cuánto de lo que entra pasa por ahí',
  columnas: ['Vía', 'Tramo', 'De cada 100 toneladas', 'Horas de más con el desvío'],
  filas: CORTES.map((c) => [c.t, c.id, o(c.parte), o(c.horas, horas)]),
}];
const capas = () => {
  const { lluvia = {}, verdor = {}, vias = {}, alimento = {} } = CAPAS, con = (c, u, e) => (estado(c) === 'falta' ? SD : o(({ lluvia, verdor })[c][u], e));
  return [{
    titulo: 'Lo que dice cada capa, por provincia',
    columnas: ['Provincia', 'Departamento', 'Lluvia, 100 es lo normal', 'Verdor, 100 es lo normal', 'Cortes de vía en el año', `${Nom} hacia Lima, toneladas`],
    filas: Object.entries(GEO.rutas).map(([u, p]) => [p.n, p.d, con('lluvia', u), con('verdor', u), estado('vias') === 'falta' ? SD : o(vias[u] ?? 0), o(alimento[u])]),
  }];
};
const bloques = () => [{
  titulo: `Precio mayorista por ciudad, en dos quincenas separadas por ocho semanas`,
  columnas: ['Ciudad', 'Antes, por kilo', 'Ahora, por kilo', 'Cambio', 'Variedades comparadas'],
  filas: [...CIUDADES].sort((a, b) => b.s - a.s).map((c) => [c.n, o(c.a, soles), o(c.b, soles), o(c.s, porciento), o(c.v)]),
}];
const red = () => {
  const n = Object.fromEntries(RED.nodos.map((x) => [x.id, x.n])), va = RED.lazos.filter((l) => l.signo !== 'x' && n[l.de] && n[l.a]);
  return [{
    titulo: 'Las uniones entre una cosa y otra, y cuánto se sabe de cada una',
    columnas: ['Esto', 'Mueve a esto', 'Se mueven juntas, de 0 a 1', 'Qué tan firme es', 'Dónde se midió'],
    filas: va.map((l) => [n[l.de], n[l.a], tipo(l) === 'logica' ? SD : o(l.r, coma), MARCA[tipo(l)], l.en ?? SD]),
  }];
};
const tablero = () => [{
  titulo: 'Las señales, con su último dato',
  columnas: ['Señal', 'Último dato', 'Hasta', 'Contra lo usual', 'Fuente'],
  filas: SENALES.map((s) => { const b = D.bloques[`s_${s.id}`]; return [s.n, s.v ? valor(s) : SD, b?.hasta ? `${fecha(b.hasta)}${estado(`s_${s.id}`) === 'tarde' ? ' (atrasado)' : ''}` : SD, FUERA[fuera(s)] ?? SD, s.f]; }),
}];
const cascada = () => [{
  titulo: 'Toneladas que entraron a Lima en cuatro semanas, por región',
  columnas: ['Región', `Hasta el ${fecha(RIOS.aa)}`, `Hasta el ${fecha(RIOS.a)}`, 'Diferencia'],
  filas: REG.map((r) => [r.n, o(r.t[0]), o(r.t[1]), o(r.t[1] - r.t[0], signo)]),
}, {
  titulo: 'Precio por kilo de cada variedad en Lima',
  columnas: ['Variedad', 'Hace ocho semanas', 'Última semana completa', 'Cambio', 'De cada 100 kilos que entran'],
  filas: VARI.map((v) => [v.n, o(v.antes, soles), o(v.ahora, soles), o(pct(v.antes, v.ahora), porciento), o(v.parte)]),
}];
const quiebre = () => {
  const m = HIS.malla;
  return [{
    titulo: 'De cada 100 semanas así, cuántas terminaron con un alza fuerte cuatro semanas después',
    columnas: ['Precio contra su promedio del año', ...m.x.map((x) => `Llega ${porciento(x)}`)],
    filas: m.z.map((z, i) => [porciento(z), ...m.m[i].map((v) => o(v))]),
  }];
};
const loma = () => [{
  titulo: 'El calor del mes contra lo que aguanta cada cultivo',
  columnas: ['Cultivo', 'Dónde', 'Este mes', 'Lo normal', 'Le va bien entre', 'Límite de abajo', 'Límite de arriba'],
  filas: LIMITES.cultivos.map((c) => [c.n, `${c.punto}, ${c.var}`, o(c.hoy, grados), o(c.normal, grados), entre(c.bien), o(c.lim[0], grados), o(c.lim[1], grados)]),
}];
const bifurca = () => {
  const p = HIS.parecidas;
  if (!p) return [];
  const r = (i) => `de ${o(p.rango?.[i]?.[0])} a ${o(p.rango?.[i]?.[1])}`;
  return [{
    titulo: `Cómo terminaron las ${p.n} veces parecidas, ocho semanas después`,
    columnas: ['Cómo terminó', 'De cada 100', 'Pudo ser', 'En una semana cualquiera'],
    filas: [['Más de 10 % abajo', o(p.baja), r(0), o(p.usual?.[0])], ['Casi igual', o(p.igual), r(1), o(p.usual?.[1])], ['Más de 10 % arriba', o(p.sube), r(2), o(p.usual?.[2])]],
  }, {
    titulo: 'Qué hizo el precio cada semana, contra el día del cambio',
    columnas: ['Semanas después', 'El del medio', 'Uno de cada diez quedó por debajo de', 'Uno de cada diez quedó por encima de'],
    filas: p.medio.map((m, i) => [String(i + 1), o(m, porciento), o(p.p10[i], porciento), o(p.p90[i], porciento)]),
  }];
};
const DE = { motor, rios, capas, bloques, red, tablero, cascada, quiebre, loma, bifurca };

/** Las tablas de un visor listo. Una que se quedó sin filas no se pone. */
export const tablas = (id) => DE[id]().filter((t) => t.filas.length);

const NUMERO = /\d|^s\/d$/; // las palabras van a la izquierda; los números, a la derecha
const celda = (c, i) => (i ? html`<td ${NUMERO.test(c) ? '' : raw('data-texto')}>${c}</td>` : html`<th scope="row">${c}</th>`);
export const dibujaTablas = (id) => html`${tablas(id).map((t) => html`<div class="vis-corre" role="region" tabindex="0" aria-label="${t.titulo}"><table><caption>${t.titulo}</caption><thead><tr>${t.columnas.map((c) => html`<th scope="col">${c}</th>`)}</tr></thead><tbody>${t.filas.map((f) => html`<tr>${f.map(celda)}</tr>`)}</tbody></table></div>`)}`;
