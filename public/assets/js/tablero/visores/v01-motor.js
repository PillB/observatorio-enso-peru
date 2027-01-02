// 1. El motor: las señales empujan los pistones, tres tubos se juntan en una cámara, y lo que sale es cuántas veces el precio terminó en un alza fuerte.
import { HIS, D, SENALES, nivelDe, TRES, VEA, La, la, estado, feriadoT, fuera, letras, Letras, lista, mesL } from './datos.js';
import { N, azar, coma, entre, escribe, fondoNoche, mezcla, signo } from './base.js';

const J_ = HIS.junta ?? null; const u_ = J_?.umbral ?? { barato: 10, bajan: 10, sube: 10, semanas: 4 }; const B0 = J_?.nada ?? 0; const PB = J_ ? J_.barato - B0 : 0; const PL = J_ ? J_.bajan - B0 : 0; const PJ = J_ ? J_.juntas - B0 - PB - PL : 0; const TOT = J_?.juntas ?? 0; const MAX = Math.max(30, TOT, B0 + Math.max(0, PB) + Math.max(0, PL)) * 1.1;
/** Las señales que alimentan el tubo de lo que llega: primero las que hoy están fuera de lo usual. */
const LOCAL = ['precio', 'llegadas', 'region', 'cosecha']; const viva = (s) => s.v && estado(`s_${s.id}`) === 'bien'; const pos = (s) => Math.abs((s.usual?.pos ?? 0.5) - 0.5); const EMP = SENALES.filter((s) => !LOCAL.includes(s.id) && viva(s)).sort((a, b) => (fuera(b) ? 1 : 0) - (fuera(a) ? 1 : 0) || pos(b) - pos(a)).slice(0, 5); const ON = EMP.filter((s) => fuera(s)); const min = (t) => t.replace(/^./, (c) => c.toLowerCase());
/** Lo que se agrega por juntarse, de dónde a dónde puede ir. */
const RANGO_ = J_ ? `de ${signo(J_.rango[0]) || 0} a ${signo(J_.rango[1]) || 0}` : '';
const NOE = EMP.filter((s) => nivelDe(s) === 'no'); const EFE = NOE.length ? `${lista(NOE.map((s, i) => (i ? min(s.c) : s.c)))}: ya se midió y no apareció un efecto claro en el precio.${NOE.length < EMP.length ? ' De las demás, los datos no lo dicen.' : ''}` : 'Cuánto mueven ellas lo que llega o lo que cuesta, los datos no lo dicen.';
const HOYP = (HIS.malla?.hoy ?? []).find((x) => x.id === D.alimento.id); const abB = !!HOYP?.barato; const abL = !!HOYP?.bajan; const MAS = PL > 2; const MISMA = (J_?.mismas?.bajan ?? 0) > (J_?.mismas?.resto ?? 1e9) + 3; const llegaT = !HOYP ? '' : `lo que llega ${HOYP.x <= -0.05 ? `bajó ${coma(-HOYP.x, 1).replace(',0', '')} %` : HOYP.x >= 0.05 ? `subió ${coma(HOYP.x, 1).replace(',0', '')} %` : 'no cambió'} contra las cuatro semanas de antes`; const sumaDe = (b, l) => (J_ ? (b && l ? J_.juntas : b ? J_.barato : l ? J_.bajan : B0) : 0); const SAL = sumaDe(abB, abL); const num = Math.max(1, EMP.length) + 3;
const TUBOS = (() => { const fila = (i) => i / (num - 1); const t = [{ id: 'base', n: 'Lo de siempre', rgb: '170,196,220', ent: [['Lo que no se ve', 1]] }, { id: 'barato', n: 'Barato para su año', rgb: '255,196,77', ent: [['Precio de antes', abB], ['Temporada', 1]] }, { id: 'bajan', n: 'Llega menos', rgb: '143,220,138', ent: EMP.length ? EMP.map((s) => [s.c, !!fuera(s)]) : [['Sin dato nuevo', false]] }]; let i = 0; for (const x of t) { x.ent = x.ent.map(([n, on]) => { const f = fila(i++); return [n, 60 + f * 408, 26 + f * 314, on]; }); x.v = x.ent.reduce((a, e) => a + e[1], 0) / (x.ent.length || 1); x.t = x.ent.reduce((a, e) => a + e[2], 0) / (x.ent.length || 1); } return t; })(); const ROSA = '255,138,230';
const parte2 = (t) => t.replace(' en vías', '').replace(' en Lima', '').replace('Lo que no se ve', 'Otras').replace('Precio de antes', 'Precio').replace('Heladas y sequías', 'Heladas').replace('Mar del norte', 'Mar').replace(' en el campo', '').replace(' del campo', '').replace(' de EE. UU.', '').replace(' en peajes', ''); const ini = { base: 0, barato: 0, bajan: 0, junta: 0 }; const estadoHoy = { base: B0, barato: abB ? PB : 0, bajan: abL ? PL : 0, junta: abB && abL ? PJ : 0 }; const nl = (abB ? 1 : 0) + (abL ? 1 : 0);

/** Las llaves de hoy en palabras, para la escena de prueba. */
const llavesDeHoy = () => (nl === 0 ? 'las dos cerradas' : nl === 1 ? 'una abierta' : 'las dos abiertas');
/** Qué semanas se cuentan, dicho con sus señales: con «así» parecían las mismas del visor 8, que da otro número. */
const cuales = (barato, bajan) => (barato && bajan ? 'con las dos señales a la vez' : barato ? 'con precio barato para su año' : bajan ? 'en que llegaba menos' : 'sin ninguna de las dos señales');
/** La bajada del último paso cuando la persona movió las llaves. `o`: cómo las dejó. */
function bajadaConSusLlaves(o) {
  const ojo = o.bajan && !o.barato && !MAS ? ' Que llegue menos no trajo más alzas después.' : '';
  return `De cada 100 semanas ${cuales(o.barato, o.bajan)}, ${sumaDe(o.barato, o.bajan)} terminaron en alza fuerte, cuatro semanas después. `
    + `Es una prueba con sus llaves: ${la} hoy tiene ${llavesDeHoy()}, con ${SAL}.${ojo}`;
}
/** La misma bajada con las llaves como están hoy. */
function bajadaDeHoy() {
  const barato = D.alimento.g === 'f' ? 'barata' : 'barato';
  const desde = abL ? '' : ` (cuenta como señal desde ${u_.bajan} % menos)`;
  return `${abB ? 'Está' : 'No está'} ${barato} para su año y ${llegaT}${desde}. `
    + `De cada 100 semanas ${cuales(abB, abL)}, ${SAL} terminaron más de 10 % arriba, cuatro semanas después.${VEA || feriadoT()}`;
}

/** Las medidas del motor en esta pantalla. `u` va a lo largo, de las entradas a la salida; `v`, a lo ancho. En el teléfono el motor va parado. */
function medidas({ W, H, tel, mini }) {
  const E = mini ? H / 490 : 1;
  const K = (tel ? 1.5 : 2.05) * (50 / MAX);
  const P = (u, v) => (tel ? [v, u] : [u * E, v * E]);
  const falta = 470 - H; // en un teléfono bajo, la cámara se acorta para que la salida no caiga sobre la cifra
  const U = tel
    ? { ent: 64, junta: 98, pist: 128, dobla: 168, boca: 236 - falta * 0.35, cam: 268 - falta * 0.5, sale: 318 - falta * 0.65 }
    : { ent: 92, junta: 158, pist: 214, dobla: 268, boca: 392, cam: 440, sale: 560 };
  return {
    W, H, tel, mini, E, U, P,
    medio: tel ? 183 : 245,
    R: tel ? 84 : 112, // medio ancho de la carcasa en la boca
    r2: tel ? 52 : 70, // medio ancho de la carcasa en la salida
    an: (x) => Math.max(0, x) * K, // ancho de un tubo
    vt: (t) => (tel ? t.t : t.v), // `v` de un tubo
    ve: (e) => (tel ? e[2] : e[1]), // `v` de una entrada
    mueve: (g, p) => g.moveTo(...P(...p)),
    linea: (g, p) => g.lineTo(...P(...p)),
    bez: (g, a, b, c) => g.bezierCurveTo(...P(...a), ...P(...b), ...P(...c)),
  };
}
/** Lo que vale para todo el cuadro: cuánto sale, y dónde queda cada tubo al entrar a la cámara, uno junto al otro. */
function cuadro(z, m, e, esc) {
  const tot = Math.max(0, m.base + m.barato + m.bajan + m.junta);
  const anc = [z.an(m.base), z.an(m.barato), z.an(m.bajan)];
  const J = z.an(m.junta);
  const todo = anc[0] + anc[1] + anc[2] + J;
  const p = z.medio - todo / 2;
  const final = [p + anc[0] / 2, p + anc[0] + anc[1] / 2, p + anc[0] + anc[1] + J + anc[2] / 2];
  const vj = p + anc[0] + anc[1] + J / 2;
  return { m, esc, T: e.reloj, quieto: e.quieto, tot, fuerza: tot / MAX, anc, J, todo, final, vj };
}
/** Un punto de la curva que une dos lugares: `t` va de 0 a 1. */
function curva(u0, v0, u1, v1, t) {
  const m = (u0 + u1) / 2;
  const q = 1 - t;
  const u = q ** 3 * u0 + 3 * q * q * t * m + 3 * q * t * t * m + t ** 3 * u1;
  const v = q ** 3 * v0 + 3 * q * q * t * v0 + 3 * q * t * t * v1 + t ** 3 * v1;
  return [u, v];
}
/** Un tubo de un punto a otro. `hueco`: el ancho del caño vacío; `w`: el de lo que corre por dentro. */
function tubo(g, z, [u0, v0], [u1, v1], { w, rgb, alfa, hueco }) {
  const trazo = (color, ancho) => {
    g.strokeStyle = color;
    g.lineWidth = ancho * z.E;
    g.beginPath();
    z.mueve(g, [u0, v0]);
    const m = (u0 + u1) / 2;
    z.bez(g, [m, v0], [m, v1], [u1, v1]);
    g.stroke();
  };
  g.lineCap = 'butt';
  if (hueco) {
    trazo('#3b556d', hueco + 7);
    trazo('#1a2c3e', hueco + 3);
    trazo('#0c1826', hueco);
  }
  if (w > 0.3) {
    trazo(`rgba(${rgb},${0.16 * alfa})`, w + 10);
    trazo(`rgba(${rgb},${0.9 * alfa})`, w);
    trazo(`rgba(255,255,255,${0.22 * alfa})`, w * 0.28);
  }
}
const huecoDe = (z, w) => Math.max(z.tel ? 20 : 28, w + 8);

/** La carcasa de metal y, recortadas dentro de ella, sus costillas. */
function dibujaCarcasa(g, z) {
  const { U, P, medio, R, r2, mueve, linea, bez } = z;
  g.beginPath();
  mueve(g, [U.boca - 34, medio - R]);
  bez(g, [U.boca + 10, medio - R - 6], [U.cam, medio - R + 2], [U.sale, medio - r2]);
  linea(g, [U.sale, medio + r2]);
  bez(g, [U.cam, medio + R - 2], [U.boca + 10, medio + R + 6], [U.boca - 34, medio + R]);
  g.closePath();
  const metal = g.createLinearGradient(...P(U.cam, medio - R), ...P(U.cam, medio + R));
  [[0, '#5d7a94'], [0.12, '#2f475c'], [0.5, '#101f2e'], [0.88, '#24394c'], [1, '#476279']].forEach(([a, c]) => metal.addColorStop(a, c));
  g.fillStyle = metal;
  g.fill();
  g.strokeStyle = '#6f8ca6';
  g.lineWidth = 1.5;
  g.stroke();
  g.save();
  g.clip();
  for (let i = 0; i < 7; i++) {
    const u = U.boca - 20 + i * (z.tel ? 14 : 27);
    g.strokeStyle = 'rgba(160,190,216,0.13)';
    g.lineWidth = 2;
    g.beginPath();
    mueve(g, [u, medio - R - 8]);
    linea(g, [u, medio + R + 8]);
    g.stroke();
  }
  g.restore();
}
/** El pistón de una entrada: la caja fija y el émbolo, que late si la señal está encendida. `brillo`: cuánto se ve. */
function dibujaPiston(g, z, { a, late, rgb, brillo }) {
  const { E, U, P, tel } = z;
  const [x, y] = P(U.ent - 9, a);
  const lw = tel ? 15 : 34 * E;
  const lh = tel ? 26 : 17 * E;
  g.fillStyle = '#1a2c3e';
  g.strokeStyle = '#6f8ca6';
  g.lineWidth = 1.3;
  g.beginPath();
  g.roundRect(x - lw / 2, y - lh / 2, lw, lh, 3);
  g.fill();
  g.stroke();
  const [cx, cy] = P(U.ent - 12 + late * 9, a);
  g.fillStyle = `rgba(${rgb},${0.35 + 0.6 * brillo})`;
  g.beginPath();
  if (tel) g.roundRect(cx - 5, cy - 3, 10, 6, 2);
  else g.roundRect(cx - 3.5 * E, cy - 6 * E, 7 * E, 12 * E, 2);
  g.fill();
}
/** Las dos gotas blancas que van de una entrada encendida a su tubo. */
function dibujaGotas(g, z, q, { a, v, i, brillo }) {
  for (let k = 0; k < 2; k++) {
    const s = curva(z.U.ent, a, z.U.junta, v, (q.T * 0.0007 + k / 2 + azar(i + v)) % 1);
    const p = z.P(...s);
    g.fillStyle = `rgba(255,255,255,${0.75 * brillo})`;
    g.beginPath();
    g.arc(p[0], p[1], 1.5 * z.E, 0, 7);
    g.fill();
  }
}
/** Una entrada completa: el caño delgado hasta su tubo, el pistón y las gotas. `en`: [nombre, v, t, encendida]. */
function dibujaEntrada(g, z, q, t, en, i) {
  const a = z.ve(en);
  const v = z.vt(t);
  const brillo = en[3] ? 1 : 0.28;
  tubo(g, z, [z.U.ent, a], [z.U.junta, v], { w: 3.4, rgb: t.rgb, alfa: brillo * 0.85, hueco: 9 });
  const late = q.quieto || !en[3] ? 0.5 : (Math.sin(q.T * 0.005 + i * 2.1 + v) + 1) / 2;
  dibujaPiston(g, z, { a, late, rgb: t.rgb, brillo });
  if (en[3]) dibujaGotas(g, z, q, { a, v, i, brillo });
}
/** Las entradas de cada tubo y su primer tramo. */
function dibujaEntradas(g, z, q) {
  TUBOS.forEach((t, k) => {
    const v = z.vt(t);
    const w = q.anc[k];
    t.ent.forEach((en, i) => dibujaEntrada(g, z, q, t, en, i));
    tubo(g, z, [z.U.junta - 2, v], [z.U.dobla, v], { w, rgb: t.rgb, alfa: 1, hueco: huecoDe(z, w) });
  });
}
/** De los tres tubos a uno: cada uno entra con su ancho y se acomoda junto a los otros. */
function dibujaTubos(g, z, { anc, final }) {
  const { U } = z;
  TUBOS.forEach((t, i) => {
    tubo(g, z, [U.dobla - 1, z.vt(t)], [U.boca, final[i]], { w: anc[i], rgb: t.rgb, alfa: 1, hueco: huecoDe(z, anc[i]) });
  });
  TUBOS.forEach((t, i) => {
    if (anc[i] > 0.3) tubo(g, z, [U.boca - 1, final[i]], [U.sale, final[i]], { w: anc[i], rgb: t.rgb, alfa: 1, hueco: 0 });
  });
}
/** Los puntos oscuros sobre lo rosado. */
function dibujaPuntos(g, z, { J, vj }) {
  g.save();
  g.clip();
  g.fillStyle = 'rgba(70,8,58,0.5)';
  for (let x = 0; x < (z.tel ? 90 : 190); x += 7) {
    for (let y = -J; y < J; y += 7) {
      const p = z.P(z.U.boca - 14 + x + ((y / 7) & 1) * 3.5, vj + y);
      g.beginPath();
      g.arc(p[0], p[1], 1.3 * z.E, 0, 7);
      g.fill();
    }
  }
  g.restore();
}
/** La chispa donde los tubos se juntan. */
function dibujaChispa(g, z, { T, quieto, J, vj }) {
  const a = z.P(z.U.boca - 4, vj);
  const ch = quieto ? 0.5 : (Math.sin(T * 0.02) + 1) / 2;
  const luz = g.createRadialGradient(...a, 2, ...a, (40 + ch * 14) * z.E);
  luz.addColorStop(0, `rgba(255,235,250,${0.95 * entre(J / 20, 0, 1)})`);
  luz.addColorStop(0.3, `rgba(${ROSA},0.5)`);
  luz.addColorStop(1, `rgba(${ROSA},0)`);
  g.fillStyle = luz;
  g.beginPath();
  g.arc(...a, 60 * z.E, 0, 7);
  g.fill();
}
/** La parte que se enciende al juntarse: punteada, porque falta probarla. */
function dibujaJunta(g, z, q) {
  const { U, mueve, linea } = z;
  const { J, vj } = q;
  g.fillStyle = `rgba(${ROSA},0.92)`;
  g.beginPath();
  mueve(g, [U.boca - (z.tel ? 8 : 14), vj]);
  linea(g, [U.cam, vj - J / 2]);
  linea(g, [U.sale, vj - J / 2]);
  linea(g, [U.sale, vj + J / 2]);
  linea(g, [U.cam, vj + J / 2]);
  g.closePath();
  g.fill();
  dibujaPuntos(g, z, q);
  dibujaChispa(g, z, q);
}
/** Dónde va una partícula: recta por su tubo, curva hasta la boca y recta hasta la salida. `s` va de 0 a 1. */
function sitioEnTubo(U, v, vFinal, s) {
  if (s < 0.25) return [mezcla(U.junta, U.dobla, s / 0.25), v];
  if (s < 0.65) return curva(U.dobla, v, U.boca, vFinal, (s - 0.25) / 0.4);
  return [mezcla(U.boca, U.sale, (s - 0.65) / 0.35), vFinal];
}
/** Partículas: cuántas, según lo que empuja cada tubo. */
function dibujaParticulas(g, z, { T, m, anc, final }) {
  TUBOS.forEach((t, i) => {
    const n = Math.round(Math.max(0, m[t.id]) * (z.mini ? 1 : 2.2));
    const v = z.vt(t);
    for (let k = 0; k < n; k++) {
      const s = (T * 0.00042 * (0.8 + azar(k, 5) * 0.5) + azar(k, i + 2)) % 1;
      const o = (azar(k, 9) - 0.5) * anc[i] * 0.84;
      const q = sitioEnTubo(z.U, v, final[i], s);
      const p = z.P(q[0], q[1] + o);
      g.fillStyle = 'rgba(255,255,255,0.85)';
      g.fillRect(p[0] - 1, p[1] - 1, 2.2 * z.E, 2.2 * z.E);
    }
  });
}
/** La turbina de la salida: gira más rápido cuanto más sale. */
function dibujaTurbina(g, z, { T, quieto, fuerza }) {
  const { E, r2, tel } = z;
  const c = z.P(z.U.sale - (tel ? 8 : 14), z.medio);
  const giro = quieto ? 0.4 : T * 0.001 * (0.4 + fuerza * 3.4);
  g.save();
  g.translate(...c);
  g.scale(tel ? 1 : 0.34, tel ? 0.34 : 1);
  for (let i = 0; i < 14; i++) {
    const a = giro + (i / 14) * Math.PI * 2;
    g.strokeStyle = 'rgba(214,230,244,0.3)';
    g.lineWidth = 3 * E;
    g.beginPath();
    g.moveTo(Math.cos(a) * 9 * E, Math.sin(a) * 9 * E);
    g.quadraticCurveTo(
      Math.cos(a + 0.25) * 34 * E,
      Math.sin(a + 0.25) * 34 * E,
      Math.cos(a + 0.4) * (r2 - 4) * E,
      Math.sin(a + 0.4) * (r2 - 4) * E,
    );
    g.stroke();
  }
  g.strokeStyle = '#8fabc4';
  g.lineWidth = 3.5 * E;
  g.beginPath();
  g.arc(0, 0, r2 * E, 0, 7);
  g.stroke();
  g.restore();
}
/** Las cinco llamas del chorro, de la más larga a la más corta. Van rosadas si las señales se empujan. */
function dibujaLlamas(g, z, { T, quieto, J, todo }, largo) {
  const { U, medio, mueve, bez } = z;
  const color = J > 0.5 ? [ROSA, '255,150,90', '255,220,150'] : ['255,120,60', '255,170,80', '255,230,170'];
  for (let i = 0; i < 5; i++) {
    const f = 1 - i * 0.17;
    const tem = quieto ? 0 : Math.sin(T * 0.013 + i * 1.7) * 7;
    const an = (todo / 2 + 4) * f;
    const luz = g.createLinearGradient(...z.P(U.sale, medio), ...z.P(U.sale + largo * f + tem, medio));
    luz.addColorStop(0, `rgba(${color[Math.min(2, i >> 1)]},${0.3 + i * 0.1})`);
    luz.addColorStop(1, `rgba(${color[0]},0)`);
    g.fillStyle = luz;
    g.beginPath();
    mueve(g, [U.sale, medio - an]);
    bez(g, [U.sale + largo * 0.35, medio - an * 1.05], [U.sale + largo * 0.7, medio - an * 0.32], [U.sale + largo * f + tem, medio]);
    bez(g, [U.sale + largo * 0.7, medio + an * 0.32], [U.sale + largo * 0.35, medio + an * 1.05], [U.sale, medio + an]);
    g.fill();
  }
}
/** Las brasas que salen con el chorro. */
function dibujaBrasas(g, z, { T, tot, todo }, largo) {
  for (let k = 0; k < tot * (z.mini ? 0.8 : 1.8); k++) {
    const s = (T * 0.0011 * (0.6 + azar(k, 4)) + azar(k, 6)) % 1;
    const p = z.P(z.U.sale + s * largo * 1.1, z.medio + (azar(k, 7) - 0.5) * todo * (1 - s * 0.7));
    g.fillStyle = `rgba(255,236,200,${0.8 * (1 - s)})`;
    g.fillRect(p[0], p[1], 2.2 * z.E, 2.2 * z.E);
  }
}
/** El chorro: más largo cuanto más sube. */
function dibujaChorro(g, z, q) {
  g.save();
  g.globalCompositeOperation = 'lighter';
  const largo = (z.tel ? 26 : 50) + q.fuerza * (z.tel ? 78 : 205);
  dibujaLlamas(g, z, q, largo);
  dibujaBrasas(g, z, q, largo);
  g.restore();
}

/** En la miniatura, solo la cifra que sale. */
function rotuloMini(g, z, { tot }) {
  if (tot > 1) escribe(g, `${Math.round(tot)} de 100`, z.W - 10, z.medio * z.E + 9, { tam: 20, peso: 800, ancla: 'right' });
}
const cifraTubo = (t, m) => (t.id === 'base' ? String(Math.round(m.base)) : signo(m[t.id]));
/** El nombre de una entrada en el teléfono. `c`: su turno; los nombres se reparten en tres filas. */
function rotuloEntradaTelefono(g, z, en, c) {
  const color = en[3] ? N.texto ?? '#f3f7fb' : N.suave;
  escribe(g, parte2(en[0]), entre(z.ve(en), 34, z.W - 34), [13, 25, 37][c % 3], { tam: 10.5, peso: en[3] ? 700 : 500, ancla: 'center', color });
}
/** Los nombres de un tubo y sus entradas en el teléfono. `cifra`: si ya toca decir cuánto empuja; `turno`: el de su primera entrada. */
function rotulosTuboTelefono(g, z, m, t, cifra, turno) {
  t.ent.forEach((en, i) => rotuloEntradaTelefono(g, z, en, turno + i));
  const x = entre(z.vt(t), t.id === 'base' ? 34 : t.id === 'barato' ? 104 : 46, z.W - 46);
  const nombre = { base: 'Siempre', barato: 'Barato', bajan: 'Llega menos' }[t.id];
  escribe(g, nombre, x, z.U.pist + 34, { tam: 12, peso: 700, ancla: 'center' });
  if (cifra) escribe(g, cifraTubo(t, m), x + Math.max(14, z.an(m[t.id]) / 2 + 8), z.U.pist + 8, { tam: 18, peso: 800, color: `rgb(${t.rgb})` });
}
/** Lo mismo en pantalla grande. */
function rotulosTuboAncho(g, z, m, t, cifra) {
  t.ent.forEach((en) => escribe(g, en[0], 10, en[1] - 13, { tam: 12.5, peso: en[3] ? 700 : 500, color: en[3] ? '#f3f7fb' : N.suave }));
  const y = z.vt(t) - Math.max(18, z.an(m[t.id]) / 2 + 8) - 8;
  escribe(g, t.n, 168, Math.max(y, 22), { tam: 14, peso: 700 });
  if (cifra) escribe(g, cifraTubo(t, m), 168 + g.measureText(t.n).width + 12, Math.max(y, 22), { tam: 22, peso: 800, color: `rgb(${t.rgb})` });
}
/** Los nombres de las entradas y de los tres tubos, con lo que empuja cada uno. */
function rotulosTubos(g, z, { m }) {
  let turno = 0;
  for (const t of TUBOS) {
    const cifra = m.base > 0.5 && (t.id === 'base' || Math.abs(m[t.id]) > 0.5);
    if (z.tel) rotulosTuboTelefono(g, z, m, t, cifra, turno);
    else rotulosTuboAncho(g, z, m, t, cifra);
    turno += t.ent.length;
  }
}
function rotuloJuntaTelefono(g, { W, U }, m) {
  escribe(g, signo(m.junta), W - 12, U.cam - 6, { tam: 22, peso: 800, ancla: 'right', color: N.rosa });
  escribe(g, 'por juntarse,', W - 8, U.cam + 11, { tam: 11, peso: 600, ancla: 'right', color: N.rosa });
  escribe(g, RANGO_, W - 8, U.cam + 25, { tam: 11, peso: 600, ancla: 'right', color: N.rosa });
}
function rotuloJuntaAncho(g, { U, medio, R }, { m, J, vj }) {
  const y = medio - R - 46;
  g.strokeStyle = N.rosa;
  g.lineWidth = 1.5;
  g.beginPath();
  g.moveTo(U.cam + 30, y + 26);
  g.lineTo(U.cam + 20, vj - J / 2);
  g.stroke();
  escribe(g, signo(m.junta), U.cam + 12, y, { tam: 30, peso: 800, color: N.rosa });
  escribe(g, J_.probada ? 'por juntarse' : `por juntarse: ${RANGO_}`, U.cam + 12, y + 18, { tam: 13, peso: 600, color: N.rosa });
}
/** Cuánto se agrega por pasar juntas: aparece de a poco, cuando ya se ve la parte rosada. */
function rotuloJunta(g, z, q) {
  if (q.J <= 3) return;
  g.globalAlpha = entre((q.J - 3) / 10, 0, 1);
  if (z.tel) rotuloJuntaTelefono(g, z, q.m);
  else rotuloJuntaAncho(g, z, q);
  g.globalAlpha = 1;
}
/** Lo que sale del motor, en palabras. `baja`: cuánto baja cada renglón desde la cifra. */
function rotuloSalida(g, { W, H, tel, medio }, { tot, esc }) {
  const r = tel
    ? { x: medio, ancla: 'center', y: H - 46, nada: H - 60, tam: [38, 13, 11.5], baja: [19, 35] }
    : { x: W - 22, ancla: 'right', y: medio + 116, nada: medio + 6, tam: [46, 15, 13], baja: [25, 45] };
  const { x, ancla, y } = r;
  if (tot > 1) {
    escribe(g, `${Math.round(tot)} de 100`, x, y, { tam: r.tam[0], peso: 800, ancla });
    escribe(g, esc === 1 ? 'sumadas, 4 semanas después' : 'en alza fuerte, 4 semanas después', x, y + r.baja[0], { tam: r.tam[1], peso: 600, ancla });
    escribe(g, 'otras veces, no es un pronóstico', x, y + r.baja[1], { tam: r.tam[2], peso: 600, ancla, color: N.suave });
  } else escribe(g, 'el precio sale por aquí', x, r.nada, { tam: 15, peso: 600, ancla, color: N.suave });
}

/** El tubo más cercano a donde se tocó, si fue en el tramo de los tubos. */
function tuboCerca({ tel, U, vt }, x, y) {
  const u = tel ? y : x;
  const v = tel ? x : y;
  if (u > U.boca || u < U.junta) return null;
  let m = null;
  let d = tel ? 40 : 60;
  for (const t of TUBOS) {
    const e = Math.abs(vt(t) - v);
    if (e < d) {
      d = e;
      m = t;
    }
  }
  return m;
}
/** Lo que se lee al tocar un tubo que no se puede abrir ni cerrar. */
function cuentaTubo(t) {
  if (t.id === 'base') return `${t.n}: ${B0} de cada 100 semanas, con las dos llaves cerradas`;
  return `${t.n}: ${t.id === 'barato' ? J_.barato : J_.bajan} de cada 100 semanas`;
}
/** Lo que se lee al tocar una llave, o al pasar por encima. */
function avisoLlave(t, abierta, clic) {
  const que = clic ? (abierta ? 'Abierta' : 'Cerrada') : `Toque para ${abierta ? 'cerrar' : 'abrir'}`;
  return `${que}: ${t.n.toLowerCase()}`;
}

export default {
  id: 'motor', n: 1, nombre: 'El motor', dato: 'pasado', dura: 1300, usa: ['precio', 'llegadas'], precio: [], listo: !!J_,
  pregunta: '¿Cómo se juntan varios problemas en un solo precio?',
  escenas: [
    { marca: 'medido', usa: EMP.map((s) => `s_${s.id}`), l: ON.length ? `${Letras(ON.length)} ${ON.length === 1 ? 'señal está' : 'señales están'} <b class="oro">fuera de lo usual</b>.` : EMP.length ? 'Ninguna señal está <b class="oro">fuera de lo usual</b>.' : 'Hoy faltan <b class="oro">las señales de afuera</b>.', s: () => !EMP.length ? 'Mar, lluvia, caminos y costos no traen dato nuevo. Por eso ese pistón está quieto.' : `${ON.length ? `${lista(ON.map((x) => x.c))}: fuera de lo visto en los últimos años.` : 'Las señales que vigilamos están dentro de lo visto en los últimos años.'} ${EFE}`, d: () => `El precio es lo que sale de este motor. A la izquierda están los pistones: lo que vigilamos. ${ON.length ? `En su último dato, ${letras(ON.length)} ${ON.length === 1 ? 'está' : 'están'} fuera de lo usual: ${lista(ON.map((x) => min(x.c)))}.` : 'En su último dato, todos están dentro de lo usual.'} Ninguna llega sola al mercado: primero tienen que mover lo que llega o lo que cuesta traerlo.`, m: ini },
    { l: `Cada una por su lado: <b class="oro">${Math.abs(PB) > 2 * Math.abs(PL) || Math.abs(PL) > 2 * Math.abs(PB) ? 'muy distintas' : 'parecidas'}</b>.`, s: () => `De cada 100 semanas, terminaron en alza fuerte, cuatro semanas después: ${B0} sin ninguna de las dos señales, ${J_.barato} con precio barato para su año, ${J_.bajan} cuando llegaba menos.${MAS ? '' : ` Que llegue menos no trajo más alzas después${MISMA ? '; en esas mismas semanas, sí' : ''}.`}`, d: () => `El ancho de cada tubo es lo que de verdad pasó. Miramos las semanas de ${J_.alimentos} alimentos desde ${J_.de.slice(0, 4)}. Sin ninguna de las dos señales, ${B0} de cada cien terminaron en un alza fuerte. Con el precio barato para su época, ${J_.barato}. Cuando llegaba menos, ${J_.bajan}.${MAS ? '' : ` O sea: después de llegar menos, no hubo más alzas.${MISMA ? ` Ojo, en esas mismas semanas sí: ${J_.mismas.bajan} de cada cien, contra ${J_.mismas.resto} en las demás. Las alzas vinieron junto con la falta, no un mes después.${J_.mismas.sin != null ? ` Y sin sus dos épocas más fuertes, esa diferencia baja de ${J_.mismas.bajan - J_.mismas.resto} a ${J_.mismas.sin}.` : ''}` : ''}`} Es lo que pasó otras veces, no un pronóstico.`, m: { base: B0, barato: PB, bajan: PL, junta: 0 } },
    { l: PJ > 1 ? '¿Se empujan al juntarse? <b class="rosa">Quizá</b>.' : 'Al juntarse, <b class="oro">no se ve</b> un empujón extra.', s: () => `Con las dos a la vez: ${J_.juntas} de cada 100, cuatro semanas después. ${PJ > 1 ? `Lo rosado, ${PJ}, es lo que se agrega por pasar juntas. En 8 de cada 10 cuentas repetidas va de ${signo(J_.rango[0]) || 0} a ${signo(J_.rango[1]) || 0}${J_.rango[0] <= 0 ? ', así que puede ser nada' : ''}.` : 'Es lo mismo que sumar cada una.'}`, d: () => `Y aquí está la pregunta de fondo: ¿los problemas solo se suman, o se empujan? Cuando pasaron las dos cosas a la vez, fueron ${J_.juntas} de cada cien. Sumando cada una por su lado esperábamos ${J_.suma}. ${PJ > 1 ? `La parte rosada es lo que se agrega por pasar juntas. Son solo ${J_.episodios} episodios: va de ${signo(J_.rango[0]) || 0} a ${signo(J_.rango[1]) || 0}${J_.rango[0] <= 0 ? ', así que puede ser nada' : ''}. Por eso va en otro color y con puntos.` : 'Hoy no se ve un empujón extra, y así lo decimos.'}`, m: { base: B0, barato: PB, bajan: PL, junta: PJ } },
    { si: !!HOYP, precio: ['lima'], l: (h) => h.otras ? `Con ${h.otras.barato && h.otras.bajan ? 'las dos llaves abiertas' : h.otras.barato ? 'solo el precio barato' : h.otras.bajan ? 'solo menos llegada' : 'las dos llaves cerradas'}: <b class="oro">${sumaDe(h.otras.barato, h.otras.bajan)}</b> de cada 100.` : `Hoy ${La.replace(/^./, (c) => c.toLowerCase())} ${nl === 0 ? 'no tiene <b class="azul">ninguna de las dos señales' : nl === 1 ? 'tiene <b class="azul">una de las dos señales' : 'tiene <b class="azul">las dos señales'}</b>.`, s: (h) => (h.otras ? bajadaConSusLlaves(h.otras) : bajadaDeHoy()), d: (h) => h.otras ? `Así se mueve el motor con sus llaves. De cada cien semanas como estas, ${sumaDe(h.otras.barato, h.otras.bajan)} terminaron en un alza fuerte, cuatro semanas después. Con las dos llaves cerradas son ${B0}. Es lo que pasó otras veces, no lo que va a pasar. Para volver a hoy, toque otra vez el paso cuatro.` : `¿Y hoy? ${La} ${abB ? 'sí' : 'no'} está ${D.alimento.g === 'f' ? 'barata' : 'barato'} para su año, y ${llegaT}. ${abL ? 'Esa llave también está abierta.' : `La llave se abre desde ${u_.bajan} por ciento menos, así que sigue cerrada.`}${feriadoT()} De las semanas ${cuales(abB, abL)}, ${SAL} de cada cien terminaron en un alza fuerte cuatro semanas después. Toque las llaves y mire qué cambia. Sirve para saber qué vigilar, no para adivinar el precio.`, m: estadoHoy },
  ],
  debajo: () => `Se cuentan semanas que ya pasaron, de ${J_.alimentos} alimentos en Lima. Alza fuerte: más de ${u_.sube} % en ${letras(u_.semanas)} semanas. Barato: ${u_.barato} % o más por debajo de su promedio del último año, con cada variedad contando igual. Llega menos: cuatro semanas con ${u_.bajan} % o más por debajo de las cuatro de antes. Las dos a la vez pasaron en ${J_.casos[3]} semanas, ${J_.episodios} episodios. Van juntas: es una asociación, no una causa. Los pistones son las señales de hoy; ${NOE.length ? `en ${lista(NOE.map((s) => min(s.c)))} se midió y no apareció un efecto claro; de lo demás, los datos no lo dicen` : 'su efecto, los datos no lo dicen'}.${TRES ? ` ${TRES}` : ''}`,
  sirve: 'Contar en un minuto cómo se juntan los riesgos, y qué conviene vigilar a la vez.',
  variables: [['Precio barato para su año', 'explica'], ['Toneladas que llegan', 'probar'], ['Las dos a la vez', 'probar'], ...EMP.map((x) => [x.n, 'probar'])],
  fuente: () => `MIDAGRI, SIEA: precios y llegadas a Lima de ${J_.alimentos} alimentos, semanas de ${mesL(J_.de)} a ${mesL(J_.a)}. Señales: ver el tablero. Lo que ya pasó, no un pronóstico.`,
  hace(op) {
    const z = medidas(op);
    const puede = () => esc === 3 && !!HOYP; let llaves = null; const suma = (k) => ({ base: B0, barato: k.barato ? PB : 0, bajan: k.bajan ? PL : 0, junta: k.barato && k.bajan ? PJ : 0 }); let esc = 0;
    const ab = () => llaves ?? (esc === 3 ? { barato: abB, bajan: abL } : { barato: esc > 0, bajan: esc > 0 }); const gira = (id) => { if (id === 'base') return; llaves = { ...ab() }; llaves[id] = !llaves[id]; yo.api.hacia(suma(llaves)); }; const prendida = (id) => id === 'base' || ab()[id];
    const yo = {
      lienzo: true, corre: true, escena(i) { esc = i; llaves = null; }, get otras() { return llaves && HOYP && esc === 3 && (llaves.barato !== abB || llaves.bajan !== abL) ? llaves : null; },
      botones: () => !HOYP ? null : ({ titulo: 'Abra o cierre las llaves', r: 3, lista: TUBOS.filter((t) => t.id !== 'base').map((t) => ({ t: t.n, on: prendida(t.id), f: () => gira(t.id) })) }),
      toca(x, y, clic) {
        const t = tuboCerca(z, x, y);
        if (!t) return null;
        if (t.id === 'base' || !puede()) return cuentaTubo(t);
        if (clic) gira(t.id);
        return avisoLlave(t, prendida(t.id), clic);
      },
      dibuja(g, m, e) {
        const q = cuadro(z, m, e, esc);
        fondoNoche(g, z.W, z.H);
        g.lineJoin = 'round';
        dibujaCarcasa(g, z);
        dibujaEntradas(g, z, q);
        dibujaTubos(g, z, q);
        if (q.J > 0.5) dibujaJunta(g, z, q);
        dibujaParticulas(g, z, q);
        dibujaTurbina(g, z, q);
        if (q.tot > 0.5) dibujaChorro(g, z, q);
        if (z.mini) {
          rotuloMini(g, z, q);
          return;
        }
        rotulosTubos(g, z, q);
        rotuloJunta(g, z, q);
        rotuloSalida(g, z, q);
      },
    }; return yo;
  },
};
