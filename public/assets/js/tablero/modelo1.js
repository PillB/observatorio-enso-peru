// Pantalla 1, «Cómo amaneció»: qué dice cada fila. Funciones puras, sin HTML.
import { fmtNumber } from '../lib/format.js';
import { indicadores, termino } from './afuera.js';
import { CAUSA, porLugar, sedesActivas } from './contraste.js';
import { esAntiguo, esCorte, esRojoPropio, eventosDe } from './reciente.js';
import { esSuprimido } from './reglas.js';
import { cuando, DIA, diaLima, diaSemana, horasDesde, ms } from './tiempo.js';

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
  const clave = (i) => `${depto(i)}:${i.rango}:${i.estado}`;
  for (const i of lista) if (i.ambito.nivel === 'provincia') cuenta.set(clave(i), (cuenta.get(clave(i)) || 0) + 1);
  const peso = (i) => propios.has(depto(i)) * 1000 + (cuenta.get(clave(i)) || 0);
  return [...lista].sort((a, b) => peso(b) - peso(a));
}

const vivo = (i) => i.estado === 'vigente';
const masViejo = (l) => l.map((i) => i.datosHasta).filter(Boolean).sort()[0] || null;
const masNuevo = (l) => l.reduce((a, i) => (i.datosHasta && (!a || i.datosHasta > a) ? i.datosHasta : a), null);
const daNivel = (i) => i.clase !== 'manual' && (i.clase === 'aviso' || i.dimension === 'rios');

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

/** Después de tres días, un nivel que no se pudo volver a leer ya no va en el titular: queda en su fila, con su fecha. Es el
 * plazo con que el robot deja de contar una estación muda (``HORAS_MUDA`` en ``ext_senamhi.py``). */
const HORAS_MUDA = 72;

/** Los que dan el nivel y callan. El resumen de ríos del país o de un departamento repite el nivel de su estación muda con la
 * hora de otra: si está la estación, vale la suya. */
function callan(lista) {
  const l = lista.filter((i) => i.estado === 'atrasado' && daNivel(i) && i.rango > 0 && !termino(i));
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
const respaldo = (i) => (i.clase === 'modelo' ? 2 : i.fuente === 'titulares' ? 1 : 0);
const nacionalPrimero = (a, b) => respaldo(a) - respaldo(b) || (b.ambito.nivel === 'nacional') - (a.ambito.nivel === 'nacional') || (b.valor ?? 0) - (a.valor ?? 0);

/** Dengue: cuánto cambió en la última semana cerrada. El total del año solo crece y no dice si hoy está peor. */
function dengue(lista) {
  const de = (familia) => lista.find((i) => i.familia === familia && i.ambito.codigo === 'PE' && vivo(i) && i.valor !== null);
  const cambia = de('dengue-cambio'), semana = de('dengue-se');
  if (!cambia || !semana) return null;
  const v = cambia.valor;
  const frente = v === 0 ? 'igual que la semana anterior' : `${fmtNumber(Math.abs(v), 1)} % ${v > 0 ? 'más' : 'menos'} que la semana anterior`;
  return { chip: 'conteo', palabra: 'Conteo', texto: `Dengue: ${fmtNumber(semana.valor)} casos en una semana, ${frente}`, hora: semana.datosHasta };
}

function soloConteo(lista) {
  const [i] = lista.filter((x) => vivo(x)).sort(nacionalPrimero);
  if (!i) return null;
  return { chip: 'conteo', palabra: i.valor === null ? 'Estado' : 'Conteo', texto: `${i.nombre}${i.ambito.nivel === 'nacional' ? '' : `, ${i.ambito.nombre}`}`, hora: i.datosHasta, modelo: i.clase === 'modelo', de: i };
}

const mayuscula = (x) => x.charAt(0).toUpperCase() + x.slice(1);

/** El indicador de un nivel que ya no llega, si es de un solo lugar: solo entonces su cifra es la de ese nivel. */
const unLugar = (peores) => (peores.length === 1 && peores[0].ambito.nivel !== 'nacional' ? peores[0] : null);

/** Si la fuente que da el nivel está caída o atrasada, un conteo de otra no la reemplaza: la fila dice lo que falta. */
function sinVigente(todos, ahora) {
  const conNivelPropio = todos.filter((i) => !vivo(i) && daNivel(i));
  const lista = conNivelPropio.length ? conNivelPropio : todos;
  const [i] = lista.filter((x) => x.estado === 'atrasado').sort(nacionalPrimero);
  const antes = ultimoNivel(todos, ahora);
  if (antes) return { chip: 'atrasado', palabra: 'Atrasado', texto: mayuscula(estabaEn(antes)), hora: antes.hora, de: unLugar(antes.peores) };
  if (i) return { chip: 'atrasado', palabra: 'Atrasado', texto: i.motivo, hora: i.datosHasta, de: i };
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

function numero(fila, lista) {
  const hecho = fila.peores?.find((i) => i.clase === 'manual');
  if (hecho) return { cifra: escrito(hecho), cambio: '' };
  const i = fila.de || (fila.peores && deNivel(fila.peores, lista));
  if (!i || fila.chip === 'sin_dato') return { cifra: '', cambio: '' };
  return { cifra: [cifra(i), CUENTA[i.familia], esAjeno(i, fila.peores) && 'en todo el Perú'].filter(Boolean).join(' '), cambio: cambio(i) };
}

const LARGO = 90;
const recorta = (x) => (x.length > LARGO ? `${x.slice(0, LARGO).trimEnd()}…` : x);
/** Lo que alguien escribió a mano al registrar un nivel, que es lo que explica el color, y su propia cifra. La de otro
 * indicador no: «Huaico en Chosica: 42 distritos» le daba al huaico la cuenta de todo el país. */
function escrito(i) {
  return [recorta(i.nombre), cifra(i)].filter(Boolean).join(': ');
}

/** Lo que calla y todavía cuenta para el titular. */
function silencio(lista, ahora) {
  const antes = ultimoNivel(lista, ahora);
  return antes?.reciente ? { ...antes, cuando: cuando(antes.hora, ahora) } : null;
}

/** Lo que el equipo pidió ver en rojo aunque nadie le ponga nivel: de qué conteo sale y cómo se dice. */
const PROPIO = { agua: ['agua-imprevistos', 'Cortes imprevistos'], transporte: ['vias', 'Vías nacionales interrumpidas'] };

/** Los departamentos de un conteo, del que tiene más al que tiene menos. */
const conCuenta = (lista, familia) => lista.filter((i) => i.familia === familia && vivo(i) && i.valor > 0 && i.ambito.nivel === 'departamento')
  .sort((a, b) => b.valor - a.valor);

function rojoPropio(id, lista) {
  const [familia, frase] = PROPIO[id] || [];
  const pais = lista.find((i) => i.familia === familia && i.ambito.codigo === 'PE' && vivo(i) && i.valor > 0);
  if (!pais) return null;
  const donde = conCuenta(lista, familia).map((i) => i.ambito.nombre);
  return { chip: 'r3', palabra: PALABRA[3], texto: donde.length ? `${frase} en ${enumera(donde)}` : frase, hora: pais.datosHasta, de: pais, propio: true };
}

/** Sin ninguna nota a la vista: que no hubo, o que se contaron y no llegó cuáles son. */
const sinNotas = (n) => (n ? `La Defensoría publicó ${n === 1 ? 'una nota' : `${fmtNumber(n)} notas`} sobre protestas en 7 días; no llegó el detalle` : 'La Defensoría no informó protestas nuevas en 7 días');

/** Problemas sociales: la última protesta informada o, si no hubo, que no hubo ninguna nota. */
function protestas(lista) {
  const cuenta = lista.find((i) => i.familia === 'protestas' && vivo(i)), [ultima] = eventosDe(lista, 'protesta');
  if (!cuenta) return null;
  if (!ultima) return { chip: 'conteo', palabra: 'Conteo', texto: sinNotas(cuenta.valor), hora: cuenta.datosHasta };
  return { chip: 'conteo', palabra: 'Nuevo', texto: `${recorta(ultima.nombre)}${cuenta.valor > 1 ? `; y ${fmtNumber(cuenta.valor - 1)} más en 7 días` : ''}`, hora: ultima.datosHasta };
}

/** Solo queda información de antes: no se muestra como si fuera de hoy, se dice dónde está. Si además falta una fuente de hoy, la
 * fila dice eso: «Antiguo» se leería como que no pasó nada. */
function soloAntiguo(lista, antiguos) {
  if (!antiguos.length || lista.some((i) => !vivo(i))) return null;
  return { chip: 'atrasado', palabra: 'Antiguo', texto: 'Sin dato nuevo; lo anterior está en su detalle, como agravante', hora: masNuevo(antiguos) };
}

/** La fila que dan las fuentes, sin mirar el rojo propio. Es la que cuenta para el titular. */
function deFuentes(lista, antiguos, ahora) {
  const caida = lista.some((i) => !vivo(i) && daNivel(i));
  return conNivel(lista) || (!caida && (protestas(lista) || dengue(lista) || soloConteo(lista))) || soloAntiguo(lista, antiguos) || sinVigente(lista, ahora);
}

/** El nivel oficial que el rojo propio dejaría sin decir: «; naranja en Tumbes», «; estaba en rojo en Tumbes». */
function nivelTapado(oficial, antes) {
  if (rangoDe(oficial)) return `; ${oficial.palabra.toLowerCase()} en ${oficial.texto}${oficial.modelo ? ' (modelo)' : ''}`;
  return antes ? `; ${estabaEn(antes)}` : '';
}

/** La fila de un tema con lo reciente. Un rojo oficial va antes que el propio. El propio se ve antes que un nivel menor, pero
 * lo nombra y guarda la fila de las fuentes en ``oficial``. */
function filaDe(id, lista, antiguos, ahora) {
  const oficial = deFuentes(lista, antiguos, ahora), propio = rojoPropio(id, lista);
  if (!propio || (oficial.chip === 'r3' && !oficial.modelo)) return oficial;
  return { ...propio, texto: `${propio.texto}${nivelTapado(oficial, ultimoNivel(lista, ahora))}`, falta: oficial.falta, oficial };
}

/** Las diez filas de «Afuera»: solo lo reciente. ``antiguos`` son los antecedentes de cada tema. */
export function afuera(docs, ahora) {
  const todos = indicadores(docs, ahora);
  return DIMENSIONES.map(([id, titulo]) => {
    const suyos = porExtension(todos.filter((i) => i.dimension === id), docs.interno);
    const antiguos = suyos.filter((i) => esAntiguo(i, ahora)), completa = suyos.filter((i) => !antiguos.includes(i));
    const lista = completa.filter((i) => !esCorte(i));
    const fila = filaDe(id, lista, antiguos, ahora);
    return { id, titulo, lista: completa, antiguos, faltan: completa.filter((i) => !vivo(i)).length, antes: silencio(lista, ahora), ...fila, ...numero(fila, lista) };
  });
}

// --- La cinta de avisos y eventos en rojo ------------------------------------------------------------------------------------

/** Cuántos hechos sueltos de un tema entran en la cinta; el total siempre se dice. */
const EN_CINTA = 5;
const conSuCuenta = (l) => l.map((i) => `${i.ambito.nombre} ${fmtNumber(i.valor)}`).join(', ');

/** De dónde sale un rojo: lo puso una fuente oficial, un modelo o una persona. Lo que pinta el tablero por su cuenta es «propio». */
const ORIGENES = { modelo: 'modelo', manual: 'manual' };
const origenDe = (i) => ({ tipoOrigen: ORIGENES[i.clase] || 'oficial', emisor: i.institucion });
const propioDe = (i) => ({ tipoOrigen: 'propio', emisor: i.institucion });

/** Los rojos que dan las fuentes de un tema, uno por cada origen: un aviso oficial y un registro a mano no van en la misma frase. */
function avisosDe(f) {
  const fila = f.oficial || f;
  if (fila.chip !== 'r3' || fila.propio) return [];
  const grupos = new Map();
  for (const i of fila.peores) {
    const o = origenDe(i), clave = `${o.tipoOrigen}:${o.emisor}`;
    grupos.set(clave, { ...o, peores: [...(grupos.get(clave)?.peores || []), i] });
  }
  return [...grupos.values()].map(({ peores, ...o }) => ({ tema: f.id, titulo: f.titulo, ...o,
    texto: [lugares(peores, f.lista), numero({ chip: 'r3', peores }, f.lista).cifra].filter(Boolean).join(' · '), hora: masViejo(peores) }));
}

function resumenPropio(f) {
  const [familia] = PROPIO[f.id] || [], r = rojoPropio(f.id, f.lista);
  if (!r) return [];
  const total = fmtNumber(r.de.valor), donde = conSuCuenta(conCuenta(f.lista, familia));
  const uno = r.de.valor === 1;
  const que = f.id === 'agua' ? (uno ? 'corte imprevisto en curso' : 'cortes imprevistos en curso') : (uno ? 'vía nacional interrumpida' : 'vías nacionales interrumpidas');
  return [{ tema: f.id, titulo: f.titulo, ...propioDe(r.de), texto: donde ? `${total} ${que}: ${donde}` : `${total} ${que}`, hora: r.hora }];
}

const suceso = (f) => (i) => ({ tema: f.id, titulo: f.titulo, ...propioDe(i), texto: f.id === 'agua' ? `${i.ambito.nombre}: ${i.nombre.replace(/^Tipo: imprevista\. /, '')}` : `${i.nombre} (${i.ambito.nombre})`, hora: i.datosHasta });

/** Solo lo rojo y vigente: los avisos y umbrales oficiales, los cortes de agua imprevistos y las vías nacionales cortadas. */
export function alertasRojas(filas) {
  const avisos = filas.flatMap(avisosDe);
  const resumen = filas.flatMap(resumenPropio);
  const sueltos = filas.flatMap((f) => eventosDe(f.lista.filter(esRojoPropio), 'corte-imprevisto', 'tramo').slice(0, EN_CINTA).map(suceso(f)));
  return [...avisos, ...resumen, ...sueltos];
}

/** ¿Lo último que se supo de un tema era un rojo, y dejó de llegar? */
const rojoCallado = (ahora) => (f) => f.antes?.rango === 3
  || f.lista.some((i) => i.estado === 'atrasado' && i.familia === PROPIO[f.id]?.[0] && i.valor > 0 && horasDesde(i.datosHasta, ahora) <= HORAS_MUDA);

/** Las fuentes de los rojos propios. Las oficiales se reconocen por ``daNivel``. */
const DAN_ROJO = new Set(['mtc-vias', 'mtc-tramos', 'sunass-cortes', 'sunass-detalle']);
const calla = (ahora) => (f) => f.estado === 'error' || f.estado === 'atrasado' || (f.datosHasta && horasDesde(f.datosHasta, ahora) > f.maxAtrasoHoras);
/** ¿Falló o está vencida una fuente que puede dar rojo a este tema? No se sabe entonces si hay uno. Se mira la fuente: un hueco
 * suelto de una que sí está al día, como una estación muda, no cuenta, porque los hay siempre. */
const sinRespuesta = (externo, ahora) => {
  const caidas = new Set(externo.fuentes.filter(calla(ahora)).map((f) => f.id));
  return (f) => f.lista.some((i) => caidas.has(i.fuente) && (daNivel(i) || DAN_ROJO.has(i.fuente)));
};

/** Qué dice la cinta cuando no lleva ningún rojo. «Sin rojos» solo se afirma si se leyó todo lo que puede darlo. ``falta`` son los
 * temas en los que puede haber uno que no llegó: se dicen también cuando la cinta lleva los de otros temas. */
export function sinRojos(filas, externo, ahora) {
  if (!externo) return { rotulo: 'Sin dato de avisos ni eventos', texto: 'No llegaron los indicadores de las instituciones.' };
  const callados = filas.filter(rojoCallado(ahora)).map((f) => f.titulo), caidos = filas.filter(sinRespuesta(externo, ahora)).map((f) => f.titulo);
  const falta = [...new Set([...callados, ...caidos])];
  if (callados.length) return { falta, rotulo: 'Sin dato nuevo de lo que estaba en rojo', texto: `${enumera(callados)}: su hora va en cada fila.` };
  if (caidos.length) return { falta, rotulo: 'No se sabe si hay rojos', texto: `${enumera(caidos)}: no respondió o está atrasada una fuente que puede darlos.` };
  return { rotulo: 'Sin avisos ni eventos en rojo en los temas del Tablero', texto: 'Ninguno en lo que se pudo leer. Lo que falta se dice en cada fila.' };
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
  const nada = suyos.every((r) => horasDesde(r.corte, ahora) > max);
  return { vencidos: claves.size, hora: cortes[0] || null, ultimo: cortes.at(-1) || null, hay: suyos.length > 0, nada };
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

/** Cuántas fuentes están al día a la hora de mirar. Las manuales no se cuentan: no las lee el robot. */
export function fuentesAlDia(externo, ahora) {
  if (!externo) return null;
  const leidas = externo.fuentes.filter((f) => f.clase !== 'manual');
  const bien = leidas.filter((f) => f.estado === 'ok' && f.datosHasta && horasDesde(f.datosHasta, ahora) <= f.maxAtrasoHoras);
  return { bien: bien.length, total: leidas.length };
}

const TITULAR = ['lluvia', 'rios', 'quebradas', 'transporte', 'agua'];

/** «partes de Piura y Tumbes»: en el titular no cabe cuántas provincias son. */
function corta(texto) {
  const corto = texto.replace(/ \(\d+ de \d+ provincias\)/g, '');
  return `${corto === texto ? '' : 'partes de '}${corto}`;
}

const rangoDe = (f) => (/^r[1-3]$/.test(f.chip) ? Number(f.chip[1]) : 0);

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
  const nivel = `${PALABRA[rangoDe(peor)]} en ${corta(peor.texto)} por ${peor.titulo.toLowerCase()}`;
  if (antes) return `${antes}. Confirmado: ${nivel.charAt(0).toLowerCase()}${nivel.slice(1)}`;
  const mudos = huecos.filter((f) => f.chip !== 'conteo').map((f) => f.titulo.toLowerCase());
  // Con un rojo confirmado, lo que falta no puede subir el titular: se dice en su fila.
  return mudos.length && rangoDe(peor) < 3 ? `${nivel}; sin dato de ${mudos.join(', ')}` : nivel;
}

/** Una frase: dónde está peor y cuánto no cuadra. El rojo propio no cuenta: vale lo que digan las fuentes de ese tema. */
export function titular(filas, contraste) {
  const donde = dondeEstaPeor(filas.filter((f) => TITULAR.includes(f.id)).map((f) => ({ ...f, ...f.oficial })));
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
