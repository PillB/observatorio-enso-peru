// La tabla de campos del tablero: qué se pregunta por cada tipo de registro, cómo se valida y cómo se explica.
//
// La leen la consola (dibuja el formulario y avisa antes de enviar) y la Function (functions/_lib/tablero-*.js, que
// vuelve a validar todo: lo del navegador es solo comodidad). Agregar un campo aquí lo muestra, lo valida y lo guarda.
// La estructura es la de docs/tablero/contrato/interno.schema.json; python/tests/test_tablero_consola.py comprueba
// que los dos validadores den el mismo veredicto sobre miles de registros dañados.
//
// Este archivo es público, como todo el sitio: aquí no va ningún dato interno, solo los nombres de las preguntas.
import { TEMAS_INTERNOS } from '../assets/js/tablero/indicadores-base.js';
import { temaEscrito } from '../assets/js/tablero/tema-escrito.js';

const op = (...pares) => pares.map(([id, etiqueta]) => ({ id, etiqueta }));

const SEDE_RE = /^[A-Z0-9-]{2,16}$/;
const UTC_RE = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/;
const DIA_RE = /^\d{4}-\d\d-\d\d$/;

const CAUSAS_CIERRE = op(['agua', 'Agua en el local o sin agua'], ['energia', 'Sin energía'], ['comunicaciones', 'Sin comunicaciones'],
  ['acceso', 'No se puede llegar'], ['sanitario', 'Riesgo sanitario'], ['seguridad', 'Seguridad'], ['personal', 'Falta personal'],
  ['estructura', 'Daño en la estructura'], ['efectivo', 'Falta efectivo'], ['otra', 'Otra']);

const sede = { id: 'sede', etiqueta: 'Sede', tipo: 'sede', ayuda: 'Código de la sede en el catálogo.' };
const departamento = { id: 'departamento', etiqueta: 'Departamento', tipo: 'departamento', ayuda: 'Los totales van por departamento, nunca por persona.' };
const conteo = (id, etiqueta, ayuda) => ({ id, etiqueta, tipo: 'entero', min: 0, nulo: true, suprime: true, ayuda });
const entero = (id, etiqueta, ayuda, extra = {}) => ({ id, etiqueta, tipo: 'entero', min: 0, ayuda, ...extra });

/** Lo que llevan todos los registros. Lo pone el servidor, menos la hora del dato y la nota. */
export const COMUNES = [
  { id: 'corte', etiqueta: 'Hora del dato', tipo: 'utc', ayuda: 'Cuándo se supo, no cuándo se escribe. En hora de Lima.' },
  { id: 'nota', etiqueta: 'Nota', tipo: 'texto', max: 500, opcional: true, ayuda: 'Una o dos frases. Sin nombres ni documentos de personas.' },
];

/** Los daños de un hecho externo, con los nombres del EDAN del INDECI. Son cifras de una fuente pública sobre un lugar, no sobre el personal. */
const dano = (id, etiqueta, ayuda) => ({ id, etiqueta, tipo: 'entero', min: 0, nulo: true, ayuda });
const DANOS = [
  dano('fallecidos', 'Fallecidos'), dano('desaparecidos', 'Desaparecidos'), dano('heridos', 'Heridos'),
  dano('damnificados', 'Damnificados', 'Perdieron su vivienda o quedó inhabitable, y necesitan ayuda para lo básico.'),
  dano('afectados', 'Afectados', 'Sufrieron daños menores y pueden seguir en su vivienda.'),
  dano('viviendasDestruidas', 'Viviendas destruidas'), dano('viviendasAfectadas', 'Viviendas afectadas'),
];

/** Lo que vio el equipo puede ser interno: mientras lo interno siga en demostración, tampoco se anota de verdad como hecho externo. */
export const sinLoVisto = ({ modo, hechos }) => modo === 'demo' && hechos === 'real';

/** Los totales de personas de un registro de salud. Un `null` es «menos de 5» si está en `suprimidos`; si no, «no se sabe». */
export const CONTEOS = ['enfermos', 'internados', 'criticos', 'ausentes', 'viviendasAfectadas'];

export const TIPOS = {
  sede: {
    titulo: 'Catálogo de sedes', clave: ['sede'],
    campos: [
      { ...sede, tipo: 'codigo', ayuda: 'De 2 a 16 letras mayúsculas, números o guiones.' },
      { id: 'nombre', etiqueta: 'Nombre', tipo: 'texto', min: 1 },
      { id: 'clase', etiqueta: 'Clase', tipo: 'opcion', opciones: op(['agencia', 'Agencia'], ['sede', 'Sede administrativa'], ['cajero', 'Cajero'], ['almacen', 'Almacén']) },
      { id: 'ubigeo', etiqueta: 'Distrito (UBIGEO)', tipo: 'ubigeo', ayuda: 'Los 6 dígitos del INEI.' },
      { id: 'lat', etiqueta: 'Latitud', tipo: 'numero', min: -18.5, max: 0.1, ayuda: 'En el Perú va de −18,5 a 0,1.' },
      { id: 'lon', etiqueta: 'Longitud', tipo: 'numero', min: -81.5, max: -68.5, ayuda: 'En el Perú va de −81,5 a −68,5.' },
      entero('clientesDia', 'Clientes por día', 'Promedio de un día normal. Vacío si no se sabe.', { nulo: true }),
      { id: 'respaldo', etiqueta: 'Sede de respaldo', tipo: 'sede', nulo: true, ayuda: 'Qué sede atiende a sus clientes si esta cierra.' },
      { id: 'activa', etiqueta: 'Activa', tipo: 'booleano', ayuda: 'Una sede inactiva deja de pedir reportes.' },
      {
        id: 'umbralRio', etiqueta: 'Umbral de río', tipo: 'objeto', nulo: true, ayuda: 'Solo si la sede depende del caudal de un río.',
        campos: [
          { id: 'estacion', etiqueta: 'Estación', tipo: 'texto', min: 1 },
          { id: 'caudalAlerta', etiqueta: 'Caudal de alerta (m³/s)', tipo: 'numero' },
          { id: 'caudalDesborde', etiqueta: 'Caudal de desborde (m³/s)', tipo: 'numero' },
          { id: 'unidad', etiqueta: 'Unidad', tipo: 'fijo', valor: 'm3/s' },
          { id: 'confirmadoPor', etiqueta: 'Confirmado por', tipo: 'texto', min: 1, nulo: true, ayuda: 'Área o cargo que lo confirmó, sin nombres. Vacío: el valor es una referencia y no enciende ninguna alerta.' },
        ],
      },
    ],
  },
  continuidad: {
    titulo: 'Agencias: ¿abrieron?', clave: ['sede'],
    campos: [
      sede,
      { id: 'estado', etiqueta: 'Estado', tipo: 'opcion', opciones: op(['abierta', 'Abierta'], ['restringida', 'Atiende con restricciones'], ['cerrada', 'Cerrada'], ['no_aperturo', 'No abrió hoy']) },
      { id: 'causas', etiqueta: 'Causas', tipo: 'varias', opciones: CAUSAS_CIERRE, visible: (r) => r.estado !== 'abierta', ayuda: 'Marque todas las que correspondan.' },
      entero('clientesImpactados', 'Clientes sin atender', 'Vacío si no se sabe; 0 solo si nadie se quedó sin atención.', { nulo: true }),
      entero('cajerosSinServicio', 'Cajeros sin servicio', 'Vacío si no se sabe.', { nulo: true }),
      { id: 'reaperturaEstimada', etiqueta: 'Reapertura estimada', tipo: 'utc', nulo: true, visible: (r) => r.estado !== 'abierta' },
      { id: 'atiendeEn', etiqueta: 'Sus clientes se atienden en', tipo: 'sede', nulo: true, visible: (r) => r.estado !== 'abierta' },
    ],
  },
  infraestructura: {
    titulo: 'Infraestructura', clave: ['sede'],
    campos: [
      sede,
      { id: 'dano', etiqueta: 'Daño', tipo: 'opcion', opciones: op(['sin_dano', 'Sin daño'], ['leve', 'Leve'], ['moderado', 'Moderado'], ['severo', 'Severo'], ['no_evaluado', 'Todavía no se evaluó']), ayuda: 'El resultado del EDAN de la agencia. Si la brigada no fue, «Todavía no se evaluó».' },
      { id: 'sistemas', etiqueta: 'Sistemas afectados', tipo: 'varias', opciones: op(['electrico', 'Eléctrico'], ['agua_desague', 'Agua y desagüe'], ['techo', 'Techo'], ['estructura', 'Estructura'], ['boveda', 'Bóveda'], ['alarma', 'Alarma'], ['comunicaciones', 'Comunicaciones'], ['climatizacion', 'Climatización']), ayuda: 'Agua, riesgo eléctrico y sanitario, y alarmas: lo que mira el EDAN dentro de la agencia.' },
      { id: 'avance', etiqueta: 'Reparación', tipo: 'opcion', opciones: op(['no_aplica', 'No hace falta'], ['sin_iniciar', 'Sin iniciar'], ['en_curso', 'En curso'], ['terminado', 'Terminada']) },
      { id: 'terminoEstimado', etiqueta: 'Término estimado', tipo: 'dia', nulo: true },
    ],
  },
  salud_personal: {
    titulo: 'Salud del personal', clave: ['departamento'], sinNota: true,
    campos: [
      departamento,
      entero('dotacion', 'Dotación', 'Cuántas personas trabajan en el departamento.'),
      conteo('enfermos', 'Enfermos', 'Total de hoy. De 1 a 4 se guarda «menos de 5».'),
      conteo('internados', 'Internados', 'De 1 a 4 se guarda «menos de 5».'),
      conteo('criticos', 'En estado crítico', 'De 1 a 4 se guarda «menos de 5».'),
      conteo('ausentes', 'Ausentes', 'Por cualquier motivo. De 1 a 4 se guarda «menos de 5».'),
      conteo('viviendasAfectadas', 'Con la vivienda afectada', 'Cuántas personas del equipo, no cuántas casas. Sin nombres ni direcciones. De 1 a 4 se guarda «menos de 5».'),
      { id: 'suprimido', etiqueta: 'Hay grupos de menos de 5', tipo: 'booleano', automatico: true },
      { id: 'suprimidos', etiqueta: 'Cuáles son menos de 5', tipo: 'varias', opciones: CONTEOS.map((id) => ({ id, etiqueta: id })), automatico: true },
    ],
  },
  equipo_seguridad: {
    titulo: 'Equipo de seguridad', clave: ['departamento', 'funcion', 'turno'],
    campos: [
      departamento,
      { id: 'funcion', etiqueta: 'Función', tipo: 'opcion', opciones: op(['monitoreo', 'Monitoreo'], ['gestion_riesgo', 'Gestión del riesgo'], ['brigada', 'Brigada'], ['supervision', 'Supervisión'], ['vigilancia', 'Vigilancia'], ['analitica', 'Analítica']) },
      { id: 'turno', etiqueta: 'Turno', tipo: 'opcion', opciones: op(['dia', 'Día'], ['noche', 'Noche'], ['unico', 'Único']) },
      entero('requerido', 'Requeridos', 'Cuántos hacen falta en el turno.'),
      entero('disponible', 'Disponibles', 'Cuántos están hoy.'),
      entero('afectado', 'Afectados', 'Cuántos no pueden venir por la emergencia.'),
      entero('reserva', 'En reserva', 'Cuántos se pueden llamar.'),
      { id: 'sistemasCaidos', etiqueta: 'Sistemas caídos', tipo: 'varias', opciones: op(['alarmas', 'Alarmas'], ['cctv', 'Cámaras'], ['radio', 'Radio'], ['central', 'Central de monitoreo']) },
    ],
  },
  entorno: {
    titulo: 'Entorno de la sede', clave: ['sede'],
    campos: [
      sede,
      { id: 'acceso', etiqueta: 'Acceso', tipo: 'opcion', opciones: op(['libre', 'Se llega normal'], ['parcial', 'Se llega con dificultad'], ['isla', 'Rodeada: no se puede llegar'], ['sin_dato', 'No se sabe']), ayuda: 'Afuera de la agencia, según el EDAN: puede estar limpia por dentro y aun así no poder abrir.' },
      { id: 'causas', etiqueta: 'Causas', tipo: 'varias', opciones: op(['inundacion', 'Inundación'], ['via_cortada', 'Vía cortada'], ['huaico', 'Huaico'], ['desague', 'Desagüe'], ['disturbio', 'Disturbio'], ['sin_transporte', 'Sin transporte'], ['otra', 'Otra']), visible: (r) => r.acceso !== 'libre' },
      { id: 'verificadoPor', etiqueta: 'Quién lo vio', tipo: 'opcion', opciones: op(['vigilante', 'Vigilante'], ['brigada', 'Brigada'], ['regional', 'Regional'], ['autoridad', 'Autoridad'], ['prensa', 'Prensa']) },
    ],
  },
  inspeccion: {
    titulo: 'Inspecciones', clave: ['sede'],
    campos: [
      sede,
      { id: 'fecha', etiqueta: 'Fecha de la visita', tipo: 'dia' },
      { id: 'resultado', etiqueta: 'Resultado', tipo: 'opcion', opciones: op(['conforme', 'Conforme'], ['observada', 'Con observaciones'], ['critica', 'Crítica']) },
      entero('pendientes', 'Necesidades abiertas', 'Cuántas necesidades del EDAN siguen sin atender.'),
      { id: 'vence', etiqueta: 'Vence', tipo: 'dia', nulo: true },
    ],
  },
  medida: {
    titulo: 'Medidas', libre: true,
    campos: [
      { id: 'titulo', etiqueta: 'Medida', tipo: 'texto', min: 3, max: 160 },
      { id: 'plazo', etiqueta: 'Plazo', tipo: 'opcion', opciones: op(['corto', 'Corto'], ['mediano', 'Mediano'], ['largo', 'Largo']) },
      { id: 'area', etiqueta: 'Área', tipo: 'opcion', opciones: op(['seguridad', 'Seguridad'], ['canales', 'Canales'], ['mantenimiento', 'Mantenimiento'], ['personas', 'Personas'], ['gestion_riesgo', 'Gestión del riesgo'], ['otra', 'Otra']) },
      { id: 'estado', etiqueta: 'Estado', tipo: 'opcion', opciones: op(['propuesta', 'Propuesta'], ['aprobada', 'Aprobada'], ['en_curso', 'En curso'], ['terminada', 'Terminada'], ['descartada', 'Descartada']) },
      { id: 'vence', etiqueta: 'Vence', tipo: 'dia', nulo: true },
      { id: 'sedes', etiqueta: 'Sedes', tipo: 'sedes', ayuda: 'Códigos separados por comas. Vacío si es general.' },
    ],
  },
  registro_externo: {
    titulo: 'Hechos externos a mano', libre: true,
    campos: [
      { id: 'dimension', etiqueta: 'Tema', tipo: 'opcion', opciones: op(['agua', 'Agua'], ['transporte', 'Transporte'], ['salud', 'Salud'], ['social', 'Problemas sociales'], ['alimentos', 'Alimentos'], ['impacto', 'Impacto humano'], ['lluvia', 'Lluvia'], ['rios', 'Ríos'],
        ['quebradas', 'Huaicos y quebradas'], ['luz', 'Electricidad'], ['combustible', 'Combustible'], ['medicinas', 'Medicinas'], ['enfermedades', 'Enfermedades']) },
      {
        id: 'ambito', etiqueta: 'Lugar', tipo: 'objeto', control: 'lugar',
        campos: [
          { id: 'nivel', etiqueta: 'Alcance', tipo: 'opcion', opciones: op(['nacional', 'Nacional'], ['departamento', 'Departamento'], ['provincia', 'Provincia'], ['distrito', 'Distrito'], ['cuenca', 'Cuenca'], ['estacion', 'Estación'], ['punto', 'Punto']) },
          { id: 'codigo', etiqueta: 'Código', tipo: 'texto', ayuda: 'UBIGEO de 2, 4 o 6 dígitos; «PE» si es nacional.' },
          { id: 'nombre', etiqueta: 'Nombre del lugar', tipo: 'texto', min: 1, max: 120 },
        ],
      },
      { id: 'hecho', etiqueta: 'Qué pasó', tipo: 'texto', min: 5, max: 280, ayuda: 'Una frase que se entienda sola. Sin nombres de personas ni datos internos: lo lee todo el que entra al tablero.' },
      { id: 'detalle', etiqueta: 'Detalle', tipo: 'texto', min: 1, max: 1000, nulo: true, ayuda: 'Lo que ayuda a entenderlo: causa, a cuántos afecta, qué se hizo. Se ve en el tablero; la nota de abajo, no.' },
      { id: 'inicio', etiqueta: 'Cuándo empezó', tipo: 'utc', nulo: true, ayuda: 'Cuándo ocurrió, según la fuente. Vacío si no lo dice.' },
      { id: 'situacion', etiqueta: 'Cómo está', tipo: 'opcion', opciones: op(['en_curso', 'Sigue'], ['termino', 'Ya terminó'], ['anulado', 'Era falso o se anotó por error']), ayuda: 'Lo anulado sale del tablero y queda en el historial. Diga por qué en la nota.' },
      { id: 'valor', etiqueta: 'Cifra', tipo: 'numero', nulo: true, ayuda: 'Para un conteo. Vacío si la fuente no da una cifra. No se suma a las cifras oficiales.' },
      { id: 'unidad', etiqueta: 'Unidad', tipo: 'texto', min: 1, max: 40, nulo: true, ayuda: 'Qué se cuenta: «locales cerrados», «tramos».' },
      { id: 'danos', etiqueta: 'Daños', tipo: 'objeto', nulo: true, soloDados: true, ayuda: 'Si una institución o un medio los da. Vacío es «no se sabe»; 0, que no hubo.', campos: DANOS },
      { id: 'rango', etiqueta: 'Nivel que dio la fuente', tipo: 'rango', nulo: true, opciones: op([0, 'Sin peligro'], [1, 'Amarillo'], [2, 'Naranja'], [3, 'Rojo']), ayuda: 'El de la institución, no el suyo. Vacío si no dio nivel.' },
      { id: 'fuente', etiqueta: 'Fuente', tipo: 'texto', min: 1, max: 200, ayuda: 'La institución o el medio, no una persona.' },
      { id: 'fuenteClase', etiqueta: 'Clase de fuente', tipo: 'opcion', opciones: op(['institucion', 'Institución oficial'], ['medio', 'Medio de prensa'], ['campo', 'Lo vio el equipo'], ['otra', 'Otra']), ayuda: 'Lo que vio el equipo solo lo ve quien tiene acceso a lo interno.',
        quita: (sitio) => (sinLoVisto(sitio) ? { opciones: ['campo'], ayuda: 'Anote solo lo que ya publicó una fuente. Lo que vio el equipo espera a que el tablero trabaje con datos reales.' } : null) },
      { id: 'confirmacion', etiqueta: 'Confirmación', tipo: 'opcion', opciones: op(['confirmado', 'Confirmado'], ['por_confirmar', 'Por confirmar']), ayuda: 'Confirmado: lo dijo la institución a cargo, o dos fuentes que no se copian.' },
      { id: 'enlace', etiqueta: 'Enlace', tipo: 'enlace', nulo: true, ayuda: 'Debe empezar con https://' },
      { id: 'referencia', etiqueta: 'Dato oficial que detalla', tipo: 'referencia', nulo: true, ayuda: 'Al guardar, el tablero busca parecidos y puede llenarlo por usted. Vacío si es un hecho aparte.' },
      { id: 'vigenteHasta', etiqueta: 'Vale hasta', tipo: 'utc' },
    ],
  },
  // Un total del frente interno, escrito directamente. `serie`: cada hora es un valor propio, y repetir el de antes también informa.
  indicador: {
    titulo: 'Frente interno: indicadores', libre: true, sinNota: true, serie: true,
    campos: [
      { id: 'tema', etiqueta: 'Tema', tipo: 'opcion', opciones: TEMAS_INTERNOS.map(({ id, nombre }) => ({ id, etiqueta: nombre })) },
      { id: 'nombre', etiqueta: 'Indicador', tipo: 'texto', min: 3, max: 80 },
      { id: 'valor', etiqueta: 'Valor', tipo: 'numero', nulo: true },
      { id: 'unidad', etiqueta: 'Unidad (opcional)', tipo: 'texto', min: 1, max: 20, nulo: true },
      { id: 'sentido', etiqueta: 'Si sube', tipo: 'opcion', opciones: op(['peor', 'Empeora'], ['mejor', 'Mejora'], ['neutro', 'Ni una ni otra']) },
      { id: 'comentario', etiqueta: 'Comentario (opcional)', tipo: 'texto', min: 1, max: 280, nulo: true },
      { id: 'visible', etiqueta: 'Se ve en el tablero', tipo: 'booleano' },
    ],
  },
};

export const NOMBRES = Object.keys(TIPOS);

// --- Estructura: lo mismo que el esquema ---------------------------------------------------------------------------

const largo = (s) => [...s].length; // en caracteres, como JSON Schema, no en unidades UTF-16
const esTexto = (v) => typeof v === 'string';
const esNumero = (v) => typeof v === 'number' && Number.isFinite(v);
const esObjeto = (v) => Boolean(v) && typeof v === 'object' && !Array.isArray(v);
const entre = (v, c) => v >= (c.min ?? -Infinity) && v <= (c.max ?? Infinity);
const unicos = (v) => new Set(v).size === v.length;
const cada = (v, f) => Array.isArray(v) && v.every(f);

function rangoTexto({ min, max }) {
  if (min !== undefined && max !== undefined) return ` entre ${String(min).replace('.', ',')} y ${String(max).replace('.', ',')}`;
  return min !== undefined ? ` de ${min} o más` : '';
}

const largoTexto = (c) => (c.max ? `Escriba entre ${c.min || 0} y ${c.max} caracteres.` : 'Este campo no puede quedar vacío.');

/** Por clase de campo: si el valor cumple y qué debe hacer la persona si no. */
const CLASES = {
  texto: [(v, c) => esTexto(v) && entre(largo(v), c), largoTexto],
  codigo: [(v) => esTexto(v) && SEDE_RE.test(v), () => 'Use de 2 a 16 letras mayúsculas, números o guiones.'],
  sede: [(v) => esTexto(v) && SEDE_RE.test(v), () => 'Elija una sede del catálogo.'],
  sedes: [(v) => cada(v, (x) => esTexto(x) && SEDE_RE.test(x)), () => 'Escriba códigos de sede separados por comas.'],
  ubigeo: [(v) => esTexto(v) && /^\d{6}$/.test(v), () => 'Escriba los 6 dígitos del distrito, con el cero inicial.'],
  departamento: [(v) => esTexto(v) && /^\d{2}$/.test(v), () => 'Elija un departamento.'],
  utc: [(v) => esTexto(v) && UTC_RE.test(v), () => 'Elija la fecha y la hora.'],
  dia: [(v) => esTexto(v) && DIA_RE.test(v), () => 'Elija la fecha.'],
  // El identificador del dato en el documento externo. Pide la familia delante: un número suelto de 8 cifras sería un DNI.
  referencia: [(v) => esTexto(v) && /^[a-z][a-z0-9-]{0,40}:[A-Za-z0-9:._-]{1,80}$/.test(v), () => 'Use «Es este» en la lista de parecidos, o déjelo vacío.'],
  enlace: [(v) => esTexto(v) && v.startsWith('https://'), () => 'Pegue un enlace que empiece con https://'],
  entero: [(v, c) => Number.isInteger(v) && entre(v, c), (c) => `Escriba un número entero${rangoTexto(c)}.`],
  numero: [(v, c) => esNumero(v) && entre(v, c), (c) => `Escriba un número${rangoTexto(c)}, sin separar los miles.`],
  rango: [(v) => [0, 1, 2, 3].includes(v), () => 'Elija el nivel o déjelo vacío.'],
  booleano: [(v) => typeof v === 'boolean', () => 'Elija sí o no.'],
  fijo: [(v, c) => v === c.valor, (c) => `Debe ser «${c.valor}».`],
  opcion: [(v, c) => c.opciones.some((o) => o.id === v), (c) => `Elija una opción: ${c.opciones.map((o) => o.etiqueta).join(', ')}.`],
  varias: [(v, c) => cada(v, (x) => c.opciones.some((o) => o.id === x)) && unicos(v), (c) => `Elija entre: ${c.opciones.map((o) => o.etiqueta).join(', ')}.`],
};

function fallasDeCampo(c, v, prefijo) {
  const campo = prefijo + c.id;
  if (v === undefined) return [{ campo, mensaje: `Falta «${c.etiqueta}».` }];
  if (v === null && c.nulo) return [];
  if (c.tipo === 'objeto') return esObjeto(v) ? fallasDeCampos(c.campos, v, `${campo}.`) : [{ campo, mensaje: `Complete «${c.etiqueta}».` }];
  const [cumple, remedio] = CLASES[c.tipo];
  return cumple(v, c) ? [] : [{ campo, mensaje: `${c.etiqueta}: ${remedio(c)}` }];
}

/** Las fallas de estructura de `r`: campos que faltan, que sobran o con un valor que el esquema no admite. */
export function fallasDeCampos(campos, r, prefijo = '') {
  const conocidos = new Set(campos.map((c) => c.id));
  const sobran = Object.keys(r).filter((k) => !conocidos.has(k));
  return [...campos.flatMap((c) => fallasDeCampo(c, Object.hasOwn(r, c.id) ? r[c.id] : undefined, prefijo)),
    // El nombre del campo que sobra lo escribió quien envía: no se repite, por si trae un dato.
    ...(sobran.length ? [{ campo: prefijo.slice(0, -1), mensaje: `Hay ${sobran.length} campo(s) que el tablero no guarda.` }] : [])];
}

const DEL_SERVIDOR = [
  { id: 'tipo', etiqueta: 'Tipo', tipo: 'opcion', opciones: NOMBRES.map((id) => ({ id, etiqueta: id })) },
  { id: 'id', etiqueta: 'Identificador', tipo: 'texto', min: 1 },
  { id: 'rev', etiqueta: 'Revisión', tipo: 'entero', min: 1 },
  { id: 'autor', etiqueta: 'Autor', tipo: 'texto', min: 1 },
];

/** Un registro completo, como sale en el documento `tablero-interno/1`. */
export function fallasDeRegistro(r) {
  if (!esObjeto(r) || !Object.hasOwn(TIPOS, r.tipo)) return [{ campo: 'tipo', mensaje: 'Tipo de registro desconocido.' }];
  return fallasDeCampos([...DEL_SERVIDOR, ...COMUNES, ...TIPOS[r.tipo].campos], r);
}

// --- Reglas de significado -----------------------------------------------------------------------------------------

/** Los que hablan de salud. La ausencia y la vivienda no: pueden ser por la lluvia, y de un equipo pequeño hay que poder decirla. */
const DE_SALUD = CONTEOS.slice(0, 3);
/** Entre los sanos deben quedar por lo menos estas personas: si no, el total señala a cada una. Provisional. */
const RESTO_MIN = 5;
const falla = (campo, mensaje) => ({ campo, mensaje });

/** Una fecha con la forma correcta también debe existir: «2027-02-30» cumple el patrón. */
function fechaExiste(v) {
  const t = Date.parse(v);
  return !Number.isNaN(t) && new Date(t).toISOString().slice(0, 10) === v.slice(0, 10);
}

const senalaATodos = (n, dotacion) => n >= 5 && n <= dotacion && dotacion - n < RESTO_MIN;

/** Con 1 a 4 personas en total, hasta «menos de 5» dice quién: de uno, «menos de 5 enfermos» es esa persona. */
const equipoMinimo = (r) => r.dotacion > 0 && r.dotacion < 5 && (r.suprimido || CONTEOS.some((k) => r[k] !== null));

function reglasSalud(r) {
  if (equipoMinimo(r)) return [falla('dotacion', 'Con menos de 5 personas en el departamento, cualquier total señala a alguien. Deje vacíos los demás campos.')];
  // El mensaje no repite el número: la respuesta de error tampoco debe decirlo.
  const chicos = CONTEOS.filter((k) => r[k] !== null && r[k] > 0 && r[k] < 5).map((k) => falla(k, 'Un grupo de 1 a 4 personas se guarda como «menos de 5».'));
  if (r.suprimidos.some((k) => r[k] !== null)) chicos.push(falla('suprimidos', 'Dice «menos de 5» de un total que lleva una cifra.'));
  if (r.suprimido !== r.suprimidos.length > 0) chicos.push(falla('suprimido', 'No coincide con la lista de totales de menos de 5.'));
  if (r.nota !== '') chicos.push(falla('nota', 'La salud del personal no lleva nota: una frase puede señalar a una persona.'));
  return [...chicos, ...CONTEOS.filter((k) => r[k] > r.dotacion).map((k) => falla(k, 'No puede ser mayor que la dotación.')),
    ...DE_SALUD.filter((k) => senalaATodos(r[k], r.dotacion)).map((k) => falla(k, 'Abarca a casi todo el departamento y señalaría a cada persona. Déjelo vacío (se leerá «sin dato») y cuente a quienes faltan en «Ausentes».'))];
}

function reglasContinuidad(r) {
  if (r.estado === 'abierta' && r.causas.length) return [falla('causas', 'Si está abierta no lleva causas: quítelas o cambie el estado.')];
  if (r.estado !== 'abierta' && !r.causas.length) return [falla('causas', 'Elija por qué no atiende con normalidad: al menos una causa.')];
  return r.atiendeEn === r.sede ? [falla('atiendeEn', 'Elija otra sede: esta es la que no atiende.')] : [];
}

function reglasSede(r) {
  const u = r.umbralRio;
  const fallas = r.respaldo === r.sede ? [falla('respaldo', 'El respaldo debe ser otra sede.')] : [];
  if (u && u.caudalAlerta >= u.caudalDesborde) fallas.push(falla('umbralRio.caudalDesborde', 'El desborde debe ser mayor que la alerta.'));
  return fallas;
}

const LARGO_UBIGEO = { departamento: 2, provincia: 4, distrito: 6 };

/** Lo que un hecho dice de sí mismo tiene que cuadrar: una cifra con su unidad, un color con quién lo puso, una anulación con su motivo. */
function reglasHecho(r) {
  const fallas = [];
  const si = (mal, campo, mensaje) => { if (mal) fallas.push(falla(campo, mensaje)); };
  si(r.valor !== null && r.unidad === null, 'unidad', 'Diga qué cuenta la cifra: «locales cerrados», «personas».');
  si(r.inicio !== null && r.inicio > r.corte, 'inicio', 'No puede empezar después de la hora del dato.');
  si(r.danos !== null && Object.values(r.danos).every((v) => v === null), 'danos', 'Escriba al menos un daño, o quite la marca de «Agregar».');
  si(r.danos !== null && !['institucion', 'medio'].includes(r.fuenteClase), 'danos', 'Los daños salen de una institución o de un medio. Con otra fuente, quite la marca de «Agregar».');
  si(r.rango !== null && r.fuenteClase !== 'institucion', 'rango', 'El color lo pone una institución oficial. Con otra fuente, déjelo vacío.');
  si(r.rango !== null && r.confirmacion !== 'confirmado', 'rango', 'Lo que está por confirmar no lleva color. Confírmelo o deje el nivel vacío.');
  si(r.situacion === 'anulado' && r.nota.trim() === '', 'nota', 'Diga por qué se anula: queda en el historial.');
  return fallas;
}

function reglasExterno(r) {
  const n = LARGO_UBIGEO[r.ambito.nivel];
  const fallas = [...(r.vigenteHasta <= r.corte ? [falla('vigenteHasta', 'Debe ser después de la hora del dato.')] : []), ...reglasHecho(r)];
  if (n && !new RegExp(`^\\d{${n}}$`).test(r.ambito.codigo)) fallas.push(falla('ambito.codigo', `Escriba el UBIGEO de ${n} dígitos.`));
  if (r.ambito.nivel === 'nacional' && r.ambito.codigo !== 'PE') fallas.push(falla('ambito.codigo', 'Si es nacional, escriba PE.'));
  return fallas;
}

const diaLima = (utc) => new Date(Date.parse(utc) - 5 * 3600e3).toISOString().slice(0, 10);
const reglasInspeccion = (r) => (r.fecha > diaLima(r.corte) ? [falla('fecha', 'La visita no puede ser posterior a la hora del dato.')] : []);

const reglasIndicador = (r) => (r.nota === '' ? [] : [falla('nota', 'Un indicador lleva comentario, no nota.')]);

const REGLAS = {
  indicador: reglasIndicador, sede: reglasSede, continuidad: reglasContinuidad, salud_personal: reglasSalud, registro_externo: reglasExterno, inspeccion: reglasInspeccion,
};

const FECHAS = new Set(['utc', 'dia']);

/** Ocho o más dígitos seguidos, o un celular con espacios o guiones: un DNI o un teléfono, no una cifra de emergencia. */
const DATO_PERSONAL = /\d{8,}|\b9\d{2}[ -]\d{3}[ -]\d{3}\b/;

/** Los textos de un registro con su ruta («umbralRio.confirmadoPor»), también los que van dentro de un objeto. */
const textosDe = (campos, r, prefijo = '') => campos.flatMap((c) => {
  if (c.campos) return r[c.id] ? textosDe(c.campos, r[c.id], `${c.id}.`) : [];
  return c.tipo === 'texto' ? [{ id: prefijo + c.id, etiqueta: c.etiqueta, valor: r[c.id] ?? '' }] : [];
});

const fallasDeTextoLibre = (tipo, r) => textosDe([...COMUNES, ...TIPOS[tipo].campos], r).filter((t) => DATO_PERSONAL.test(t.valor))
  .map((t) => falla(t.id, `${t.etiqueta}: parece llevar un documento o un teléfono. Quítelo: aquí no van datos de personas.`));

/** Reglas que se comprueban con el registro solo. Se llama cuando la estructura ya está bien. */
export function reglasDeRegistro(tipo, r) {
  const fechas = [...COMUNES, ...TIPOS[tipo].campos].filter((c) => FECHAS.has(c.tipo) && r[c.id] !== null && !fechaExiste(r[c.id]));
  if (fechas.length) return fechas.map((c) => falla(c.id, `${c.etiqueta}: esa fecha no existe.`));
  return [...(REGLAS[tipo] || (() => []))(r), ...fallasDeTextoLibre(tipo, r)];
}

/** El identificador de un registro: «continuidad:DEMO-01». En los tipos libres lo elige quien lo crea. */
export function idDe(tipo, r, libre = '') {
  const { clave } = TIPOS[tipo];
  return `${tipo}:${clave ? clave.map((k) => r[k]).join(':') : libre}`;
}

export const LIBRE_RE = /^[a-z0-9-]{1,40}$/;

/** Lo que la persona escribe de un tipo (sin lo que pone el servidor). */
export const camposEditables = (tipo) => [...COMUNES, ...TIPOS[tipo].campos];

/** Convierte 1 a 4 en null antes de que el número salga del navegador, y anota cuáles fueron. Lo vacío queda como «no se sabe». */
export function suprimir(r) {
  const suprimidos = CONTEOS.filter((k) => Number.isInteger(r[k]) && r[k] > 0 && r[k] < 5);
  return { ...r, ...Object.fromEntries(suprimidos.map((k) => [k, null])), suprimido: suprimidos.length > 0, suprimidos };
}

/**
 * Un registro de salud de antes del 25 dic 2026 no dice cuáles totales eran de menos de 5, solo que había alguno. Se leen
 * todos los vacíos así, como hasta entonces: decir «no se sabe» de un grupo que sí existe sería peor.
 */
export function conSuprimidos(r) {
  if (!esObjeto(r) || r.suprimidos !== undefined || typeof r.suprimido !== 'boolean') return r;
  return { ...r, suprimidos: r.suprimido ? CONTEOS.filter((k) => r[k] === null) : [] };
}

const HECHO_NUEVO = ['detalle', 'inicio', 'situacion', 'danos', 'fuenteClase', 'confirmacion', 'referencia'];

/**
 * Un hecho externo anotado antes del 29 dic 2026, o enviado por una pestaña abierta desde entonces, no trae los campos nuevos.
 * El formulario de entonces pedía el nivel «que dio la institución»: con nivel se lee como oficial; sin él, por confirmar. Su tema, que tenía menos
 * opciones, es el que ya mostraban las pantallas.
 */
export function conHecho(r) {
  if (!esObjeto(r) || HECHO_NUEVO.some((k) => r[k] !== undefined)) return r; // a medias no es de antes: que se vea lo que falta
  const oficial = Number.isInteger(r.rango);
  const dimension = typeof r.hecho === 'string' ? temaEscrito(r.dimension, r.hecho) : r.dimension;
  return { ...r, dimension, detalle: null, inicio: null, situacion: 'en_curso', danos: null, fuenteClase: oficial ? 'institucion' : 'otra', confirmacion: oficial ? 'confirmado' : 'por_confirmar', referencia: null };
}

/** Cómo se lee un registro guardado antes de un cambio de su tabla de campos. */
const AL_DIA = { salud_personal: conSuprimidos, registro_externo: conHecho };
export const alDia = (tipo, r) => (AL_DIA[tipo] ? AL_DIA[tipo](r) : r);

/** Nivel de un río según el umbral de una sede. Sin confirmar es una referencia: nunca enciende nada. */
export function nivelDeRio(umbral, caudal) {
  if (!umbral || caudal === null || caudal === undefined) return { rango: null, referencia: false };
  if (!umbral.confirmadoPor) return { rango: null, referencia: true };
  if (caudal >= umbral.caudalDesborde) return { rango: 3, referencia: false };
  return { rango: caudal >= umbral.caudalAlerta ? 2 : 0, referencia: false };
}
