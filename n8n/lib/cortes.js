// Lectura del registro de interrupciones de la Sunass y de sus fichas. Lógica pura, sin red: la usan los nodos Code
// del flujo y las pruebas. Los nombres, correos y teléfonos de las fichas nunca salen de aquí.

const COLUMNAS = ['codigo', 'ubigeo', 'departamento', 'provincia', 'distrito', 'direccion', 'inicio', 'retorno_previsto', 'tipo', 'causa', 'motivo',
  'conexiones', 'cifra_dudosa', 'horario_dudoso', 'empresa', 'estado_registro', 'causa_origen', 'horas', 'horas_seguidas', 'densidad', 'alerta'];
const SIN_PRECISAR = 'Otra, sin precisar';
const TITULOS = { 1: 'CODIGO', 3: 'REGION', 4: 'EPS', 6: 'ESTADO', 9: 'FECHA/HORA DE INICIO',
  10: 'FECHA/HORA PREVISTA DE RESTABLECIMIENTO', 11: 'FECHA/HORA PREVISTA DE REAPERTURA', 12: 'TIPO DE INTERRUPCION', 13: 'SERVICIO AFECTADO', 14: 'MOTIVO' };
const ESTADOS = ['COMPLETO', 'INCOMPLETO', 'ANULADO'];
const TIPOS = ['PROGRAMADA', 'IMPREVISTA'];
const MAXIMO_CREIBLE = 100000;
const MAXIMO_POSIBLE = 10000000; // más que todas las conexiones del país: es otro número escrito en esa casilla

const limpio = (s) => String(s ?? '').replace(/\s+/g, ' ').trim();
const plano = (s) => limpio(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase();
const ENTIDADES = { amp: '&', lt: '<', gt: '>', quot: '"', nbsp: ' ', apos: "'" };
const sinHtml = (s) => limpio(s.replace(/<[^>]+>/g, ' ')
  .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n))
  .replace(/&(\w+);/g, (e, n) => ENTIDADES[n] ?? e));

// ---- Pedido: las dos fechas que escribe la persona ----

function leerFecha(texto, campo) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(limpio(texto));
  const f = m && new Date(Date.UTC(+m[1], m[2] - 1, +m[3]));
  if (!f || f.toISOString().slice(0, 10) !== m[0]) throw new Error(`«${campo}» debe ser una fecha AAAA-MM-DD; llegó «${limpio(texto)}»`);
  return m[0];
}

function comprobarPedido(desde, hasta) {
  const [d, h] = [leerFecha(desde, 'Desde'), leerFecha(hasta, 'Hasta')];
  const dias = (Date.parse(h) - Date.parse(d)) / 86400000 + 1;
  if (dias < 1) throw new Error(`«Desde» (${d}) es posterior a «Hasta» (${h})`);
  if (dias > 31) throw new Error(`El rango es de ${dias} días; pide como máximo 31 por corrida`);
  const aSunass = (f) => f.split('-').reverse().join('/');
  return { desde: d, hasta: h, desdeSunass: aSunass(d), hastaSunass: aSunass(h) };
}

// ---- Tabla del registro ----

function hora(texto) {
  const m = /^(\d\d)\/(\d\d)\/(\d\d) (\d\d:\d\d)/.exec(texto);
  if (!m) throw new Error(`Una hora del registro no se lee: «${texto.slice(0, 30)}»`);
  return `20${m[3]}-${m[2]}-${m[1]} ${m[4]}`;
}

// Las dos horas previstas difieren en una o dos horas. Más de tres días es un mes o un día mal escrito: el corte 079643 decía
// 28/12/26 en una y 28/01/27 en la otra.
const DISTAN = 3 * 86400000;
const enMs = (h) => Date.parse(`${h.replace(' ', 'T')}:00Z`);

/** La más tardía de las dos horas previstas o, si una está mal escrita, la más temprana que siga al inicio. La misma regla que `_fin`, en `python/enso/tablero/ext_sunass.py`. */
function retornoDe(inicio, ...previstas) {
  const siguen = previstas.filter((h) => h > inicio);
  const posibles = (siguen.length ? siguen : previstas).sort();
  const [primera, ultima] = [posibles[0], posibles.at(-1)];
  return enMs(ultima) - enMs(primera) > DISTAN ? primera : ultima;
}

const celdas = (fila, etiqueta) => [...fila.matchAll(new RegExp(`<${etiqueta}\\b[^>]*>([\\s\\S]*?)</${etiqueta}>`, 'g'))].map((m) => sinHtml(m[1]));

function comprobarTitulos(html) {
  const th = celdas(html, 'th').map(plano);
  const mal = Object.entries(TITULOS).filter(([i, t]) => th[i] !== t).map(([i, t]) => `${t} (columna ${i}: «${th[i] ?? ''}»)`);
  if (mal.length) throw new Error(`La tabla de la Sunass cambió de columnas: ${mal.join('; ')}`);
}

function leerFila(tr) {
  const c = celdas(tr, 'td');
  if (c.length < 15 || !/^\d{6}$/.test(c[1])) return null;
  const id = /name="int" value="([^"]+)"/.exec(tr);
  const inicio = hora(c[9]);
  const r = { codigo: c[1], id: id ? id[1] : '', empresa: c[4], estado: plano(c[6]), inicio, retorno: retornoDe(inicio, hora(c[10]), hora(c[11])),
    tipo: plano(c[12]), servicio: plano(c[13]), motivo: c[14] };
  if (!ESTADOS.includes(r.estado) || !TIPOS.includes(r.tipo) || r.servicio !== 'AGUA POTABLE' || !r.id) {
    throw new Error(`El corte ${r.codigo} trae un valor desconocido: ${r.estado}, ${r.tipo}, ${r.servicio}`);
  }
  return r;
}

/** Las filas del registro. Falla si cambió la tabla o si llegaron menos filas de las que la página dice tener. */
function leerRegistro(html, { desde, hasta }) {
  comprobarTitulos(html);
  const filas = (html.match(/<tr\b[\s\S]*?<\/tr>/g) || []).map(leerFila).filter(Boolean);
  const total = /Mostrando \d+ - \d+ de (\d+) registros/.exec(html);
  if (!total || +total[1] !== filas.length) throw new Error(`El registro dice tener ${total ? total[1] : 'un total ilegible de'} cortes y llegaron ${filas.length}`);
  const fuera = filas.filter((f) => f.inicio.slice(0, 10) < desde || f.inicio.slice(0, 10) > hasta);
  if (fuera.length) throw new Error(`La Sunass devolvió ${fuera.length} cortes fuera del rango pedido, como el ${fuera[0].codigo}`);
  return filas;
}

// ---- Qué fichas hace falta leer ----

const grupo = (r) => [r.empresa, r.inicio, r.retorno].join('|');

// Lo que la tabla del registro dice de un corte, escrito como queda en el CSV: si algo difiere, la empresa lo corrigió.
const DEL_REGISTRO = { inicio: (r) => r.inicio, retorno_previsto: (r) => r.retorno, tipo: (r) => r.tipo.toLowerCase(),
  estado_registro: (r) => r.estado.toLowerCase(), motivo: (r) => enFrase(r.motivo), empresa: (r) => r.empresa };

/** `modelo` dice si hay quien aclare una causa pendiente. Desde `revisarDesde` se relee todo: la ficha puede corregirse sin que cambie el registro. */
function cambio(r, previa, { modelo, revisarDesde }) {
  if (!previa || r.inicio.slice(0, 10) >= revisarDesde) return true;
  return (modelo && previa.causa_origen === 'pendiente') || Object.entries(DEL_REGISTRO).some(([c, de]) => sinFormula(de(r)) !== previa[c]);
}

/** El día desde el que se releen las fichas: `dias` días antes de hoy, en hora de Lima. */
const diaDeRevision = (dias, ahora = Date.now()) => new Date(ahora - 5 * 3600000 - dias * 86400000).toISOString().slice(0, 10);

/** Al releer una ficha no se pierde la causa que ya halló el modelo o el agente, salvo que la empresa cambie el motivo. */
function conservarCausa(fila, previa) {
  const sirve = fila.causa_origen === 'pendiente' && previa && ['modelo', 'agente'].includes(previa.causa_origen) && previa.motivo === fila.motivo;
  return sirve ? { ...fila, causa: previa.causa, causa_origen: previa.causa_origen } : fila;
}

/**
 * Los cortes nuevos o cambiados y los que comparten empresa y horario con ellos: solo así se reconoce un corte anotado dos veces.
 * `porReleer` son las fichas que fallaron antes: se piden con su grupo aunque en el registro no haya cambiado nada.
 */
function fichasPorLeer(filas, previas, opciones) {
  const conocidas = new Map(previas.map((p) => [p.codigo, p]));
  const vigentes = filas.filter((r) => r.estado !== 'ANULADO');
  const faltan = new Set(opciones.porReleer);
  const grupos = new Set(vigentes.filter((r) => faltan.has(r.codigo) || cambio(r, conocidas.get(r.codigo), opciones)).map(grupo));
  return vigentes.filter((r) => grupos.has(grupo(r)));
}

// ---- Ficha PDF ----

const PIE = /^(Fecha Impresión:|Sede Central Av\.|https:\/\/www\.sunass)/;
const enPagina = (t) => t.y < 765 && t.y > 62 && !PIE.test(t.texto);
const textoDeFicha = (trozos) => trozos.map((t) => t.texto.trim()).filter(Boolean).join('\n');
const entre = (t, a, b) => { const m = new RegExp(`${a}([\\s\\S]*?)${b}`).exec(t); return m ? limpio(m[1]) : ''; };

// Quien reporta firma dentro del texto libre, casi siempre en mayúsculas y tras una de estas palabras.
const FIRMA = /\b(REPORTR?A|INFORM[OA](?: EL)?|CAPATAZ|CAPTAZ|CAPT?|OPERARIO|SUPERVISOR|T[EÉ]CNICO|TEC|ING|SR|SRA|REP|INF)\b\.?:?(?: Y)?(?: (?!GRUPO|FUGA|ROTURA|FALTA|FALLA|BAJ|AVER|TUBER|CAMBIO|CON |POR |QUE |LOS |LAS |DEL )[A-ZÑÁÉÍÓÚ]{3,}){1,5}/g;
const INICIAL_Y_APELLIDO = /(?<!\p{L}|(?<!\p{L}{3})\.)[A-ZÑ][.,] ?[A-ZÑ]\p{L}{2,}/gu;
const INICIAL_SIN_PUNTO = /(?<!\p{L}|\b(?:MZ|LT|LOTE|ETAPA|SECTOR|ZONA|CA)\.? )[BCF-NP-SVWXZ] [A-ZÑ]{4,}/gu;

/** Quita correos, teléfonos, documentos y el nombre del encargado o de quien reporta, que la ficha repite dentro del texto libre. */
function sinPersonas(texto, encargado) {
  const partes = plano(encargado).split(' ').filter((p) => p.length > 2);
  return limpio(limpio(texto).replace(/\S+@\S+/g, '[correo]').replace(/\b\d{8,9}\b/g, '[número]')
    .replace(/\p{L}+/gu, (p) => (partes.includes(plano(p)) ? '' : p)).replace(FIRMA, '$1 [nombre]').replace(FIRMA, '$1 [nombre]')
    .replace(INICIAL_Y_APELLIDO, '[nombre]').replace(INICIAL_SIN_PUNTO, '[nombre]'));
}

const numero = (s) => +s.replace(/\D/g, '');

// Dónde empieza cada columna de la tabla de áreas, en puntos desde la izquierda. Medido en 277 fichas de diciembre de 2026.
const COLUMNAS_AREA = [['afectados', 494], ['unidades', 430], ['conexiones', 360], ['cuadrante', 297], ['sector', 235], ['localidad', 167], ['direccion', 100], ['distrito', 0]];

// Si la palabra llena justo la columna, la ficha se come el espacio («RESERVORIO» + «CR-195»). Se repone solo donde no hay duda:
// tras una coma, antes de un número o de un código como «CR-1», y tras RESERVORIO, la palabra que más lo sufre.
const faltaEspacio = (a, b) => (/,$/.test(a) && /^[\p{L}\d]/u.test(b)) || (/\p{L}$/u.test(a) && /^(\d|\p{Lu}{1,3}[-.]? ?\d)/u.test(b))
  || (/RESERVORIO$/.test(a) && /^(?!S\b)[\p{L}\d(]/u.test(b));

/** Una fila por área. La ficha parte las palabras largas sin guion y deja un espacio al final de las que terminan: casi siempre basta con unir. */
function leerAreas(trozos) {
  const negrita = trozos[0]?.fuente;
  const areas = []; let abierta = null;
  for (const t of trozos.filter(enPagina)) {
    if (t.fuente === negrita) {
      abierta = t.texto.trim() === 'ART. 76.5' ? Object.fromEntries(COLUMNAS_AREA.map(([c]) => [c, ''])) : null;
      if (abierta) areas.push(abierta);
    } else if (abierta) {
      const c = COLUMNAS_AREA.find(([, x]) => t.x >= x)[0];
      abierta[c] += (faltaEspacio(abierta[c], t.texto) ? ' ' : '') + t.texto;
    }
  }
  return areas.map((a) => Object.fromEntries(Object.entries(a).map(([k, v]) => [k, limpio(v)])));
}

const sinContacto = (s) => limpio(s).replace(/\S+@\S+/g, '').replace(/\b9\d{8}\b/g, '').replace(/^[-.\s]+$/, '');
const distintos = (lista) => [...new Set(lista.filter(Boolean))].join('; ');

// Un corte con cero conexiones afectadas no existe: es una casilla sin llenar.
const posible = (n) => (n > 0 && n < MAXIMO_POSIBLE ? n : '');

function leerFicha(trozos, codigo) {
  const t = textoDeFicha(trozos.filter(enPagina));
  if (!t.includes(`\nINT-${codigo}\n`)) throw new Error('la ficha no es la de este corte');
  const encargado = entre(t, 'Encargado de la comunicación:', 'Cargo de quien');
  const areas = leerAreas(trozos);
  return {
    departamento: entre(t, '\nDepartamento:', '\nProvincia:'),
    provincia: entre(t, '\nProvincia:', '\n(?:Medios de comunicación|Áreas afectadas)'),
    detalle: sinPersonas(entre(t, 'Detalle de motivo:', '\nFecha de inicio'), encargado).slice(0, 1500),
    conexiones: posible(areas.reduce((s, a) => s + numero(a.conexiones), 0)),
    distritos: areas.map((a) => a.distrito),
    // Unas 5 de cada 100 fichas traen «-» en la dirección: ahí va la localidad.
    direccion: distintos(areas.map((a) => sinContacto(a.direccion) || sinContacto(a.localidad))),
    lugar: areas.map((a) => [a.direccion, a.localidad, a.sector, a.cuadrante].join(' ')).join(' '),
  };
}

// ---- Lugar y causa ----

/** El distrito que escribió la empresa. A veces le agrega algo («MOQUEGUA - C.P. San Francisco»): vale el nombre más largo con el que empieza. */
function distritoDe(lugar, candidatos) {
  const t = `${plano(lugar)} `;
  return candidatos.filter((d) => t.startsWith(`${d.clave} `) || t.startsWith(`${d.clave}-`))
    .sort((a, b) => b.clave.length - a.clave.length)[0];
}

function ubicar(ficha, geo) {
  const dep = geo.departamentos.find((d) => plano(d.nombre) === plano(ficha.departamento));
  const prov = dep && geo.provincias.find((p) => p.ubigeo.startsWith(dep.ubigeo) && plano(p.nombre) === plano(ficha.provincia));
  const candidatos = prov ? geo.distritos.filter((d) => d.ubigeo.startsWith(prov.ubigeo)).map((d) => ({ ...d, clave: plano(d.nombre) })) : [];
  const hallados = new Map(ficha.distritos.map((l) => distritoDe(l, candidatos)).filter(Boolean).map((d) => [d.ubigeo, d.nombre]));
  const unico = hallados.size === 1 ? [...hallados.keys()][0] : '';
  return {
    ubigeo: unico || (prov ?? dep ?? { ubigeo: '' }).ubigeo,
    departamento: dep ? dep.nombre : ficha.departamento,
    provincia: prov ? prov.nombre : ficha.provincia,
    distrito: [...hallados.values()].join('; '),
  };
}

// Una quebrada explica un corte, salvo que sea claramente el nombre de un lugar: «AA.HH. Quebrada Verde», o «en Quebrada Verde»
// si nada en el texto dice que se activó, creció o arrastró algo.
const LUGAR_QUEBRADA = /\b(?:A\.? ?A?\.? ?H\.? ?H?\.?|ASENTAMIENTOS? HUMANOS?|URB(?:ANIZACION)?\.?|SECTOR|CALLE|JR\.?|JIRON|AV\.?|AVENIDA|PASAJE|PSJE\.?|BARRIO|ASOC(?:IACION)?\.?|CASERIO|ANEXO|CENTRO POBLADO|C\.? ?P\.?) (?:LAS? )?QUEBRADAS?\b(?![^.]{0,60}(?:SU ACTIVACION|ACTIVACION DE LA MISMA))/g;
const EN_QUEBRADA = /\bEN (?:LAS? )?QUEBRADAS? (?!(?:POR|DEBIDO|QUE|Y|A|DE|DEL|SE|CON)\b)[A-Z]+/g;
const OBRA_DE_QUEBRADA = /ACTIV|CAUDAL|ARRAS|LODO|SOCAV|INUND|LLEVO/;
function sinLugares(texto) {
  const t = texto.replace(LUGAR_QUEBRADA, '');
  return OBRA_DE_QUEBRADA.test(t) ? t : t.replace(EN_QUEBRADA, '');
}

// Las palabras que explican un corte imprevisto, de la que más dice a la que menos.
const REGLAS = [
  ['Lluvia, huaico o agua turbia', /TURBI|HUA[IY]CO|LLUVI|SEDIMENT|CRECID|INCREMENTO .{0,20}CAUDAL|DESLIZ|DERRUMB|DESCONGEL|QUEBRADA|DESPRENDIMIENTOS? DE (?:TERRENO|TIERRA|ROCA|PIEDRA|MATERIAL|TALUD)/],
  ['Falta de electricidad', /ELECTRIC[OA]?(?![A-Z])|ELECTRICIDAD|ENERGIA/],
  ['Falla de bomba o pozo', /BOMBA|POZO|BOMBEO|ELECTROMEC/],
  ['Bajo nivel de reservorio o baja presión', /BAJO NIVEL|BAJ[OA]S? PRESI|NIVEL(ES)? BAJO/],
];
const CAUSAS = [...REGLAS.map(([c]) => c), 'Rotura de tubería de agua potable', 'Fuga en conexión', 'Mantenimiento de redes secundarias',
  'Trabajos de mejoramiento/rehabilitación', 'Limpieza y desinfección de reservorio/cisterna', 'Cambio de válvula', 'Ejecución de empalme',
  'Rotura de tubería por tercero', 'Rotura de línea de impulsión', 'Problemas en colectores', 'Baja producción en planta', 'Limpieza o mantenimiento de planta de tratamiento', SIN_PRECISAR];
const enFrase = (s) => { const t = limpio(s).toLowerCase(); return t.charAt(0).toUpperCase() + t.slice(1); };

// Frases que nombran una bomba o un pozo sin que hayan fallado.
const SIN_FALLA = /MAL USO[^.]*?BOMBEO|OPTIMIZAR[^.]*/g;

/** La regla que explica un corte imprevisto. Si la empresa ya marcó una rotura y la ficha habla de la tubería, solo la lluvia dice algo más. */
function reglaPara(motivo, detalle) {
  const texto = sinLugares(plano(`${motivo} ${detalle}`)).replace(SIN_FALLA, '');
  const firme = motivo === 'PROBLEMAS EN COLECTORES' || (motivo.startsWith('ROTURA') && /TUBERIA|LINEA/.test(plano(detalle)));
  return REGLAS.slice(0, firme ? 1 : REGLAS.length).find(([, patron]) => patron.test(texto));
}

/** Manda lo que explica la ficha; si no dice nada reconocible, su motivo. «Otros» queda pendiente del modelo. */
function causaDe(tipo, motivo, detalle) {
  const m = plano(motivo);
  if (m === 'CORTE DE SERVICIO DE ELECTRICIDAD') return { causa: 'Falta de electricidad', causa_origen: 'ficha' };
  const regla = tipo === 'IMPREVISTA' && reglaPara(m, detalle);
  if (regla) return { causa: regla[0], causa_origen: 'regla' };
  return m === 'OTROS' ? { causa: SIN_PRECISAR, causa_origen: 'pendiente' } : { causa: enFrase(motivo), causa_origen: 'ficha' };
}

const siNo = (v) => (v ? 'si' : 'no');

/** La fila que se publica, más tres campos internos (con «_») que solo sirven para comparar y no llegan al CSV. */
function armarFila(r, ficha, geo) {
  return {
    codigo: r.codigo, ...ubicar(ficha, geo), direccion: ficha.direccion, inicio: r.inicio, retorno_previsto: r.retorno, tipo: r.tipo.toLowerCase(),
    ...causaDe(r.tipo, r.motivo, ficha.detalle), motivo: enFrase(r.motivo), conexiones: String(ficha.conexiones),
    cifra_dudosa: siNo(ficha.conexiones === '' || ficha.conexiones > MAXIMO_CREIBLE), horario_dudoso: siNo(r.retorno <= r.inicio),
    empresa: r.empresa, estado_registro: r.estado.toLowerCase(),
    _lugar: plano(ficha.lugar), _detalle: ficha.detalle,
  };
}

// ---- CSV ----

function leerCsv(texto) {
  const filas = []; let fila = [];
  for (const m of texto.replace(/^\ufeff/, '').matchAll(/(?:"((?:[^"]|"")*)"|([^",\r\n]*))(,|\r?\n|$)/g)) {
    fila.push(m[1] === undefined ? m[2] : m[1].replace(/""/g, '"'));
    if (m[3] !== ',') { filas.push(fila); fila = []; }
    if (m[3] === '') break;
  }
  if (filas.at(-1)?.join('') === '') filas.pop();
  const [titulos = [], ...resto] = filas;
  return resto.map((f) => {
    if (f.length !== titulos.length) throw new Error(`El CSV publicado trae una fila de ${f.length} columnas y deberían ser ${titulos.length}`);
    return Object.fromEntries(titulos.map((t, i) => [t, f[i]]));
  });
}

// Una celda que empieza con = + - @ se abriría como fórmula en una hoja de cálculo.
const sinFormula = (v) => String(v ?? '').replace(/^(?=[=+\-@])/, "'");
const celda = (v) => { const s = sinFormula(v); return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
const escribirCsv = (filas) => `${[COLUMNAS.join(','), ...filas.map((r) => COLUMNAS.map((c) => celda(r[c])).join(','))].join('\n')}\n`;

// ---- Respuesta del modelo y última comprobación ----

function leerRespuesta(texto) {
  const m = /\[[\s\S]*\]/.exec(String(texto ?? ''));
  try { const v = JSON.parse(m[0]); return Array.isArray(v) ? v : []; } catch { return []; }
}

/** Código → causa, solo con causas de la lista. «Otra, sin precisar» también es una respuesta: no se vuelve a preguntar. */
function causasDelModelo(respuestas) {
  const pares = respuestas.flatMap((r) => leerRespuesta(r.text ?? r.output)).filter((x) => x && CAUSAS.includes(x.causa));
  return new Map(pares.map((x) => [String(x.codigo), x.causa]));
}

/** Los cortes por clasificar, de veinte en veinte para gastar pocas consultas. El texto ya viene sin nombres, correos ni teléfonos. */
function lotesDe(filas) {
  const lotes = [];
  for (let i = 0; i < filas.length; i += 20) lotes.push(filas.slice(i, i + 20));
  return lotes.map((lote) => ({ causas: CAUSAS.map((c) => `- ${c}`).join('\n'),
    cortes: JSON.stringify(lote.map((f) => ({ codigo: f.codigo, texto: f._detalle.slice(0, 400) }))) }));
}

/** Qué pasó con la lectura. Que falten fichas no es «sin novedades»: se dice aparte, aunque el CSV no cambie. */
function resultadoDe({ cambio, fallidas }) {
  if (fallidas) return 'parcial';
  return cambio ? 'completo' : 'sin_novedades';
}

/**
 * Con demasiadas fichas sin leer no se publica: la corrida termina en error y n8n la guarda y avisa.
 * Las de `reintentos` ya habían fallado y siguen anotadas: que una falle otra vez no impide publicar lo demás ni el estado.
 */
const PERDIDA_MAXIMA = 0.2;
function comprobarCobertura(fallas, pedidas, reintentos = []) {
  const nuevas = fallas.filter((f) => !reintentos.includes(f.codigo));
  const primeras = pedidas - reintentos.length;
  if (nuevas.length > primeras * PERDIDA_MAXIMA) {
    throw new Error(`No se pudieron leer ${nuevas.length} de ${primeras} fichas; no se publica nada. La primera: ${nuevas[0].codigo}, ${nuevas[0].motivo}`);
  }
}

function comprobarSalida(r, plan) {
  const codigos = r.filas.map((f) => f.codigo);
  if (new Set(codigos).size !== codigos.length) throw new Error('Hay códigos repetidos después de quitar duplicados; no se publica');
  const mala = r.filas.find((f) => COLUMNAS.some((c) => f[c] === undefined));
  if (mala) throw new Error(`Al corte ${mala.codigo} le falta una columna; no se publica`);
  const hay = new Set(codigos);
  const explicados = new Set([...r.anulados, ...r.mismo_corte.map((p) => p.sale)]);
  const perdidos = plan.previas.filter((f) => !hay.has(f.codigo) && !explicados.has(f.codigo));
  if (perdidos.length) throw new Error(`Se perderían ${perdidos.length} cortes ya publicados, como el ${perdidos[0].codigo}; no se publica`);
}

// @export
module.exports = { COLUMNAS, CAUSAS, SIN_PRECISAR, comprobarPedido, leerRegistro, retornoDe, fichasPorLeer, diaDeRevision, conservarCausa, resultadoDe, comprobarCobertura, leerFicha, sinPersonas, ubicar, causaDe, armarFila, leerCsv, escribirCsv,
  causasDelModelo, lotesDe, comprobarSalida, plano, limpio };
