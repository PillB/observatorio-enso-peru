// El contrato del documento público se comprueba antes de guardarlo sin recortar sus campos.
// Reutiliza el esquema que valida el robot: no se acepta una propiedad ajena ni una malla incompleta.
import contrato from '../../docs/tablero/contrato/tormentas.schema.json' with { type: 'json' };

const tipos = {
  object: (v) => v !== null && typeof v === 'object' && !Array.isArray(v),
  array: Array.isArray,
  string: (v) => typeof v === 'string',
  number: Number.isFinite,
  integer: Number.isInteger,
  boolean: (v) => typeof v === 'boolean',
  null: (v) => v === null,
};
const patrones = new Map();
function coincide(patron, texto) {
  if (!patrones.has(patron)) patrones.set(patron, new RegExp(patron));
  return patrones.get(patron).test(texto);
}
function tipoValido(permitidos, v) {
  if (!permitidos) return true;
  return Array.isArray(permitidos) ? permitidos.some((t) => tipos[t]?.(v)) : tipos[permitidos]?.(v);
}
const dentro = (n, s) => (s.minimum === undefined || n >= s.minimum) && (s.maximum === undefined || n <= s.maximum)
  && (s.exclusiveMinimum === undefined || n > s.exclusiveMinimum);
const cantidad = (n, min = 0, max = Infinity) => n >= min && n <= max;

// Se devuelve una ruta del contrato. Nunca se refleja el valor recibido ni el nombre de un campo ajeno.
function fallaPropiedad(s, k, v, ruta) {
  if (s.propertyNames && !coincide(s.propertyNames.pattern, k)) return ruta;
  const conocido = Object.hasOwn(s.properties ?? {}, k);
  const regla = conocido ? s.properties[k] : s.additionalProperties;
  if (regla === false) return ruta + ' (campo ajeno)';
  return fallaEsquema(regla, v, conocido ? ruta + '.' + k : ruta + '.*');
}

function fallaObjeto(s, v, ruta) {
  const claves = Object.keys(v);
  if (!cantidad(claves.length, s.minProperties, s.maxProperties)) return ruta;
  for (const k of s.required ?? []) if (!Object.hasOwn(v, k)) return ruta + '.' + k;
  for (const k of claves) {
    const falla = fallaPropiedad(s, k, v[k], ruta);
    if (falla) return falla;
  }
  return null;
}

function fallaLista(s, v, ruta) {
  if (!cantidad(v.length, s.minItems, s.maxItems)) return ruta;
  for (const [i, elemento] of v.entries()) {
    const falla = fallaEsquema(s.prefixItems?.[i] ?? s.items, elemento, ruta + '[' + i + ']');
    if (falla) return falla;
  }
  return null;
}
function textoValido(s, v) {
  return cantidad(v.length, s.minLength) && (!s.pattern || coincide(s.pattern, v));
}
function fallaAtomo(s, v, ruta) {
  if (Object.hasOwn(s, 'const') && s.const !== v) return ruta;
  if (s.enum && !s.enum.includes(v)) return ruta;
  if (typeof v === 'number' && !dentro(v, s)) return ruta;
  if (typeof v === 'string' && !textoValido(s, v)) return ruta;
  return null;
}

/** Subconjunto de JSON Schema usado por tablero-tormentas/1. Los tests verifican las palabras admitidas. */
function fallaEsquema(s, v, ruta) {
  if (s === undefined || s === true) return null;
  if (s === false) return ruta;
  if (s.$ref) return fallaEsquema(contrato.$defs[s.$ref.split('/').at(-1)], v, ruta);
  if (!tipoValido(s.type, v)) return ruta;
  if (s.oneOf) return s.oneOf.filter((opcion) => !fallaEsquema(opcion, v, ruta)).length === 1 ? null : ruta;
  if (Array.isArray(v)) return fallaLista(s, v, ruta);
  if (tipos.object(v)) return fallaObjeto(s, v, ruta);
  return fallaAtomo(s, v, ruta);
}

// Los pares RLE deben cubrir exactamente el recuadro. Se cuenta sin descomprimir ni reservar las celdas.
function fallaMalla(m, maximo, ruta) {
  let pares;
  try { pares = atob(m.datos); } catch { return ruta + '.datos'; }
  if (pares.length % 2) return ruta + '.datos';
  let total = 0;
  for (let i = 0; i < pares.length; i += 2) {
    const valor = pares.charCodeAt(i), n = pares.charCodeAt(i + 1);
    if (!n || (valor > maximo && valor < 254)) return ruta + '.datos';
    total += n;
  }
  return total === m.filas * m.columnas ? null : ruta + '.datos';
}

const caja = (m) => [m.norte, m.oeste, m.paso, m.filas, m.columnas].join('/');
const MINUTOS = [[30, 90], [90, 150], [150, 210], [210, 390]];
function horasVentana(v, i, horaImagen) {
  const [desde, hasta] = MINUTOS[i];
  return Date.parse(v.desde) === horaImagen + desde * 60e3 && Date.parse(v.hasta) === horaImagen + hasta * 60e3;
}
function fallaVentanas(ventanas, imagen) {
  const recuadro = caja(ventanas[0].malla);
  for (const [i, v] of ventanas.entries()) {
    const ruta = 'ventanas[' + i + ']';
    if (v.ventana !== i + 1 || caja(v.malla) !== recuadro || !horasVentana(v, i, Date.parse(imagen.hora))) return ruta;
    const falla = fallaMalla(v.malla, 100, ruta + '.malla');
    if (falla) return falla;
  }
  return null;
}

export function fallaContratoTormentas(doc) {
  const falla = fallaEsquema(contrato, doc, 'tormentas') || fallaMalla(doc.lluvia, 6, 'lluvia') || fallaVentanas(doc.ventanas, doc.imagen);
  return falla ? falla + ': incumple el contrato público.' : null;
}
