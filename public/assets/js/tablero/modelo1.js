// Pantalla 1, «Cómo amaneció»: qué dice cada fila. Funciones puras, sin HTML.
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { daNivel, indicadores, internoQueCuenta, termino } from './afuera.js';
import { cambio, cambioNivel, cifra, deBoletin, frenteA, nombreDe, PALABRA, semanaDe } from './cifras.js';
import { CAUSA, porLugar, sedesActivas } from './contraste.js';
import { esSuprimido } from './reglas.js';
import { cuando, diaLima, diaSemana, horasDesde, ms } from './tiempo.js';

export { cifra, nombreDe, PALABRA };

export const DIMENSIONES = [
  ['lluvia', 'Lluvia'], ['rios', 'Ríos y embalses'], ['quebradas', 'Quebradas'], ['agua', 'Agua'], ['transporte', 'Transporte'],
  ['salud', 'Salud'], ['impacto', 'Impacto humano'], ['social', 'Problemas sociales'], ['alimentos', 'Alimentos'], ['enfen', 'ENFEN'],
];

/** Cuántos lugares nombra una fila. */
export const NOMBRADOS = 2;

/** «Piura, Tumbes y 3 más». */
export function enumera(nombres, max = NOMBRADOS) {
  const u = [...new Set(nombres)];
  const visibles = u.slice(0, max), resto = u.length - visibles.length;
  if (resto > 0) return `${visibles.join(', ')} y ${resto} más`;
  return visibles.length > 1 ? `${visibles.slice(0, -1).join(', ')} y ${visibles.at(-1)}` : visibles[0] || '';
}

/** Los lugares en el orden en que importan: primero donde hay sedes propias y después donde más provincias comparten el
 * peor nivel. En orden alfabético, Piura con siete provincias en rojo quedaba escondida detrás de «y 3 más». */
function porExtension(lista, interno) {
  const depto = (i) => (/^\d+$/.test(i.ambito.codigo) ? i.ambito.codigo.slice(0, 2) : '');
  const propios = new Set(interno ? sedesActivas(interno).map((s) => s.ubigeo.slice(0, 2)) : []);
  const cuenta = new Map();
  const clave = (i) => `${depto(i)}:${i.rango}:${i.estado}`;
  for (const i of lista) if (i.ambito.nivel === 'provincia') cuenta.set(clave(i), (cuenta.get(clave(i)) || 0) + 1);
  const peso = (i) => propios.has(depto(i)) * 1000 + (cuenta.get(clave(i)) || 0);
  return [...lista].sort((a, b) => peso(b) - peso(a));
}

const vivo = (i) => i.estado === 'vigente';
export const masViejo = (l) => l.map((i) => i.datosHasta).filter(Boolean).sort()[0] || null;

const esEstacion = (i) => i.ambito.nivel === 'estacion';
export const esEmbalse = (i) => i.familia === 'embalse';
/** De dos embalses, el más vacío; uno sin cifra no es el más vacío. */
export const masVacio = (a, b) => (a.valor === null) - (b.valor === null) || a.valor - b.valor;

/** Cómo se llama un departamento: como lo escribe la fuente o, si solo dio partes de él, como está en el catálogo. */
const nombreDep = (codigo, lista, ambito) => lista.find((i) => i.ambito.codigo === codigo)?.ambito.nombre || DEP_NAMES[codigo] || ambito.nombre;

/** Las provincias que se pueden contar: las del aviso de lluvia vienen todas. Del de quebradas llegan solo las que tienen aviso, así que
 * «5 de 7» diría un total que no es. */
const contable = (i) => i.ambito.nivel === 'provincia' && i.familia !== 'aviso-quebradas';

/** El nombre de un departamento en ese nivel, con la parte que lo tiene: «Talara (Piura)» o «Piura (3 de 8 provincias)».
 * El nivel de un departamento es el más alto de sus provincias: decir solo «Piura» mandaría gente al otro extremo. */
function parte({ ambito, clase }, peores, lista) {
  const codigo = ambito.codigo.slice(0, 2);
  const suyas = (l) => l.filter((i) => contable(i) && i.ambito.codigo.startsWith(codigo));
  const enNivel = suyas(peores), todas = suyas(lista), nombre = nombreDep(codigo, lista, ambito);
  // Un huaico escrito a mano es de su distrito. Los de un aviso no se nombran uno por uno: el 28-12-2026 eran 332.
  if (ambito.nivel === 'distrito' && clase === 'manual' && !enNivel.length) return `${ambito.nombre} (${nombre})`;
  if (enNivel.length === 1 && enNivel[0].ambito.nombre !== nombre) return `${enNivel[0].ambito.nombre} (${nombre})`;
  if (enNivel.length === 1) return `la provincia de ${nombre}`; // «Tumbes, provincia y Chiclayo» se leía como tres lugares
  return enNivel.length && enNivel.length < todas.length ? `${nombre} (${enNivel.length} de ${todas.length} provincias)` : nombre;
}

/** ¿Su código es el de un departamento, una provincia o un distrito? */
export const conUbigeo = (i) => /^\d+$/.test(i.ambito.codigo) && !['estacion', 'punto', 'cuenca'].includes(i.ambito.nivel);

/** Los lugares de una lista, con lo que se sabe de cada uno: las estaciones por su nombre, con lo escrito a mano, que es de otro
 * lugar y no un resumen de ellas; o, si no hay, uno por departamento.
 * El total nacional no es un lugar si hay otros más finos. */
export function lugaresDe(peores, lista) {
  const hayEstacion = peores.some(esEstacion);
  const finos = peores.filter((i) => i.ambito.nivel !== 'nacional' && (!hayEstacion || esEstacion(i) || i.clase === 'manual'));
  const son = new Map();
  for (const i of finos.length ? finos : peores) {
    const nombre = conUbigeo(i) ? parte(i, peores, lista) : i.ambito.nombre;
    son.set(nombre, [...(son.get(nombre) || []), i]);
  }
  return son;
}
const lugares = (peores, lista) => enumera([...lugaresDe(peores, lista).keys()]);

/** Lo que no se pudo leer de lo que da nivel. Una estación suelta va en el detalle, salvo que su última lectura fuera
 * naranja o roja: una crecida es justo lo que deja muda a una estación. */
function sinLeer(lista) {
  const faltan = lista.filter((i) => !vivo(i) && daNivel(i) && (!esEstacion(i) || i.rango >= 2));
  const lugaresQueFaltan = faltan.some((i) => i.ambito.nivel !== 'nacional') ? faltan.filter((i) => i.ambito.nivel !== 'nacional') : faltan;
  return enumera(lugaresQueFaltan.sort((a, b) => (b.rango ?? 0) - (a.rango ?? 0))
    .map((i) => (i.rango >= 2 ? `${i.ambito.nombre}, que estaba en ${PALABRA[i.rango].toLowerCase()}` : i.ambito.nombre)));
}

/** Después de tres días, un nivel que no se pudo volver a leer ya no va en el titular: queda en su fila, con su fecha. Es el
 * plazo con que el robot deja de contar una estación muda (``HORAS_MUDA`` en ``ext_senamhi.py``). */
const HORAS_MUDA = 72;

/** Los que tenían nivel y callan. No el de un aviso que llegó a su término ni lo escrito a mano que venció: esos terminaron. */
const quedaron = (lista) => lista.filter((i) => i.estado === 'atrasado' && i.clase !== 'manual' && i.rango > 0 && !termino(i));

/** De esos, los que dan el nivel de la fila. El resumen de ríos del país o de un departamento repite el nivel de su estación muda con la
 * hora de otra: si está la estación, vale la suya. */
function callan(lista) {
  const l = quedaron(lista).filter(daNivel);
  return l.filter((i) => i.familia !== 'rio-umbral' || !l.some((e) => esEstacion(e) && e.rango === i.rango));
}

/** El nivel más alto que tenía lo que dejó de llegar, dónde y de cuándo es (con varios lugares, la hora del más viejo). Una fuente que calla no puede parecer una
 * mejora, y un nivel de hace semanas no tapa a uno que calló hoy. Lo escrito a mano no calla: tiene su propio término. */
function ultimoNivel(lista, ahora) {
  const todos = callan(lista), nuevos = todos.filter((i) => horasDesde(i.datosHasta, ahora) <= HORAS_MUDA);
  const callados = nuevos.length ? nuevos : todos;
  if (!callados.length) return null;
  const rango = Math.max(...callados.map((i) => i.rango)), peores = callados.filter((i) => i.rango === rango);
  return { rango, donde: lugares(peores, lista), hora: masViejo(peores), peores, reciente: nuevos.length > 0 };
}

/** El nivel más alto que se sabe de una fila, también el de una fuente que calla. */
export const ultimoRango = (f) => Math.max(rangoDe(f), ...quedaron(f.lista).map((i) => i.rango));

export const estabaEn = ({ rango, donde }) => `estaba en ${PALABRA[rango].toLowerCase()} en ${donde}`;

/** La fila cuando alguna fuente da nivel. Un «sin peligro» con otra fuente de avisos caída no se puede afirmar. */
function conNivel(lista) {
  const leidos = lista.filter((i) => vivo(i) && i.rango !== null).sort((a, b) => b.rango - a.rango);
  if (!leidos.length) return null;
  const rango = leidos[0].rango;
  const caida = lista.find((i) => !vivo(i) && daNivel(i));
  if (rango === 0 && caida) return { chip: 'sin_dato', palabra: 'Incompleto', texto: `Falta: ${caida.nombre.toLowerCase()} (${caida.institucion})`, hora: leidos[0].datosHasta };
  const peores = leidos.filter((i) => i.rango === rango);
  const texto = rango === 0 ? 'Ninguna zona con aviso' : lugares(peores, lista);
  return { chip: `r${rango}`, palabra: PALABRA[rango], texto, hora: masViejo(peores), peores, falta: sinLeer(lista), modelo: peores.every((i) => i.clase === 'modelo') };
}

/** Un reporte oficial antes que un recuento de notas de prensa, y lo que ya pasó antes que lo que un modelo prevé: 7 vías
 * cortadas importan más que 13 notas o que 634 km con crecida posible. */
export const respaldo = (i) => (i.clase === 'modelo' ? 2 : i.fuente === 'titulares' ? 1 : 0);
const nacionalPrimero = (a, b) => respaldo(a) - respaldo(b) || (b.ambito.nivel === 'nacional') - (a.ambito.nivel === 'nacional')
  || esEmbalse(a) - esEmbalse(b) || (esEmbalse(a) ? masVacio(a, b) : (b.valor ?? 0) - (a.valor ?? 0)); // de los embalses, el más vacío, y después de lo que se cuenta

const delPais = (lista, familia) => lista.find((i) => i.familia === familia && i.ambito.codigo === 'PE' && vivo(i) && i.valor !== null);

/** El total del año, si no hay semana que mostrar: solo crece y no dice si hoy está peor. El período sale de su nombre. */
function dengueDelAnio(lista) {
  const i = delPais(lista, 'dengue-casos');
  const que = i && /^Casos de dengue de (.+)$/.exec(i.nombre);
  return que ? { texto: `Dengue: ${fmtNumber(i.valor)} casos en ${que[1]}`, hora: i.datosHasta, dichos: [i] } : null;
}

/** Dengue: los casos de la última semana cerrada y, si se puede comparar, cuánto cambió. */
function dengue(lista, corto) {
  const cambia = delPais(lista, 'dengue-cambio'), semana = delPais(lista, 'dengue-se');
  if (!semana) return dengueDelAnio(lista);
  const texto = `Dengue: ${fmtNumber(semana.valor)} casos ${semanaDe(semana.nombre) || 'en una semana'}`;
  if (!cambia) return { texto, hora: semana.datosHasta, dichos: [semana] };
  const contra = frenteA(cambia.valor, !corto ? 'la semana anterior' : cambia.valor === 0 && 'la anterior');
  return { texto: `${texto}, ${contra}`, hora: semana.datosHasta, dichos: [semana, cambia] };
}

/** Muertes por toda causa del último mes cerrado, contra el mismo mes del año anterior. «Por toda causa» va siempre: no son
 * muertes por lluvias ni por dengue. El mes sale del nombre que arma ``ext_defunciones.py``. */
function muertes(lista) {
  const i = delPais(lista, 'defunciones-cambio');
  const mes = i && /^Muertes por toda causa en (\p{L}+) frente a /u.exec(i.nombre);
  return mes ? { texto: `muertes por toda causa en ${mes[1]}: ${frenteA(i.valor, 'hace un año')}`, hora: i.datosHasta, dichos: [i] } : null;
}

/** Salud: dengue y, si hay, muertes. ``asunto``: de qué es la primera cifra; junto a las muertes, sus casos se leerían como muertes. Si no hay ninguna cifra vigente de dengue se dice: es lo que esa fila muestra siempre. */
function deSalud(lista) {
  const m = muertes(lista), d = dengue(lista, Boolean(m));
  if (!m && !d) return null;
  const texto = [d ? d.texto : 'Dengue: sin dato al día', m?.texto].filter(Boolean).join('; ');
  return { chip: 'conteo', palabra: 'Conteo', texto, hora: (d || m).hora, boletin: true, asunto: d ? 'Dengue' : '', dichos: [d, m].flatMap((x) => x?.dichos || []) };
}

function soloConteo(lista) {
  const [i] = lista.filter((x) => vivo(x)).sort(nacionalPrimero);
  if (!i) return null;
  return { chip: 'conteo', palabra: i.valor === null ? 'Estado' : 'Conteo', texto: `${nombreDe(i)}${i.ambito.nivel === 'nacional' ? '' : `, ${i.ambito.nombre}`}`, hora: i.datosHasta, boletin: deBoletin(i), modelo: i.clase === 'modelo', de: i };
}

/** Los estados que una institución nombra sin darles color, como el del ENFEN: ninguna cuenta de niveles los ve. */
export const sinColor = (lista) => lista.filter((i) => i.nivel?.texto && i.rango === null);

export const mayuscula = (x) => x.charAt(0).toUpperCase() + x.slice(1);

/** El indicador de un nivel que ya no llega, si es de un solo lugar: solo entonces su cifra es la de ese nivel. */
const unLugar = (peores) => (peores.length === 1 && peores[0].ambito.nivel !== 'nacional' ? peores[0] : null);

/** Si la fuente que da el nivel está caída o atrasada, un conteo de otra no la reemplaza: la fila dice lo que falta. */
function sinVigente(todos, ahora) {
  const conNivelPropio = todos.filter((i) => !vivo(i) && daNivel(i));
  const lista = conNivelPropio.length ? conNivelPropio : todos;
  const [i] = lista.filter((x) => x.estado === 'atrasado').sort(nacionalPrimero);
  const antes = ultimoNivel(todos, ahora);
  if (antes) return { chip: 'atrasado', palabra: 'Atrasado', texto: mayuscula(estabaEn(antes)), hora: antes.hora, de: unLugar(antes.peores) };
  if (i) return { chip: 'atrasado', palabra: 'Atrasado', texto: sinColor([i]).length ? `Decía: ${i.nivel.texto}` : i.motivo, hora: i.datosHasta, boletin: deBoletin(i), de: i };
  return { chip: 'sin_dato', palabra: 'Sin dato', texto: lista[0]?.motivo || 'Ninguna fuente conectada', hora: null };
}

/** Qué cuenta el número, cuando su unidad sola no lo dice. */
const CUENTA = { 'umbral-lluvia': 'sobre su umbral', 'rio-umbral': 'sobre su umbral' };

/** El número que acompaña a un nivel: el del propio lugar en ese nivel. El de otro lugar no: «Piura, 72,5 %» con el embalse
 * de Arequipa sería falso. Un total del país solo si se sabe decir qué cuenta (``CUENTA``): «Piura, 634,8 km» con los
 * kilómetros de todo el Perú se leía como de Piura. */
function deNivel(peores, lista) {
  const donde = new Set(peores.map((i) => i.ambito.codigo));
  const propio = (i) => peores.includes(i) * 4 + Boolean(i.anterior) * 2 + (i.ambito.nivel === 'nacional');
  return lista.filter((i) => vivo(i) && cifra(i) && (donde.has(i.ambito.codigo) || (i.ambito.nivel === 'nacional' && CUENTA[i.familia]))).sort((a, b) => propio(b) - propio(a))[0];
}

/** ¿La cifra es de todo el país y la fila nombra un lugar? */
const esAjeno = (i, peores) => i.ambito.nivel === 'nacional' && Boolean(peores?.some((p) => p.ambito.nivel !== 'nacional'));

function numero(fila, lista, ahora) {
  const hecho = fila.peores?.find((i) => i.clase === 'manual');
  if (hecho) return { cifra: escrito(hecho), cambio: '', da: hecho };
  const i = fila.de || (fila.peores && deNivel(fila.peores, lista));
  if (!i || fila.chip === 'sin_dato') return { cifra: '', cambio: '' };
  return { cifra: [cifra(i), CUENTA[i.familia], esAjeno(i, fila.peores) && 'en todo el Perú'].filter(Boolean).join(' '), cambio: cambio(i, ahora), da: i };
}

const LARGO = 90;
/** Lo que alguien escribió a mano al registrar un nivel, que es lo que explica el color, y su propia cifra. La de otro
 * indicador no: «Huaico en Chosica: 42 distritos» le daba al huaico la cuenta de todo el país. */
function escrito(i) {
  const nombre = i.nombre.length > LARGO ? `${i.nombre.slice(0, LARGO).trimEnd()}…` : i.nombre;
  return [nombre, cifra(i)].filter(Boolean).join(': ');
}

/** Lo que calla y todavía cuenta para el titular. */
function silencio(lista, ahora) {
  const antes = ultimoNivel(lista, ahora);
  return antes?.reciente ? { ...antes, cuando: cuando(antes.hora, ahora) } : null;
}

/** Las diez filas de «Afuera». ``dichos``: los indicadores cuyo número ya da la fila. */
export function afuera(docs, ahora) {
  const todos = indicadores(docs, ahora);
  return DIMENSIONES.map(([id, titulo]) => {
    const lista = porExtension(todos.filter((i) => i.dimension === id), internoQueCuenta(docs));
    const caida = lista.some((i) => !vivo(i) && daNivel(i));
    const nivel = conNivel(lista), antes = cambioNivel(nivel?.peores || [], ahora, (l) => lugares(l, lista));
    const fila = nivel || (!caida && (deSalud(lista) || soloConteo(lista))) || sinVigente(lista, ahora);
    const { da, ...num } = numero(fila, lista, ahora);
    return { id, titulo, lista, faltan: lista.filter((i) => !vivo(i)).length, antes: silencio(lista, ahora), nuevo: antes.nuevo, nivelAntes: antes.texto, ...fila, ...num, dichos: fila.dichos || (da ? [da] : []) };
  });
}

// --- Adentro ------------------------------------------------------------------------------------------------------

/** Un bloque interno vence si alguno de sus registros pasó su plazo o nunca llegó. Hora: la del más viejo. */
function vigenciaDe(tipo, interno, ahora) {
  const max = interno.configuracion.maxHoras[tipo] ?? Infinity;
  const suyos = interno.registros.filter((r) => r.tipo === tipo);
  // Uno vencido está en las dos listas: se une por su ámbito, que es su id sin el tipo.
  const quienes = new Map(interno.faltantes.filter((f) => f.tipo === tipo).map((f) => [f.ambito, { ambito: f.ambito, ultimo: f.ultimoCorte, maxHoras: f.maxHoras }]));
  for (const r of suyos) if (horasDesde(r.corte, ahora) > max) { const ambito = r.id.slice(tipo.length + 1); quienes.set(ambito, { ambito, ultimo: r.corte, maxHoras: max }); }
  const cortes = suyos.map((r) => r.corte).sort();
  const nada = suyos.every((r) => horasDesde(r.corte, ahora) > max);
  return { vencidos: quienes.size, quienes: [...quienes.values()], hora: cortes[0] || null, ultimo: cortes.at(-1) || null, hay: suyos.length > 0, nada };
}

const suma = (l, f) => l.reduce((a, x) => a + f(x), 0);
const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;

/** Cuántas agencias tienen afuera un nivel naranja o rojo: es lo primero que se pregunta al llegar un aviso. Aquellas cuyo
 * aviso dejó de llegar se dicen aparte: sin eso, la cuenta bajaría sola. */
function bajoAviso(tabla) {
  const suyas = tabla.filter((x) => x.clase === 'agencia'), altas = suyas.filter((x) => x.rango >= 2).length;
  const sinSaber = suyas.filter((x) => x.falta && !(x.rango >= 2)).length;
  const partes = [altas && `${fmtNumber(altas)} en zona naranja o roja`, sinSaber && `${fmtNumber(sinSaber)} con el aviso vencido o sin leer`].filter(Boolean);
  return partes.length ? `${partes.join('; ')}. ` : '';
}

function agencias(interno, ahora, tabla) {
  const max = interno.configuracion.maxHoras.continuidad, registro = porLugar(interno, ahora);
  const estados = sedesActivas(interno).filter((s) => s.clase === 'agencia').map((s) => registro('continuidad', s.sede))
    .map((c) => (c && c.estado && c.horas <= max ? c : null));
  const son = (...e) => estados.filter((c) => c && e.includes(c.estado));
  const cerradas = son('cerrada', 'no_aperturo'), sinDato = estados.filter((c) => !c).length;
  const partes = [cerradas.length && `${n(cerradas.length, 'cerrada', 'cerradas')} por ${enumera(cerradas.flatMap((c) => c.causas.map((x) => CAUSA[x])))}`,
    son('restringida').length && `${n(son('restringida').length, 'con restricciones', 'con restricciones')}`, sinDato && `${fmtNumber(sinDato)} sin dato`];
  return {
    id: 'continuidad', nada: sinDato === estados.length, titulo: 'Agencias que atienden', grande: `${fmtNumber(son('abierta', 'restringida').length)} de ${fmtNumber(estados.length)}`,
    texto: partes.filter(Boolean).join('; ') || 'Ninguna cerrada',
    extra: `${bajoAviso(tabla)}Clientes impactados: ${conteo(estados, 'clientesImpactados')}; cajeros caídos: ${conteo(estados, 'cajerosSinServicio')}`,
  };
}

function infraestructura(interno) {
  const l = interno.registros.filter((r) => r.tipo === 'infraestructura');
  const mal = l.filter((r) => ['moderado', 'severo'].includes(r.dano) && r.avance !== 'terminado');
  const fechas = mal.map((r) => r.terminoEstimado).filter(Boolean).sort(), sinFecha = mal.length - fechas.length;
  const sinEvaluar = l.filter((r) => r.dano === 'no_evaluado').length;
  const plazo = fechas.length ? `la última termina el ${diaSemana(fechas.at(-1))}` : '';
  return {
    id: 'infraestructura', titulo: 'Infraestructura', grande: n(mal.length, 'sede', 'sedes'), texto: 'con daño moderado o severo',
    extra: [plazo, sinFecha && `${fmtNumber(sinFecha)} sin fecha`, sinEvaluar && `${fmtNumber(sinEvaluar)} sin evaluar`].filter(Boolean).join('; '),
  };
}

/** «12», «al menos 12» si alguien no lo dijo, o «sin dato». Un hueco no es un cero. */
function conteo(registros, campo) {
  const dichos = registros.filter((r) => r && r[campo] !== null);
  if (!dichos.length) return 'sin dato';
  return conHuecos(suma(dichos, (r) => r[campo]), registros.length - dichos.length);
}

/** «Al menos 0» no dice nada: con cero, lo que importa es que falta alguien por responder. */
function conHuecos(total, faltan) {
  if (!faltan) return fmtNumber(total);
  return total ? `al menos ${fmtNumber(total)}` : `0 en lo reportado, ${faltan === 1 ? 'falta un dato' : `faltan ${fmtNumber(faltan)} datos`}`;
}

/** Suma de un conteo de personas. Un grupo de 1 a 4 llega suprimido: se lee «menos de 5», nunca cero ni vacío. */
export function personas(registros, campo) {
  const dichos = registros.filter((r) => r[campo] !== null), total = suma(dichos, (r) => r[campo]);
  const suprimidos = registros.filter((r) => r[campo] === null && esSuprimido(r, campo)).length;
  const faltan = registros.length - dichos.length - suprimidos;
  if (!registros.length || faltan === registros.length) return 'sin dato';
  if (suprimidos) return total ? `más de ${fmtNumber(total)}` : suprimidos === 1 ? 'menos de 5' : 'pocos, en grupos de menos de 5';
  return conHuecos(total, faltan);
}

function salud(interno) {
  const l = interno.registros.filter((r) => r.tipo === 'salud_personal');
  return {
    id: 'salud_personal', titulo: 'Salud del personal', grande: personas(l, 'enfermos'), texto: `enfermos; ${personas(l, 'ausentes')} ausentes`,
    extra: `Internados: ${personas(l, 'internados')}. Críticos: ${personas(l, 'criticos')}. Con la vivienda afectada: ${personas(l, 'viviendasAfectadas')}`,
  };
}

export const FUNCION = { monitoreo: 'monitoreo', gestion_riesgo: 'gestión del riesgo', brigada: 'brigada', supervision: 'supervisión', vigilancia: 'vigilancia', analitica: 'analítica' };
export const SISTEMA = { alarmas: 'alarmas', cctv: 'cámaras', radio: 'radio', central: 'central' };

function equipo(interno) {
  const l = interno.registros.filter((r) => r.tipo === 'equipo_seguridad');
  const [peor] = l.filter((r) => r.disponible < r.requerido).sort((a, b) => (b.requerido - b.disponible) - (a.requerido - a.disponible));
  const caidos = [...new Set(l.flatMap((r) => r.sistemasCaidos))].map((s) => SISTEMA[s]);
  return {
    id: 'equipo_seguridad', titulo: 'Equipo de seguridad', grande: `${fmtNumber(suma(l, (r) => Math.min(r.disponible, r.requerido)))} de ${fmtNumber(suma(l, (r) => r.requerido))}`,
    texto: peor ? `puestos cubiertos; falta más en ${FUNCION[peor.funcion]}` : 'puestos cubiertos',
    extra: `${n(suma(l, (r) => r.reserva), 'persona', 'personas')} en reserva${caidos.length ? `; fallan: ${caidos.join(', ')}` : ''}`,
  };
}

function entorno(interno, ahora) {
  const max = interno.configuracion.maxHoras.entorno;
  const l = interno.registros.filter((r) => r.tipo === 'entorno' && horasDesde(r.corte, ahora) <= max);
  const con = (a) => l.filter((r) => r.acceso === a).length;
  const revisadas = new Set(l.filter((r) => r.acceso !== 'sin_dato').map((r) => r.sede)).size, sedes = sedesActivas(interno).length;
  const islas = con('isla'), cuantas = n(islas, 'isla', 'islas'), parcial = revisadas < sedes;
  return {
    id: 'entorno', nada: !revisadas, titulo: 'Entorno', grande: parcial && islas ? `al menos ${cuantas}` : cuantas,
    texto: parcial && !islas ? (revisadas === 1 ? 'en la única sede revisada' : `en las ${fmtNumber(revisadas)} sedes revisadas`) : 'no se puede llegar',
    extra: `${n(con('parcial'), 'acceso parcial', 'accesos parciales')}; ${fmtNumber(sedes - revisadas)} de ${fmtNumber(sedes)} sin revisar`,
  };
}

const BLOQUES = { continuidad: agencias, infraestructura, salud_personal: salud, equipo_seguridad: equipo, entorno };
/** Qué era el número grande de un bloque, cuando el número solo no lo dice. */
const ERA = { continuidad: ' agencias atendían', infraestructura: ' con daño', salud_personal: ' enfermos', equipo_seguridad: ' puestos cubiertos', entorno: '' };

/** Un bloque del que no queda ningún reporte vigente: ni cero ni el número de antes en grande, sino «Sin dato» y, debajo,
 * lo último que se supo con su hora. «0 islas» con todo vencido se leía como «ya se puede llegar a todas». */
function sinReporte(b, v, interno, ahora, tabla) {
  const extra = b.id === 'continuidad' ? bajoAviso(tabla).trim() : '';
  if (!v.hay) return { grande: 'Sin dato', texto: 'Nadie registró este bloque', extra, nada: true };
  const antes = BLOQUES[b.id](interno, ms(v.ultimo), tabla);
  const texto = antes.nada || antes.grande === 'sin dato' ? 'Ningún reporte vigente' : `Lo último: ${antes.grande}${ERA[b.id]}, ${cuando(v.ultimo, ahora)}`;
  return { grande: 'Sin dato', texto, extra, nada: true };
}

/** Los cinco bloques de «Adentro». Un bloque sin ningún registro vigente dice «sin dato», no cero. */
export function adentro(interno, ahora, tabla = []) {
  if (!interno) return null;
  return Object.values(BLOQUES).map((arma) => {
    const b = arma(interno, ahora, tabla), v = vigenciaDe(b.id, interno, ahora), nada = Boolean(b.nada || v.nada);
    return { ...b, ...v, nada, ...(nada ? sinReporte(b, v, interno, ahora, tabla) : {}) };
  });
}

/** Agrega a cada bloque cómo estaba ayer. Si a ayer le faltaban reportes se dice: sin eso, «ayer: 60 de 100» parecería una
 * mejora. Sin documento de ayer no se agrega nada. */
export function conAyer(bloques, docAyer) {
  if (!bloques || !docAyer) return bloques;
  const antes = new Map(adentro(docAyer, ms(docAyer.generadoEn)).map((b) => [b.id, b]));
  return bloques.map((b) => ({ ...b, ayer: textoAyer(b, antes.get(b.id)) }));
}

function textoAyer(hoy, antes) {
  if (hoy.nada) return ''; // sin dato de hoy no hay qué comparar: «Ayer: 2 islas» junto a un hueco parece una mejora
  if (antes.nada) return 'Sin dato de ayer';
  const faltaban = antes.vencidos ? `, con ${n(antes.vencidos, 'reporte vencido', 'reportes vencidos')}` : '';
  return hoy.grande === antes.grande && !faltaban ? 'Igual que ayer' : `Ayer: ${antes.grande}${faltaban}`;
}

// --- Franja y titular ---------------------------------------------------------------------------------------------

/** Si una fuente está al día a la hora de mirar. */
export const alDia = (f, ahora) => f.estado === 'ok' && Boolean(f.datosHasta) && horasDesde(f.datosHasta, ahora) <= f.maxAtrasoHoras;

/** Cuántas fuentes están al día a la hora de mirar. Las manuales no se cuentan: no las lee el robot. */
export function fuentesAlDia(externo, ahora) {
  if (!externo) return null;
  const leidas = externo.fuentes.filter((f) => f.clase !== 'manual');
  return { bien: leidas.filter((f) => alDia(f, ahora)).length, total: leidas.length };
}

const TITULAR = ['lluvia', 'rios', 'quebradas', 'transporte', 'agua'];

const EN_PARTE = / \(\d+ de \d+ provincias\)$/;
/** «Tumbes y partes de Piura»: en el titular no cabe cuántas provincias son. Los que están enteros van antes, que detrás de «partes
 * de» se leería que no lo están. */
export function corta(texto) {
  const resto = / y \d+ más$/.exec(texto)?.[0] || '', nombres = texto.slice(0, texto.length - resto.length).split(/, | y /);
  const enteros = nombres.filter((n) => !EN_PARTE.test(n)), partidos = nombres.filter((n) => EN_PARTE.test(n)).map((n) => n.replace(EN_PARTE, ''));
  if (!partidos.length) return texto;
  const grupo = `partes de ${enumera(partidos, partidos.length)}`;
  if (resto) return `${[...enteros, grupo].join(', ')},${resto}`; // los que no se nombran pueden estar enteros
  return enteros.length ? `${enteros.join(', ')} y ${grupo}` : grupo;
}

export const rangoDe = (f) => (/^r[1-3]$/.test(f.chip) ? Number(f.chip[1]) : 0);

/** Lo que dejó de llegar y estaba igual o peor que lo peor confirmado va primero: si no, un aviso rojo que no se pudo leer
 * bajaría el titular a naranja como si hubiera mejorado. */
function callado(filas, rango) {
  const [f] = filas.filter((x) => x.antes && x.antes.rango >= Math.max(rango, 1) && rangoDe(x) < x.antes.rango).sort((a, b) => b.antes.rango - a.antes.rango);
  return f ? `Sin dato nuevo de ${f.titulo.toLowerCase()}: ${estabaEn({ ...f.antes, donde: corta(f.antes.donde) })} (${f.antes.cuando})` : '';
}

/** Dónde está peor, con lo que falta saber. */
function dondeEstaPeor(filas) {
  const [peor] = filas.filter(rangoDe).sort((a, b) => rangoDe(b) - rangoDe(a));
  const antes = callado(filas, peor ? rangoDe(peor) : 0);
  const huecos = filas.filter((f) => TITULAR.slice(0, 3).includes(f.id) && !/^r/.test(f.chip));
  if (!peor) return antes || (huecos.length ? 'Faltan datos para decir dónde está peor' : 'Ninguna zona con aviso');
  const minuscula = `${PALABRA[rangoDe(peor)].toLowerCase()} en ${corta(peor.texto)} por ${peor.titulo.toLowerCase()}`;
  if (antes) return `${antes}. Confirmado: ${minuscula}`;
  const nivel = peor.nuevo ? `Nuevo: ${minuscula}` : mayuscula(minuscula); // «nuevo»: ayer esos lugares estaban más bajo
  const mudos = huecos.filter((f) => f.chip !== 'conteo').map((f) => f.titulo.toLowerCase());
  // Con un rojo confirmado, lo que falta no puede subir el titular: se dice en su fila.
  return mudos.length && rangoDe(peor) < 3 ? `${nivel}; sin dato de ${mudos.join(', ')}` : nivel;
}

/** Una frase: dónde está peor y cuánto no cuadra. No cuenta lo que se comparó con agencias inventadas. */
export function titular(filas, contraste) {
  const donde = dondeEstaPeor(filas.filter((f) => TITULAR.includes(f.id)));
  if (contraste.sinInterno) return donde;
  if (contraste.inventado) return contraste.noCuadranAfuera ? `${donde}; ${comparado({ noCuadran: contraste.noCuadranAfuera })}` : donde;
  return `${donde}; ${comparado(contraste)}`;
}

/** «Nada se contradice» solo si se pudo comparar todo: lo que no se comparó no tranquiliza a nadie. */
function comparado({ noCuadran, cuadran, faltan }) {
  if (noCuadran) return noCuadran === 1 ? 'un dato no cuadra' : `${fmtNumber(noCuadran)} datos no cuadran`;
  if (faltan) return faltan === 1 ? 'una comparación sin dato' : `${fmtNumber(faltan)} comparaciones sin dato`;
  return cuadran ? 'nada se contradice' : 'nada que comparar todavía';
}

export const vencidos = (bloques) => (bloques ? suma(bloques, (b) => b.vencidos) : null);
export const esHoy = (iso, ahora) => Boolean(iso) && diaLima(ms(iso)) === diaLima(ahora);
