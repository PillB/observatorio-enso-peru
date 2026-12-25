// Las mallas del documento `tablero-tormentas/1`: descomprimir, consultar un punto y pintar. Sin red ni página.
// El formato lo arma python/enso/tormentas/documento.py: pares (valor, repeticiones) por filas, de norte a sur, en base64.

/** Valores que no son una lluvia ni una probabilidad: el satélite no vio, y fuera del Perú, donde no se pronostica. */
export const SIN_DATO = 255, FUERA = 254;

/** Las celdas de una malla. Falla si no trae las que dice: una malla corta pintaría la lluvia en otro lugar. */
export function descomprime({ datos, filas, columnas }) {
  const pares = Uint8Array.from(atob(datos), (c) => c.charCodeAt(0));
  const celdas = new Uint8Array(filas * columnas);
  let n = 0;
  for (let i = 0; i + 1 < pares.length; i += 2) {
    const sigue = n + pares[i + 1];
    celdas.fill(pares[i], n, sigue);
    n = sigue;
  }
  if (n !== celdas.length) throw new Error(`la malla trae ${n} celdas y se esperaban ${celdas.length}`);
  return celdas;
}

/** El valor de la celda que contiene un punto, o null si cae fuera de la malla. */
export function valorEn(malla, celdas, lat, lon) {
  const f = Math.floor((malla.norte - lat) / malla.paso), c = Math.floor((lon - malla.oeste) / malla.paso);
  return f >= 0 && f < malla.filas && c >= 0 && c < malla.columnas ? celdas[f * malla.columnas + c] : null;
}

/** Bandas de probabilidad (desde, color) y de lluvia (clase del documento, color). Lo medido va en azul y lo proyectado en
 * magenta. Amarillo, naranja y rojo no se usan: son de los avisos del SENAMHI. */
export const BANDAS = [[10, '#f1d3e4'], [20, '#df9cc4'], [40, '#c2559a'], [60, '#94106a'], [80, '#4d0036']];
export const LLUVIA = [[1, '#b7d6ee'], [2, '#8fbfe3'], [3, '#4d8fcc'], [4, '#2f5fae'], [5, '#3b2f8f'], [6, '#1d0f3f']];
export const TRAMA = '#9aa6b4'; // sin dato

const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));

/** RGBA de cada valor posible (0 a 255); lo que no llega a la primera banda es transparente. */
export function paleta(bandas) {
  const tabla = new Uint8ClampedArray(256 * 4);
  for (let v = 0; v < FUERA; v += 1) {
    const b = bandas.filter(([desde]) => v >= desde).at(-1);
    if (b) tabla.set([...rgb(b[1]), 215], v * 4);
  }
  tabla.set([...rgb(TRAMA), 150], SIN_DATO * 4);
  return tabla;
}

/**
 * El borde de lo que llega a `desde`, como trazo SVG en celdas (x al este, y al sur): los lados entre una celda que llega y una
 * que no. Los colores van por bandas; esta línea va justo en el porcentaje que la persona eligió.
 */
export function contorno(celdas, { filas, columnas }, desde) {
  const llega = (f, c) => f >= 0 && f < filas && c >= 0 && c < columnas && celdas[f * columnas + c] >= desde && celdas[f * columnas + c] < FUERA;
  const tramos = (largo, ancho, hay, pinta_) => {
    const salen = [];
    for (let i = 0; i <= ancho; i += 1) {
      for (let j = 0, inicio = -1; j <= largo; j += 1) {
        const es = j < largo && hay(i, j);
        if (es && inicio < 0) inicio = j;
        if (!es && inicio >= 0) { salen.push(pinta_(i, inicio, j - inicio)); inicio = -1; }
      }
    }
    return salen;
  };
  return [...tramos(columnas, filas, (f, c) => llega(f - 1, c) !== llega(f, c), (f, c, n) => `M${c} ${f}h${n}`),
    ...tramos(filas, columnas, (c, f) => llega(f, c - 1) !== llega(f, c), (c, f, n) => `M${c} ${f}v${n}`)].join('');
}

/** Los píxeles RGBA de una malla. */
export function pinta(celdas, bandas) {
  const tabla = paleta(bandas), px = new Uint8ClampedArray(celdas.length * 4);
  for (let i = 0; i < celdas.length; i += 1) px.set(tabla.subarray(celdas[i] * 4, celdas[i] * 4 + 4), i * 4);
  return px;
}
