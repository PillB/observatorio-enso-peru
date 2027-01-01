// Motor propio de relieve en 3D, sin librerías ni WebGL: funciona igual en cualquier teléfono y se puede probar sin navegador.
// El terreno se pinta una vez con profundidad (z-buffer); encima solo se mueven los puntos de luz, que se esconden detrás de los cerros.
import { RELIEVE } from './datos.js';

const aBytes = (t) => Uint8Array.from(atob(t), (c) => c.charCodeAt(0));
const EXAGERA = 0.0063; // celdas por metro: la altura se ve unas 22 veces más grande que en la realidad
export const BASE = 13; // grosor del bloque, en celdas
const mezcla = (a, b, t) => a + (b - a) * t;
const entre = (x, a, b) => Math.min(b, Math.max(a, x));

function borra(a, dentro, w, h, r) { // promedio en caja, solo con celdas del país
  const s = new Float32Array(a.length); const t = new Float32Array(a.length);
  for (const [de, a2, paso, largo, filas, salto] of [[a, t, 1, w, h, w], [t, s, w, h, w, 1]]) {
    for (let f = 0; f < filas; f++) {
      let suma = 0; let n = 0; const o = f * salto;
      for (let i = -r; i < largo; i++) {
        if (i + r < largo && dentro[o + (i + r) * paso]) { suma += de[o + (i + r) * paso]; n++; }
        if (i - r - 1 >= 0 && dentro[o + (i - r - 1) * paso]) { suma -= de[o + (i - r - 1) * paso]; n--; }
        if (i >= 0) a2[o + i * paso] = n ? suma / n : 0;
      }
    }
  }
  return s;
}
// Colores por altura (m): [costa árida], [con selva]
const SECO = [[0, 176, 154, 122], [700, 158, 128, 94], [2000, 136, 104, 74], [3300, 150, 122, 84], [4200, 166, 150, 122], [4900, 196, 192, 186], [5600, 244, 246, 250]];
const VERDE = [[0, 30, 78, 62], [700, 40, 90, 62], [2000, 74, 100, 62], [3300, 120, 116, 78], [4200, 160, 148, 120], [4900, 196, 192, 186], [5600, 244, 246, 250]];
function tinte(tabla, m, c) { let i = 1; while (i < tabla.length - 1 && m > tabla[i][0]) i++; const [a, b] = [tabla[i - 1], tabla[i]]; const t = entre((m - a[0]) / (b[0] - a[0]), 0, 1); return mezcla(a[c], b[c], t); }

let guardado = null;
/** Abre los datos una sola vez: altura en celdas, provincia de cada celda y color ya sombreado. */
export function terreno() {
  if (guardado) return guardado;
  const { w, h, alt, prov, verde, paso } = RELIEVE; const n = w * h; const P = new Uint8Array(n); let k = 0;
  for (let i = 0; i < prov.length; i += 2) { P.fill(prov[i], k, k + prov[i + 1]); k += prov[i + 1]; }
  const bytes = aBytes(alt); const A = new Float32Array(n); const M = new Float32Array(n); const V = new Float32Array(n); k = 0;
  for (let i = 0; i < n; i++) if (P[i]) { M[i] = bytes[k++] * paso; A[i] = M[i] * EXAGERA; V[i] = verde[P[i] - 1] / 100; }
  const S = borra(A, P, w, h, 1); const B = borra(borra(V, P, w, h, 7), P, w, h, 7); const ancho = borra(A, P, w, h, 10);
  const C = new Uint8Array(n * 3);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * w + x; if (!P[i]) continue;
    const z = (dx, dy) => { const j = i + dx + dy * w; return x + dx >= 0 && x + dx < w && y + dy >= 0 && y + dy < h && P[j] ? S[j] : S[i]; };
    const gx = (z(1, 0) - z(-1, 0)) * 0.75; const gy = (z(0, 1) - z(0, -1)) * 0.75; const l = Math.hypot(gx, gy, 1);
    const luz = entre((0.62 * gx + 0.38 * gy + 0.68) / l, 0, 1.15); // luz desde el noreste, baja: los cerros tiran sombra hacia la costa
    const hondo = entre(1 + (A[i] - ancho[i]) * 0.05, 0.62, 1.18); const g = entre((B[i] - 0.34) / 0.34, 0, 1);
    for (let c = 0; c < 3; c++) C[i * 3 + c] = entre(mezcla(tinte(SECO, M[i], c + 1), tinte(VERDE, M[i], c + 1), g) * (0.3 + 0.82 * luz) * hondo, 0, 255);
  }
  guardado = { w, h, A: S, M, P, C };
  return guardado;
}
export const alturaEn = (t, x, y) => { const i = Math.round(y) * t.w + Math.round(x); return t.P[i] ? t.A[i] : 0; };

/** La caja que ocupa el país visto así: cada sexta celda, en su altura y en la base. */
function cabe(t, crudo) {
  const c = [1e9, -1e9, 1e9, -1e9];
  const suma = ([u, v]) => { c[0] = Math.min(c[0], u); c[1] = Math.max(c[1], u); c[2] = Math.min(c[2], v); c[3] = Math.max(c[3], v); };
  for (let y = 0; y < t.h; y += 6) for (let x = 0; x < t.w; x += 6) { const i = y * t.w + x; if (t.P[i]) for (const z of [-BASE, t.A[i]]) suma(crudo(x, y, z)); }
  return c;
}

/** Cámara: gira (yaw) e inclina (pitch) en grados. Encuadra el país completo en W × H dejando los márgenes pedidos. */
const DE_SIEMPRE = { yaw: -44, pitch: 46, zoom: 1, margen: [10, 10, 10, 10], foco: null, hondo: 0.00055 };
export function camara(t, pedido) {
  const { W, H, yaw, pitch, zoom, margen, foco, hondo } = { ...DE_SIEMPRE, ...pedido };
  const a = yaw * Math.PI / 180; const b = pitch * Math.PI / 180; const ca = Math.cos(a); const sa = Math.sin(a); const sb = Math.sin(b); const cb = Math.cos(b); const X0 = t.w / 2; const Y0 = t.h / 2;
  const crudo = (x, y, z) => { const X = x - X0; const Y = y - Y0; const r = ca * X - sa * Y; const f = sa * X + ca * Y; const p = 1 / (1 - f * hondo); return [r * p, (f * sb - z * cb) * p, f * cb + z * sb]; };
  const [x0, x1, y0, y1] = cabe(t, crudo);
  const [mt, mr, mb, ml] = margen; const k = Math.min((W - ml - mr) / (x1 - x0), (H - mt - mb) / (y1 - y0)) * zoom;
  let ox = ml + (W - ml - mr) / 2 - k * (x0 + x1) / 2; let oy = mt + (H - mt - mb) / 2 - k * (y0 + y1) / 2;
  if (foco && zoom > 1) { const [u, v] = crudo(foco[0], foco[1], 0); const s = Math.min(1, (zoom - 1) * 1.6); ox = mezcla(ox, W / 2 - k * u, s); oy = mezcla(oy, mt + (H - mt - mb) * 0.56 - k * v, s); }
  return { W, H, k, punto: (x, y, z) => { const [u, v, f] = crudo(x, y, z); return [ox + k * u, oy + k * v, f]; } };
}

/** Un triángulo sobre la imagen. `a`, `b`, `c`: sus puntas; `ia`, `ib`, `ic`: la celda de la que sale el color de cada una. */
function triangulo({ W, H, px, zb, C, apaga }, a, b, c, ia, ib, ic) {
  ia *= 3; ib *= 3; ic *= 3;
  const x0 = Math.max(0, Math.ceil(Math.min(a[0], b[0], c[0]) - 0.5)); const x1 = Math.min(W - 1, Math.floor(Math.max(a[0], b[0], c[0]) + 0.5));
  const y0 = Math.max(0, Math.ceil(Math.min(a[1], b[1], c[1]) - 0.5)); const y1 = Math.min(H - 1, Math.floor(Math.max(a[1], b[1], c[1]) + 0.5));
  const d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); if (Math.abs(d) < 1e-6) return;
  for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
    const u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / d; const v = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / d;
    if (u < -0.02 || v < -0.02 || u + v > 1.02) continue;
    const z = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]); const i = y * W + x; if (z <= zb[i]) continue;
    zb[i] = z; const o = 1 - u - v;
    for (let q = 0; q < 3; q++) px[i * 4 + q] = (C[ia + q] * o + C[ib + q] * u + C[ic + q] * v) * apaga;
    px[i * 4 + 3] = 255;
  }
}
/** El color de la tierra a cada hondura, de 0 (arriba) a 1 (la base). */
const TIERRA = [[0.3, [124, 92, 64]], [0.62, [96, 68, 50]], [Infinity, [64, 47, 40]]];
/** La orilla del bloque: una tira que baja de `p` hasta `q`, la base, con capas de tierra. */
function tira({ W, H, px, zb }, p, q, lado, luz) {
  const x0 = Math.max(0, Math.round(p[0] - lado)); const x1 = Math.min(W - 1, Math.round(p[0] + lado)); const alto = q[1] - p[1];
  for (let j = Math.max(0, Math.round(p[1])); j <= Math.min(H - 1, Math.round(q[1])); j++) {
    const f = (j - p[1]) / alto; const [r, g, b] = (TIERRA.find(([tope]) => f < tope) ?? TIERRA[2])[1];
    for (let c = x0; c <= x1; c++) {
      const i = j * W + c; if (q[2] <= zb[i] + 0.4) continue;
      zb[i] = q[2]; px[i * 4] = r * luz; px[i * 4 + 1] = g * luz; px[i * 4 + 2] = b * luz; px[i * 4 + 3] = 255;
    }
  }
}
/** Dos triángulos entre cuatro celdas vecinas; si falta una, el que se pueda. `i`: la celda de abajo a la derecha. */
function cuadro(im, [a, b, d, e], i, salta, w) {
  const ja = i - salta - w * salta; const jb = i - w * salta; const jd = i - salta;
  const pon = (p, q, r, ip, iq, ir) => { const hay = p && q && r; if (hay) triangulo(im, p, q, r, ip, iq, ir); return hay; };
  pon(a, b, d, ja, jb, jd) || pon(a, b, e, ja, jb, i) || pon(a, d, e, ja, jd, i);
  pon(b, e, d, jb, i, jd);
}

/** Pinta el terreno en una imagen de W × H (por `densidad`). Devuelve los colores y la profundidad de cada píxel. */
export function pinta(t, cam, pedido) {
  const { densidad, salta, apaga } = { densidad: 1, salta: 1, apaga: 1, ...pedido };
  const W = Math.round(cam.W * densidad); const H = Math.round(cam.H * densidad); const { w, h, A, P, C } = t;
  const im = { W, H, px: new Uint8ClampedArray(W * H * 4), zb: new Float32Array(W * H).fill(-1e9), C, apaga }; const n = Math.ceil(w / salta) + 1;
  const ve = (x, y, z) => { const p = cam.punto(x, y, z); return [p[0] * densidad, p[1] * densidad, p[2]]; };
  const esta = (x, y) => x >= 0 && y >= 0 && x < w && y < h && P[y * w + x];
  const adentro = (x, y) => esta(x - salta, y) && esta(x + salta, y) && esta(x, y - salta) && esta(x, y + salta);
  const luzLado = (x, y) => { const nx = (esta(x - salta, y) ? 1 : 0) - (esta(x + salta, y) ? 1 : 0); return { 1: 1.12, 0: 0.96, '-1': 0.8 }[nx] * apaga; };
  const lado = cam.k * salta * densidad * 0.95;
  const filaDe = (y) => { const fila = new Array(n); for (let x = 0, c = 0; x < w; x += salta, c++) if (esta(x, y)) fila[c] = ve(x, y, A[y * w + x]); return fila; };
  let previa = null;
  for (let y = 0; y < h; y += salta) {
    const fila = filaDe(y);
    if (previa) for (let x = salta, c = 1; x < w; x += salta, c++) cuadro(im, [previa[c - 1], previa[c], fila[c - 1], fila[c]], y * w + x, salta, w);
    for (let x = 0, c = 0; x < w; x += salta, c++) if (fila[c] && !adentro(x, y)) tira(im, fila[c], ve(x, y, -BASE), lado, luzLado(x, y));
    previa = fila;
  }
  return { W, H, px: im.px, zb: im.zb, densidad, cam };
}
/** ¿Se ve este punto o lo tapa un cerro? */
export function seVe(img, p, holgura = 2.2) { const x = Math.round(p[0] * img.densidad); const y = Math.round(p[1] * img.densidad); if (x < 0 || y < 0 || x >= img.W || y >= img.H) return false; return img.zb[y * img.W + x] <= p[2] + holgura; }
