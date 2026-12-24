// Las tablas de lo propio en la pestaña «Detalle»: los registros de cada bloque, uno por fila. Solo dibuja.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { ACCESO, CAUSA, DANO, ESTADO, INSPECCION, sedesActivas } from './contraste.js';
import { FUNCION, hayViviendas, PALABRA, personas, SISTEMA } from './modelo1.js';
import { AREA, PLAZO } from './modelo2.js';
import { chip, hora } from './piezas.js';
import { fechaCorta, finDelDia, horasDesde } from './tiempo.js';

const tabla = (columnas, filas) => html`<table class="tb-tabla"><thead><tr>${columnas.map((c) => html`<th scope="col">${c}</th>`)}</tr></thead><tbody>${filas}</tbody></table>`;
const dato = (v) => (v === null || v === undefined ? 'sin dato' : typeof v === 'number' ? fmtNumber(v) : v);
const fila = (nombre, ...celdas) => html`<tr><th scope="row">${nombre}</th>${celdas.map((c) => html`<td>${c}</td>`)}</tr>`;
const palabras = (lista, nombres) => lista.map((x) => nombres[x] || x).join(', ');

const SISTEMAS = { electrico: 'eléctrico', agua_desague: 'agua y desagüe', techo: 'techo', estructura: 'estructura', boveda: 'bóveda', alarma: 'alarma', comunicaciones: 'comunicaciones', climatizacion: 'climatización' };
const AVANCE = { sin_iniciar: 'Sin iniciar', en_curso: 'En curso', terminado: 'Terminado', no_aplica: 'No aplica' };
const ENTORNO = { inundacion: 'inundación', via_cortada: 'vía cortada', huaico: 'huaico', desague: 'desagüe', disturbio: 'disturbio', sin_transporte: 'sin transporte', otra: 'otra causa' };
const VERIFICA = { vigilante: 'Vigilante', brigada: 'Brigada', regional: 'Regional', autoridad: 'Autoridad', prensa: 'Prensa' };
const TURNO = { dia: 'día', noche: 'noche', unico: 'único' };
const MEDIDA = { propuesta: 'Propuesta', aprobada: 'Aprobada', en_curso: 'En curso', terminada: 'Terminada', descartada: 'Descartada' };

// --- Agencias -----------------------------------------------------------------------------------------------------

function nivelDe(x) {
  if (x.rango !== null) return html`${chip(`r${x.rango}`, PALABRA[x.rango])} ${x.peor.nombre}${x.falta ? `; sin dato: ${x.falta.nombre.toLowerCase()}` : ''}`;
  return chip('sin_dato', 'Sin dato');
}

const estadoDe = (x) => (x.estado ? `${ESTADO[x.estado]}${x.causas.length ? ` por ${palabras(x.causas, CAUSA)}` : ''}` : chip('vencido', x.corte ? 'Vencido' : 'Sin reporte'));

const tablaAgencias = (agencias, t) => tabla(['Sede', 'Atiende', 'Afuera, en su zona', 'Acceso', 'Clientes impactados', 'La atiende', 'Hora'],
  agencias.map((x) => fila(x.nombre, estadoDe(x), nivelDe(x), ACCESO[x.acceso], dato(x.clientes), x.atiende || '—', hora(x.corte, t))));

// --- Los demás bloques --------------------------------------------------------------------------------------------

/** Por tipo de registro: las columnas y las celdas de una fila. ``lugar`` da el nombre de la sede o del departamento. */
const TABLAS = {
  infraestructura: [['Sede', 'Daño', 'Sistemas', 'Avance', 'Termina'], (r) => [DANO[r.dano], palabras(r.sistemas, SISTEMAS) || '—', AVANCE[r.avance], r.terminoEstimado ? fechaCorta(r.terminoEstimado) : 'Sin fecha']],
  salud_personal: [['Departamento', 'Enfermos', 'Internados', 'Críticos', 'Ausentes', 'Vivienda afectada', 'Dotación'], (r) => [...['enfermos', 'internados', 'criticos', 'ausentes'].map((c) => personas([r], c)), hayViviendas([r]) ? personas([r], 'viviendasAfectadas') : 'sin dato', dato(r.dotacion)]],
  equipo_seguridad: [['Departamento', 'Función', 'Turno', 'Disponibles', 'Afectados', 'Reserva', 'Fallan'], (r) => [FUNCION[r.funcion], TURNO[r.turno], `${r.disponible} de ${r.requerido}`, dato(r.afectado), dato(r.reserva), palabras(r.sistemasCaidos, SISTEMA) || '—']],
  entorno: [['Sede', 'Acceso', 'Causas', 'Quién lo vio'], (r) => [ACCESO[r.acceso], palabras(r.causas, ENTORNO) || '—', VERIFICA[r.verificadoPor]]],
  inspeccion: [['Sede', 'Fecha', 'Resultado', 'Pendientes', 'Vence'], (r) => [fechaCorta(r.fecha), INSPECCION[r.resultado], dato(r.pendientes), r.vence ? fechaCorta(r.vence) : 'Sin fecha']],
};

function nombrador(interno, nombreZona) {
  const sedes = new Map(sedesActivas(interno).map((s) => [s.sede, s.nombre]));
  return (r) => (r.sede ? sedes.get(r.sede) || r.sede : nombreZona(r.departamento));
}

const horaCon = (r, max, t) => html`${hora(r.corte, t)}${horasDesde(r.corte, t) > max ? html` ${chip('vencido', 'Vencido')}` : ''}`;

/** Los registros de un bloque. ``nombreZona`` traduce el código de un departamento. */
export function registros(tipo, { docs: { interno }, agencias, t }, nombreZona) {
  if (tipo === 'continuidad') return tablaAgencias(agencias, t);
  const [columnas, celdas] = TABLAS[tipo], max = interno.configuracion.maxHoras[tipo] ?? Infinity, lugar = nombrador(interno, nombreZona);
  const suyos = interno.registros.filter((r) => r.tipo === tipo).sort((a, b) => lugar(a).localeCompare(lugar(b), 'es', { numeric: true }));
  if (!suyos.length) return html`<p>Nadie registró este bloque todavía.</p>`;
  return tabla([...columnas, 'Hora'], suyos.map((r) => fila(lugar(r), ...celdas(r), horaCon(r, max, t))));
}

// --- Para decidir -------------------------------------------------------------------------------------------------

const vence = (m, t) => {
  if (!m.vence) return 'Sin fecha';
  return html`${fechaCorta(m.vence)}${!['terminada', 'descartada'].includes(m.estado) && t >= finDelDia(m.vence) ? html` ${chip('vencida', 'Vencida')}` : ''}`;
};

/** Todas las medidas, también las terminadas: lo que ya se hizo es parte de la respuesta. */
export function tablaMedidas({ docs: { interno }, t }) {
  const orden = Object.keys(PLAZO), l = interno.registros.filter((r) => r.tipo === 'medida').sort((a, b) => orden.indexOf(a.plazo) - orden.indexOf(b.plazo) || (a.vence || '9').localeCompare(b.vence || '9'));
  if (!l.length) return html`<p>Ninguna medida registrada.</p>`;
  return tabla(['Medida', 'Plazo', 'Área', 'Estado', 'Vence', 'Sedes'], l.map((m) => fila(m.titulo, PLAZO[m.plazo], AREA[m.area], MEDIDA[m.estado], vence(m, t), m.sedes.join(', ') || 'Todas')));
}

export function tablaPeligros(peligros) {
  const provisional = peligros.some((x) => x.origen === 'provisional');
  return html`${provisional ? html`<p>Orden provisional: falta el resultado de la votación de los especialistas.</p>` : ''}
    ${tabla(['Peligro', 'Qué dicen hoy las instituciones', 'Visto en el entorno de una sede', 'Qué viene'],
    peligros.map((x) => fila(`${x.orden}. ${x.nombre}`, html`${chip(x.ahora.chip, x.ahora.palabra)} ${x.ahora.texto}`, x.propio, x.viene)))}`;
}
