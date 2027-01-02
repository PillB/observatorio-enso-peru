// 2. Los ríos de comida: el alimento baja a Lima sobre el relieve real. Cada punto de luz es una cantidad fija de toneladas que llegaron.
import { CAPAS, CORTES, RIOS, LIMA, de, fecha, hay, la, lista, masmenos, mismo, pct, tramo, va } from './datos.js';
import { terreno, alturaEn, camara, pinta, seVe } from './relieve.js';
import { N, acomoda, azar, entre, escribe, fondoNoche, mezcla, miles, signo, coma } from './base.js';

const R = RIOS ?? { r: [], total: [0, 0], dibujado: [0, 0], viaje: [0, 0], lejos: [0, 0] }; const conAntes = R.dibujado[0] > 0;
const POR_PUNTO = [1, 2, 5, 10, 20, 50, 60, 100, 200, 500, 1000, 2000, 5000].find((x) => Math.max(...R.dibujado) / x <= 950) ?? 10000;
/** Regiones de origen: cuánto mandaron antes y ahora, y de qué provincia sale su rótulo. */
const REGI = Object.values(R.r.reduce((o, r) => { const q = (o[r.d] ??= { n: r.d, t: [0, 0], u: null, m: -1 }); q.t[0] += r.t[0]; q.t[1] += r.t[1]; const p = Math.max(...r.t); if (p > q.m) { q.m = p; q.u = r; } return o; }, {})).sort((a, b) => b.t[1] - a.t[1]);
const nombreR = (q) => (q.n === 'Lima' ? 'la región Lima' : q.n); const dif = (q) => q.t[1] - q.t[0]; const porDif = [...REGI].sort((a, b) => Math.abs(dif(b)) - Math.abs(dif(a))); const MOV = porDif[0]; const SUBE = [...REGI].sort((a, b) => dif(b) - dif(a))[0]; const TOT = pct(R.dibujado[0], R.dibujado[1]); const VT = va(TOT);
const punta = (q) => q.u.p.slice(0, 2); const encuadra = (x, y) => { const d = Math.hypot(x - LIMA[0], y - LIMA[1]); return { fx: (x + LIMA[0]) / 2, fy: (y + LIMA[1]) / 2, zoom: entre(285 / Math.max(d, 1), 1.15, 2.3) }; };
const LEJOS = R.viaje[1] - R.viaje[0]; const vl = Math.abs(LEJOS) < 0.45 ? 0 : Math.sign(LEJOS); const par = R.viaje.map((x) => coma(x ?? 0, 1));
/** Parte que pasa por una vía. Si otro camino demora casi lo mismo, se dice el rango. */
const parteT = (c) => (c.rango[1] - c.rango[0] > 5 ? `entre ${c.rango[0]} y ${c.rango[1]} %` : `${c.parte} %`); const duda = (c) => (c.rango[1] - c.rango[0] > 5 ? `, según qué camino tomen los camiones de ${lista(c.dudosos)}` : ''); const vuelta = (c) => (c.horas === null ? 'No hay otra vía asfaltada' : c.horas < 0.2 ? 'Dar la vuelta casi no demora más' : `Dar la vuelta toma ${coma(c.horas, 1)} horas más`);
const VH_ = CAPAS.viasHoy; const V0 = CORTES.length ? CORTES.reduce((a, b) => (b.parte > a.parte ? b : a)) : null;

let caminos = null;
function prepara() {
  if (caminos) return caminos; const t = terreno();
  caminos = R.r.map((r, j) => {
    const p = []; let s = 0;
    for (let i = 0; i + 3 < r.p.length; i += 2) { const [x0, y0, x1, y1] = r.p.slice(i, i + 4); const d = Math.hypot(x1 - x0, y1 - y0); const n = Math.max(1, Math.round(d / 2)); for (let k = i ? 1 : 0; k <= n; k++) { const x = mezcla(x0, x1, k / n); const y = mezcla(y0, y1, k / n); if (p.length) s += Math.hypot(x - p.at(-1).x, y - p.at(-1).y); p.push({ x, y, s, z: alturaEn(t, x, y) + 1 }); } }
    const puerta = {}; for (const c of CORTES) if (r.pj.includes(c.id)) { let m = 1e9; for (const q of p) { const d = Math.hypot(q.x - c.x, q.y - c.y); if (d < m) { m = d; puerta[c.id] = q.s; } } }
    return { r, j, p, largo: s, puerta, lima: r.d === 'Lima', n: r.t.map((v) => v / POR_PUNTO) };
  });
  return caminos;
}
function en(c, s) { const p = c.p; const u = entre(s, 0, c.largo) ; let a = 0; let b = p.length - 1; while (b - a > 1) { const m = (a + b) >> 1; if (p[m].s <= u) a = m; else b = m; } const d = p[b].s - p[a].s || 1; const t = (u - p[a].s) / d; return [mezcla(p[a].x, p[b].x, t), mezcla(p[a].y, p[b].y, t), mezcla(p[a].z, p[b].z, t), (p[b].x - p[a].x) / d, (p[b].y - p[a].y) / d]; }

/* Piezas del dibujo. `o` lleva lo de este cuadro: lienzo, medidas, montaje (m), cámara, vía cerrada y escena (k). */

/** Línea tenue de un camino, más ancha cuanto más trae. */
function dibujaRuta({ g, cam, pt }, c, n) {
  g.beginPath();
  let arriba = false;
  for (let i = 0; i < c.p.length; i += 2) {
    const q = pt([c.p[i].x, c.p[i].y, c.p[i].z]);
    if (arriba) g.lineTo(q[0], q[1]);
    else g.moveTo(q[0], q[1]);
    arriba = true;
  }
  g.strokeStyle = c.lima ? 'rgba(95,224,208,0.22)' : 'rgba(255,196,77,0.2)';
  g.lineWidth = entre(Math.sqrt(n) * 0.5, 0.8, 7) * (cam.k / 1.8);
  g.stroke();
}
function dibujaRutas(o, C) {
  o.g.lineCap = 'round';
  o.g.lineJoin = 'round';
  for (const c of C) {
    const n = mezcla(c.n[0], c.n[1], o.m.f);
    if (n >= 0.5) dibujaRuta(o, c, n);
  }
}

/** Con la vía cerrada, el punto k avanza hasta su lugar en la fila y ahí se queda. */
function enFila(c, k, { n, enteros, tope }, espera) {
  const fila = (k / Math.max(1, enteros)) * Math.min(tope * 0.8, 9 + n * 0.1);
  const fin = tope - fila;
  const avance = azar(k + 1, c.j) * tope + espera * 0.02;
  return avance >= fin ? { s: fin, parado: true } : { s: avance, parado: false };
}
/** Con la vía libre, da la vuelta al llegar a Lima y vuelve a salir. */
const enMarcha = (c, k, reloj) => ({ s: (azar(k + 1, c.j) * c.largo + reloj * 0.018) % c.largo, parado: false });
/** Lugar del camino corrido a un costado, para que los puntos no vayan en una sola hilera. */
const alLado = (q, lado) => [q[0] - q[4] * lado, q[1] + q[3] * lado, q[2]];

function dibujaParado({ g, grano }, p, a) {
  g.fillStyle = `rgba(255,92,80,${a})`;
  g.beginPath();
  g.arc(p[0], p[1], grano * 0.95, 0, 7);
  g.fill();
}
/** Punto que avanza: una estela desde p0 y la cabeza clara en p. */
function dibujaEnMarcha({ g, grano }, lima, p0, p, a) {
  g.strokeStyle = `rgba(${lima ? '95,232,214' : '255,190,70'},${a * 0.42})`;
  g.lineWidth = grano;
  g.beginPath();
  g.moveTo(p0[0], p0[1]);
  g.lineTo(p[0], p[1]);
  g.stroke();
  g.fillStyle = lima ? `rgba(190,255,246,${a})` : `rgba(255,232,170,${a})`;
  g.fillRect(p[0] - grano * 0.55, p[1] - grano * 0.55, grano * 1.1, grano * 1.1);
}
function dibujaPunto(o, c, k, flujo) {
  const { s, parado } = flujo.tope === null ? enMarcha(c, k, o.reloj) : enFila(c, k, flujo, o.espera);
  const lado = (azar(k, c.j + 9) - 0.5) * flujo.ancho * (parado ? 1.5 : 1);
  const p = o.pt(alLado(en(c, s), lado));
  const a = seVe(o.img, p) ? 0.95 : 0.2;
  if (parado) {
    dibujaParado(o, p, a);
    return;
  }
  const p0 = o.pt(alLado(en(c, Math.max(0, s - 3.2)), lado));
  dibujaEnMarcha(o, c.lima, p0, p, a);
}
/** Cuántos puntos lleva un camino, qué tan ancho va y en qué lugar lo corta la vía cerrada (null si no la usa). */
function flujoDe(c, f, corte) {
  const n = mezcla(c.n[0], c.n[1], f);
  const enteros = Math.floor(n) + (azar(c.j, 3) < n % 1 ? 1 : 0);
  const ancho = entre(Math.sqrt(n) * 0.32, 0.4, 4.2);
  const tope = corte ? c.puerta[corte.id] ?? null : null;
  return { n, enteros, ancho, tope };
}
/** Puntos de luz: la cantidad es exacta, uno por cada POR_PUNTO toneladas. */
function dibujaPuntos(o, C) {
  for (const c of C) {
    const flujo = flujoDe(c, o.m.f, o.corte);
    for (let k = 0; k < flujo.enteros; k++) dibujaPunto(o, c, k, flujo);
  }
}

/** Lima: un punto blanco y un anillo que late. */
function dibujaLima({ g, pt, mini, quieto, reloj }) {
  const L = pt([LIMA[0], LIMA[1], 1]);
  const late = quieto ? 0.4 : (reloj / 1600) % 1;
  g.strokeStyle = `rgba(255,255,255,${0.8 * (1 - late)})`;
  g.lineWidth = 1.6;
  g.beginPath();
  g.ellipse(L[0], L[1], 6 + 20 * late, (6 + 20 * late) * 0.6, 0, 0, 7);
  g.stroke();
  g.fillStyle = '#fff';
  g.beginPath();
  g.arc(L[0], L[1], mini ? 3.5 : 5, 0, 7);
  g.fill();
}

/** Regiones que llevan rótulo en la escena k. */
function regionesConRotulo({ k, corte, tel }) {
  if (k === 2) return [SUBE, ...REGI.slice(0, 2)];
  if (k === 1) return [MOV, ...REGI.slice(0, 3)];
  if (corte) return REGI.filter((x) => R.r.some((r) => r.d === x.n && r.pj.includes(corte.id))).slice(0, 3);
  const antes = [...REGI].sort((x, y) => y.t[0] - x.t[0]);
  return [...REGI.filter((x) => x.n === 'Lima'), ...antes.slice(0, tel ? 2 : 3)];
}
/** Toneladas de una región. Si creció más de 300 %, se dice cuánto era en vez del porcentaje. */
function cifraRegion(q, nuevo) {
  const v = `${miles(q.t[nuevo ? 1 : 0])} t`;
  if (!nuevo || !conAntes) return v;
  const p = pct(...q.t);
  return p === null || p > 300 ? `${v}, eran ${miles(q.t[0])}` : `${v} (${signo(p)} %)`;
}
/** Caja de un rótulo de dos líneas (a, b), `alto` píxeles encima de su lugar. Null si cae fuera del lienzo. */
function cajaRotulo({ g, pt, T, W, H }, lugar, a, b, color, alto) {
  const p = pt(lugar);
  g.font = `700 ${T}px sans-serif`;
  const w = Math.max(a.length * T * 0.56, b.length * (T - 1) * 0.54) + 6;
  if (p[0] < -20 || p[0] > W + 20 || p[1] < -10 || p[1] > H + 20) return null;
  return { x: p[0] - w / 2, y: p[1] - alto - 30, w, h: 30, p, a, b, color };
}
function rotuloLima(o) {
  return cajaRotulo(o, [LIMA[0], LIMA[1], 1], 'Mercado de Lima', `${miles(o.nuevo ? R.total[1] : R.total[0])} t`, '#fff', o.tel ? -62 : -58);
}
function rotuloCorte(o) {
  const { corte, t } = o;
  const parte = parteT(corte).replace('entre ', '').replace(' y ', ' a ');
  return cajaRotulo(o, [corte.x, corte.y, alturaEn(t, corte.x, corte.y)], corte.t, `supuesto: cerrada, ${parte} ${de}`, N.rojo, 74);
}
function rotuloRegion(o, q, c) {
  const { x, y, z } = c.p[0];
  const cifra = cifraRegion(q, o.nuevo);
  return q.n === 'Lima' ? cajaRotulo(o, [x, y, z], 'Región Lima', cifra, N.agua, 62) : cajaRotulo(o, [x, y, z], q.n, cifra, N.oro, 44);
}
/** Un rótulo ya acomodado, con el tallo que lo une a su lugar. */
function dibujaRotulo({ g, T }, c) {
  const abajo = c.y > c.p[1];
  g.strokeStyle = c.color;
  g.globalAlpha = 0.75;
  g.lineWidth = 1.2;
  g.beginPath();
  g.moveTo(c.p[0], c.p[1]);
  g.lineTo(entre(c.p[0], c.x + 8, c.x + c.w - 8), abajo ? c.y : c.y + c.h);
  g.stroke();
  g.globalAlpha = 1;
  escribe(g, c.a, c.x + c.w / 2, c.y + 12, { tam: T, peso: 700, color: c.color, ancla: 'center' });
  escribe(g, c.b, c.x + c.w / 2, c.y + 27, { tam: T - 1, peso: 500, ancla: 'center' });
}
/** Rótulos de Lima, de la vía cerrada y de las regiones, en ese orden de prioridad. */
function dibujaRotulos(o, C) {
  const cajas = [rotuloLima(o)];
  if (o.corte) cajas.push(rotuloCorte(o));
  for (const q of new Set(regionesConRotulo(o).filter(Boolean))) {
    const c = C.find((x) => x.r === q.u);
    if (c) cajas.push(rotuloRegion(o, q, c));
  }
  for (const c of acomoda(cajas.filter(Boolean), o.W, o.H)) dibujaRotulo(o, c);
}

/** Señal de paso cerrado sobre la vía. */
function dibujaCierre({ g, pt, t, corte }) {
  const q = pt([corte.x, corte.y, alturaEn(t, corte.x, corte.y) + 1]);
  g.fillStyle = N.rojo;
  g.strokeStyle = '#07131f';
  g.lineWidth = 2;
  g.beginPath();
  g.arc(q[0], q[1], 9, 0, 7);
  g.fill();
  g.stroke();
  g.fillStyle = '#07131f';
  g.fillRect(q[0] - 5.5, q[1] - 1.7, 11, 3.4);
}

export default {
  id: 'rios', n: 2, nombre: 'Los ríos de comida', dato: 'medido', dura: 1500, usa: ['llegadas'], listo: !!RIOS,
  pregunta: '¿De dónde viene lo que come Lima, y qué pasa si se corta un camino?',
  escenas: [
    { si: conAntes, l: `Así bajaba ${la} a <b class="oro">Lima</b> hace un año.`, s: () => `${tramo(R.ade, R.aa)}: ${miles(R.total[0])} toneladas. Cada punto de luz son ${POR_PUNTO}.`, d: () => `Esto es un mes ${de}. Cada punto de luz son ${miles(POR_PUNTO)} toneladas que llegaron al mercado mayorista. En celeste, lo que sale de la propia región Lima. En dorado, lo que viene de las demás regiones.`, m: { f: 0, yaw: -46, pitch: 46, zoom: 1.55, fx: 175, fy: 372, sur: 0 } },
    { si: conAntes && !!MOV, r: 1, l: () => (Math.abs(dif(MOV)) < 0.02 * R.dibujado[1] ? 'Llega casi de los mismos lugares que hace un año.' : dif(MOV) < 0 ? `El hueco más grande lo dejó <b class="agua">${nombreR(MOV)}</b>.` : `Lo que más creció fue <b class="oro">${nombreR(MOV)}</b>.`),
      s: () => `${nombreR(MOV)[0].toUpperCase() + nombreR(MOV).slice(1)} mandó ${masmenos(pct(...MOV.t) ?? 0)} que hace un año. En total entró ${VT === 0 ? 'casi lo mismo' : masmenos(TOT)}: ${miles(R.total[1])} toneladas del ${tramo(R.de, R.a)}.`,
      d: () => `Un año después, mire ${nombreR(MOV)}: pasó de ${miles(MOV.t[0])} a ${miles(MOV.t[1])} toneladas.${SUBE !== MOV && dif(SUBE) > 0 ? ` La que más creció fue ${nombreR(SUBE)}, con ${miles(dif(SUBE))} toneladas más.` : ''} ${VT < 0 ? `No alcanzó: entró ${miles(-TOT)} por ciento menos.` : VT > 0 ? `En total entró ${miles(TOT)} por ciento más.` : 'En total, entró casi lo mismo.'}`, m: { f: 1, yaw: -40, pitch: 48, ...(MOV ? encuadra(...punta(MOV)) : {}) } },
    { si: conAntes && !!SUBE, r: 2, l: vl > 0 ? `Hoy ${la} viene de más <b class="oro">lejos</b>.` : vl < 0 ? `Hoy ${la} viene de más <b class="agua">cerca</b>.` : 'El camino a Lima casi no cambió.', s: () => `${dif(SUBE) > 0 ? `${nombreR(SUBE)[0].toUpperCase() + nombreR(SUBE).slice(1)} pasó de ${miles(SUBE.t[0])} a ${miles(SUBE.t[1])} toneladas. ` : ''}El viaje promedio ${vl ? `pasó de ${par[0]} a ${par[1]} horas` : `sigue en ${par[1]} horas`}.`,
      d: () => `${vl > 0 ? 'Lo que llega ahora hace un camino más largo' : vl < 0 ? 'Lo que llega ahora hace un camino más corto' : 'El camino es casi el mismo de hace un año'}: ${par[1]} horas en promedio; hace un año eran ${par[0]}. ${R.lejos[1]} de cada 100 toneladas viajan más de diez horas; antes eran ${R.lejos[0]}.${vl > 0 ? ' Más lejos son más kilómetros donde algo puede fallar.' : ''}`, m: { f: 1, yaw: -52, pitch: 50, ...(SUBE ? encuadra(...punta(SUBE)) : {}), sur: 1 } },
    { si: !!V0, r: 3, marca: 'supuesto', l: (h) => (h.via ? `¿Y si se <b class="rojo">cierra</b> la ${h.via.t}?` : 'Toque una vía para <b class="rojo">cerrarla</b>.'), s: (h) => (h.via ? `Supuesto: por ahí pasa ${parteT(h.via)} ${de}${duda(h.via)}. ${vuelta(h.via)}.` : 'Es un supuesto: se busca la mejor ruta que no pase por ahí.'),
      d: (h) => { const c = h.via ?? V0; return `Hagamos la prueba. Si mañana se cierra la ${c.t}, ${parteT(c)} ${de} de Lima se queda esperando o da la vuelta${c.horas ? `: ${coma(c.horas, 1)} horas más` : ''}. No sabemos qué camino tomó cada camión: la ruta es la más corta, y por eso a veces damos un rango. Toque otra vía y compare. Eso ayuda a decidir cuál se cuida primero.`; }, m: { f: 1, yaw: -40, pitch: 48, zoom: 2.1, fx: 165, fy: 372 } },
  ],
  debajo: () => `No es un modelo: son las toneladas que registró el mercado mayorista, puestas sobre la ruta más corta por carretera. El cierre es un supuesto: se busca la mejor ruta que no pase por ese peaje y se cuenta cuánto más demora, sin tráfico ni colas. Cuando otra ruta demora como mucho una hora más, se dice un rango, porque no se sabe cuál usó el camión.${VH_ ? ` El ${fecha(VH_.hasta)} el MTC reportó ${VH_.cerradas} ${VH_.cerradas === 1 ? 'vía cerrada' : 'vías cerradas'} y ${VH_.restringidas} con paso restringido en el país.` : ''}`,
  sirve: 'Decidir qué carretera se abre primero y a qué región llamar cuando falta producto.',
  variables: [['Toneladas por origen', 'explica'], ['Vía cerrada', 'probar'], ['Horas de viaje', 'contexto'], ['Desvío disponible', 'probar'], ['Relieve', 'contexto']],
  fuente: () => `Llegadas: MIDAGRI, SIEA, ${tramo(R.de, R.a)}${conAntes ? `, contra ${tramo(R.ade, R.aa)}` : ''}. Rutas y horas: cálculo propio sobre los caminos de © colaboradores de OpenStreetMap, con velocidades supuestas. Relieve: Mapzen (SRTM, GMTED y otras), altura agrandada 22 veces.`,

  hace({ W, H, tel, mini, densidad }) {
    const t = terreno(); const C = prepara(); let img = null; let clave = ''; let tela = null; let cierra = null; let desde = 0; let gira = 0; let inclina = 0;
    const vista = (m) => camara(t, { W, H, yaw: m.yaw + gira + (tel ? 24 : 0), pitch: entre(m.pitch + inclina + (tel ? 12 : 0), 24, 82), zoom: tel ? mezcla(1, m.zoom, 0.95) : m.zoom, foco: [m.fx, m.fy], margen: tel ? [30, 8, 24, 8] : [18, 12, 14, 12] });
    const fondo = (m, e) => {
      const k = [m.yaw, m.pitch, m.zoom, m.fx, m.fy, gira, inclina].map((x) => x.toFixed(2)).join(); const fina = !e.mudando && !yo.arrastra; const q = k + fina; if (q === clave) return; clave = q;
      img = pinta(t, vista(m), { densidad: fina ? Math.min(densidad, mini ? 1 : 1.6) : 0.6, salta: fina ? 1 : 2, apaga: 0.78 });
      tela = document.createElement('canvas'); tela.width = img.W; tela.height = img.H; const g = tela.getContext('2d'); const d = g.createImageData(img.W, img.H); d.data.set(img.px); g.putImageData(d, 0, 0);
    };
    const yo = {
      lienzo: true, corre: true, arrastra: false,
      escena(i, s) { yo.k = s.r ?? 0; const c = yo.k === 3 ? CORTES.indexOf(V0) : null; yo.cierra(c); gira = 0; inclina = 0; },
      cierra(c) { if (c !== cierra) desde = -1; cierra = c; yo.aviso?.(c); yo.api?.ensucia(); }, get via() { return cierra === null ? null : CORTES[cierra]; },
      botones: () => !CORTES.length ? null : ({ titulo: 'Cierre una vía y mire', r: 3, lista: CORTES.map((c, k) => ({ t: c.t, on: cierra === k, f: () => yo.cierra(cierra === k ? null : k) })) }),
      mueve(dx, dy) { gira += dx * 0.25; inclina = entre(inclina + dy * 0.15, -18, 30); yo.api.ensucia(); },
      dibuja(g, m, e) {
        fondo(m, e);
        fondoNoche(g, W, H);
        g.imageSmoothingEnabled = true;
        g.drawImage(tela, 0, 0, W, H);
        if (desde < 0) desde = e.reloj;
        const { cam } = img;
        const o = {
          g, m, W, H, tel, mini, t, img, cam, k: yo.k, corte: yo.via, quieto: e.quieto, reloj: e.reloj,
          pt: (q) => cam.punto(q[0], q[1], q[2]),
          espera: e.quieto ? 9000 : e.reloj - desde,
          grano: entre(cam.k * (mini ? 0.75 : 0.62), 1, 3.2),
          nuevo: m.f > 0.5,
          T: tel ? 12 : 13.5,
        };
        dibujaRutas(o, C);
        dibujaPuntos(o, C);
        dibujaLima(o);
        if (mini) return;
        dibujaRotulos(o, C);
        if (o.corte) dibujaCierre(o);
      },
      cuenta: () => (cierra === null ? '' : `Supuesto: ${CORTES[cierra].t} cerrada. Pasa ${parteT(CORTES[cierra])} ${de}. ${vuelta(CORTES[cierra])}${CORTES[cierra].sinOtra ? `, y ${CORTES[cierra].sinOtra} % de esa carga no tiene otra vía asfaltada` : ''}.`),
    };
    return yo;
  },
};
