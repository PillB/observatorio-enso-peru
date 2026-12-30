// El documento `tablero-interno/1`: lo vigente, lo vencido y lo que falta. Sin acceso a la base: solo cálculo.
//
// Un registro vencido sigue en `registros`, porque «cerrada, hace 14 horas» dice más que un hueco, y además aparece en
// `faltantes` con el mismo `tipo` y `ambito` (su `id` es «tipo:ambito»). Lo que nunca se reportó aparece solo en
// `faltantes`, con `ultimoCorte: null`.

import { fallasDeRegistro, idDe, NOMBRES, reglasDeRegistro, TIPOS } from '../../public/admin/tablero-campos.js';
import { fallasDeConfig } from './tablero-config.js';
import { horaValida, horaZ } from './tablero-base.js';

const HORA = 3600e3;
const DIA = 24 * HORA;
/** Un hecho externo que venció se conserva dos días a la vista, para preguntar si sigue. Provisional. */
export const EXTERNO_VENCIDO = 2 * DIA;
/** Una medida cerrada deja la pantalla a los 30 días. Provisional. */
const MEDIDA_CERRADA = 30 * DIA;
/** Un cajero no reporta por su cuenta: sus fallas van en `cajerosSinServicio` de la agencia. Provisional. */
const NO_REPORTAN = new Set(['cajero']);

const porSede = (tipo) => TIPOS[tipo].clave?.join() === 'sede' && tipo !== 'sede';
const vencido = (corte, maxHoras, ahora) => ahora - Date.parse(corte) > maxHoras * HORA;
const ambitoDe = (r) => r.id.slice(r.tipo.length + 1);

const ALCANCES = {
  registro_externo: (r, ahora) => r.situacion !== 'anulado' && ahora - Date.parse(r.vigenteHasta) <= EXTERNO_VENCIDO,
  medida: (r, ahora) => !['terminada', 'descartada'].includes(r.estado) || ahora - Date.parse(r.corte) <= MEDIDA_CERRADA,
};

/** Lo que cuenta hoy: sin las sedes cerradas para siempre, los hechos viejos ni las medidas ya terminadas. */
function alAlcance(registros, activas, ahora) {
  return registros.filter((r) => {
    if (porSede(r.tipo)) return activas.has(r.sede);
    return ALCANCES[r.tipo] ? ALCANCES[r.tipo](r, ahora) : true;
  });
}

/** Los ámbitos que deben reportar un tipo aunque nunca lo hayan hecho. */
function esperados(tipo, sedes) {
  const reportan = sedes.filter((s) => s.activa && !NO_REPORTAN.has(s.clase));
  if (porSede(tipo)) return reportan.map((s) => s.sede);
  return TIPOS[tipo].clave?.[0] === 'departamento' ? [...new Set(reportan.map((s) => s.ubigeo.slice(0, 2)))] : [];
}

function faltantesDe(tipo, maxHoras, registros, sedes, ahora) {
  const activas = new Set(sedes.filter((s) => s.activa).map((s) => s.sede));
  const propios = registros.filter((r) => r.tipo === tipo && (!porSede(tipo) || activas.has(r.sede)));
  // «20:brigada:dia» cubre al departamento 20: lo que se espera es que alguien haya reportado ahí.
  const cubiertos = new Set(propios.map((r) => ambitoDe(r).split(':')[0]));
  const nunca = esperados(tipo, sedes).filter((a) => !cubiertos.has(a)).map((a) => ({ tipo, ambito: a, ultimoCorte: null, maxHoras }));
  const viejos = propios.filter((r) => vencido(r.corte, maxHoras, ahora)).map((r) => ({ tipo, ambito: ambitoDe(r), ultimoCorte: r.corte, maxHoras }));
  return [...nunca, ...viejos].sort((a, b) => (a.ambito < b.ambito ? -1 : 1));
}

export function calcularFaltantes(registros, maxHoras, ahora) {
  const sedes = registros.filter((r) => r.tipo === 'sede');
  return Object.entries(maxHoras).flatMap(([tipo, h]) => faltantesDe(tipo, h, registros, sedes, ahora));
}

export function documentoInterno({ registros, config, demo, ahora }) {
  const activas = new Set(registros.filter((r) => r.tipo === 'sede' && r.activa).map((r) => r.sede));
  const visibles = alAlcance(registros, activas, ahora);
  return {
    schema: 'tablero-interno/1', demo: Boolean(demo), generadoEn: horaZ(ahora),
    configuracion: config, registros: visibles, faltantes: calcularFaltantes(visibles, config.maxHoras, ahora),
  };
}

// --- Validador del documento entero: dice lo mismo que docs/tablero/contrato/validar.py ----------------------------

const CLAVES = 'configuracion,demo,faltantes,generadoEn,registros,schema';
const repetidos = (ids) => [...new Set(ids.filter((x, i) => ids.indexOf(x) !== i))];

function fallasDeFaltante(f) {
  const claves = f && typeof f === 'object' ? Object.keys(f).sort().join() : '';
  const bien = claves === 'ambito,maxHoras,tipo,ultimoCorte' && NOMBRES.includes(f.tipo) && typeof f.ambito === 'string' && f.ambito !== ''
    && typeof f.maxHoras === 'number' && (f.ultimoCorte === null || horaValida(f.ultimoCorte));
  return bien ? [] : [{ regla: 'ESQUEMA', donde: 'faltantes' }];
}

function fallasDeEstructura(doc) {
  const forma = doc && typeof doc === 'object' && Object.keys(doc).sort().join() === CLAVES && doc.schema === 'tablero-interno/1'
    && typeof doc.demo === 'boolean' && horaValida(doc.generadoEn) && Array.isArray(doc.registros) && Array.isArray(doc.faltantes);
  if (!forma) return [{ regla: 'ESQUEMA', donde: '(raíz)' }];
  return [...fallasDeConfig(doc.configuracion).map((f) => ({ regla: 'ESQUEMA', donde: f.campo })),
    ...doc.registros.flatMap((r) => fallasDeRegistro(r).map((f) => ({ regla: 'ESQUEMA', donde: `${r?.id}.${f.campo}` }))),
    ...doc.faltantes.flatMap(fallasDeFaltante)];
}

const REGLA = { salud_personal: 'I1', continuidad: 'I2', sede: 'I3' };

function fallasDeSentido(r, sedes, generadoEn) {
  const propias = reglasDeRegistro(r.tipo, r).map((f) => ({ regla: REGLA[r.tipo] || 'I0', donde: `${r.id}.${f.campo}` }));
  if (r.tipo === 'sede' && r.respaldo !== null && !sedes.has(r.respaldo)) propias.push({ regla: 'I3', donde: r.id });
  if (porSede(r.tipo) && !sedes.has(r.sede)) propias.push({ regla: 'I5', donde: r.id });
  if (r.corte > generadoEn) propias.push({ regla: 'I6', donde: r.id });
  if (TIPOS[r.tipo].clave && r.id !== idDe(r.tipo, r)) propias.push({ regla: 'I0', donde: r.id });
  return propias;
}

/** Fallas del documento, [] si cumple. Lo usan las pruebas de paridad y la restauración de un respaldo. */
export function validarDocumento(doc) {
  const estructura = fallasDeEstructura(doc);
  if (estructura.length) return estructura;
  const sedes = new Set(doc.registros.filter((r) => r.tipo === 'sede').map((r) => r.sede));
  return [...repetidos(doc.registros.map((r) => r.id)).map((id) => ({ regla: 'I4', donde: id })),
    ...doc.registros.flatMap((r) => fallasDeSentido(r, sedes, doc.generadoEn))];
}
