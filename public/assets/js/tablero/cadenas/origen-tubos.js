// El dibujo de la máquina: cada toma es un tubo de vidrio tan ancho como lo que suele mandar, lleno hasta lo que mandó. Todos entran en uno, el que va a
// Lima. Solo geometría: recibe medidas en píxeles y devuelve trazos. El mismo tubo va de izquierda a derecha o, en un teléfono, de lado y hacia abajo.

const PASOS = 22;
const n1 = (v) => (Math.round(v * 10) / 10).toString();
const punto = ([x, y]) => `${n1(x)} ${n1(y)}`;

/** Una curva que sale y llega horizontal, en puntos con su normal hacia abajo. */
export function curva([x0, y0], [x1, y1]) {
  const medio = (x0 + x1) / 2, dy = y1 - y0;
  return Array.from({ length: PASOS + 1 }, (_, k) => {
    const t = k / PASOS, u = 1 - t, x = u ** 3 * x0 + 3 * u * u * t * medio + 3 * u * t * t * medio + t ** 3 * x1, y = y0 + dy * (3 * u * t * t + t ** 3);
    return conNormal([x, y], [3 * u * u * (medio - x0) + 3 * t * t * (x1 - medio), 6 * u * t * dy]);
  });
}
const conNormal = (p, [dx, dy]) => { const l = Math.hypot(dx, dy) || 1; return { p, normal: [-dy / l, dx / l] }; };
/** De lado y, tras un codo de radio ``r``, hacia abajo. */
export function codo([x0, y0], [x1, y1], r) {
  const arco = Array.from({ length: PASOS + 1 }, (_, k) => { const a = (Math.PI / 2) * (k / PASOS); return conNormal([x1 - r + r * Math.sin(a), y0 + r - r * Math.cos(a)], [Math.cos(a), Math.sin(a)]); });
  return [conNormal([x0, y0], [1, 0]), ...arco, conNormal([x1, y1], [0, 1])];
}

/** Una franja a lo largo de la línea, entre dos distancias a su centro. Hacia abajo (o a la izquierda, tras el codo) es positivo. */
export function franja(linea, desde, hasta) {
  const a = (d) => ({ p: [x, y], normal: [nx, ny] }) => punto([x + nx * d, y + ny * d]);
  return `M${linea.map(a(desde)).join('L')}L${[...linea].reverse().map(a(hasta)).join('L')}Z`;
}
const orilla = (linea, d) => `M${linea.map(({ p: [x, y], normal: [nx, ny] }) => punto([x + nx * d, y + ny * d])).join('L')}`;

/** Un tubo sobre su línea: el vidrio, lo que trae, lo que pasa de lo usual, la raya de lo usual y el brillo del vidrio. ``k``: píxeles por tonelada. */
export function tubo(linea, { hay, usual }, k) {
  const ancho = Math.max(hay ?? 0, usual ?? 0) * k, piso = ancho / 2, nivel = (t) => piso - t * k, pasa = usual !== null && hay > usual;
  return {
    ancho,
    vidrio: franja(linea, -piso, piso),
    lleno: hay > 0 ? franja(linea, nivel(pasa ? usual : hay), piso) : '',
    demas: pasa ? franja(linea, -piso, nivel(usual)) : '',
    raya: pasa && usual > 0 ? orilla(linea, nivel(usual)) : '',
    brillo: hay * k > 9 ? orilla(linea, nivel(hay) + Math.min(5, hay * k * 0.22)) : '',
  };
}

// --- La compuerta ---------------------------------------------------------------------------------------------------------

/** El punto a ``d`` píxeles del comienzo de la línea, con su normal: va derecha en un tubo echado y en uno que baja. */
function aLos(linea, d) {
  let va = 0;
  for (let k = 1; k < linea.length; k += 1) {
    const [a, b] = [linea[k - 1], linea[k]], l = Math.hypot(b.p[0] - a.p[0], b.p[1] - a.p[1]), t = (d - va) / (l || 1);
    if (t <= 1) return { p: [0, 1].map((e) => a.p[e] + (b.p[e] - a.p[e]) * t), normal: a.normal };
    va += l;
  }
  return linea.at(-1);
}
const LEJOS = 24, PLACA = 7, SALE = 3;
/** Cierra, desde abajo, la parte del tubo que hoy tiene su vía cortada: con la mitad de la carga en otro camino, media compuerta. ``senal``: su centro. */
function compuerta(linea, ancho, parte) {
  if (!parte) return null;
  const { p: [x, y], normal: [nx, ny] } = aLos(linea, LEJOS), piso = ancho / 2 + SALE, techo = piso - (ancho * parte + 2 * SALE), m = PLACA / 2;
  const esquina = (n, t) => punto([x + nx * n + ny * t, y + ny * n - nx * t]), medio = (piso + techo) / 2;
  return { placa: `M${esquina(piso, -m)}L${esquina(piso, m)}L${esquina(techo, m)}L${esquina(techo, -m)}Z`, senal: [x + nx * medio, y + ny * medio] };
}
const conCompuerta = (linea, x, k) => { const t = tubo(linea, x, k); return { ...t, compuerta: compuerta(linea, t.ancho, x.cerrada ?? 0) }; };

/** Dónde llega cada tubo a la boca común, uno al lado del otro y en el orden de las filas: así ninguno cruza a otro. */
function llegadas(anchos, desde) {
  let c = desde;
  return anchos.map((w) => { c += w; return c - w / 2; });
}
const suma = (l) => l.reduce((s, v) => s + v, 0);
const anchoDe = (k) => ({ hay, usual }) => Math.max(hay ?? 0, usual ?? 0) * k;
const recta = (a, b, rumbo) => [conNormal(a, rumbo), conNormal(b, rumbo)];
const ANILLO = 10;
/** El aro por donde entra: se ve aunque esa semana no haya mandado nada. */
const conBoca = (x, y) => ({ ...x, boca: { x: -3, y: y - x.ancho / 2 - 3, ancho: 5, alto: x.ancho + 6 } });
/** Del punto de un lugar en el mapa a su fila. */
export const guia = (desde, hasta) => `M${punto(desde)}C${punto([(desde[0] + hasta[0]) / 2, desde[1]])} ${punto([(desde[0] + hasta[0]) / 2, hasta[1]])} ${punto(hasta)}`;

/** Por dónde va el letrero de lo que falta: por el medio de lo vacío, y dobla con el tubo para no salirse. Más angosto que una letra, no va. */
const LETRA = 22;
const letrero = (linea, { hay, usual, falta, cerrada }, k) => (falta * k < LETRA ? null : { linea: orilla(linea, (-hay * k) / 2), desde: cerrada ? LEJOS + 14 : 12 });
const echado = (linea, x, y, k) => ({ ...conBoca(conCompuerta(linea, x, k), y), letrero: letrero(linea, x, k) });
/** Cuánto de la cifra de Lima cabe dentro de lo lleno: toda, sin lo usual (la fila lo dice) o nada, y entonces va debajo del tronco. */
const CABEN = [[80, ''], [56, 'corta']];
export const cifraEn = (alto) => CABEN.find(([desde]) => alto >= desde)?.[1] ?? 'fuera';
/** De izquierda a derecha. ``en``: a qué altura está cada fila; ``boca``: dónde se juntan; ``k``: píxeles por tonelada; ``libre``: lo que ya está ocupado
 *  arriba del tronco. ``entra``: el hueco del tronco donde va la cifra. */
export function echados(corte, { ancho, alto, en, k, boca, libre = 0 }) {
  const anchos = corte.tomas.map(anchoDe(k)), junto = suma(anchos), centro = Math.max(alto / 2, libre + junto / 2), a = llegadas(anchos, centro - junto / 2), total = anchoDe(k)(corte), lleno = Math.min(corte.hay ?? 0, corte.usual ?? corte.hay ?? 0) * k;
  return {
    ancho, alto,
    tomas: corte.tomas.map((x, i) => echado(curva([0, en[i]], [boca, a[i]]), x, en[i], k)),
    anillo: { x: boca - 2, y: centro - junto / 2 - 4, ancho: ANILLO, alto: junto + 8 },
    tronco: tubo(recta([boca + ANILLO - 2, centro], [ancho, centro], [1, 0]), corte, k),
    entra: { 'tronco-x': ancho - boca - ANILLO, 'tronco-y': centro + total / 2 - lleno, 'tronco-alto': lleno },
  };
}

/** En un teléfono entran de lado y bajan juntos por la derecha: la primera fila queda más afuera. ``baja``: lo que sigue el tronco tras la última. */
export function bajando(corte, { ancho, alto, en, k, baja }) {
  const anchos = corte.tomas.map(anchoDe(k)), junto = suma(anchos), a = llegadas(anchos, 1).map((c) => ancho - c), x = ancho - 1 - junto / 2, fin = alto - baja;
  return {
    ancho, alto,
    tomas: corte.tomas.map((t, i) => conBoca(conCompuerta(codo([0, en[i]], [a[i], fin], Math.max(6, anchos[i] / 2 + 4)), t, k), en[i])),
    anillo: { x: ancho - 1 - junto - 4, y: fin - 2, ancho: junto + 5, alto: ANILLO },
    tronco: tubo(recta([x, fin + ANILLO - 2], [x, alto], [0, 1]), corte, k),
  };
}
