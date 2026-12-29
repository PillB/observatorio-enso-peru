// Motor de contraste: arma los casos de las ocho reglas (reglas.js) a partir de los documentos externo e interno, los
// ordena por lo que más pesa y agrupa los repetidos. Corre en el navegador: los datos internos no salen de la sesión.
import { afueraDe, indicadores, rangoPara, soloInternoDeEjemplo } from './afuera.js';
import { esSuprimido, evaluar } from './reglas.js';
import { hace, horasDesde } from './tiempo.js';

/** Desde cuántas alertas iguales de un departamento se muestra una sola línea que se abre. */
export const AGRUPA_DESDE = 3;
const ORDEN = { no_cuadra: 0, falta_dato: 1, cuadra: 2 };
export const COLOR = ['sin aviso', 'amarillo', 'naranja', 'rojo'];
const CERRADAS = ['cerrada', 'no_aperturo'];

// --- Palabras -----------------------------------------------------------------------------------------------------

export const ESTADO = { abierta: 'Abierta', restringida: 'Atiende con restricciones', cerrada: 'Cerrada', no_aperturo: 'No abrió' };
export const CAUSA = {
  agua: 'agua', energia: 'energía', comunicaciones: 'comunicaciones', acceso: 'acceso', sanitario: 'riesgo sanitario',
  seguridad: 'seguridad', personal: 'personal', estructura: 'estructura', efectivo: 'efectivo', otra: 'otra causa',
};
export const ACCESO = { libre: 'Acceso libre', parcial: 'Acceso parcial', isla: 'No se puede abrir: zona inaccesible', sin_dato: 'Acceso sin revisar' };
export const INSPECCION = { conforme: 'Inspección conforme', observada: 'Inspección con observaciones', critica: 'Inspección crítica' };
export const DANO = { sin_dano: 'Sin daño', leve: 'Daño leve', moderado: 'Daño moderado', severo: 'Daño severo', no_evaluado: 'Daño sin evaluar' };

/** Qué hacer, por regla y resultado. Dice el paso, nunca de quién fue la falta. */
export const ACCION = {
  R1: { no_cuadra: 'Llamar a la agencia y confirmar si se puede llegar', falta_dato: 'Mirar el aviso en la página de la institución' },
  R2: { no_cuadra: 'Verificar en el lugar: puede ser un punto ciego de la red oficial', falta_dato: 'Mirar el aviso en la página de la institución' },
  R3: { no_cuadra: 'Confirmar cómo entran y salen clientes y personal', falta_dato: 'Pedir que revisen el entorno' },
  R4: { no_cuadra: 'Buscar otro respaldo', falta_dato: 'Confirmar qué agencia la respalda y si atiende' },
  R5: { no_cuadra: 'Confirmar el conteo de enfermos del departamento', falta_dato: 'Pedir el corte de salud o esperar la semana de dengue' },
  R6: { no_cuadra: 'Repetir la inspección', falta_dato: 'Pedir la evaluación de daños' },
  R7: { falta_dato: 'Pedir el estado de la agencia' },
  R8: { no_cuadra: 'Tratar la zona como si el aviso fuera más alto y avisar al especialista', falta_dato: 'Mirar las estaciones en la página del SENAMHI' },
};

const evidencia = (lado, texto, fuente, hora) => ({ lado, texto, fuente, hora });

function eAfuera({ peor, falta }, usa) {
  if (usa === null || !peor) {
    if (!falta) return evidencia('Frente externo', 'Ninguna fuente da nivel para este lugar', 'Sin fuente', null);
    return evidencia('Frente externo', `${falta.nombre}: ${falta.estado === 'sin_dato' ? 'sin dato' : 'atrasado'}`, falta.institucion, falta.datosHasta);
  }
  return evidencia('Frente externo', `${peor.nombre}: ${COLOR[peor.rango]} en ${peor.ambito.nombre}`, peor.institucion, peor.datosHasta);
}

const causas = (r) => (r.causas.length ? ` por ${r.causas.map((c) => CAUSA[c]).join(' y ')}` : '');

function eContinuidad(c, quien = 'Continuidad') {
  if (!c) return evidencia('Frente interno', 'No hay ningún reporte de continuidad', quien, null);
  return evidencia('Frente interno', c.estado ? `${ESTADO[c.estado]}${causas(c)}` : 'Reporte de continuidad vencido', quien, c.corte);
}

function eEntorno(e, max) {
  if (!e) return evidencia('Frente interno', 'Entorno sin revisar', 'Entorno', null);
  return evidencia('Frente interno', e.horas > max ? `${ACCESO[e.acceso]}, ${hace(e.horas)}: ya venció` : ACCESO[e.acceso], 'Entorno', e.corte);
}

// --- Los registros internos de cada sede --------------------------------------------------------------------------

const conHoras = (r, ahora) => (r ? { ...r, horas: horasDesde(r.corte, ahora) } : null);

/** Lo interno por sede y por departamento, con su antigüedad. */
export function porLugar(interno, ahora) {
  const mapa = new Map();
  for (const r of interno.registros) mapa.set(`${r.tipo}:${r.sede ?? r.departamento ?? r.id}`, conHoras(r, ahora));
  // Un registro vencido puede llegar solo como faltante: se sabe cuándo fue el último, no qué decía.
  for (const f of interno.faltantes) {
    const clave = `${f.tipo}:${f.ambito}`;
    if (!mapa.has(clave) && f.ultimoCorte) mapa.set(clave, conHoras({ corte: f.ultimoCorte, estado: null, causas: [] }, ahora));
  }
  return (tipo, lugar) => mapa.get(`${tipo}:${lugar}`) || null;
}

/** De un código de sede a su nombre. Uno que no está en el catálogo queda como llegó. */
export function nombreSede(interno) {
  const nombres = new Map(interno.registros.filter((r) => r.tipo === 'sede').map((s) => [s.sede, s.nombre]));
  return (codigo) => nombres.get(codigo) || codigo;
}

export const sedesActivas = (interno) => interno.registros.filter((r) => r.tipo === 'sede' && r.activa);
const departamento = (sede) => sede.ubigeo.slice(0, 2);

// --- Casos por sede -----------------------------------------------------------------------------------------------

export const vigente = (r, horas) => Boolean(r) && Boolean(r.estado) && r.horas <= horas;

function casosContinuidad(cx) {
  const { fuera, c, entorno, max } = cx;
  if (!vigente(c, max.continuidad)) return [['R7', { continuidad: c }, [eAfuera(fuera, rangoPara(fuera, 3)), eContinuidad(c)]]];
  const casos = [c.estado === 'abierta' ? casoAbierta(cx) : casoCerrada(cx)];
  if (CERRADAS.includes(c.estado)) casos.push(casoRespaldo(cx));
  if (c.estado !== 'abierta' && entorno) casos.push(casoEntorno(cx));
  return casos;
}

const casoEntorno = ({ c, entorno, max }) => ['R3', { continuidad: c, entorno }, [eEntorno(entorno, max.entorno), eContinuidad(c)]];

/** Una agencia abierta da una sola línea: si alguien ya vio que es una isla, eso pesa más que no haberlo confirmado. */
function casoAbierta(cx) {
  const { fuera, c, entorno, max } = cx;
  if (entorno && entorno.acceso === 'isla' && entorno.horas <= max.entorno) return casoEntorno(cx);
  const ext = rangoPara(fuera, 3);
  return ['R1', { ext, continuidad: c, entorno }, [eAfuera(fuera, ext), { ...eContinuidad(c), texto: `Abierta. ${eEntorno(entorno, max.entorno).texto}` }]];
}

/** Para explicar un cierre alcanza con que haya algo en el departamento: aquí se busca un punto ciego, no un lugar. */
function casoCerrada({ fueraAmplio, c }) {
  const ext = rangoPara(fueraAmplio, 1);
  return ['R2', { ext, continuidad: c }, [eAfuera(fueraAmplio, ext), eContinuidad(c)]];
}

function casoRespaldo({ sede, c, registro, nombre }) {
  const quien = c.atiendeEn || sede.respaldo;
  const respaldo = quien ? registro('continuidad', quien) : null;
  const dice = quien ? { ...eContinuidad(respaldo), texto: `Respaldo ${nombre(quien)}: ${eContinuidad(respaldo).texto.toLowerCase()}` }
    : evidencia('Frente interno', 'No tiene respaldo asignado', 'Catálogo de sedes', sede.corte);
  return ['R4', { continuidad: c, respaldo: respaldo && respaldo.estado ? respaldo : null }, [eContinuidad(c), dice]];
}

function casoInspeccion({ sede, registro, max }) {
  const i = registro('inspeccion', sede.sede), d = registro('infraestructura', sede.sede);
  if (!i || i.horas > max.inspeccion || i.resultado !== 'critica') return [];
  const dano = d && d.horas <= max.infraestructura ? d.dano : null;
  const dice = d ? evidencia('Frente interno', dano ? DANO[dano] : 'Reporte de daños vencido', 'Infraestructura', d.corte)
    : evidencia('Frente interno', 'Sin reporte de daños', 'Infraestructura', null);
  return [['R6', { inspeccion: i.resultado, infraestructura: dano }, [evidencia('Frente interno', INSPECCION[i.resultado], 'Inspección', i.corte), dice]]];
}

const masViejo = (evidencias, ahora) => Math.max(0, ...evidencias.filter((e) => e.hora).map((e) => horasDesde(e.hora, ahora)));

function deSede(cx, ahora, config) {
  return [...casosContinuidad(cx), ...casoInspeccion(cx)].map(([regla, caso, evidencias]) => ({
    regla, resultado: evaluar(regla, caso, config), titulo: cx.sede.nombre, lugar: departamento(cx.sede), evidencias,
    rango: cx.fuera.peor ? cx.fuera.peor.rango : 0, clientes: cx.sede.clientesDia || 0, horas: masViejo(evidencias, ahora),
  }));
}

// --- Casos por departamento ---------------------------------------------------------------------------------------

/** Cuánto cambió el dengue en una semana: el ``dengue-cambio`` que ya calcula el robot (en %) o, si no lo hay, el conteo
 * contra la semana anterior. ``null`` si no está vigente, no hay con qué comparar o son menos de 20 casos. */
function cambioDengue(d) {
  const directo = valorVigente(d.dengueCambio, 'valor');
  return directo === null ? cambio(d.dengue) : directo / 100;
}

function cambio(i) {
  if (!i || i.estado !== 'vigente' || !i.anterior || i.anterior.valor < 20) return null;
  return (i.valor - i.anterior.valor) / i.anterior.valor;
}

const eIndicador = (i, texto, siFalta) => (i
  ? evidencia('Frente externo', i.estado === 'vigente' ? texto : `${i.nombre}: ${i.estado === 'sin_dato' ? 'sin dato' : 'atrasado'}`, i.institucion, i.datosHasta)
  : evidencia('Frente externo', siFalta, 'Sin fuente', null));

const enfermos = (s) => (s.enfermos === null ? (esSuprimido(s, 'enfermos') ? 'menos de 5 enfermos' : 'enfermos sin dato') : `${s.enfermos} enfermos`);

function casoDengue(d, registro) {
  const salud = registro('salud_personal', d.codigo);
  if (!d.dengue || !salud) return [];
  const c = cambioDengue(d);
  const sube = c === null ? `Dengue: ${d.dengue.valor} casos, sin semana comparable` : `Dengue: ${c >= 0 ? 'sube' : 'baja'} ${Math.abs(Math.round(c * 100))} % en la semana`;
  return [['R5', { dengueCambio: c, salud }, [eIndicador(d.dengue, sube), evidencia('Frente interno', `Personal: ${enfermos(salud)}`, 'Salud del personal', salud.corte)]]];
}

const valorVigente = (i, campo) => (i && i.estado === 'vigente' ? i[campo] : null);

function casoLluvia(d) {
  if (!d.umbral) return [];
  const aviso = valorVigente(d.aviso, 'rango'), sobre = valorVigente(d.umbral, 'valor');
  const oficial = d.aviso ? `${d.aviso.nombre}: ${COLOR[d.aviso.rango]}` : '';
  return [['R8', { aviso, sobreUmbral: sobre }, [eIndicador(d.aviso, oficial, 'Sin aviso de lluvia leído para la zona'),
    evidencia('Frente externo', sobre === null ? 'Estaciones sin lectura vigente' : `${sobre} ${sobre === 1 ? 'estación' : 'estaciones'} sobre su umbral de lluvia`, d.umbral.institucion, d.umbral.datosHasta)]]];
}

const mayor = (a, b) => (!a || (b.rango ?? -1) > (a.rango ?? -1) ? b : a);

const CAMPO = { 'umbral-lluvia': 'umbral', 'dengue-se': 'dengue', 'dengue-cambio': 'dengueCambio' };

/** Los indicadores que se comparan por departamento. El aviso toma el nivel más alto de sus provincias. */
function departamentos(lista) {
  const mapa = new Map();
  for (const i of lista.filter((x) => ['departamento', 'provincia', 'distrito'].includes(x.ambito.nivel))) {
    const codigo = i.ambito.codigo.slice(0, 2);
    const d = mapa.get(codigo) || { codigo, nombre: null, aviso: null, umbral: null, dengue: null, dengueCambio: null };
    if (i.ambito.nivel === 'departamento') d.nombre = i.ambito.nombre;
    if (i.dimension === 'lluvia' && i.clase === 'aviso') d.aviso = mayor(d.aviso, i);
    if (CAMPO[i.familia]) d[CAMPO[i.familia]] = i;
    mapa.set(codigo, d);
  }
  return [...mapa.values()];
}

function deDepartamento(d, registro, clientes, ahora, config) {
  return [...casoDengue(d, registro), ...casoLluvia(d)].map(([regla, caso, evidencias]) => ({
    regla, resultado: evaluar(regla, caso, config), titulo: d.nombre || `Departamento ${d.codigo}`, lugar: d.codigo, evidencias,
    rango: valorVigente(d.aviso, 'rango') || 0, clientes: clientes.get(d.codigo) || 0, horas: masViejo(evidencias, ahora),
  }));
}

// --- Orden, grupos y resultado ------------------------------------------------------------------------------------

/** Resultado, nivel, clientes por día y antigüedad, en ese orden: nunca un producto de escalas (Cox, 2008). */
export function ordenar(a, b) {
  return ORDEN[a.resultado] - ORDEN[b.resultado] || b.rango - a.rango || b.clientes - a.clientes || b.horas - a.horas
    || a.titulo.localeCompare(b.titulo, 'es');
}

/** Alertas de la misma regla, resultado y departamento en una sola línea, en el lugar de la primera. */
export function agrupar(ordenadas) {
  const grupos = new Map();
  for (const x of ordenadas) {
    const clave = `${x.regla}|${x.resultado}|${x.lugar}`;
    if (!grupos.has(clave)) grupos.set(clave, []);
    grupos.get(clave).push(x);
  }
  const salida = [];
  for (const x of ordenadas) {
    const g = grupos.get(`${x.regla}|${x.resultado}|${x.lugar}`);
    if (g.length < AGRUPA_DESDE) salida.push({ ...x, incluye: [x] });
    else if (g[0] === x) salida.push({ ...x, titulo: `${g.length} casos iguales`, incluye: g });
  }
  return salida;
}

/** Reglas que comparan dos datos de afuera: valen aunque lo interno sea de ejemplo. */
const DE_AFUERA = ['R8'];

/**
 * El contraste completo a la hora ``ahora``.
 * → { lineas: lo que no cuadra o falta, ya agrupado; cuadran, noCuadran, faltan: cuántas comparaciones;
 *     inventado: las agencias son de ejemplo y lo de afuera no; noCuadranAfuera: cuántas no cuadran sin contar agencias }
 */
export function contrastar(docs, ahora, { estaciones = {} } = {}) {
  const { interno } = docs;
  if (!interno) return { lineas: [], cuadran: 0, noCuadran: 0, faltan: 0, sinInterno: true };
  const config = interno.configuracion, max = { ...config.maxHoras };
  const lista = indicadores(docs, ahora), registro = porLugar(interno, ahora), sedes = sedesActivas(interno), nombre = nombreSede(interno);
  const clientes = new Map();
  for (const s of sedes) clientes.set(departamento(s), (clientes.get(departamento(s)) || 0) + (s.clientesDia || 0));
  const donde = { estaciones, radio: config.reglas['C2.radioKm'] };
  const todas = [
    ...sedes.flatMap((sede) => deSede({
      sede, registro, nombre, max, c: registro('continuidad', sede.sede), entorno: registro('entorno', sede.sede),
      fuera: afueraDe(sede, lista, donde), fueraAmplio: afueraDe(sede, lista, { ...donde, amplio: true }),
    }, ahora, config)),
    ...departamentos(lista).flatMap((d) => deDepartamento(d, registro, clientes, ahora, config)),
  ].map((x) => ({ ...x, accion: ACCION[x.regla][x.resultado] || null })).sort(ordenar);
  const cuantas = (r) => todas.filter((x) => x.resultado === r).length;
  return {
    lineas: agrupar(todas.filter((x) => x.resultado !== 'cuadra')),
    cuadran: cuantas('cuadra'), noCuadran: cuantas('no_cuadra'), faltan: cuantas('falta_dato'), sinInterno: false,
    inventado: soloInternoDeEjemplo(docs), noCuadranAfuera: todas.filter((x) => x.resultado === 'no_cuadra' && DE_AFUERA.includes(x.regla)).length,
  };
}
