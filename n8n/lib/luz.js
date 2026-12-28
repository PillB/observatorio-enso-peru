// Cortes de luz que publica Osinergmin (Monitoreo de Interrupciones): lectura, unión con lo ya publicado y resumen.
// La fuente da una fila por lugar afectado y solo los últimos 30 días. Aquí queda una fila por corte y no se pierde lo viejo.
const COLUMNAS = ['registro', 'inicio', 'fin', 'horas', 'departamentos', 'provincias', 'lugares', 'ubigeos', 'empresa', 'motivo', 'causa',
  'detalle', 'origen', 'usuarios', 'registrado', 'repetido_de', 'retirado'];
const CAMPOS = ['Reg_cod', 'Reg_fecha', 'Fec_ini', 'Fec_fin', 'Mot_motivo', 'Mot_causa', 'Mot_detalle', 'Inst_tipo', 'Afec_usuarios', 'Sis_lugar',
  'Sis_ubigeo', 'empresa'];
/** Si faltan más cortes que esta parte de los que ya se conocían, la respuesta está incompleta y no se publica. */
const PERDIDA_MAXIMA = 0.2;
const DIAS_SIN_CORTES = 3;
/** La fuente da 30 días. Se deja uno de margen, porque el borde se mueve con la hora. */
const DIAS_SEGUROS = 29;
const HORA = 3600000;
const NOMBRES = { FALLA: 'Falla', OPERACION: 'Operación', PROGRAMADO: 'Programado', 'RECHAZO DE CARGA': 'Rechazo de carga', INTERNAS: 'Internas',
  'FENOMENOS NATURALES': 'Fenómenos naturales', TERCEROS: 'Terceros', 'OTROS SUMINISTRADORES': 'Otros suministradores', DISTRIBUCION: 'Distribución',
  TRANSMISION: 'Transmisión', GENERACION: 'Generación' };

const texto = (v) => String(v ?? '').replace(/\s+/g, ' ').trim();
/** El detalle lo escribe la empresa a mano: se quitan correos, celulares y DNI antes de publicarlo. */
const sinContacto = (t) => t.replace(/\S+@\S+/g, '[correo]').replace(/\bD\.? ?N\.? ?I(?![A-Z])\D{0,15}\d{8}\b/gi, '[documento]').replace(/(?<!\d)(?:\+?51[ .-]?)?9\d{2}[ .-]?\d{3}[ .-]?\d{3}(?!\d)/g, '[teléfono]');
/** Una celda que empieza como fórmula no debe ejecutarse al abrir el CSV en una hoja de cálculo. */
const sinFormula = (t) => t.replace(/^[=+@\-\s]+/, '');
/** Motivo, causa y origen salen de listas cerradas. Con una palabra nueva los conteos saldrían mal sin avisar: se detiene. */
function nombre(v, campo) {
  const n = NOMBRES[texto(v).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase()];
  if (!n) throw new Error(`Osinergmin usa un valor nuevo en ${campo}: «${texto(v)}»`);
  return n;
}
/** Las horas de la fuente son de Lima, que está siempre en UTC−5. */
const instante = (f) => Date.parse(`${f.replace(' ', 'T')}-05:00`);
const enLima = (ms) => new Date(ms - 5 * HORA).toISOString().slice(0, 19).replace('T', ' ');

/** «27/12/2026 20:41:45» → «2026-12-27 20:41:45». Una fecha que no existe detiene la corrida. */
function fecha(v, campo) {
  const m = /^(\d\d)\/(\d\d)\/(\d{4}) (\d\d:\d\d:\d\d)$/.exec(texto(v));
  const iso = m && `${m[3]}-${m[2]}-${m[1]} ${m[4]}`;
  if (!iso || Number.isNaN(instante(iso)) || enLima(instante(iso)) !== iso) throw new Error(`Osinergmin cambió el formato de ${campo}: «${texto(v)}»`);
  return iso;
}

const unicos = (lista) => [...new Set(lista.filter(Boolean))].sort();
const juntos = (lista) => unicos(lista).join('; ');

function duracion(inicio, fin) {
  if (!fin) return '';
  const h = (instante(fin) - instante(inicio)) / HORA;
  return h >= 0 ? String(Math.round(h * 100) / 100) : '';
}

/** Un ubigeo que termina en 0000 solo dice el departamento. En los demás, la provincia tiene que existir. */
const ubigeoConocido = (u, geo) => /^\d{6}$/.test(u) && u.slice(0, 2) in geo && (u.endsWith('0000') || u.slice(0, 4) in geo);

function comprobarFila(f, geo) {
  const faltan = CAMPOS.filter((c) => !(c in f));
  if (faltan.length) throw new Error(`Osinergmin cambió sus columnas: falta ${faltan.join(', ')}`);
  if (!/^\d{5,}$/.test(texto(f.Reg_cod))) throw new Error(`Código de registro inesperado: «${texto(f.Reg_cod)}»`);
  if (!ubigeoConocido(texto(f.Sis_ubigeo), geo)) throw new Error(`Ubigeo inesperado en ${f.Reg_cod}: «${texto(f.Sis_ubigeo)}»`);
  if (!/^\d*$/.test(texto(f.Afec_usuarios))) throw new Error(`Usuarios inesperados en ${f.Reg_cod}: «${texto(f.Afec_usuarios)}»`);
}

/** Todas las filas de un registro son el mismo corte en otro lugar: los usuarios son del corte entero y no se suman. */
function corteDe(filas, geo) {
  const [f] = filas;
  const inicio = fecha(f.Fec_ini, 'Fec_ini');
  const fin = texto(f.Fec_fin) ? fecha(f.Fec_fin, 'Fec_fin') : '';
  const ubigeos = filas.map((x) => texto(x.Sis_ubigeo));
  return {
    registro: texto(f.Reg_cod), inicio, fin, horas: duracion(inicio, fin), departamentos: juntos(ubigeos.map((u) => geo[u.slice(0, 2)])),
    provincias: juntos(ubigeos.map((u) => geo[u.slice(0, 4)])), lugares: juntos(filas.map((x) => sinFormula(texto(x.Sis_lugar)))), ubigeos: juntos(ubigeos),
    empresa: sinFormula(texto(f.empresa)), motivo: nombre(f.Mot_motivo, 'Mot_motivo'), causa: nombre(f.Mot_causa, 'Mot_causa'), detalle: sinFormula(sinContacto(texto(f.Mot_detalle))),
    origen: nombre(f.Inst_tipo, 'Inst_tipo'), usuarios: texto(f.Afec_usuarios), registrado: fecha(f.Reg_fecha, 'Reg_fecha'), repetido_de: '', retirado: 'no',
  };
}

/** Lee la respuesta de ConsultaAlerta. Falla si no es una lista, está vacía o lo más nuevo ya es viejo. */
function leerCortes(respuesta, geo, ahora) {
  const filas = respuesta && respuesta.d;
  if (!Array.isArray(filas) || !filas.length) throw new Error('Osinergmin no devolvió cortes; no se publica nada');
  filas.forEach((f) => comprobarFila(f, geo));
  const grupos = new Map();
  for (const f of filas) grupos.set(texto(f.Reg_cod), [...(grupos.get(texto(f.Reg_cod)) ?? []), f]);
  const cortes = [...grupos.values()].map((g) => corteDe(g, geo));
  const ultimo = cortes.map((c) => c.registrado).sort().at(-1);
  if (ahora - instante(ultimo) > DIAS_SIN_CORTES * 24 * HORA) throw new Error(`Osinergmin no registra cortes desde ${ultimo}; no se publica nada`);
  return cortes;
}

const celda = (v) => (/[",\n\r]/.test(v) ? `"${v.replaceAll('"', '""')}"` : v);
const escribirCsv = (filas) => `${[COLUMNAS, ...filas.map((f) => COLUMNAS.map((c) => f[c]))].map((l) => l.map(celda).join(',')).join('\n')}\n`;

/** El CSV ya publicado. Si sus columnas no son las esperadas se detiene, para no borrar la historia. */
function leerCsv(csv) {
  if (!csv) return [];
  const filas = [[]];
  for (const m of csv.matchAll(/(?:"((?:[^"]|"")*)"|([^",\n]*))(,|\n|$)/g)) {
    if (m.index === csv.length) break;
    filas.at(-1).push(m[1] === undefined ? m[2] : m[1].replaceAll('""', '"'));
    if (m[3] === '\n') filas.push([]);
  }
  const [cabecera, ...resto] = filas.filter((f) => f.length);
  if (cabecera.join() !== COLUMNAS.join() || resto.some((f) => f.length !== COLUMNAS.length)) throw new Error('El CSV publicado no tiene las columnas esperadas; no se publica nada');
  return resto.map((f) => Object.fromEntries(COLUMNAS.map((c, i) => [c, f[i]])));
}

/** Dos registros con la misma empresa, inicio, usuarios y lugares son el mismo corte anotado dos veces: se señalan, no se borran. Se cuenta el que trae la hora de fin y, si no decide, el de código menor. */
function marcarRepetidos(filas) {
  const vistos = new Map();
  return [...filas].sort((a, b) => Number(!a.fin) - Number(!b.fin) || Number(a.registro) - Number(b.registro)).map((f) => {
    if (f.retirado === 'si') return { ...f, repetido_de: '' };
    const clave = JSON.stringify([f.empresa, f.inicio, f.usuarios, f.lugares, f.ubigeos]);
    if (!vistos.has(clave)) vistos.set(clave, f.registro);
    return { ...f, repetido_de: vistos.get(clave) === f.registro ? '' : vistos.get(clave) };
  });
}

const masNuevo = (a, b) => b.inicio.localeCompare(a.inicio) || Number(b.registro) - Number(a.registro);

/**
 * Une lo publicado con lo que da hoy la fuente. Lo que salió de los 30 días se conserva. Lo que sigue en esos días y ya no
 * viene, la empresa lo retiró: queda con «retirado». Los días se cuentan desde ahora y no desde la respuesta: así una
 * fecha mal escrita no los alarga y una respuesta recortada no los encoge.
 */
function unir(previas, actuales, ahora) {
  const hoy = new Set(actuales.map((c) => c.registro));
  const desde = enLima(ahora - DIAS_SEGUROS * 24 * HORA);
  const enVentana = previas.filter((f) => f.inicio > desde && f.retirado === 'no');
  const perdidas = enVentana.filter((f) => !hoy.has(f.registro));
  if (perdidas.length > enVentana.length * PERDIDA_MAXIMA) throw new Error(`Faltan ${perdidas.length} de ${enVentana.length} cortes ya conocidos: la respuesta parece incompleta y no se publica`);
  const retirados = new Set(perdidas.map((f) => f.registro));
  const viejas = previas.filter((f) => !hoy.has(f.registro)).map((f) => (retirados.has(f.registro) ? { ...f, retirado: 'si' } : f));
  return marcarRepetidos([...viejas, ...actuales]).sort(masNuevo);
}

/** Lo que pasó en las últimas 24 horas y qué cambió. Los repetidos y los retirados no se cuentan. */
function resumir(filas, previas, ahora) {
  const antes = new Map(previas.map((f) => [f.registro, escribirCsv([f])]));
  const validas = filas.filter((f) => !f.repetido_de && f.retirado === 'no');
  const edad = (f) => ahora - instante(f.inicio);
  const dia = validas.filter((f) => edad(f) >= 0 && edad(f) <= 24 * HORA);
  const cuenta = (causa) => dia.filter((f) => f.causa === causa).length;
  return {
    total: filas.length, nuevos: filas.filter((f) => !antes.has(f.registro)).length,
    actualizados: filas.filter((f) => antes.has(f.registro) && antes.get(f.registro) !== escribirCsv([f])).length,
    repetidos: filas.filter((f) => f.repetido_de).length, retirados: filas.filter((f) => f.retirado === 'si').length,
    ultimo_inicio: filas[0].inicio, ultimo_registrado: filas.map((f) => f.registrado).sort().at(-1),
    ultimas_24_horas: { cortes: dia.length, por_fenomenos_naturales: cuenta('Fenómenos naturales'), sin_hora_de_fin: dia.filter((f) => !f.fin).map((f) => f.registro) },
  };
}

/** Lo que hay en la rama de datos. Si la rama no existe se crea al final; cualquier otra respuesta de GitHub detiene la corrida. */
function leerPublicado(rama, csv) {
  if (rama.statusCode === 404) return { nueva: true, anterior: '', parents: [], base: {} };
  for (const r of [rama, csv]) if (r.statusCode !== 200) throw new Error(`GitHub respondió ${r.statusCode} al leer lo publicado; no se publica nada`);
  const anterior = String(csv.data ?? csv.body ?? '');
  if (!anterior) throw new Error('El CSV publicado llegó vacío; no se publica nada');
  const { sha, commit } = rama.body.commit;
  return { nueva: false, anterior, parents: [sha], base: { base_tree: commit.tree.sha } };
}

// @export
if (typeof module !== 'undefined') module.exports = { COLUMNAS, leerCortes, leerCsv, escribirCsv, unir, resumir, leerPublicado, sinContacto };
