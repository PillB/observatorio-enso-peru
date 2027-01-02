// 5. La red de causas: todo lo que podría mover el precio, y cuánto sabemos de cada conexión.
import { D, HIS, PRUEBAS, RED, Nom, fecha, letras, Letras, lista } from './datos.js';
import { N, azar, entre, escribe, fondoNoche, mezcla, coma } from './base.js';

// Lugar de cada pieza conocida: x, y en pantalla grande (0 a 1) y x, y en teléfono (null: no sale). Una pieza nueva se acomoda sola.
const LUGAR = {
  mar: [0.07, 0.16, 0.15, 0.05], diesel_int: [0.07, 0.42, 0.7, 0.05], grano_int: [0.07, 0.68, null], conflicto: [0.07, 0.92, 0.5, 0.05], calor: [0.25, 0.08, 0.13, 0.28], lluvia: [0.25, 0.32, 0.4, 0.22], fertil: [0.25, 0.56, null], alimento_ave: [0.27, 0.78, 0.91, 0.05],
  rio: [0.36, 0.46, null], combustible: [0.43, 0.64, 0.86, 0.35], huaico: [0.44, 0.34, 0.64, 0.32], cosecha: [0.43, 0.1, 0.14, 0.47], via: [0.59, 0.46, 0.55, 0.49], ingreso: [0.6, 0.17, 0.2, 0.67], pollo: [0.55, 0.9, 0.91, 0.3], flete: [0.62, 0.7, 0.86, 0.5], mayor: [0.77, 0.3, 0.4, 0.83], consumidor: [0.9, 0.54, 0.66, 0.93], costo_hogar: [0.9, 0.86, 0.87, 0.78],
};
const NOM = { mar: 'Mar\ncaliente', lluvia: 'Lluvia', calor: 'Calor en\nel campo', rio: 'Ríos', conflicto: 'Protestas', diesel_int: 'Petróleo', grano_int: 'Maíz\nde afuera', fertil: 'Fertilizante', huaico: 'Huaicos', cosecha: 'Cosecha', via: 'Vía\ncerrada', combustible: 'Diésel\nen Lima', flete: 'Flete', alimento_ave: 'Maíz\nen Lima', ingreso: `${Nom} que\nllega`, mayor: 'Precio\nmayorista', consumidor: 'Precio en\nel mercado', costo_hogar: 'Gasto\ndel hogar', pollo: 'Pollo' };
const FIN = 'costo_hogar'; const todos = (RED?.lazos ?? []).filter((l) => l.signo !== 'x' && !l.a.includes('>')); const SINDATO = todos.filter((l) => l.linea === 'none');
const MIS = HIS.junta?.mismas;
/** firme: hay un número medido que no vive de dos épocas y que sigue en la mitad más reciente de sus años, o es una suma. débil: aguantó lo primero y no lo segundo. lógica: se espera y no está medida. Lo que llega y el precio tiene una cuenta de semanas: va como lógica. */
export const tipo = (l) => (!l.medida ? 'logica' : l.base === 'arithmetic' || (l.r !== null && l.marca === 'firme' && !(l.de === 'ingreso' && l.en && l.en !== D.alimento.n.toLowerCase())) ? 'si' : l.r !== null && l.marca === 'debil' ? 'debil' : 'logica'); const ENG = PRUEBAS.enganan ?? [];
const SUBE = new Set([FIN]); for (let c = true; c;) { c = false; for (const l of todos) if (l.linea !== 'none' && SUBE.has(l.a) && !SUBE.has(l.de)) { SUBE.add(l.de); c = true; } }
const CAIDA = new Map(todos.filter((l) => l.r !== null && l.medida && l.marca === 'no').map((l) => [`${l.de}>${l.a}`, l.sin]));
/** Las uniones. Lo que llega se midió en un alimento: con otro en la página, su número no se enseña. */
const LAZOS = [...todos.filter((l) => l.linea !== 'none' && SUBE.has(l.a) && SUBE.has(l.de)).map((l) => [l.de, l.a, tipo(l), l.de === 'ingreso' && l.en && l.en !== D.alimento.n.toLowerCase() ? null : l.r]), ...ENG.filter((x) => SUBE.has(x.de)).map((x) => [x.de, x.a, 'falsa', x.junto, x.mes])].filter((l, i, t) => l[2] === 'falsa' || !t.some((o) => o[2] === 'falsa' && o[0] === l[0] && o[1] === l[1]));
const IDS = [...new Set(LAZOS.flatMap((l) => [l[0], l[1]]))]; const nn = (id) => NOM[id] ?? RED.nodos.find((x) => x.id === id)?.n ?? id; const corto = (id) => nn(id).replace('\n', ' ').replace(/^./, (x) => x.toLowerCase());
/** El camino más firme del mar al bolsillo: el que tiene menos pasos por probar. */
const HASTA = Object.fromEntries(todos.map((l) => [`${l.de}>${l.a}`, l.hasta ? +l.hasta.slice(0, 4) : null])); const VIEJO = +(RED?.fecha ?? D.hoy).slice(0, 4) - 3; const viejo = (l) => (HASTA[`${l[0]}>${l[1]}`] && HASTA[`${l[0]}>${l[1]}`] < VIEJO ? HASTA[`${l[0]}>${l[1]}`] : null);
const ACABA = (() => { const c = todos.filter((l) => l.medida && l.r !== null && l.marca === 'no' && SUBE.has(l.a) && SUBE.has(l.de)).sort((a, b) => b.r - a.r)[0]; return c ? viejo([c.de, c.a]) : null; })();
/** Las que tenían número y se cayeron al quitar sus dos épocas más fuertes. */
const CAYO = todos.filter((l) => l.medida && l.r !== null && l.marca === 'no' && SUBE.has(l.a) && SUBE.has(l.de)).sort((a, b) => b.r - a.r); const epo = (l) => (l.de === 'mar' ? `dos Niños grandes, ${lista(l.epocas.map(String))}` : `dos épocas, que acaban en ${lista(l.epocas.map(String))}`);
/** Dónde se midió: en la costa norte, o en un alimento. Lo medido en la papa no vale igual para el arroz. */
const EN = (l) => { const e = todos.find((x) => x.de === l[0] && x.a === l[1])?.en; return !e ? '' : /^costa/.test(e) ? `, en la ${e}` : /^\d/.test(e) ? `, en ${e}` : `, ${/^(papa|harina|cebolla|uva)/.test(e) ? 'en la' : 'en el'} ${e}`; };
/** Una unión que solo vale para otro alimento (por ejemplo, el calor en los galpones: pollo y huevos) no entra al camino de este. */
const SOLO = (a, b) => { const s = todos.find((l) => l.de === a && l.a === b)?.solo; return !!s && !(/chicken/.test(s) && /pollo|huevo/i.test(D.alimento.id)); };
const RUTA = (() => { let mejor = null; const sal = LAZOS.filter((l) => l[2] !== 'falsa'); const anda = (id, c) => { if (id === FIN) { const f = c.filter((l) => l[2] !== 'si').length; const p = [f, -(c.length - f), -c.reduce((s, l) => s + Math.abs(l[3] ?? 0), 0)]; const d = mejor ? p.map((x, i) => x - mejor.p[i]).find((x) => x) : -1; if (d < 0) mejor = { p, c }; return; } if (c.length > 9) return; for (const l of sal) if (l[0] === id && !SOLO(l[0], l[1]) && !c.some((q) => q[0] === l[1])) anda(l[1], [...c, l]); }; anda('mar', []); return mejor?.c ?? []; })();
const SUMA = RUTA.some((l) => l[2] === 'si' && l[3] === null); const par = (l) => `${corto(l[0]).replace(/^./, (c) => c.toUpperCase())} y ${EN(l) === ', en la costa norte' ? corto(l[1]).replace(' en el campo', '') : corto(l[1])}${EN(l)}`; const HIST = [['mar', 'el mar'], ['diesel_int', 'el petróleo'], ['conflicto', 'las protestas'], ['lluvia', 'la lluvia'], ['fertil', 'el fertilizante'], ['via', 'la vía cerrada'], ['calor', 'el calor']]; const ruta_ = RUTA.map((l) => `${l[0]}>${l[1]}`); const RF = RUTA.filter((l) => l[2] === 'si').length; const RD = RUTA.filter((l) => l[2] === 'debil').length; const RL = RUTA.length - RF - RD; const PASOS = `${Letras(RF)} ${RF === 1 ? 'está firme' : 'están firmes'}${RD ? `${RL ? ',' : ' y'} ${letras(RD)} ${RD === 1 ? 'es débil' : 'son débiles'}` : ''}${RL ? ` y ${letras(RL)} ${RL === 1 ? 'es un supuesto' : 'son supuestos'}` : ''}`;
const SI = LAZOS.filter((l) => l[2] === 'si' && l[3] !== null).sort((a, b) => Math.abs(b[3]) - Math.abs(a[3])); const MAL = ENG.filter((x) => SUBE.has(x.de)); const DEB = LAZOS.filter((l) => l[2] === 'debil').sort((a, b) => b[3] - a[3]); const COL = { si: '95,224,208', debil: '255,214,140', logica: '255,138,230', falsa: '255,107,94' }; const c2 = (x) => coma(x, 2);
const CAEN = (() => { const x = todos.find((l) => l.a === 'consumidor' && l.caen?.length); return x ? ` Del mayorista al mercado se sostiene en la ${x.en}; en ${lista(x.caen)}, no.` : ''; })();
/** Las débiles que se dibujan en esta pantalla, y qué les pasó. El año sale de la cuenta: es donde empieza la segunda mitad de sus meses. */
const LZ = (l) => todos.find((o) => o.de === l[0] && o.a === l[1]); const DEBS = (h) => DEB.filter((l) => h.hay(l[0]) && h.hay(l[1]));
const DEBIL = (l) => { const o = LZ(l); return o.mitades[1] < o.mitades[0] / 2 ? `Era ${o.mitades[0] >= 0.5 ? '' : 'más '}fuerte hasta ${o.mitad_desde.slice(0, 4)}; después, mucho más débil.` : o.sin < 0.2 ? `Sin sus dos épocas más fuertes queda ${c2(o.sin)}: es poco.` : o.mitades[1] < o.r / 2 ? 'En la mitad más reciente de sus años vale menos de la mitad.' : 'Otra cuenta la da por débil.'; };
/** Cada unión firme va con su límite: lo que se puede decir, y nada más. corto: lo que se lee junto al número. */
const FRASE = {
  'mar>calor': { corto: 'costa norte', d: 'Con el mar del norte caliente, hace más calor en la costa norte.' },
  'mar>lluvia': { vale: /enero a abril/, corto: 'costa norte,\nenero a abril', d: 'Y de enero a abril, ahí mismo, suele llover más; de junio a noviembre, no.', bajo: 'La lluvia se midió por satélite: de junio a noviembre no va con el mar.' },
  'lluvia>rio': { vale: /ríos del país/, corto: '90 ríos juntos', d: 'Si llueve más en la cuenca, baja más agua en el río, ese mes y el siguiente.', bajo: 'La de los ríos junta 90: no vale para cada uno.' },
  'ingreso>mayor': { vale: /^papa$/, corto: 'llega menos,\nya subió', s: 'Si llega menos papa, su precio suele subir casi enseguida: al cerrar la semana ya pasó la mayor parte, y no sirve para anticiparse.', d: 'Cuando llega menos papa a Lima, su precio suele subir casi enseguida. Cuando se termina de contar la semana, la mayor parte ya pasó: no alcanza para anticiparse.', bajo: 'La papa que llega se cuenta por semanas, desde 2019.' },
  'mayor>consumidor': { vale: /^papa$/, corto: 'en la papa', d: 'El precio mayorista y el del mercado van juntos en la papa.' },
};
const DIC = (l) => { const f = FRASE[`${l[0]}>${l[1]}`]; return f && (!f.vale || f.vale.test(LZ(l)?.en ?? '')) ? f : null; }; const num = (l) => c2(l[2] === 'si' ? Math.abs(l[3]) : l[3]); const FIRMES = (h) => { const o = Object.keys(FRASE); const k = (l) => (o.indexOf(`${l[0]}>${l[1]}`) + 99) % 99; return SI.filter((l) => h.hay(l[0]) && h.hay(l[1])).sort((a, b) => k(a) - k(b)); };
/** Dos paros de camioneros, hechos con fecha: no cambian con la corrida diaria. Sin promedio, sin pronóstico, sin aviso; noviembre y diciembre de 2022 no van: no se distinguen de una semana cualquiera. La línea de la vía cerrada sigue cortada. */
const PAROS = LAZOS.some((l) => l[0] === 'via' && l[1] === 'mayor' && l[2] === 'logica') ? {
  s: ' Vía cerrada: en dos paros de camioneros, 2021 y 2022, lo fresco subió; en el bloqueo usual, de una sola región, no se ve.',
  d: ' De la vía cerrada ya sabemos algo. En el bloqueo usual, de una sola región, no vimos que el precio subiera más que en otras regiones. Eso mira el precio, no a la gente que se quedó sin paso. En dos paros de camioneros, sí subió. En marzo de 2021 y en marzo de 2022, a los mercados mayoristas de Lima les faltó esa semana cerca de la cuarta parte de lo que les entra, y lo fresco subió entre 14 y 27 % en el mayorista. En 2022, subió más lo que menos llegó. Son dos casos, no un pronóstico.',
  bajo: ' Los dos paros se comparan con las mismas fechas de otros años, en dos cuentas separadas. Semana del 17 mar 2021: 23 % menos toneladas, lo fresco entre 22 y 27 % más caro. Semana del 30 mar 2022: 25 % menos, entre 14 y 16 % más caro. En el mercado del barrio tardó unas dos semanas en volver. Otros dos paros, a fines de 2022, no se distinguen de una semana cualquiera.',
  fuente: ' Paros: llegadas y precios del MIDAGRI, marzo de 2021 y de 2022.' } : null;
const LLEGA = SI.find((l) => l[0] === 'ingreso' && DIC(l));

// ---------- el dibujo: dónde va cada pieza y cada unión ----------
/** Radio de las piezas y márgenes de arriba y abajo, según la pantalla. */
const medidas = ({ tel, mini }) => {
  if (mini) return { R: 8, mt: 20, mb: 16 };
  if (tel) return { R: 14, mt: 26, mb: 26 };
  return { R: 17, mt: 34, mb: 30 };
};
/** Lugar de una pieza conocida, de 0 a 1. Nulo: en teléfono no sale. */
const lugarConocido = (l, tel) => {
  if (!tel) return [l[0], l[1]];
  return l[2] == null ? null : [l[2], l[3]];
};
/** Lugar de una pieza nueva: abajo, una al lado de otra. En teléfono no hay sitio. */
const libre = (i, tel) => (tel ? null : [0.16 + (i % 5) * 0.17, 0.98]);
const ponePiezas = ({ W, H, tel, mini }) => {
  const { mt, mb } = medidas({ tel, mini });
  const P = {};
  let nuevo = 0;
  for (const id of IDS) {
    const l = LUGAR[id];
    const c = l ? lugarConocido(l, tel) : libre(nuevo++, tel);
    if (!c) continue;
    P[id] = { id, t: nn(id).split('\n'), x: c[0] * W, y: mt + c[1] * (H - mt - mb) };
  }
  return P;
};
/** Punto de control de la curva de p a q, con `u` de comba. */
const comba = (p, q, u) => {
  const mx = (p.x + q.x) / 2;
  const my = (p.y + q.y) / 2;
  const dx = q.x - p.x;
  const dy = q.y - p.y;
  return [mx - dy * u, my + dx * u];
};
/** Punto de la unión a la altura t, de 0 a 1. */
const en = (l, t) => {
  const u = 1 - t;
  return [u * u * l.p.x + 2 * u * t * l.c[0] + t * t * l.q.x, u * u * l.p.y + 2 * u * t * l.c[1] + t * t * l.q.y];
};
/** Cuántas veces una curva pasa por encima de otra pieza. */
const choques = (l, P, R) => {
  let n = 0;
  for (const o of Object.values(P)) {
    if (o.id === l.p.id || o.id === l.q.id) continue;
    for (let i = 1; i < 24; i++) {
      const [x, y] = en(l, i / 24);
      if (Math.hypot(x - o.x, y - o.y) < R + 3) n++;
    }
  }
  return n;
};
/** La línea no pasa por encima de otra pieza: si pasa, se curva más. */
const ponUnion = ([a, b, clase, r, r2], k, P, R) => {
  const p = P[a];
  const q = P[b];
  const c0 = clase === 'falsa' && b === 'consumidor' ? 0.16 : 0.1 * (azar(k) > 0.5 ? 1 : -1) * 0.8;
  const choca = (u) => choques({ p, q, c: comba(p, q, u) }, P, R);
  const curva = [c0, -c0, 0.17, -0.17, 0.25, -0.25].reduce((s, u) => (choca(u) < choca(s) ? u : s), c0);
  return { a, b, tipo: clase, r, r2, p, q, c: comba(p, q, curva), k, id: `${a}>${b}` };
};

// ---------- el dibujo: qué hay bajo el dedo ----------
const piezaEn = (P, x, y) => {
  let d = 34;
  let m = null;
  for (const p of Object.values(P)) {
    const e = Math.hypot(p.x - x, p.y - y);
    if (e < d) {
      d = e;
      m = p.id;
    }
  }
  return m;
};
/** Una pieza y sus uniones, contadas por lo que se sabe de ellas. */
const resumen = ({ P, L }, id) => {
  const v = L.filter((l) => l.a === id || l.b === id);
  const n = (t) => v.filter((l) => l.tipo === t).length;
  const cuentas = [
    n('si') && `${n('si')} ${n('si') === 1 ? 'firme' : 'firmes'}`,
    n('debil') && `${n('debil')} débil${n('debil') === 1 ? '' : 'es'}`,
    n('logica') && `${n('logica')} ${n('logica') === 1 ? 'supuesta' : 'supuestas'}`,
    n('falsa') && `${n('falsa')} que engaña`,
  ].filter(Boolean);
  return `${P[id].t.join(' ')}: ${cuentas.join(', ')}`;
};

// ---------- el dibujo: las uniones ----------
// `red` es lo que no cambia (medidas, piezas P, uniones L, radio R); `vista` es lo de este cuadro: g, m, e y la pieza tocada.
/** Cuánta luz lleva una unión. Con una pieza tocada, solo las suyas; las otras quedan en `apagada`. */
const luzUnion = (l, { m, sobre }, apagada) => {
  if (sobre) return l.a === sobre || l.b === sobre ? 1 : apagada;
  return Math.max(m[l.tipo], ruta_.includes(l.id) ? m.ruta : 0);
};
const trazaTramo = (g, l, t0, t1) => {
  g.beginPath();
  for (let i = 0; i <= 24; i++) {
    const q = en(l, mezcla(t0, t1, i / 24));
    if (i) g.lineTo(q[0], q[1]);
    else g.moveTo(q[0], q[1]);
  }
  g.stroke();
};
/** La línea en dos mitades: la que engaña se abre al medio. */
const trazaMitades = (g, l, corta) => {
  trazaTramo(g, l, 0, 0.5 - corta * 0.07);
  trazaTramo(g, l, 0.5 + corta * 0.07, 1);
};
const grosorUnion = (l, m, mini) => {
  const enRuta = ruta_.includes(l.id) && m.ruta > 0.5;
  return (l.tipo === 'si' ? 3 : 2) * (mini ? 0.7 : 1) * (enRuta ? 1.5 : 1);
};
const colorUnion = (l, m, a) => (m.si < 0.35 && a < 0.35 ? `rgba(160,184,206,${a * 1.15})` : `rgba(${COL[l.tipo]},${0.12 + a * 0.85})`);
/** Puntos que corren por la línea, de la causa a lo que mueve. */
const dibujaPulsos = ({ g, e }, l, a, mini) => {
  for (let i = 0; i < 4; i++) {
    const t = ((e.reloj * (l.tipo === 'si' ? 0.00032 : 0.00018)) + i / 4 + azar(l.k, 2)) % 1;
    const q = en(l, t);
    g.fillStyle = { si: '#e9fffb', debil: '#fff3d9' }[l.tipo] ?? '#ffe1f8';
    g.globalAlpha = a;
    g.beginPath();
    g.arc(q[0], q[1], mini ? 1.5 : 2.6, 0, 7);
    g.fill();
    g.globalAlpha = 1;
  }
};
/** La equis roja al medio de la que engaña. */
const dibujaEquis = (g, l, mini) => {
  const q = en(l, 0.5);
  const s = mini ? 4 : 7;
  g.strokeStyle = N.rojo;
  g.lineWidth = 3;
  g.beginPath();
  g.moveTo(q[0] - s, q[1] - s);
  g.lineTo(q[0] + s, q[1] + s);
  g.moveTo(q[0] + s, q[1] - s);
  g.lineTo(q[0] - s, q[1] + s);
  g.stroke();
};
const dibujaUnion = (mini, vista, l, a) => {
  const { g, m } = vista;
  const corta = l.tipo === 'falsa' ? m.corta : 0;
  const gr = grosorUnion(l, m, mini);
  g.setLineDash(l.tipo === 'logica' ? [7, 6] : []);
  if (a > 0.5) {
    g.strokeStyle = `rgba(${COL[l.tipo]},${a * 0.16})`;
    g.lineWidth = gr * 4;
    trazaMitades(g, l, corta);
  }
  g.strokeStyle = colorUnion(l, m, a);
  g.lineWidth = gr;
  trazaMitades(g, l, corta);
  g.setLineDash([]);
  if (a > 0.6 && l.tipo !== 'falsa') dibujaPulsos(vista, l, a, mini);
  if (corta > 0.5 && a > 0.5) dibujaEquis(g, l, mini);
};
/** Dibuja todas las uniones y devuelve, por pieza, la luz de su unión más viva. */
const dibujaUniones = ({ L, mini }, vista) => {
  const viva = {};
  for (const l of L) {
    const a = luzUnion(l, vista, 0.06);
    viva[l.a] = Math.max(viva[l.a] ?? 0, a);
    viva[l.b] = Math.max(viva[l.b] ?? 0, a);
    dibujaUnion(mini, vista, l, a);
  }
  return viva;
};

// ---------- el dibujo: las piezas ----------
/** Ninguna clase de unión tiene la luz encima: todas las piezas se ven un poco más. */
const parejo = (m) => m.si < 0.35 && m.falsa < 0.5 && m.logica < 0.5 && m.ruta < 0.5;
const luzTocada = (p, sobre, viva) => {
  if (p.id === sobre) return 1;
  return viva[p.id] > 0.5 ? 0.9 : 0.25;
};
const luzPieza = (p, { m, sobre }, viva) => {
  if (sobre) return luzTocada(p, sobre, viva);
  const enRuta = ruta_.some((r) => r.split('>').includes(p.id));
  if (m.ruta > 0.5 && !enRuta) return 0.28;
  return Math.max(0.35, Math.min(1, (viva[p.id] ?? 0) * 1.1 + (parejo(m) ? 0.5 : 0)));
};
/** El círculo de una pieza. Las de precio van en dorado. Deja puesta la luz `a` para el nombre. */
const dibujaCirculo = (g, p, { r, a, precio, mini }) => {
  const color = precio ? N.oro : '#cfe0ef';
  g.fillStyle = '#0b1b2a';
  g.beginPath();
  g.arc(p.x, p.y, r, 0, 7);
  g.fill();
  g.globalAlpha = a;
  g.fillStyle = precio ? 'rgba(255,196,77,0.28)' : 'rgba(124,196,255,0.16)';
  g.fill();
  g.strokeStyle = color;
  g.lineWidth = mini ? 1.2 : 2;
  g.stroke();
  g.beginPath();
  g.arc(p.x, p.y, r * 0.34, 0, 7);
  g.fillStyle = color;
  g.fill();
};
const escribeNombre = (g, p, r, tel) => {
  const tam = tel ? 11.5 : 13.5;
  const baja = tel ? 12 : 15;
  const renglon = tel ? 12.5 : 15;
  p.t.forEach((s, i) => escribe(g, s, p.x, p.y + r + baja + i * renglon, { tam, peso: 600, ancla: 'center', borde: 4 }));
};
const dibujaPiezas = ({ P, R, tel, mini }, vista, viva) => {
  const { g } = vista;
  for (const p of Object.values(P)) {
    const precio = ['mayor', 'consumidor', 'costo_hogar'].includes(p.id);
    const r = R * (precio ? 1.2 : 1);
    dibujaCirculo(g, p, { r, a: luzPieza(p, vista, viva), precio, mini });
    if (!mini) escribeNombre(g, p, r, tel);
    g.globalAlpha = 1;
  }
};

// ---------- el dibujo: los números ----------
// Una caja es [x, y, ancho, alto].
/** Lo que un número no debe tapar: el círculo y el nombre de cada pieza. */
const cajasPiezas = ({ P, R, tel }) => Object.values(P).flatMap((n) => {
  const w = Math.max(...n.t.map((x) => x.length)) * (tel ? 7 : 8.2);
  return [[n.x - R, n.y - R, 2 * R, 2 * R], [n.x - w / 2, n.y + R, w, n.t.length * (tel ? 13 : 15.5) + 5]];
});
/** Cuánto se pisan dos cajas, con 4 de aire. */
const pisa = (z, c) => {
  const ancho = Math.max(0, Math.min(z[0] + z[2], c[0] + c[2]) - Math.max(z[0], c[0]) + 4);
  const alto = Math.max(0, Math.min(z[1] + z[3], c[1] + c[3]) - Math.max(z[1], c[1]) + 4);
  return ancho * alto;
};
const dentro = (q, z) => q[0] > z[0] - 4 && q[0] < z[0] + z[2] + 4 && q[1] > z[1] - 4 && q[1] < z[1] + z[3] + 4;
/** Cuánto pasa la unión `o` por encima de una caja. */
const cruza = (z, o) => {
  let c = 0;
  for (let i = 1; i < 20; i++) if (dentro(en(o, i / 20), z)) c += 25;
  return c;
};
/** Lo que cuesta poner el número de `l` en la caja z, a la altura k de su línea. Gana la que menos cuesta. */
const costoSitio = ({ L, W }, { cajas, puestos }, l, z, k) => {
  const afuera = Math.max(0, 4 - z[0]) + Math.max(0, z[0] + z[2] - W + 4);
  const piezas = cajas.reduce((a, c) => a + pisa(z, c), 0);
  const numeros = puestos.reduce((a, c) => a + 3 * pisa(z, c), 0);
  const lineas = L.reduce((a, o) => a + (o === l ? 0 : cruza(z, o)), 0);
  return piezas + numeros + lineas + afuera * 50 + Math.abs(k - 0.5) * 40;
};
/** La frase corta que va debajo del número, por renglones. */
const frase = (l) => (l.tipo === 'si' && DIC([l.a, l.b])?.corto ? DIC([l.a, l.b]).corto.split('\n') : []);
/** Tamaño de esa frase. */
const tamFrase = (T, tel) => T - (tel ? 3 : 4.5);
/** El número va junto a su línea, donde no tape una pieza, un nombre ni otro número. */
const sitio = (red, ocupado, l, { t, T, sub }) => {
  const w = Math.max(t.length * T * 0.62, ...sub.map((s) => s.length * tamFrase(T, red.tel) * 0.58));
  const h = T * (0.8 + sub.length * 0.9);
  let mejor = null;
  for (const k of [0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.2, 0.8]) {
    const e = en(l, k);
    for (const [dx, dy] of [[-w / 2, -h - 7], [9, -h / 2], [-w - 9, -h / 2], [-w / 2, 8], [9, -h - 2], [9, 2], [-w - 9, 2], [-w - 9, -h - 2]]) {
      const z = [e[0] + dx, e[1] + dy, w, h];
      const costo = costoSitio(red, ocupado, l, z, k);
      if (!mejor || costo < mejor[4]) mejor = [...z, costo];
    }
  }
  return mejor;
};
/** La que engaña lleva dos números: lo que parecía y lo que es. */
const rotuloFalsa = (g, l, T, W) => {
  const q = en(l, 0.5);
  const borde = q[0] > W - 70;
  const x = borde ? q[0] - 34 : q[0];
  const ancla = borde ? 'right' : 'center';
  escribe(g, `parecía ${c2(l.r)}`, x, q[1] - (borde ? 8 : 18), { tam: T - 1, peso: 600, ancla, color: N.suave });
  escribe(g, `es ${c2(l.r2)}`, x, q[1] + (borde ? 14 : 30), { tam: T + 5, peso: 800, ancla, color: N.rojo });
};
const rotuloMedida = (red, ocupado, g, l, T) => {
  const t = CAIDA.has(l.id) ? `${c2(l.r)} → ${c2(CAIDA.get(l.id))}` : num([l.a, l.b, l.tipo, l.r]);
  const sub = frase(l);
  const z = sitio(red, ocupado, l, { t, T, sub });
  ocupado.puestos.push(z);
  sub.forEach((s, i) => escribe(g, s, z[0], z[1] + T * (1.7 + i * 0.88), { tam: tamFrase(T, red.tel), peso: 600, color: '#d5f5ef', borde: 5 }));
  const color = { si: N.agua, debil: `rgb(${COL.debil})` }[l.tipo] ?? N.rosa;
  escribe(g, t, z[0], z[1] + T * 0.78, { tam: T, peso: 800, color, borde: 5 });
};
const rotulos = (red, vista) => {
  const ocupado = { cajas: cajasPiezas(red), puestos: [] };
  const T = red.tel ? 14 : 17;
  for (const l of red.L) {
    if (l.r === null || luzUnion(l, vista, 0) < 0.6) continue;
    if (l.tipo === 'falsa') rotuloFalsa(vista.g, l, T, red.W);
    else rotuloMedida(red, ocupado, vista.g, l, T);
  }
};
export default {
  id: 'red', n: 5, nombre: 'La red de causas', dato: 'prueba', dura: 1000, usa: [], listo: LAZOS.length > 0, fecha: RED?.fecha,
  pregunta: '¿Qué mueve a qué, y cuánto de eso está medido?',
  escenas: [
    { l: 'Todo parece conectado con <b class="oro">todo</b>.', s: (h) => `${Letras(h.nn)} piezas y ${letras(h.nl)} conexiones que alguien podría contar como verdad.`, d: (h) => `Cuando un alimento sube, todos tienen una explicación: ${HIST.filter(([id]) => h.hay(id)).slice(0, 4).map((x) => x[1]).join(', ')}. Aquí están todas juntas. La pregunta es cuáles son ciertas.`, m: { si: 0.3, debil: 0.3, logica: 0.3, falsa: 0.3, ruta: 0, corta: 0, num: 0 } },
    { si: MAL.length > 0, l: MAL.length > 1 ? 'Estas parecían amigas. <b class="rojo">Mes a mes, casi nada.</b>' : 'Esta parecía amiga. <b class="rojo">Mes a mes, casi nada.</b>', s: () => `${MAL[0].n[0]} y ${MAL[0].n[1]} se parecen ${c2(MAL[0].junto)} si mira las líneas. Mes a mes, ${c2(MAL[0].mes)}: casi nada.`, d: () => `Primero, las que engañan. ${MAL[0].n[0]} y ${MAL[0].n[1]} parecen ir juntos: ${c2(MAL[0].junto)} de uno. Pero los dos suben con los años, como casi todo. Cuando se mira el cambio de un mes a otro, queda ${c2(MAL[0].mes)}.${MAL[1] ? ` Con ${MAL[1].n[0].toLowerCase()} y ${MAL[1].n[1]} pasa algo parecido.` : ''} Si decidimos con eso, nos equivocamos.`, m: { si: 0.1, debil: 0.1, logica: 0.1, falsa: 1, corta: 1, num: 1 } },
    { si: SI.length > 0, l: (h) => { const n = DEBS(h).length; return n ? `Estas sí <b class="agua">aguantaron</b>. ${n === 1 ? 'Una ya <b class="oro">es débil</b>' : `${Letras(n)} ya <b class="oro">son débiles</b>`}.` : 'Estas sí <b class="agua">aguantaron</b> la prueba.'; }, s: (h) => `1: siempre juntas. 0: nada que ver. ${LLEGA ? DIC(LLEGA).s : SI.some((l) => l[0] === 'mar') ? 'Mar: cuánto se aparta de lo normal. Precios: cómo cambian de un mes a otro.' : 'Es cómo cambian de un mes a otro.'}${DEBS(h).slice(0, 2).map((l) => ` ${par(l)}: ${c2(l[3])}. ${DEBIL(l)}`).join('')}`, d: (h) => `Estas sí aguantaron la prueba. ${FIRMES(h).slice(0, 5).map((l) => `${(DIC(l)?.d ?? `${par(l)}: ${num(l)}.`).replace(/\.$/, viejo(l) ? `, con datos hasta ${viejo(l)}.` : '.')}`).join(' ')} ${DEBS(h).length ? `Con la de ${lista(DEBS(h).slice(0, 2).map((l) => `${corto(l[0])} y ${corto(l[1])}`))}, hoy no cuente. ${DEBS(h).slice(0, 2).map(DEBIL).join(' ')} ` : ''}Sirven para explicar, no para pronosticar el precio.`, m: { si: 1, debil: 1, logica: 0.1, falsa: 0.06, corta: 1, num: 1 } },
    { l: 'Estas tienen lógica, pero son <b class="rosa">supuestos</b>.', s: () => `${CAYO.length ? `${par([CAYO[0].de, CAYO[0].a])}: ${c2(CAYO[0].r)}, y no es firme. Casi todo viene de ${epo(CAYO[0])}; sin eso queda ${c2(CAYO[0].sin)}.${ACABA ? ` Y esos datos terminan en ${ACABA}.` : ''}` : `Línea cortada: es lo que se espera, no lo que se midió.${PAROS?.s ?? ''}`}${SINDATO.some((l) => l.a === 'flete') ? ' Del flete no hay precio publicado.' : ''}`, d: () => `Y estas son las que todos damos por hechas: que la lluvia baja la cosecha, que la vía cerrada sube el precio. Tienen lógica, pero los datos no lo confirman.${PAROS?.d ?? ''}${CAYO.length ? ` Mire la de ${par([CAYO[0].de, CAYO[0].a]).replace(/^./, (c) => c.toLowerCase())}. Tiene un buen número, ${c2(CAYO[0].r)}, y casi todo viene de ${epo(CAYO[0])}. Si los quitamos, queda ${c2(CAYO[0].sin)}.${ACABA ? ` Además, esos datos terminan en ${ACABA}.` : ''} Por eso no va como firme.` : ''}`, m: { si: 0.14, debil: 0.1, logica: 1, falsa: 0.06, corta: 1, num: 1 } },
    { si: RUTA.length > 1, l: () => `Del <b class="agua">mar</b> a su <b class="oro">bolsillo</b>, en ${letras(RUTA.length)} pasos.`, s: () => `${PASOS}. La cadena vale lo que vale su paso más débil.`, d: () => `Así se cuenta la historia completa: ${lista(RUTA.map((l) => corto(l[0])))}, y al final, el gasto del hogar. ${Letras(RUTA.length)} pasos. ${PASOS}${SUMA ? `; de las firmes, una es una suma: el gasto sale de sumar los precios` : ''}. ${RUTA.filter((l) => l[2] === 'si' && !DIC(l) && EN(l) === ', en la costa norte').map((l) => `La de ${corto(l[0])} y ${corto(l[1])} se midió en la costa norte. `).join('')}${LLEGA && ruta_.includes('ingreso>mayor') ? 'La de la papa que llega cuenta lo que ya pasó: no alcanza para anticiparse. ' : ''}${RL ? `${RL === 1 ? 'El supuesto es' : 'Los supuestos son'} ${lista(RUTA.filter((l) => l[2] === 'logica').map((l) => `de ${corto(l[0])} a ${corto(l[1])}`))}. Ahí es donde conviene poner el esfuerzo de medir.` : ''}`, m: { si: 0.1, debil: 0.1, logica: 0.1, falsa: 0.05, ruta: 1, corta: 1, num: 1 } },
  ],
  debajo: (h) => `Entre precios se compara el cambio de un mes con el del otro, no las líneas completas: dos líneas que suben con los años se parecen aunque no tengan nada que ver. Con el mar, cuánto se aparta cada mes de lo normal. Firme: la medida aguantó quitarle los dos tramos de año y medio que más la empujan, todavía le queda 0,20 o más y sigue en la mitad más reciente de sus años; o es una suma. Débil: aguantó lo primero y no lo demás.${DEBS(h).map((l) => ` ${par(l)}: ${c2(LZ(l).mitades[0])} en la primera mitad de sus años y ${c2(LZ(l).mitades[1])} en la segunda.`).join('')}${FIRMES(h).map((l) => (DIC(l)?.bajo ? ` ${DIC(l).bajo}` : '')).join('')}${CAEN}${MIS?.sin != null ? ` ${LLEGA ? 'Con alzas fuertes, en todos los alimentos, no se sostiene' : 'Lo que llega y el precio va como supuesto'}: entre llegar menos y no, la diferencia baja de ${MIS.bajan - MIS.resto} a ${MIS.sin} de cada 100 semanas sin esos dos tramos.` : ''}${PAROS?.bajo ?? ''} Se siguen ${(RED?.lazos ?? []).length} uniones; aquí van ${h.nl}, las que llegan al precio de la comida. En la lista de variables, la marca dice si la pieza tiene una unión firme, no si mueve el precio.`,
  sirve: 'Responder «¿y eso de dónde sale?» y separar lo medido de lo supuesto.',
  // La marca es de la pieza: «explica» si alguna de sus uniones, la que entra o la que sale, es firme.
  variables: LAZOS.filter((l, i) => LAZOS.findIndex((o) => o[0] === l[0] && (o[2] === l[2])) === i && (l[2] === 'falsa' || l[2] === 'si' || !LAZOS.some((o) => o[0] === l[0] && o[2] === 'si'))).map((l) => [l[2] === 'falsa' ? `${MAL.find((x) => x.de === l[0]).n.join(' y ')}` : `${nn(l[0]).replace('\n', ' ')}`, l[2] !== 'falsa' && LAZOS.some((o) => (o[0] === l[0] || o[1] === l[0]) && o[2] === 'si') ? 'explica' : { si: 'explica', logica: 'probar', debil: 'probar', falsa: 'no' }[l[2]]]),
  fuente: () => `Prueba propia con datos por mes${LLEGA ? ', y por semana en la papa que llega' : ''}: ${lista(['BCRP', 'MIDAGRI', 'NOAA', 'SENAMHI', SI.some((l) => l[1] === 'lluvia' && DIC(l)) && 'lluvia por satélite CHIRPS', SI.some((l) => l[1] === 'rio' && DIC(l)) && 'caudales CAMELS-PE (hasta 2025)'].filter(Boolean))}. Revisada el ${fecha(RED.fecha)}.${PAROS?.fuente ?? ''}`,
  hace({ W, H, tel, mini }) {
    let sobre = null;
    const { R } = medidas({ tel, mini });
    const P = ponePiezas({ W, H, tel, mini });
    const L = LAZOS.filter(([a, b]) => P[a] && P[b]).map((l, k) => ponUnion(l, k, P, R));
    const red = { W, H, tel, mini, P, L, R };
    const yo = {
      lienzo: true, corre: true, hay: (id) => !!P[id], nn: Object.keys(P).length, nl: L.length, escena() { sobre = null; },
      toca(x, y, clic) {
        const m = piezaEn(P, x, y);
        /* el cursor que sale de una pieza solo la suelta */
        if (!clic && m === null && sobre) {
          sobre = null;
          return null;
        }
        sobre = m;
        return m ? resumen(red, m) : null;
      },
      dibuja(g, m, e) {
        const vista = { g, m, e, sobre };
        fondoNoche(g, W, H);
        g.lineCap = 'round';
        const viva = dibujaUniones(red, vista);
        dibujaPiezas(red, vista, viva);
        if (mini || m.num < 0.5) return;
        rotulos(red, vista);
      },
    }; return yo;
  },
};
