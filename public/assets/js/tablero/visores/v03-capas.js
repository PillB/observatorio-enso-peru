// 3. Las capas del Perú: varios mapas del mismo país, uno encima de otro, y un alfiler que los atraviesa en un lugar.
import { CAPAS, CIUDADES, D, GEO, LIMA, RELIEVE, RIOS, S, de, estado, fecha, hay, la, letras, Letras, lista, mesL, nivelDe, Nom, tramo, valor } from './datos.js';
import { terreno } from './relieve.js';
import { N, coma, entre, escribe, fondoNoche, mezcla, miles, signo } from './base.js';

const rampa = (t, c) => { const u = entre(t, 0, 1) * (c.length - 1); const i = Math.min(c.length - 2, Math.floor(u)); return [0, 1, 2].map((k) => mezcla(c[i][k], c[i + 1][k], u - i)); };
const GRIS = [44, 62, 80]; const maxi = (o, m) => Math.max(m, ...Object.values(o ?? {}).map(Math.abs)); const X_ = (id, u) => CAPAS[id]?.[u];
const mar = S.mar?.v ? S.mar.ult : null; const marN = mar === null ? '' : mar >= 0.5 ? 'Mar caliente' : mar <= -0.5 ? 'Mar frío' : 'Mar normal'; const marT = mar === null ? '' : valor(S.mar);
const VH = CAPAS.viasHoy; if (VH) CAPAS.vias = { ...Object.fromEntries(Object.keys(VH.paso).map((u) => [u, 0.5])), ...VH.prov }; const mA = maxi(CAPAS.alimento, 1); const mV = maxi(CAPAS.vias, 3); const mP = maxi(CAPAS.precio, 30); const viasT = CAPAS.viasDesde && D.bloques.vias.hasta ? tramo(CAPAS.viasDesde, D.bloques.vias.hasta) : '';
const H = [
  mar !== null && { id: 'mar', n: marN, q: `${marT} ${S.mar.u.replace('°C ', '')}, ${mesL(S.mar.a)}`, marca: nivelDe(S.mar), lee: () => `${marT} en el mar del norte` },
  CAPAS.lluvia && { id: 'lluvia', n: 'Lluvia', q: 'marrón: llovió menos de lo normal; azul: más', marca: 'probar', lee: (u) => (X_('lluvia', u) === undefined ? 'sin dato' : `${X_('lluvia', u)} % de lo normal`), c: (v) => (v < 100 ? rampa((100 - v) / 40, [[196, 206, 214], [214, 150, 84], [158, 84, 32]]) : rampa((v - 100) / 60, [[196, 206, 214], [92, 160, 232], [36, 92, 190]])) },
  CAPAS.verdor && { id: 'verdor', n: 'Verdor del campo', q: 'más verde, mejor que lo normal', marca: 'probar', lee: (u) => (X_('verdor', u) === undefined ? 'sin dato' : `${X_('verdor', u)} % de lo normal`), c: (v) => rampa((v - 85) / 45, [[150, 128, 66], [128, 170, 84], [66, 200, 120]]) },
  VH && { id: 'vias', n: 'Vías cerradas', q: `rojo, vía cerrada; ámbar, paso restringido; ${fecha(VH.hasta)}`, marca: 'probar', lee: (u) => [VH.prov[u] && `${VH.prov[u]} ${VH.prov[u] === 1 ? 'vía cerrada' : 'vías cerradas'}`, VH.paso[u] && `${VH.paso[u]} con paso restringido`].filter(Boolean).join(' y ') || 'sin vías cerradas', c: (w) => (w >= 1 ? [255, 107, 94] : [232, 178, 92]) },
  !VH && CAPAS.vias && { id: 'vias', n: 'Cortes de vía', q: `más rojo, más cortes; ${viasT}`, marca: 'probar', lee: (u) => `${X_('vias', u) ? `${X_('vias', u)} ${X_('vias', u) === 1 ? 'corte' : 'cortes'}` : 'sin cortes'}${tarde('vias') ? `, hasta ${mesL(D.bloques.vias.hasta, false)}` : ' en un año'}`, c: (v) => rampa(Math.sqrt(v / mV), [[120, 66, 62], [255, 107, 94], [255, 176, 150]]) },
  CAPAS.alimento && { id: 'alimento', n: `${Nom} para Lima`, q: `más dorado, más toneladas; ${RIOS ? tramo(RIOS.de, RIOS.a) : ''}`, marca: 'explica', lee: (u) => (X_('alimento', u) ? `${miles(X_('alimento', u))} t de esta provincia` : 'esta provincia no manda'), c: (v) => rampa(Math.pow(v / mA, 0.4), [[70, 72, 62], [190, 140, 52], [255, 214, 110]]) },
  CAPAS.precio && { id: 'precio', n: `Precio ${de}`, q: 'más rojo, subió más; azul, bajó', marca: 'explica', lee: (u) => (X_('precio', u) === undefined ? 'sin mercado medido' : `${signo(X_('precio', u))} % en ocho semanas`), c: (v) => (v >= 0 ? rampa(v / mP, [[196, 196, 190], [255, 190, 96], [255, 120, 76], [232, 52, 56]]) : rampa(-v / mP, [[196, 196, 190], [110, 176, 232], [44, 104, 200]])) },
].filter(Boolean); const NC = H.length; const cual = (id) => H.findIndex((x) => x.id === id);
function tarde(id) { return estado(id) === 'tarde'; }

/** El alfiler: la provincia que más manda, la que más creció y Lima. El centro sale del mapa. */
const centro = (u) => { const p = RELIEVE.provs.indexOf(u) + 1; const t = terreno(); let x = 0; let y = 0; let n = 0; for (let i = 0; i < t.P.length; i++) if (t.P[i] === p) { x += i % t.w; y += Math.floor(i / t.w); n++; } return n ? { x: x / n, y: y / n } : null; };
/** La provincia donde más subió el precio. */
const subeMas = () => Object.entries(CAPAS.precio ?? {}).sort((x, y) => y[1] - x[1])[0]?.[0];
/** La provincia que más manda y, de las demás, la que más creció. */
function mandan() {
  const r = [...(RIOS?.r ?? [])];
  const mayor = r[0];
  const crece = r.filter((x) => x !== mayor && x.u !== '1501').sort((x, y) => y.t[1] - y.t[0] - (x.t[1] - x.t[0]))[0];
  return [mayor?.u, crece?.u];
}
const LUGARES = (() => {
  const [mayor, crece] = mandan();
  const c = subeMas();
  const us = [mayor ?? c, crece ?? null, mayor && crece ? null : c].filter((u, i, q) => u && u !== '1501' && q.indexOf(u) === i);
  const lugares = [...us.map((u) => ({ n: GEO.rutas[u].n, u, ...centro(u) })), { n: 'Lima', u: '1501', x: LIMA[0], y: LIMA[1] }];
  return lugares.filter((l) => l.x !== undefined);
})();
const parte = (u) => (X_('alimento', u) ? (100 * X_('alimento', u)) / RIOS.dibujado[1] : 0); const comoV = (v) => (v === undefined ? null : Math.abs(v - 100) < 3 ? 'llovió lo normal' : v < 100 ? `llovió ${100 - v} % menos de lo normal` : `llovió ${v - 100} % más de lo normal`); const comoG = (v) => (v === undefined ? null : Math.abs(v - 100) < 3 ? 'el campo está como siempre' : v > 100 ? `el campo está ${v - 100} % más verde` : `el campo está ${100 - v} % menos verde`);
const NLL = new Set([...Object.keys(CAPAS.lluvia ?? {}), ...Object.keys(CAPAS.verdor ?? {})]).size; const ult = (u) => { const c = CIUDADES.find((x) => x.u === u); return c?.ult ? ` (último precio: ${fecha(c.ult, false)})` : ''; };
const resumen = (l) => { const p = parte(l.u); const t = [comoV(X_('lluvia', l.u)), comoG(X_('verdor', l.u)), X_('precio', l.u) === undefined ? null : X_('precio', l.u) >= 0 ? `el precio subió ${X_('precio', l.u)} % en ocho semanas${ult(l.u)}` : `el precio bajó ${-X_('precio', l.u)} % en ocho semanas${ult(l.u)}`]; return `${p >= 1 ? `De esta sola provincia sale ${miles(p)} % ${de} de Lima. ` : ''}${t.some(Boolean) ? `${lista(t).replace(/^./, (x) => x.toUpperCase())}.` : ''}`.trim() || 'Aquí no hay más datos hoy.'; };
const hechos = (l) => (parte(l.u) >= 1 ? 1 : 0) + [X_('lluvia', l.u), X_('verdor', l.u), X_('precio', l.u)].filter((v) => v !== undefined).length;
const seca = (() => { if (!RIOS || !CAPAS.lluvia) return null; let s = 0; let m = 0; let n = 0; for (const r of RIOS.r) { const v = X_('lluvia', r.u); if (v === undefined) continue; n += r.t[1]; if (v < 90) s += r.t[1]; if (v > 110) m += r.t[1]; } return n ? { s: (100 * s) / n, m: (100 * m) / n } : null; })(); const llu = !seca ? 0 : seca.s >= 40 ? -1 : seca.m >= 40 ? 1 : 0;
/** Pone un color en la celda que empieza en `o`. `f` lo aclara o lo oscurece. */
function ponColor(X, o, r, f, alfa) {
  X[o] = r[0] * f;
  X[o + 1] = r[1] * f;
  X[o + 2] = r[2] * f;
  X[o + 3] = alfa;
}
/** La primera columna con tierra en cada fila: ahí empieza la costa. */
const costaDe = ({ w, h, P }) => Array.from({ length: h }, (_, y) => {
  for (let x = 0; x < w; x++) if (P[y * w + x]) return x;
  return 0;
});
/** El color del mar en una fila: más fuerte cuanto más al norte. */
function tonoMar(y) {
  const q = entre(1 - (y - 120) / 420, 0.1, 1);
  const z = entre(mar / 4, -1, 1);
  return z >= 0
    ? rampa(q * z, [[52, 96, 150], [240, 150, 70], [255, 84, 60]])
    : rampa(-q * z, [[52, 96, 150], [70, 150, 220], [150, 214, 255]]);
}
/** La hoja del mar: el relieve, y una franja de agua que se apaga al alejarse de la costa. */
function llenaMar(X, t) {
  const { w, h, P, C } = t;
  const costa = costaDe(t);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = y * w + x;
      const cerca = x < costa[y] ? entre(1 - (costa[y] - x) / 90, 0, 1) : 0;
      if (P[i]) ponColor(X, i * 4, [C[i * 3], C[i * 3 + 1], C[i * 3 + 2]], 0.9, 255);
      else if (cerca > 0 && y > 120) ponColor(X, i * 4, tonoMar(y), 1, 235 * Math.pow(cerca, 0.7));
    }
  }
}
/** ¿La celda toca el borde del país? */
function esBorde({ w, h, P }, x, y) {
  const i = y * w + x;
  return x === 0 || y === 0 || x === w - 1 || y === h - 1 || !P[i - 1] || !P[i + 1] || !P[i - w] || !P[i + w];
}
/** ¿Empieza otra provincia a la derecha o abajo? */
function esLimite({ w, h, P }, x, y) {
  const i = y * w + x;
  return (x + 1 < w && P[i + 1] && P[i + 1] !== P[i]) || (y + 1 < h && P[i + w] && P[i + w] !== P[i]);
}
/** Una celda de provincia: el color de su valor, o gris si no hay dato. */
function pintaCelda(X, t, k, x, y) {
  const i = y * t.w + x;
  const v = X_(k.id, RELIEVE.provs[t.P[i] - 1]);
  const borde = esBorde(t, x, y);
  const f = borde ? 1.25 : esLimite(t, x, y) ? 0.72 : 1;
  if (v === undefined) ponColor(X, i * 4, GRIS, f, borde ? 200 : 84);
  else ponColor(X, i * 4, k.c(v), f, 240);
}
/** La hoja de una capa que tiene un valor por provincia. */
function llenaProvincias(X, t, k) {
  for (let y = 0; y < t.h; y++) {
    for (let x = 0; x < t.w; x++) {
      if (t.P[y * t.w + x]) pintaCelda(X, t, k, x, y);
    }
  }
}
let hojas = null;
function pintaHojas() {
  if (hojas) return hojas;
  const t = terreno();
  hojas = H.map((k) => {
    const c = document.createElement('canvas');
    c.width = t.w;
    c.height = t.h;
    const g = c.getContext('2d');
    const d = g.createImageData(t.w, t.h);
    if (k.id === 'mar') llenaMar(d.data, t);
    else llenaProvincias(d.data, t, k);
    g.putImageData(d, 0, 0);
    return c;
  });
  return hojas;
}
const P0 = LUGARES[0]; const P1 = LUGARES[1] ?? LUGARES[0]; const aca = (h) => LUGARES[h.cual ?? 0] ?? P0;

/** La primera columna con tierra en la fila 150: la costa norte, donde va la cifra del mar. */
function costaNorte(t) {
  for (let x = 0; x < t.w; x++) if (t.P[150 * t.w + x]) return x;
  return 60;
}
/** Cuánto mide el mapa y dónde va su centro, según la pantalla. `ancho`: el del mapa ya girado, en celdas. */
function encuadre({ W, H: A, tel, mini }, ancho) {
  if (tel) { // en un teléfono bajo, las hojas se juntan y se achican para no taparse con la lista de abajo
    const f = (A - 120) / 350;
    return { k0: (W - 8) / ancho * 1.12 * f, cx: W * 0.47, alto: 197 * f, separa: 42 * f, acerca: 1 };
  }
  if (mini) return { k0: (W * 0.8) / ancho, cx: W * 0.5, alto: A * 0.5, separa: 21, acerca: 1 };
  return { k0: (W * 0.66) / ancho, cx: W * 0.35, alto: A * 0.5, separa: 54, acerca: 1.2 };
}
/** Las medidas de las hojas inclinadas. `pos` dice dónde cae en la pantalla una celda del mapa, en la hoja `j`. */
function medidas(op) {
  const { W, H: A, tel, mini } = op;
  const t = terreno();
  const yaw = (tel ? -52 : -56) * (Math.PI / 180);
  const sb = Math.sin(((tel ? 30 : 31) * Math.PI) / 180);
  const ca = Math.cos(yaw);
  const sa = Math.sin(yaw);
  const { k0, cx, alto, separa, acerca } = encuadre(op, Math.abs(t.w * ca) + Math.abs(t.h * sa));
  const talla = (m) => k0 * mezcla(acerca, 1, entre((m.capas - 1) / 3, 0, 1));
  const pos = (x, y, j, m) => {
    const k = talla(m);
    const X = x - t.w / 2;
    const Y = y - t.h / 2;
    const n = Math.min(NC - 1, Math.max(0, m.capas - 1));
    const sube = separa * m.abre;
    const cy = alto + (sube * n) / 2;
    return [cx + (ca * X - sa * Y) * k, cy + (sa * X + ca * Y) * sb * k - j * sube];
  };
  return { W, A, tel, mini, t, ca, sa, sb, talla, pos, norte: costaNorte(t) };
}
/** Dónde está clavado el alfiler: entre dos lugares mientras se mueve. */
function alfilerEn(m) {
  const i0 = Math.floor(m.lugar);
  const l0 = LUGARES[i0];
  const l1 = LUGARES[Math.min(LUGARES.length - 1, i0 + 1)];
  const f = m.lugar - i0;
  return { lugar: LUGARES[entre(Math.round(m.lugar), 0, LUGARES.length - 1)], x: mezcla(l0.x, l1.x, f), y: mezcla(l0.y, l1.y, f) };
}

/** Una hoja, inclinada y en su piso. Las de arriba llevan su sombra 3 puntos más abajo. `a`: cuánto se ve. */
function dibujaHoja(g, z, hoja, m, j, a) {
  const { ca, sa, sb } = z;
  const k = z.talla(m);
  const o = z.pos(0, 0, j + (1 - a) * 1.6, m);
  const dens = g.getTransform();
  const inclina = (baja) => g.setTransform(dens.a * ca * k, dens.a * sa * sb * k, dens.a * -sa * k, dens.a * ca * sb * k, dens.a * o[0], dens.a * (o[1] + baja));
  g.save();
  g.globalAlpha = a * (j ? (m.pin > 0.5 ? 0.86 : 0.92) : 1);
  if (j) {
    inclina(3);
    g.globalAlpha = a * 0.5;
    g.filter = 'brightness(0.35)';
    g.drawImage(hoja, 0, 0);
    g.filter = 'none';
    g.globalAlpha = a * 0.92;
  }
  inclina(0);
  g.drawImage(hoja, 0, 0);
  g.restore();
}
/** El paso del alfiler por una hoja: el tramo hasta la de arriba y el aro donde la atraviesa. */
function dibujaCruce(g, z, aguja, m, j, a) {
  const p = z.pos(aguja.x, aguja.y, j, m);
  g.globalAlpha = m.pin * a;
  if (j < NC - 1) {
    const q = z.pos(aguja.x, aguja.y, j + 1, m);
    g.strokeStyle = '#ffffff';
    g.lineWidth = 2;
    g.beginPath();
    g.moveTo(p[0], p[1]);
    g.lineTo(q[0], q[1]);
    g.stroke();
  }
  g.strokeStyle = '#07131f';
  g.lineWidth = 4;
  g.beginPath();
  g.ellipse(p[0], p[1], 9, 5, 0, 0, 7);
  g.stroke();
  g.strokeStyle = '#fff';
  g.lineWidth = 2;
  g.stroke();
  g.globalAlpha = 1;
}
/** Todas las hojas que ya se ven, de abajo hacia arriba, con el alfiler que las cruza. */
function dibujaHojas(g, z, pintadas, aguja, m) {
  for (let j = 0; j < NC; j++) {
    const a = entre(m.capas - j, 0, 1);
    if (a <= 0.01) continue;
    dibujaHoja(g, z, pintadas[j], m, j, a);
    if (m.pin > 0.02) dibujaCruce(g, z, aguja, m, j, a);
  }
}
/** La cabeza del alfiler, sobre la última hoja, con el nombre del lugar. */
function dibujaCabeza(g, z, aguja, m) {
  const { tel, mini } = z;
  g.globalAlpha = m.pin;
  const p = z.pos(aguja.x, aguja.y, NC - 1, m);
  const q = [p[0], Math.max(tel ? 44 : 34, p[1] - (tel ? 40 : 50))];
  g.strokeStyle = '#fff';
  g.lineWidth = 2;
  g.beginPath();
  g.moveTo(p[0], p[1]);
  g.lineTo(q[0], q[1]);
  g.stroke();
  g.fillStyle = N.oro;
  g.beginPath();
  g.arc(q[0], q[1], 7, 0, 7);
  g.fill();
  if (!mini) escribe(g, aguja.lugar.n, q[0], q[1] - 13, { tam: tel ? 16 : 19, peso: 800, ancla: 'center' });
  g.globalAlpha = 1;
}
/** El mar del norte lleva su cifra en su sitio. */
function rotuloMar(g, z, m) {
  const p = z.pos(z.norte - 26, 150, 0, m);
  g.globalAlpha = 1 - m.pin;
  g.fillStyle = '#fff';
  g.beginPath();
  g.arc(p[0], p[1], 3.5, 0, 7);
  g.fill();
  escribe(g, marT, entre(p[0], 40, z.W - 40), p[1] + 20, { tam: z.tel ? 14 : 16, peso: 800, ancla: 'center' });
  g.globalAlpha = 1;
}
/** Parte un texto en renglones de unas 31 letras. */
function renglones(texto) {
  const filas = [''];
  for (const w of texto.split(' ')) {
    if ((filas.at(-1) + w).length > 31) filas.push('');
    filas[filas.length - 1] += `${w} `;
  }
  return filas;
}
/** El rótulo de una capa en pantalla grande: su nombre y, debajo, cómo se lee o lo que vale donde está el alfiler. La marca va encima: al lado no siempre cabe. */
function rotuloAncho(g, capa, x, y, leido) {
  escribe(g, capa.n, x, y - 4, { tam: 15, peso: 700 });
  if (capa.marca === 'probar') escribe(g, 'efecto supuesto', x, y - 20, { tam: 12, peso: 600, color: N.rosa });
  if (leido !== null) escribe(g, leido, x, y + 15, { tam: 14, peso: 700, color: N.oro });
  else renglones(capa.q).forEach((s, r) => escribe(g, s.trim(), x, y + 13 + r * 15, { tam: 12, peso: 500, color: N.suave }));
}
/** Rótulos a la derecha, en pantalla grande, cada uno con la línea que lo une a su hoja. */
function rotulosAncho(g, z, aguja, m) {
  const n = Math.ceil(m.capas - 0.01);
  const paso = 70;
  const x = z.W * 0.722;
  for (let j = 0; j < n; j++) {
    const y = z.A - 42 - j * paso - (NC - n) * 22;
    const p = z.pos(z.t.w * 0.93, z.t.h * 0.86, j, m);
    g.globalAlpha = entre((m.capas - j) * 2 - 1, 0, 1);
    g.strokeStyle = N.linea;
    g.lineWidth = 1;
    if (H[j].id !== 'mar') {
      g.beginPath();
      g.moveTo(p[0], p[1]);
      g.lineTo(x - 22, y - 5);
      g.lineTo(x - 8, y - 5);
      g.stroke();
    }
    rotuloAncho(g, H[j], x, y, m.pin > 0.5 ? H[j].lee(aguja.lugar.u) : null);
    g.globalAlpha = 1;
  }
}
/** Lo que va al lado del nombre de una capa en el teléfono cuando no hay alfiler. */
function notaTelefono(capa) {
  if (capa.id === 'mar') return `${marT} en el norte`;
  return capa.marca === 'probar' ? 'efecto supuesto' : '';
}
/** Rótulos debajo del mapa, en el teléfono: un renglón por capa. */
function rotulosTelefono(g, z, aguja, m) {
  const n = Math.ceil(m.capas - 0.01);
  const conAlfiler = m.pin > 0.5;
  for (let j = 0; j < n; j++) {
    const capa = H[j];
    const y = z.A - 12 - j * 19;
    g.globalAlpha = entre((m.capas - j) * 2 - 1, 0, 1);
    escribe(g, capa.n, 12, y, { tam: 13, peso: 700 });
    const nota = conAlfiler ? capa.lee(aguja.lugar.u) : notaTelefono(capa);
    const color = conAlfiler ? N.oro : capa.marca === 'probar' ? N.rosa : N.suave;
    escribe(g, nota, z.W - 12, y, { tam: 13, peso: 600, ancla: 'right', color });
  }
  g.globalAlpha = 1;
}

export default {
  id: 'capas', n: 3, nombre: 'Las capas del Perú', dato: 'medido', dura: 1300, usa: ['llegadas', CAPAS.lluvia && 'lluvia', CAPAS.verdor && 'verdor'].filter(Boolean), listo: NC >= 2,
  pregunta: '¿Qué está pasando a la vez en un mismo lugar?',
  escenas: [
    { si: mar !== null, l: mar >= 0.5 ? `El mar del norte está <b class="rojo">${coma(mar, 1)} °C</b> más caliente.` : mar <= -0.5 ? `El mar del norte está <b class="agua">${coma(-mar, 1)} °C</b> más frío.` : 'El mar del norte está casi normal.', s: () => `${S.mar.usual?.fuera ? `${S.mar.usual.fuera > 0 ? 'Es más' : 'Es menos'} que en la misma época de los últimos ${letras(S.mar.usual.anos)} años. ` : S.mar.usual?.anos ? 'Está dentro de lo visto en los últimos años. ' : ''}Pero un solo mapa cuenta una sola cosa.`, d: () => `Empecemos por el mar. Frente a la costa norte, en ${mesL(S.mar.a)}, estaba a ${marT.replace('+', '')} de lo normal. Eso es un dato. Lo importante es qué pasa encima.`, m: { capas: 1, abre: 0, pin: 0, lugar: 0 } },
    { si: !!seca && D.alimento.campo, l: llu < 0 && seca.s < 60 ? `En parte de donde crece ${la} llueve <b class="oro">menos</b>.` : llu > 0 && seca.m < 60 ? `En parte de donde crece ${la} llueve <b class="azul">más</b>.` : llu < 0 ? `Donde crece ${la} llueve <b class="oro">menos</b>.` : llu > 0 ? `Donde crece ${la} llueve <b class="azul">más</b>.` : `Donde crece ${la}, la lluvia está cerca de lo normal.`, s: () => (llu > 0 ? `${miles(seca.m)} % ${de} de Lima sale de provincias con más de 110 % de su lluvia normal.` : `${miles(seca.s)} % ${de} de Lima sale de provincias con menos de 90 % de su lluvia normal.`), d: () => `Ahora pongamos encima la lluvia de los últimos tres meses. Marrón es donde llovió menos de lo normal y azul donde llovió más. ${llu > 0 ? `De las provincias más mojadas salen ${miles(seca.m)} de cada 100 toneladas ${de} que llegan a Lima.` : `De las provincias más secas salen ${miles(seca.s)} de cada 100 toneladas ${de} que llegan a Lima.`} Lo que se siembra ahora se cosecha en unos meses: por eso conviene seguirla desde ahora.`, m: { capas: cual('lluvia') + 1, abre: 1, pin: 0, lugar: 0 } },
    { precio: CAPAS.precio ? ['ciudades'] : [], l: `${Letras(NC).replace('Una', 'Un')} mapas del <b class="oro">mismo</b> país, uno sobre otro.`, s: () => `${lista(H.map((x, i) => (i ? x.n.toLowerCase().replace('lima', 'Lima') : x.n)))}. Cada uno viene de su propia fuente y tiene su propia fecha.`, d: () => `Sumemos todo: ${lista(H.map((x) => x.n.toLowerCase().replace('lima', 'Lima')))}. ${Letras(NC)} mapas del mismo país, uno sobre otro.`, m: { capas: NC, abre: 1, pin: 0, lugar: 0 } },
    { si: !!P0 && hechos(P0) >= 3, r: 11, precio: ['ciudades'], l: (h) => `Un alfiler en <b class="oro">${aca(h).n}</b> lo junta todo.`, s: (h) => resumen(aca(h)), d: (h) => `Y aquí está la gracia. Clavemos un alfiler en ${aca(h).n}. ${resumen(aca(h))} Que coincidan en un lugar es una pista para preguntar, no una prueba de qué causó qué.`, m: { capas: NC, abre: 1, pin: 1, lugar: 0 } },
    { si: LUGARES.length > 1 && LUGARES.some((l) => hechos(l) >= 2), r: 12, precio: ['ciudades'], l: (h) => `${hechos(P0) >= 3 ? 'Ahora mueva' : 'Mueva'} el alfiler: <b class="agua">${aca(h).n}</b>.`, s: (h) => resumen(aca(h)), d: (h) => `Movamos el alfiler a ${aca(h).n}. ${resumen(aca(h))} Así se compara un lugar con otro en segundos y se decide a quién llamar primero.`, m: { capas: NC, abre: 1, pin: 1, lugar: 1 } },
  ],
  debajo: () => `No es un modelo: son ${letras(NC).replace('una', 'un')} mediciones puestas sobre el mismo mapa de ${RELIEVE.provs.length} provincias${NLL && NLL < RELIEVE.provs.length ? ` (lluvia y verdor: ${NLL})` : ''}. El alfiler lee el valor de cada una. Que dos cosas coincidan en un lugar es una pista para preguntar, no una prueba de que una causó la otra.`,
  sirve: 'Explicar un lugar completo en un minuto y decidir dónde mirar primero.',
  variables: [['Mar', S.mar ? nivelDe(S.mar) : 'probar'], ['Lluvia', 'probar'], ['Verdor del campo', 'probar'], ['Cortes de vía', 'probar'], [`${Nom} para Lima`, 'explica'], ['Precio', 'contexto']],
  fuente: () => [S.mar?.a && `Mar: NOAA, ${mesL(S.mar.a)}`, hay('lluvia') && `Lluvia: CHIRPS, tres meses hasta el ${fecha(D.bloques.lluvia.hasta)}`, hay('verdor') && `Verdor: MODIS, ${fecha(D.bloques.verdor.hasta)}`, VH ? `Vías: MTC, ${fecha(VH.hasta)}` : hay('vias') && `Cortes: MTC, ${viasT}`, hay('llegadas') && `Llegadas y precio: MIDAGRI, ${fecha(D.bloques.llegadas.hasta)}; en cada ciudad, el precio es el promedio de sus variedades`].filter(Boolean).join('. ') + '.',
  hace(op) {
    const z = medidas(op);
    const { pos } = z;
    const Q = pintaHojas();
    const pincha = (k) => { yo.cual = k; yo.api.hacia({ pin: 1, lugar: k }); };
    const yo = {
      lienzo: true, corre: false, escena(i, s) { yo.cual = s.m.lugar; },
      botones: () => !LUGARES.some((l) => hechos(l) >= 2) ? null : ({ titulo: 'Mueva el alfiler', r: [11, 12], lista: LUGARES.map((l, k) => ({ t: l.n, on: yo.cual === k, f: () => pincha(k) })) }),
      toca(x, y, clic) { if (!clic || yo.api.ahora.capas < NC - 0.1) return null; let d = 60; let m = null; LUGARES.forEach((l, i) => { for (let j = 0; j < NC; j++) { const q = pos(l.x, l.y, j, yo.api.ahora); const e = Math.hypot(q[0] - x, q[1] - y); if (e < d) { d = e; m = i; } } }); if (m !== null) pincha(m); return null; },
      dibuja(g, m) {
        fondoNoche(g, z.W, z.A);
        g.imageSmoothingEnabled = true;
        const aguja = alfilerEn(m);
        dibujaHojas(g, z, Q, aguja, m);
        if (m.pin > 0.02) dibujaCabeza(g, z, aguja, m);
        if (z.mini) return;
        if (H[0].id === 'mar' && m.pin < 0.5) rotuloMar(g, z, m);
        if (z.tel) rotulosTelefono(g, z, aguja, m);
        else rotulosAncho(g, z, aguja, m);
      },
    }; return yo;
  },
};
