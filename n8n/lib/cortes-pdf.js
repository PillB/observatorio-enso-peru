// Texto con su posición, tomado de la ficha PDF de la Sunass, sin bibliotecas: el nodo Code de n8n no permite importar
// zlib ni pdf.js. Sirve para estas fichas (texto simple, comprimido con Flate), no para cualquier PDF.
// La descompresión sigue la RFC 1951.

const BASE_LARGO = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
const EXTRA_LARGO = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const BASE_LEJOS = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const ORDEN = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];

function lectorDeBits(b, inicio) {
  let pos = inicio, bufer = 0, hay = 0;
  const bits = (n) => {
    while (hay < n) {
      if (pos >= b.length) throw new Error('la ficha PDF llegó cortada');
      bufer |= b[pos++] << hay; hay += 8;
    }
    const v = bufer & ((1 << n) - 1);
    bufer >>>= n; hay -= n;
    return v;
  };
  const crudo = () => { bufer = 0; hay = 0; const n = b[pos] | (b[pos + 1] << 8); pos += 4 + n; return b.subarray(pos - n, pos); };
  return { bits, crudo };
}

function tablaHuffman(largos) {
  const cuenta = new Array(16).fill(0), inicio = new Array(16).fill(0), simbolos = [];
  largos.forEach((l) => { cuenta[l]++; });
  cuenta[0] = 0;
  for (let i = 1; i < 16; i++) inicio[i] = inicio[i - 1] + cuenta[i - 1];
  largos.forEach((l, s) => { if (l) simbolos[inicio[l]++] = s; });
  return { cuenta, simbolos };
}

function simbolo(lector, { cuenta, simbolos }) {
  let codigo = 0, primero = 0, indice = 0;
  for (let l = 1; l < 16; l++) {
    codigo |= lector.bits(1);
    if (codigo - cuenta[l] < primero) return simbolos[indice + (codigo - primero)];
    indice += cuenta[l]; primero = (primero + cuenta[l]) << 1; codigo <<= 1;
  }
  throw new Error('la ficha PDF está dañada');
}

function repetir(lector, s, largos) {
  if (s === 16) return new Array(3 + lector.bits(2)).fill(largos.at(-1));
  return new Array(s === 17 ? 3 + lector.bits(3) : 11 + lector.bits(7)).fill(0);
}

function tablasDinamicas(lector) {
  const [nl, nd, nc] = [lector.bits(5) + 257, lector.bits(5) + 1, lector.bits(4) + 4];
  const previos = new Array(19).fill(0);
  for (let i = 0; i < nc; i++) previos[ORDEN[i]] = lector.bits(3);
  const t = tablaHuffman(previos), largos = [];
  while (largos.length < nl + nd) {
    const s = simbolo(lector, t);
    largos.push(...(s < 16 ? [s] : repetir(lector, s, largos)));
  }
  return [tablaHuffman(largos.slice(0, nl)), tablaHuffman(largos.slice(nl, nl + nd))];
}

const FIJAS = () => [tablaHuffman(Array.from({ length: 288 }, (_, i) => (i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8))), tablaHuffman(new Array(30).fill(5))];

function bloque(lector, [literales, lejos], salida) {
  for (let s = simbolo(lector, literales); s !== 256; s = simbolo(lector, literales)) {
    if (s < 256) { salida.push(s); continue; }
    const largo = BASE_LARGO[s - 257] + lector.bits(EXTRA_LARGO[s - 257]);
    const d = simbolo(lector, lejos);
    const atras = BASE_LEJOS[d] + lector.bits(d < 4 ? 0 : (d >> 1) - 1);
    for (let i = 0; i < largo; i++) salida.push(salida[salida.length - atras]);
  }
}

/** Descomprime un flujo zlib (dos bytes de cabecera y Deflate). */
function descomprimir(bytes) {
  const lector = lectorDeBits(bytes, 2), salida = [];
  for (let ultimo = 0; !ultimo;) {
    ultimo = lector.bits(1);
    const tipo = lector.bits(2);
    if (tipo === 0) salida.push(...lector.crudo());
    else bloque(lector, tipo === 1 ? FIJAS() : tablasDinamicas(lector), salida);
  }
  return salida;
}

// De la página de códigos 1252 solo hace falta lo que difiere de Latin-1.
const CP1252 = { 0x80: '€', 0x85: '…', 0x91: '‘', 0x92: '’', 0x93: '“', 0x94: '”', 0x95: '•', 0x96: '–', 0x97: '—' };
const letra = (n) => CP1252[n] ?? String.fromCharCode(n);
const cadena = (s) => s.replace(/\\(?:([0-7]{1,3})|([\s\S]))/g, (_, o, c) => (o ? letra(parseInt(o, 8)) : { n: '\n', r: '', t: ' ' }[c] ?? c));

const TEXTO = /\/(F\d+) [\d.]+ Tf|1 0 0 1 ([\d.-]+) ([\d.-]+) Tm|\[((?:\((?:\\[\s\S]|[^\\)])*\)|[^\]()])*)\]TJ|\(((?:\\[\s\S]|[^\\)])*)\)Tj/g;
const deArreglo = (s) => [...s.matchAll(/\(((?:\\[\s\S]|[^\\)])*)\)/g)].map((m) => m[1]).join('');

function trozos(contenido, pagina) {
  const r = []; let fuente = '', x = 0, y = 0;
  for (const m of contenido.matchAll(TEXTO)) {
    if (m[1]) fuente = m[1];
    else if (m[2]) { x = +m[2]; y = +m[3]; }
    else r.push({ pagina, fuente, x, y, texto: cadena(m[0].endsWith('TJ') ? deArreglo(m[0]) : m[5]) });
  }
  return r;
}

/** Los trozos de texto de la ficha en el orden en que se escribieron: página, fuente, posición y texto. */
function textoConPosicion(bytes) {
  const crudo = Array.from(bytes, (n) => String.fromCharCode(n)).join('');
  if (!crudo.startsWith('%PDF')) throw new Error('la Sunass no devolvió un PDF');
  const partes = [...crudo.matchAll(/<<([^>]*)>>\s*stream\r?\n/g)].filter((m) => m[1].includes('/FlateDecode') && !m[1].includes('/Image'));
  const paginas = partes.map((m) => descomprimir(bytes.subarray(m.index + m[0].length)).map(letra).join('')).filter((c) => c.includes(' Tm'));
  return paginas.flatMap(trozos);
}

// @export
module.exports = { descomprimir, textoConPosicion };
