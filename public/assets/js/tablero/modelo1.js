// Pantalla 1, «Cómo amaneció»: qué dice cada fila. Funciones puras, sin HTML.
import { fmtNumber } from '../lib/format.js';
import { indicadores } from './afuera.js';
import { CAUSA, porLugar, sedesActivas } from './contraste.js';
import { DIA, diaLima, diaSemana, horasDesde, ms } from './tiempo.js';

export const DIMENSIONES = [
  ['lluvia', 'Lluvia'], ['rios', 'Ríos y embalses'], ['quebradas', 'Quebradas'], ['agua', 'Agua'], ['transporte', 'Transporte'],
  ['salud', 'Salud'], ['impacto', 'Impacto humano'], ['social', 'Problemas sociales'], ['alimentos', 'Alimentos'], ['enfen', 'ENFEN'],
];
/** La palabra que acompaña siempre al color. */
export const PALABRA = ['Sin peligro', 'Amarillo', 'Naranja', 'Rojo'];

/** «Piura, Tumbes y 3 más». */
export function enumera(nombres, max = 2) {
  const u = [...new Set(nombres)];
  const visibles = u.slice(0, max), resto = u.length - visibles.length;
  if (resto > 0) return `${visibles.join(', ')} y ${resto} más`;
  return visibles.length > 1 ? `${visibles.slice(0, -1).join(', ')} y ${visibles.at(-1)}` : visibles[0] || '';
}

const conUnidad = (v, unidad) => `${fmtNumber(v, 1)}${unidad && unidad !== 'nivel' ? ` ${unidad === 'm3/s' ? 'm³/s' : unidad}` : ''}`;

/** «6 de 24 estaciones» o «1 180 m³/s»; vacío si no hay número o el número es el propio nivel. */
export function cifra(i) {
  if (i.valor === null || i.unidad === 'nivel') return '';
  return i.denominador === null ? conUnidad(i.valor, i.unidad) : `${fmtNumber(i.valor, 1)} de ${conUnidad(i.denominador, i.unidad)}`;
}

/** El cambio contra el corte anterior, con la palabra que corresponde a su fecha. */
export function cambio(i) {
  if (!i.anterior || i.valor === null) return '';
  const d = i.valor - i.anterior.valor;
  const dias = Math.round((ms(i.datosHasta) - ms(i.anterior.datosHasta)) / DIA);
  const antes = dias === 1 ? 'ayer' : dias === 7 ? 'la semana anterior' : `hace ${dias} días`;
  if (d === 0) return `igual que ${antes}`;
  return `${d > 0 ? '▲' : '▼'} ${fmtNumber(Math.abs(d), 1)} desde ${antes}`;
}

/** Los lugares en el orden en que importan: primero donde hay sedes propias y después donde más provincias comparten el
 * peor nivel. En orden alfabético, Piura con siete provincias en rojo quedaba escondida detrás de «y 3 más». */
function porExtension(lista, interno) {
  const depto = (i) => (/^\d+$/.test(i.ambito.codigo) ? i.ambito.codigo.slice(0, 2) : '');
  const propios = new Set(interno ? sedesActivas(interno).map((s) => s.ubigeo.slice(0, 2)) : []);
  const cuenta = new Map();
  for (const i of lista) if (i.ambito.nivel === 'provincia' && vivo(i)) cuenta.set(`${depto(i)}:${i.rango}`, (cuenta.get(`${depto(i)}:${i.rango}`) || 0) + 1);
  const peso = (i) => propios.has(depto(i)) * 1000 + (cuenta.get(`${depto(i)}:${i.rango}`) || 0);
  return [...lista].sort((a, b) => peso(b) - peso(a));
}

const vivo = (i) => i.estado === 'vigente';
const masNuevo = (l) => l.reduce((a, i) => (i.datosHasta && (!a || i.datosHasta > a) ? i.datosHasta : a), null);
const daNivel = (i) => i.clase === 'aviso' || i.dimension === 'rios';

const esEstacion = (i) => i.ambito.nivel === 'estacion';

/** El nombre de un departamento en ese nivel, con la parte que lo tiene: «Talara (Piura)» o «Piura (3 de 8 provincias)».
 * El nivel de un departamento es el más alto de sus provincias: decir solo «Piura» mandaría gente al otro extremo. */
function parte({ ambito }, peores, lista) {
  const codigo = ambito.codigo.slice(0, 2);
  const suyas = (l) => l.filter((i) => i.ambito.nivel === 'provincia' && i.ambito.codigo.startsWith(codigo));
  const enNivel = suyas(peores), todas = suyas(lista);
  const nombre = lista.find((i) => i.ambito.codigo === codigo)?.ambito.nombre || ambito.nombre;
  if (enNivel.length === 1 && enNivel[0].ambito.nombre !== nombre) return `${enNivel[0].ambito.nombre} (${nombre})`;
  if (enNivel.length === 1) return `${nombre}, provincia`;
  return enNivel.length && enNivel.length < todas.length ? `${nombre} (${enNivel.length} de ${todas.length} provincias)` : nombre;
}

/** Los lugares de una lista: las estaciones por su nombre o, si no hay, uno por departamento. El total nacional no es un
 * lugar si hay otros más finos. */
function lugares(peores, lista) {
  const estaciones = peores.filter(esEstacion);
  const finos = estaciones.length ? estaciones : peores.filter((i) => i.ambito.nivel !== 'nacional');
  const conUbigeo = (i) => /^\d+$/.test(i.ambito.codigo) && !['estacion', 'punto', 'cuenca'].includes(i.ambito.nivel);
  return enumera((finos.length ? finos : peores).map((i) => (conUbigeo(i) ? parte(i, peores, lista) : i.ambito.nombre)));
}

/** Lo que no se pudo leer de lo que da nivel. Una estación suelta va en el detalle, salvo que su última lectura fuera
 * naranja o roja: una crecida es justo lo que deja muda a una estación. */
function sinLeer(lista) {
  const faltan = lista.filter((i) => !vivo(i) && daNivel(i) && (!esEstacion(i) || i.rango >= 2));
  const lugaresQueFaltan = faltan.some((i) => i.ambito.nivel !== 'nacional') ? faltan.filter((i) => i.ambito.nivel !== 'nacional') : faltan;
  return enumera(lugaresQueFaltan.sort((a, b) => (b.rango ?? 0) - (a.rango ?? 0))
    .map((i) => (i.rango >= 2 ? `${i.ambito.nombre}, que estaba en ${PALABRA[i.rango].toLowerCase()}` : i.ambito.nombre)));
}

/** La fila cuando alguna fuente da nivel. Un «sin peligro» con otra fuente de avisos caída no se puede afirmar. */
function conNivel(lista) {
  const leidos = lista.filter((i) => vivo(i) && i.rango !== null).sort((a, b) => b.rango - a.rango);
  if (!leidos.length) return null;
  const rango = leidos[0].rango;
  const caida = lista.find((i) => !vivo(i) && daNivel(i));
  if (rango === 0 && caida) return { chip: 'sin_dato', palabra: 'Incompleto', texto: `Falta: ${caida.nombre.toLowerCase()} (${caida.institucion})`, hora: leidos[0].datosHasta };
  const peores = leidos.filter((i) => i.rango === rango);
  const texto = rango === 0 ? 'Ninguna zona con aviso' : lugares(peores, lista);
  return { chip: `r${rango}`, palabra: PALABRA[rango], texto, hora: masNuevo(peores), peores, falta: sinLeer(lista), modelo: peores.every((i) => i.clase === 'modelo') };
}

/** Un reporte oficial antes que un recuento de notas de prensa, y lo que ya pasó antes que lo que un modelo prevé: 7 vías
 * cortadas importan más que 13 notas o que 634 km con crecida posible. */
const respaldo = (i) => (i.clase === 'modelo' ? 2 : i.fuente === 'titulares' ? 1 : 0);
const nacionalPrimero = (a, b) => respaldo(a) - respaldo(b) || (b.ambito.nivel === 'nacional') - (a.ambito.nivel === 'nacional') || (b.valor ?? 0) - (a.valor ?? 0);

const delPais = (lista, familia) => lista.find((i) => i.familia === familia && i.ambito.codigo === 'PE' && vivo(i) && i.valor !== null);

/** «6 % más que …», «4 % menos que …» o «igual que …». */
const frente = (v, que, igual = que) => (v === 0 ? `igual${igual}` : `${fmtNumber(Math.abs(v), 1)} % ${v > 0 ? 'más' : 'menos'}${que}`);

/** El total del año, si no hay semana que mostrar: solo crece y no dice si hoy está peor. El período sale de su nombre. */
function dengueDelAnio(lista) {
  const i = delPais(lista, 'dengue-casos');
  const que = i && /^Casos de dengue de (.+)$/.exec(i.nombre);
  return que ? { texto: `Dengue: ${fmtNumber(i.valor)} casos en ${que[1]}`, hora: i.datosHasta } : null;
}

/** Dengue: los casos de la última semana cerrada y, si se puede comparar, cuánto cambió. */
function dengue(lista, corto) {
  const cambia = delPais(lista, 'dengue-cambio'), semana = delPais(lista, 'dengue-se');
  if (!semana) return dengueDelAnio(lista);
  const texto = `Dengue: ${fmtNumber(semana.valor)} casos en una semana`;
  if (!cambia) return { texto, hora: semana.datosHasta };
  const contra = corto ? frente(cambia.valor, '', ' que la anterior') : frente(cambia.valor, ' que la semana anterior');
  return { texto: `${texto}, ${contra}`, hora: semana.datosHasta };
}

/** Muertes por toda causa del último mes cerrado, contra el mismo mes del año anterior. «Por toda causa» va siempre: no son
 * muertes por lluvias ni por dengue. Y «cuenta no oficial»: la da un tercero, y el panel se titula «lo que dicen las
 * instituciones». El mes sale del nombre que arma ``ext_defunciones.py``. */
function muertes(lista) {
  const i = delPais(lista, 'defunciones-cambio');
  const mes = i && /^Muertes por toda causa en (\p{L}+) frente a /u.exec(i.nombre);
  return mes ? { texto: `muertes por toda causa en ${mes[1]}: ${frente(i.valor, ' que hace un año')} (cuenta no oficial)`, hora: i.datosHasta } : null;
}

/** Salud: dengue y, si hay, muertes. Si no hay ninguna cifra vigente de dengue se dice: es lo que esa fila muestra siempre. */
function deSalud(lista) {
  const m = muertes(lista), d = dengue(lista, Boolean(m));
  if (!m && !d) return null;
  const texto = [d ? d.texto : 'Dengue: sin dato al día', m?.texto].filter(Boolean).join('; ');
  return { chip: 'conteo', palabra: 'Conteo', texto, hora: (d || m).hora };
}

function soloConteo(lista) {
  const [i] = lista.filter((x) => vivo(x)).sort(nacionalPrimero);
  if (!i) return null;
  return { chip: 'conteo', palabra: i.valor === null ? 'Estado' : 'Conteo', texto: `${i.nombre}${i.ambito.nivel === 'nacional' ? '' : `, ${i.ambito.nombre}`}`, hora: i.datosHasta, modelo: i.clase === 'modelo', de: i };
}

/** Si la fuente que da el nivel está caída o atrasada, un conteo de otra no la reemplaza: la fila dice lo que falta. */
function sinVigente(todos) {
  const conNivelPropio = todos.filter((i) => !vivo(i) && daNivel(i));
  const lista = conNivelPropio.length ? conNivelPropio : todos;
  const [i] = lista.filter((x) => x.estado === 'atrasado').sort(nacionalPrimero);
  if (i) return { chip: 'atrasado', palabra: 'Atrasado', texto: i.motivo, hora: i.datosHasta, de: i };
  return { chip: 'sin_dato', palabra: 'Sin dato', texto: lista[0]?.motivo || 'Ninguna fuente conectada', hora: null };
}

/** Qué cuenta el número, cuando su unidad sola no lo dice. */
const CUENTA = { 'umbral-lluvia': 'sobre su umbral', 'rio-umbral': 'sobre su umbral' };

/** El número que acompaña a un nivel: el del propio lugar en ese nivel o un total nacional. El de otro lugar no: «Piura,
 * 72,5 %» con el embalse de Arequipa sería falso. */
function deNivel(peores, lista) {
  const donde = new Set(peores.map((i) => i.ambito.codigo));
  const propio = (i) => peores.includes(i) * 4 + Boolean(i.anterior) * 2 + (i.ambito.nivel === 'nacional');
  return lista.filter((i) => vivo(i) && cifra(i) && (donde.has(i.ambito.codigo) || i.ambito.nivel === 'nacional')).sort((a, b) => propio(b) - propio(a))[0];
}

function numero(fila, lista) {
  const i = fila.de || (fila.peores && deNivel(fila.peores, lista));
  if (!i || fila.chip === 'sin_dato') return { cifra: '', cambio: '' };
  return { cifra: [cifra(i), CUENTA[i.familia]].filter(Boolean).join(' '), cambio: cambio(i) };
}

/** Las diez filas de «Afuera». */
export function afuera(docs, ahora) {
  const todos = indicadores(docs, ahora);
  return DIMENSIONES.map(([id, titulo]) => {
    const lista = porExtension(todos.filter((i) => i.dimension === id), docs.interno);
    const caida = lista.some((i) => !vivo(i) && daNivel(i));
    const fila = conNivel(lista) || (!caida && (deSalud(lista) || soloConteo(lista))) || sinVigente(lista);
    return { id, titulo, lista, faltan: lista.filter((i) => !vivo(i)).length, ...fila, ...numero(fila, lista) };
  });
}

// --- Adentro ------------------------------------------------------------------------------------------------------

/** Un bloque interno vence si alguno de sus registros pasó su plazo o nunca llegó. Hora: la del más viejo. */
function vigenciaDe(tipo, interno, ahora) {
  const max = interno.configuracion.maxHoras[tipo] ?? Infinity;
  const suyos = interno.registros.filter((r) => r.tipo === tipo);
  const faltan = interno.faltantes.filter((f) => f.tipo === tipo);
  const claves = new Set(faltan.map((f) => f.ambito));
  for (const r of suyos) if (horasDesde(r.corte, ahora) > max) claves.add(r.sede || r.departamento || r.id);
  const cortes = suyos.map((r) => r.corte).sort();
  return { vencidos: claves.size, hora: cortes[0] || null, hay: suyos.length > 0 };
}

const suma = (l, f) => l.reduce((a, x) => a + f(x), 0);
const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;

/** Cuántas agencias tienen afuera un nivel naranja o rojo: es lo primero que se pregunta al llegar un aviso. */
function bajoAviso(tabla) {
  const altas = tabla.filter((x) => x.clase === 'agencia' && x.rango >= 2).length;
  return altas ? `${fmtNumber(altas)} en zona naranja o roja. ` : '';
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
  const suprimidos = registros.filter((r) => r[campo] === null && r.suprimido).length;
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
  return {
    id: 'entorno', titulo: 'Entorno', grande: n(con('isla'), 'isla', 'islas'), texto: con('isla') === 1 ? 'una sede a la que no se puede llegar' : 'sedes a las que no se puede llegar',
    extra: `${n(con('parcial'), 'acceso parcial', 'accesos parciales')}; ${fmtNumber(sedes - revisadas)} de ${fmtNumber(sedes)} sin revisar`,
  };
}

/** Los cinco bloques de «Adentro». Un bloque sin ningún registro dice «sin dato», no cero. */
export function adentro(interno, ahora, tabla = []) {
  if (!interno) return null;
  return [agencias(interno, ahora, tabla), infraestructura(interno), salud(interno), equipo(interno), entorno(interno, ahora)].map((b) => {
    const v = vigenciaDe(b.id, interno, ahora);
    return { ...b, ...v, ...(v.hay ? {} : { grande: 'Sin dato', texto: 'Nadie registró este bloque', extra: '' }) };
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
  if (!antes.hay || antes.nada) return 'Sin dato de ayer';
  const faltaban = antes.vencidos ? `, con ${n(antes.vencidos, 'reporte vencido', 'reportes vencidos')}` : '';
  return hoy.grande === antes.grande && !faltaban ? 'Igual que ayer' : `Ayer: ${antes.grande}${faltaban}`;
}

// --- Franja y titular ---------------------------------------------------------------------------------------------

/** Cuántas fuentes están al día a la hora de mirar. Las manuales no se cuentan: no las lee el robot. */
export function fuentesAlDia(externo, ahora) {
  if (!externo) return null;
  const leidas = externo.fuentes.filter((f) => f.clase !== 'manual');
  const bien = leidas.filter((f) => f.estado === 'ok' && f.datosHasta && horasDesde(f.datosHasta, ahora) <= f.maxAtrasoHoras);
  return { bien: bien.length, total: leidas.length };
}

const TITULAR = ['lluvia', 'rios', 'quebradas', 'transporte', 'agua'];

/** Una frase: dónde está peor y cuánto no cuadra. */
export function titular(filas, contraste) {
  const niveles = filas.filter((f) => TITULAR.includes(f.id) && /^r[1-3]$/.test(f.chip)).sort((a, b) => b.chip.localeCompare(a.chip));
  const [peor] = niveles;
  const incompleto = filas.some((f) => TITULAR.slice(0, 3).includes(f.id) && !/^r/.test(f.chip));
  const corto = peor?.texto.replace(/ \(\d+ de \d+ provincias\)/g, '');
  const donde = peor ? `${PALABRA[Number(peor.chip[1])]} en ${corto === peor.texto ? '' : 'partes de '}${corto} por ${peor.titulo.toLowerCase()}`
    : incompleto ? 'Faltan datos para decir dónde está peor' : 'Ninguna zona con aviso';
  if (contraste.sinInterno) return donde;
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
