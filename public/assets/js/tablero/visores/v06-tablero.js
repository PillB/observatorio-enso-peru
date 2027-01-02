// 6. El tablero de señales: todas las líneas que se vigilan, y solo se encienden las que están fuera de lo usual.
import { D, abiertaT, PRUEBAS, RET, SENALES, de, estado, fecha, fuera, letras, Letras, lista, mas, mesL, nivelDe, valor } from './datos.js';
import { ca, li, pu, tx } from './svg.js';
import { entre, mezcla } from './base.js';

const MARCA = { mide: ['dice dónde mirar', 'd-oro', 'r-oro'], explica: ['ayuda a explicar', 'd-agua', 'r-agua'], probar: ['supuesto', 'd-rosa', 'r-rosa'], falsa: ['no se ve efecto', 'd-rojo', 'r-rojo'], contexto: ['contexto', 'd-s', 'r-gris'] };
const dato = (s) => estado(`s_${s.id}`);
/** No hay años anteriores con qué comparar. */
const sinUsual = (u) => u?.us === null || u?.us === undefined;
/** La marca de una señal, según cómo salió su prueba. */
const marcaDe = (s) => ({ mejora: 'mide', no: 'falsa' }[nivelDe(s)] ?? nivelDe(s));
/** La señal leída como nivel. La que se compara por su cambio en un año se escribe en %. */
const comoNivel = (s) => ({ ...s, modo: 'nivel', ...(s.modo === 'cambio' ? { u: '%', dec: 0 } : {}) });
/** La línea chica de la casilla: en revisión, atrasada, sin comparación, o lo usual para la época. */
const notaDe = (s, e, fin, cuando) => {
  const u = s.usual;
  if (s.id === 'precio' && RET?.lima) return `${fecha(fin, false)}, en revisión`;
  if (e === 'tarde') return `atrasado: hasta ${cuando}`;
  if (sinUsual(u)) return `${cuando}; sin años para comparar`;
  return `lo usual, ${s.modo === 'cambio' ? `${u.us} %` : valor(s, u.us).replace('S/ ', '').replace('US$ ', '')}`;
};
const usoDe = (s) => {
  const u = s.usual;
  if (sinUsual(u)) return '';
  return `Lo usual en esta época va de ${valor(comoNivel(s), u.lo)} a ${valor(comoNivel(s), u.hi)}.`;
};
/** Cada casilla: su valor, lo usual para la época, si está fuera y cuánto se sabe de ella. Lo atrasado no se enciende. */
const casilla = (s) => {
  const e = dato(s);
  const marca = marcaDe(s);
  if (!s.v || e === 'falta') return { s, n: s.c, v: 'sin dato', q: 'no llegó', fuera: 0, marca, e: 'falta' };
  const fin = s.cada === 'semana' ? mas(s.a, 6) : s.a; /* la semana se nombra por su último día, como en las notas */
  const cuando = s.cada === 'semana' ? fecha(fin, false) : mesL(s.a, s.a.slice(0, 4) !== D.hoy.slice(0, 4));
  const v = s.modo === 'cambio' ? valor({ ...s, modo: 'nivel' }, s.ult) : valor(s);
  return { s, n: s.c, v, q: notaDe(s, e, fin, cuando), uso: usoDe(s), fuera: fuera(s) ?? 0, marca, e, cuando };
};
const F = SENALES.map(casilla);
const N_ = F.length;
const ON = F.filter((f) => f.fuera);
const TAR = F.filter((f) => f.e === 'tarde');
const NORM = F.filter((f) => f.fuera === 0 && f.e !== 'tarde' && f.e !== 'falta' && f.uso).length;
const SIN = F.filter((f) => f.e === 'falta');
const MIDE = F.filter((f) => f.marca === 'mide');
const FAL = F.filter((f) => f.marca === 'falsa');
const FALON = FAL.filter((f) => f.fuera);
const L_ = PRUEBAS.lista;
const minus = (t) => t[0].toLowerCase() + t.slice(1);
const signoFig = (m, x, y, r) => ({ mide: `<path class="r-oro" d="M${x} ${y - r}l${r} ${r}l${-r} ${r}l${-r} ${-r}z"/>`, explica: pu(x, y, r * 0.9, 'r-agua'), probar: `<circle class="l l-rosa" cx="${x}" cy="${y}" r="${r * 0.8}" stroke-width="2" stroke-dasharray="2.4 2.4"/>`, falsa: li(`M${x - r * 0.8} ${y - r * 0.8}L${x + r * 0.8} ${y + r * 0.8}M${x + r * 0.8} ${y - r * 0.8}L${x - r * 0.8} ${y + r * 0.8}`, 'l-rojo', 2.2), contexto: ca(x - r * 0.75, y - r * 0.75, r * 1.5, r * 1.5, 'r-gris') })[m];
/** Aire dentro de una casilla: a los lados, y lo que la línea deja arriba y abajo para el texto. */
const aire = ({ tel, mini }) => {
  if (mini) return { pad: 4, arriba: 4, abajo: 4 };
  if (tel) return { pad: 6, arriba: 50, abajo: 20 };
  return { pad: 10, arriba: 60, abajo: 12 };
};
/** Un nombre en dos renglones: el primero, de hasta 12 letras. */
const dosRenglones = (n) => {
  let a1 = '';
  let a2 = '';
  for (const w of n.split(' ')) {
    if (!a2 && (a1 + w).length <= 12) a1 += `${w} `;
    else a2 += `${w} `;
  }
  return [a1.trim(), a2.trim()];
};
/** El borde rojo de la casilla que está fuera de lo usual. */
const bordeFuera = (x, y, cw, ch, luz, mini) => {
  const trazo = `rx="${mini ? 4 : 9}" stroke-width="${mini ? 1.5 : 2.5}"`;
  return `<rect class="l l-rojo" x="${x + 1}" y="${y + 1}" width="${cw - 2}" height="${ch - 2}" ${trazo} opacity="${luz.toFixed(2)}"/>`;
};
/** La línea de la señal, la de lo usual en punteado y el punto del último dato. */
const grafico = (L, rojo, mini) => {
  let o = '';
  if (L.u) o += li(L.u, 'l-tenue', mini ? 1 : 1.5, { r: '3 3', o: 0.8 });
  o += li(L.p, rojo ? 'l-rojo' : 'l-azul', mini ? 1.6 : 2.4);
  return o + pu(L.fin[0], L.fin[1], mini ? 2 : 4, rojo ? 'r-rojo' : 'r-azul');
};
/** Lo escrito en una casilla de teléfono: nombre en dos renglones, valor y la marca en la esquina. */
const textoTel = (f, x, y, marca, { pad, cw }) => {
  const [a1, a2] = dosRenglones(f.n);
  let o = tx(x + pad, y + 15, a1, { s: 10.5, p: 600 });
  o += tx(x + pad, y + 27, a2, { s: 10.5, p: 600 });
  o += tx(x + pad, y + 44, f.v, { s: 14, p: 800 });
  if (marca > 0.02) o += `<g opacity="${marca.toFixed(2)}">${signoFig(f.marca, x + cw - 11, y + 39, 5)}</g>`;
  return o;
};
/** Lo escrito en una casilla grande: nombre, valor y abajo la nota, que le deja su lugar a la marca. */
const textoGrande = (f, x, y, marca, { pad }) => {
  let o = tx(x + pad, y + 18, f.n, { s: 12.5, p: 600, c: 'd-s' });
  o += tx(x + pad, y + 38, f.v, { s: 19, p: 800 });
  if (marca < 0.98) o += tx(x + pad, y + 53, f.q, { s: 11.5, c: 'd-s', o: 1 - marca });
  if (marca > 0.02) {
    const t = MARCA[f.marca];
    const rotulo = tx(x + pad + 15, y + 53, t[0], { s: 12, p: 700, c: t[1] });
    o += `<g opacity="${marca.toFixed(2)}">${rotulo}${signoFig(f.marca, x + pad + 5, y + 49, 5.5)}</g>`;
  }
  return o;
};
export default {
  id: 'tablero', n: 6, nombre: 'El tablero de señales', dato: 'medido', dura: 900, usa: ['precio', 'llegadas'], listo: F.some((f) => f.e !== 'falta'),
  pregunta: '¿Qué está raro hoy entre todo lo que vigilamos?',
  escenas: [
    { l: `${Letras(N_)} señales, <b class="oro">todas</b> reales.`, s: () => `Mar, campo, caminos y precios. Cada línea es lo medido.${SIN.length ? ` Hoy no hay dato de ${lista(SIN.map((f) => minus(f.n)))}.` : ''}`, d: () => `Esto es lo que vigilamos: ${letras(N_)} señales del mar, del campo, de los caminos y de los mercados. Todas medidas. Así, todas juntas, no dicen nada. Hay que saber cuál mirar.`, m: { luz: 0, marca: 0 } },
    { l: !ON.length ? 'Ninguna está <b class="rojo">fuera</b> de lo usual.' : ON.length === 1 ? 'Solo una está <b class="rojo">fuera</b> de lo usual.' : `${Letras(ON.length)} están <b class="rojo">fuera</b> de lo usual.`, s: () => `${NORM && ON.length ? (NORM > 1 ? `Otras ${letras(NORM)} están dentro de lo usual y se apagan.` : 'Otra está dentro de lo usual y se apaga.') : ''}${TAR.length ? ` ${TAR.length > 1 ? `${Letras(TAR.length)} están atrasadas y no cuentan` : 'Una está atrasada y no cuenta'}.` : ''}`.trim() || 'Hoy todo se mueve dentro de lo visto en los últimos años.', d: () => (ON.length ? `Apaguemos las que están normales${TAR.length ? ' y las que traen un dato viejo' : ''}. ${ON.length > 1 ? `Quedan ${letras(ON.length)} encendidas` : 'Queda una encendida'}: ${lista(ON.map((f) => minus(f.n))).replace(/\.$/, '')}. Encendida quiere decir que está fuera de lo que se vio en la misma época de los últimos años. Esa es la conversación de hoy.` : 'Apaguemos las que están normales. Hoy no queda ninguna encendida: todo está dentro de lo que se vio en la misma época de los últimos años. Eso también es una noticia.'), m: { luz: 1, marca: 0 } },
    { l: 'Estar fuera de lo usual <b class="rosa">no las hace la causa</b>.', s: () => `${FALON.length ? `${lista(FALON.map((f) => f.n))}: se midió, y no apareció un efecto claro en el precio.` : 'Cada una lleva su marca: qué se midió y qué es un supuesto.'}`, d: () => `Cuidado aquí. Que dos cosas estén altas a la vez no dice que una causó la otra. Por eso cada señal lleva su marca: la que ayuda a explicar, la que es un supuesto y la que parece pero no es.`, m: { luz: 1, marca: 1 } },
    { si: !!L_, l: L_?.gana && MIDE.length ? 'Solo una <b class="oro">ya ayuda</b> a mirar adelante.' : 'Ninguna ayuda a mirar adelante.', s: () => (L_.gana ? `La lista de dónde mirar usa los precios anteriores y la temporada. ${L_.t.replace("Arman la lista de dónde mirar primero. ", "")}` : 'La lista de dónde mirar dejó de pasar su prueba: hoy no se usa.'), d: () => (L_.gana ? `De todo el tablero, solo el precio ya pasó la prueba. Con los precios anteriores y la temporada armamos una lista de dónde mirar primero. ${L_.t.replace("Arman la lista de dónde mirar primero. ", "")} Las demás sirven para explicar y preguntar mejor.` : 'Hoy ninguna señal pasa la prueba de mirar adelante. Sirven para explicar y para preguntar mejor.'), m: { luz: 0, marca: 1 } },
  ],
  debajo: () => `Cada señal se compara con la misma época de los últimos cinco años, cuando existen. Se enciende si queda por encima del valor más alto o por debajo del más bajo de esos años. El jornal, que casi siempre sube, se compara por cuánto cambió en un año. Lo atrasado no se enciende. La marca sale de otra prueba: si el cambio de un mes va con el cambio del precio.`,
  sirve: 'Empezar la reunión: qué cambió y qué se puede ignorar hoy.',
  variables: F.map((f) => [f.s.id === 'precio' ? 'Precios anteriores y temporada' : f.n, { mide: 'mejora', falsa: 'no' }[f.marca] ?? f.marca]),
  fuente: () => `${[...new Set(SENALES.flatMap((s) => s.f.split(',')[0].split(' y ')))].join(', ')}. El precio pesa cada variedad por las toneladas que entran. Cada casilla termina en su último dato${TAR.length ? `; atrasadas: ${TAR.map((f) => `${minus(f.n)}, ${mesL(f.s.a)}`).join('; ')}` : ''}.`,
  hace({ W, H, tel, mini }) {
    const col = 4; const fil = Math.max(3, Math.ceil(N_ / 4)); const sep = mini ? 5 : tel ? 6 : 10; const m0 = mini ? 8 : tel ? 6 : 14; const cw = (W - 2 * m0 - sep * (col - 1)) / col; const ch = (H - 2 * m0 - sep * (fil - 1)) / fil; let sobre = null; const lugar = (k) => [m0 + (k % col) * (cw + sep), m0 + Math.floor(k / col) * (ch + sep)];
    const linea = (s, x, y, w, h) => { const us = s.us ?? []; const v = [...s.v, ...us].filter((q) => q !== null); const a = Math.min(...v); const b = Math.max(...v); const Y = (q) => y + h - ((q - a) / (b - a || 1)) * h; const X = (i) => x + (i / Math.max(1, s.v.length - 1)) * w; const traza = (l) => { let d = ''; let abre = true; l.forEach((q, i) => { if (q === null) { abre = true; return; } d += `${abre ? 'M' : 'L'}${X(i).toFixed(1)} ${Y(q).toFixed(1)}`; abre = false; }); return d; }; let u = s.v.length - 1; while (u > 0 && s.v[u] === null) u--; return { p: traza(s.v), u: traza(us), fin: [X(u), Y(s.v[u])] }; };
    const yo = {
      lienzo: false, corre: false, escena() { sobre = null; },
      toca(x, y) { let m = null; F.forEach((f, i) => { const [a, b] = lugar(i); if (x > a && x < a + cw && y > b && y < b + ch) m = i; }); if (m !== sobre) { sobre = m; yo.api.ensucia(); } if (m === null) return null; const f = F[m]; return f.e === 'falta' ? `${f.s.n}: sin dato. ${f.s.f}.` : `${f.s.n}: ${f.v}${f.s.u.startsWith('S/') || f.s.u.startsWith('US$') || f.s.u.startsWith('%') || f.s.u.startsWith('°C') ? '' : ` (${f.s.u})`}. ${f.uso} ${f.s.f}, hasta ${f.cuando}${f.e === 'tarde' ? ', atrasado' : ''}. ${MARCA[f.marca][0]}.${f.s.id === 'precio' ? ` ${abiertaT()}` : ''}`.trim(); },
      dibuja(m) {
        const { pad, arriba, abajo } = aire({ tel, mini });
        const escrito = tel ? textoTel : textoGrande;
        /* la tocada y las que están fuera van con toda la luz */
        const luzCasilla = (f, i) => (sobre === i || f.fuera ? 1 : mezcla(1, 0.28, m.luz));
        const pinta = (f, i) => {
          const [x, y] = lugar(i);
          const on = f.fuera;
          let o = `<g opacity="${luzCasilla(f, i).toFixed(2)}">${ca(x, y, cw, ch, 'r-caja', { r: mini ? 4 : 10 })}`;
          if (on && m.luz > 0.02) o += bordeFuera(x, y, cw, ch, m.luz, mini);
          if (f.e !== 'falta') o += grafico(linea(f.s, x + pad, y + arriba, cw - 2 * pad, ch - arriba - abajo), on && m.luz > 0.5, mini);
          if (!mini) o += escrito(f, x, y, m.marca, { pad, cw });
          return `${o}</g>`;
        };
        return F.map(pinta).join('');
      },
    }; return yo;
  },
};
