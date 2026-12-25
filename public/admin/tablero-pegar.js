// Pegar el catálogo de sedes desde Excel: entender la tabla, unir columnas por nombre y decir qué cambia. Sin pantalla.
import { camposEditables, fallasDeCampos, reglasDeRegistro, TIPOS } from './tablero-campos.js';
import { ahoraZ, numeroDe } from './tablero-piezas.js';

export const MAX_FILAS = 500;

/** Una tabla copiada de Excel (tabuladores) o un CSV (comas o punto y coma), con comillas. Las filas vacías no cuentan. */
export function leerTabla(texto) {
  const s = texto.replace(/^\ufeff/, '');
  const titulo = s.split(/\r?\n/, 1)[0];
  const sep = ['\t', ';', ','].find((x) => titulo.includes(x)) || '\t';
  const filas = [[]];
  // Celda entre comillas (con "" adentro) o suelta, y lo que la termina: separador, salto de línea o fin.
  const re = new RegExp(`(?:"((?:[^"]|"")*)"|([^${sep}\\r\\n]*))(${sep}|\\r?\\n|$)`, 'gy');
  for (let m = re.exec(s); m && (m[0] !== '' || re.lastIndex < s.length); m = re.exec(s)) {
    filas.at(-1).push((m[1] !== undefined ? m[1].replaceAll('""', '"') : m[2]).trim());
    if (m[3] !== sep && m[3] !== '') filas.push([]);
  }
  return filas.filter((f) => f.some((c) => c !== ''));
}

export const llano = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]/g, '');

/** ¿Está en `texto` cada palabra de lo buscado? Sin mayúsculas, acentos ni signos. */
export function coincide(texto, buscado) {
  const t = llano(texto);
  return buscado.split(/\s+/).every((p) => t.includes(llano(p)));
}

const OTROS_NOMBRES = {
  sede: ['codigo', 'cod', 'codigosede', 'codigoagencia', 'codigodesede', 'codigodeagencia'], nombre: ['agencia', 'nombresede', 'nombreagencia', 'nombredelasede'],
  clase: ['tipo'], ubigeo: ['codigoubigeo', 'distritoubigeo'], lat: ['latitud', 'coordenadalatitud'], lon: ['long', 'lng', 'longitud', 'coordenadalongitud'],
  clientesDia: ['clientesdiarios', 'clientespordia'], respaldo: ['sederespaldo', 'agenciarespaldo', 'agenciaderespaldo'], nota: ['observacion', 'observaciones'],
};

/** Las columnas del catálogo; las del umbral de río, una por dato («umbralRio.estacion»). La hora la pone el envío. */
export const COLUMNAS = camposEditables('sede').filter((c) => c.id !== 'corte')
  .flatMap((c) => (c.campos ? c.campos.map((x) => ({ ...x, ruta: `${c.id}.${x.id}` })) : [{ ...c, ruta: c.id }]));

const nombresDe = (c) => new Set([llano(c.ruta), llano(c.etiqueta), ...(OTROS_NOMBRES[c.ruta] || [])]);

/** Qué campo es cada columna, por su nombre y nunca por su posición. */
export function reconocer(titulos) {
  const usados = new Set();
  const campos = titulos.map((t) => {
    const c = COLUMNAS.find((x) => !usados.has(x.ruta) && nombresDe(x).has(llano(t)));
    if (c) usados.add(c.ruta);
    return c || null;
  });
  return { campos, ignoradas: titulos.filter((t, i) => !campos[i] && t), faltan: COLUMNAS.filter((c) => ['sede', 'nombre', 'clase', 'ubigeo', 'lat', 'lon'].includes(c.ruta) && !usados.has(c.ruta)).map((c) => c.etiqueta) };
}

// --- De la celda al valor --------------------------------------------------------------------------------------------

const SI = new Set(['si', '1', 'true', 'verdadero', 'x', 'activa']), NO = new Set(['no', '0', 'false', 'falso', 'inactiva']);

const CELDA = {
  numero: numeroDe,
  entero: numeroDe,
  codigo: (s) => s.toUpperCase(),
  sede: (s) => s.toUpperCase(),
  ubigeo: (s) => (/^\d{5}$/.test(s) ? `0${s}` : s), // Excel borra el cero inicial
  booleano: (s) => (SI.has(llano(s)) ? true : NO.has(llano(s)) ? false : s),
  opcion: (s, c) => c.opciones.find((o) => llano(o.id) === llano(s) || llano(o.etiqueta) === llano(s))?.id ?? s,
};

/** El apóstrofo que pone el CSV exportado para que una nota no sea una fórmula se quita al volver. */
const sinApostrofo = (s) => (/^'+[=+\-@]/.test(s) ? s.slice(1) : s);

function valorDe(c, celda) {
  if (celda === '') return c.tipo === 'booleano' ? undefined : c.nulo || c.tipo !== 'texto' ? null : '';
  return CELDA[c.tipo] ? CELDA[c.tipo](celda, c) : sinApostrofo(celda);
}

const ponEn = (r, ruta, v) => {
  const [a, b] = ruta.split('.');
  if (b) r[a] = { ...(r[a] || {}), [b]: v };
  else r[a] = v;
};

const VACIA = { nota: '', clientesDia: null, respaldo: null, activa: true, umbralRio: null };
const conDato = (v) => ![null, '', undefined].includes(v);

/** El umbral con lo pegado encima. Estación y caudales vacíos no son un umbral a medias: es que no hay. */
function umbralDe(base, pegado) {
  if (!pegado) return base;
  const u = { confirmadoPor: null, ...base, ...pegado, unidad: 'm3/s' };
  return [u.estacion, u.caudalAlerta, u.caudalDesborde, pegado.confirmadoPor].some(conDato) ? u : null;
}

function registroDe(campos, celdas, vigentes) {
  const suelto = {};
  campos.forEach((c, i) => {
    const v = c ? valorDe(c, celdas[i] ?? '') : undefined;
    if (v !== undefined) ponEn(suelto, c.ruta, v); // «Activa» vacía no dice nada: queda como estaba
  });
  const antes = vigentes.get(suelto.sede);
  const { tipo: _t, id: _i, rev = 0, autor: _a, corte: _c, ...base } = antes || VACIA; // una columna que no vino conserva lo guardado
  return { antes, rev, registro: { ...base, ...suelto, umbralRio: umbralDe(base.umbralRio, suelto.umbralRio), corte: ahoraZ() } };
}

// --- Revisar -----------------------------------------------------------------------------------------------------------

const campoDe = (id) => TIPOS.sede.campos.find((c) => c.id === id);
const cabe = (id, v) => typeof v === 'number' && v >= campoDe(id).min && v <= campoDe(id).max;

/** Latitud y longitud intercambiadas: cada una cabe en el rango de la otra y no en el suyo. */
export const alReves = (r) => !cabe('lat', r.lat) && !cabe('lon', r.lon) && cabe('lat', r.lon) && cabe('lon', r.lat);

/** Si el punto cae fuera de la caja de su distrito. Avisa, no bloquea: los límites y las direcciones tienen errores. */
export function fueraDeDistrito(r, cajas) {
  const b = cajas?.[r.ubigeo];
  if (!b || !cabe('lat', r.lat) || !cabe('lon', r.lon)) return false;
  const x = r.lon * 1000, y = r.lat * 1000;
  return x < b[0] - 1 || x > b[2] + 1 || y < b[1] - 1 || y > b[3] + 1;
}

function fallasDeSede(r, { distritos, codigos, vistas }) {
  if (alReves(r)) return [{ campo: 'lat', mensaje: 'La latitud y la longitud parecen intercambiadas: cambie los títulos de esas dos columnas.' }];
  const estructura = fallasDeCampos(camposEditables('sede'), r);
  const fallas = estructura.length ? estructura : reglasDeRegistro('sede', r);
  if (vistas.has(r.sede)) fallas.push({ campo: 'sede', mensaje: 'Este código está dos veces en lo que pegó.' });
  if (distritos && /^\d{6}$/.test(r.ubigeo) && !Object.hasOwn(distritos, r.ubigeo)) fallas.push({ campo: 'ubigeo', mensaje: 'Ese distrito no existe en la lista del INEI.' });
  if (r.respaldo && !codigos.has(r.respaldo)) fallas.push({ campo: 'respaldo', mensaje: 'Esa sede no está en el catálogo ni en lo que pegó.' });
  return fallas;
}

const igual = (c, a, b) => JSON.stringify(enOrden(c, a) ?? null) === JSON.stringify(enOrden(c, b) ?? null);
const enOrden = (c, v) => {
  if (c.campos && v) return c.campos.map((x) => v[x.id]);
  return c.tipo === 'varias' && v ? c.opciones.map((o) => o.id).filter((o) => v.includes(o)) : v;
};
/** Los campos que no dicen lo mismo. La hora del dato no cuenta: cambia en cada envío. */
export const distintos = (tipo, a, b) => camposEditables(tipo).filter((c) => c.id !== 'corte' && !igual(c, a[c.id], b[c.id]));

/**
 * Lo pegado contra lo guardado. No guarda nada.
 * → {error} o {filas: [{linea, registro, rev, fallas, aviso, que: 'error'|'nueva'|'cambia'|'igual', cambios}], ignoradas}
 */
export function revisar(texto, { vigentes, distritos = null, cajas = null }) {
  const [titulos, ...resto] = leerTabla(texto);
  if (!titulos || !resto.length) return { error: 'Pegue la tabla con su fila de títulos y al menos una sede.' };
  if (resto.length > MAX_FILAS) return { error: `Pegó ${resto.length} sedes. Pegue hasta ${MAX_FILAS} por vez.` };
  const { campos, ignoradas, faltan } = reconocer(titulos);
  if (!campos.some((c) => c?.ruta === 'sede')) return { error: 'No se reconoce la columna del código. La primera fila debe llevar los títulos; póngale «Sede» o «Código» a esa columna.' };
  const por = new Map(vigentes.map((s) => [s.sede, s]));
  const leidas = resto.map((celdas) => registroDe(campos, celdas, por));
  if (faltan.length && leidas.some((x) => !x.antes)) return { error: `Hay sedes nuevas y faltan columnas: ${faltan.join(', ')}.` };
  const codigos = new Set([...por.keys(), ...leidas.map((x) => x.registro.sede)]);
  const vistas = new Set();
  const filas = leidas.map(({ antes, rev, registro }, i) => {
    const fallas = fallasDeSede(registro, { distritos, codigos, vistas });
    vistas.add(registro.sede);
    const cambios = antes ? distintos('sede', antes, registro) : [];
    const que = fallas.length ? 'error' : !antes ? 'nueva' : cambios.length ? 'cambia' : 'igual';
    return { linea: i + 2, registro, antes, rev, fallas, cambios, que, aviso: fueraDeDistrito(registro, cajas) ? 'El punto cae fuera del distrito declarado. Revise las coordenadas o el UBIGEO.' : null };
  });
  return { filas, ignoradas };
}
