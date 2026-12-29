// Lo que se puede decir de una comparación, según su intervalo (Memoria de desastres y Mi zona). Estas frases iban
// escritas a mano y afirmaban más que los datos que tenían al lado: «el efecto se repitió en 2016-2025» con un intervalo
// que incluye 1, o «Unas 7 veces más» con uno de 0,4 a 104. Aquí salen de resumen.json → validacion y de los
// indicadores, así que si cambian los datos cambia la frase. Sin DOM: se prueba con node.

import * as M from './historico-model.js';

/** Un número con ``d`` decimales fijos; lo que se redondea a cero se escribe «0,00» y no «-0,00» (``signDisplay:
 * 'negative'`` lo haría solo, pero no existe antes de Chrome 106 y Safari 15.4, y ahí caía toda la página). */
export const num = (v, d) => (Math.abs(v) < 0.5 / 10 ** d ? 0 : v).toLocaleString('es', { minimumFractionDigits: d, maximumFractionDigits: d });
const range = ([lo, hi], d) => `${num(lo, d)}–${num(hi, d)}`;
/** El intervalo de una razón con un decimal, y con más mientras un extremo que no es 1 se escriba como 1: con «1,0–2,3» o
 * «1,00–2,30» no se ve de qué lado queda 1,002. Sin intervalo, una raya. */
export function rangoRazon(ic) {
  if (typeof ic?.[0] !== 'number') return '—';
  let d = 1;
  while (d < 3 && ic.some((x) => x !== 1 && num(x, d) === num(1, d))) d++;
  return range(ic, d);
}

/** «a, b y c»; «e» antes del sonido i. */
export function list(xs) {
  if (xs.length < 2) return xs[0] || '';
  const last = xs.at(-1);
  return `${xs.slice(0, -1).join(', ')} ${/^h?[ií](?!e)/i.test(last) ? 'e' : 'y'} ${last}`;
}

/** De qué lado de ``neutral`` queda todo el intervalo: 1, −1, o 0 si lo incluye o no hay intervalo. */
export function side(ic, neutral = 1) {
  const [lo, hi] = ic || [];
  if (typeof lo !== 'number' || typeof hi !== 'number') return 0;
  if (lo > neutral) return 1;
  return hi < neutral ? -1 : 0;
}

const SIN_PRUEBA = 'aún no hay datos posteriores para comprobarlo';

/** ¿Se repitió el efecto de El Niño en las temporadas de prueba, donde antes fue claro? Sigue a «En esos departamentos». */
export function ninoReplica(v) {
  const g = v?.nino?.departamento?.grupos?.find((x) => x.clase === 'mayor');
  if (!g || typeof g.rrPruebaIC?.[0] !== 'number') return SIN_PRUEBA;
  const cifra = `${num(g.rrPrueba, 2)} veces los lugares con daños de las demás temporadas; IC 95 %: ${range(g.rrPruebaIC, 2)}`;
  const period = `${v.prueba[0]}-${v.prueba[1]}`, n = v.aniosNinoPrueba.length;
  const s = side(g.rrPruebaIC);
  if (s > 0) return `el efecto se repitió en ${period} (${cifra})`;
  if (s < 0) return `en ${period} ocurrió lo contrario (${cifra})`;
  return `los datos de ${period}, con ${n} temporadas con Niño, no alcanzan para saber si el efecto se repitió (${cifra}; como el intervalo incluye 1, ni lo confirma ni lo descarta)`;
}

/** ¿Señalan lo mismo las tres formas de medir el efecto de El Niño, en los departamentos donde la razón publicada es clara? */
export function ninoMetodos(sens) {
  const clear = (sens || []).filter((r) => r.codigo !== 'PE' && side(r.razonIC) > 0);
  if (!clear.length) return '';
  const part = (key) => {
    const yes = clear.filter((r) => side(r[key]) > 0).map((r) => r.nombre);
    if (yes.length === clear.length) return 'también en todos';
    return yes.length ? `solo en ${list(yes)}` : 'en ninguno';
  };
  return `La razón publicada queda claramente sobre 1 en ${clear.length} departamentos (${list(clear.map((r) => r.nombre))}); la respuesta por grado de ICEN, ${part('porGradoICENIC')}; con la regla anterior, ${part('razonReglaAnteriorIC')}.`;
}

/** El efecto de El Niño en una línea: en qué departamentos fue claro, con cada forma de medirlo, y si se repitió. */
export function ninoResumen(v, sens) {
  const methods = ninoMetodos(sens), n = v?.nino?.departamento?.grupos?.find((x) => x.clase === 'mayor')?.areas;
  return `${methods ? `${methods} ` : ''}En ${n ? `los ${n} departamentos donde fue claro` : 'los departamentos donde fue claro'}, ${ninoReplica(v)}.`;
}

const VERDICTS = [[1, 'mejor'], [0, 'sin diferencia clara'], [-1, 'peor']];
const EMERGENCIES = { todas: 'todas las emergencias' };
const emergency = (r) => EMERGENCIES[r.emergencias] || `las emergencias ${r.emergencias}`;

/** ¿Le ganan los puntos a la vara más simple, ordenar los distritos por su superficie? */
function frenteASuperficie(rows) {
  const own = rows.filter((r) => typeof r.aucSuperficie === 'number');
  if (!own.length) return '';
  const win = own.filter((r) => side(r.diferenciaSuperficieIC, 0) > 0);
  if (win.length) return ` También le ganan a ordenarlos solo por su superficie para ${list(win.map(emergency))}.`;
  const auc = own.map((r) => r.aucSuperficie);
  return ` En ningún caso le ganan a ordenarlos solo por su superficie (AUC ${range([Math.min(...auc), Math.max(...auc)], 2)}): un distrito grande tiene más puntos y más emergencias.`;
}

/** ¿Anticipan los puntos del INGEMMET las emergencias mejor que la frecuencia histórica? Una frase con cada resultado. */
export function inventario(v) {
  const rows = (v?.inventario?.pruebas || []).filter((r) => r.diferencia !== null);
  const parts = VERDICTS.map(([s, words]) => {
    const own = rows.filter((r) => side(r.diferenciaIC, 0) === s);
    return own.length ? `${words} para ${list(own.map((r) => `${emergency(r)} (AUC ${num(r.aucInventario, 2)} frente a ${num(r.aucFrecuencia, 2)})`))}` : '';
  }).filter(Boolean);
  return parts.length ? `Frente a la frecuencia histórica, los puntos de peligro que el INGEMMET inventarió hasta ${v.inventario.hasta} ordenan los distritos ${parts.join('; ')}. 0,5 es azar.${frenteASuperficie(rows)}` : '';
}

/** Lectura de una fila de la tabla del inventario. */
export function inventarioLectura(r) {
  const f = { 1: 'Mejor que la frecuencia', 0: 'Sin diferencia clara con la frecuencia', '-1': 'Peor que la frecuencia' };
  const s = { 1: 'mejor que la superficie', 0: 'sin diferencia clara con la superficie', '-1': 'peor que la superficie' };
  return `${f[side(r.diferenciaIC, 0)]}; ${s[side(r.diferenciaSuperficieIC, 0)]}`;
}

const ratioText = (razon, ic) => `${num(razon, 1)} veces (IC 95 %: ${rangoRazon(ic)})`;
const MORE = { 1: 'más', '-1': 'menos' };
/** Qué cuenta la razón de El Niño de un área: en una provincia o un departamento, los lugares con daños de cada año; en un
 * distrito, que es un solo lugar, los años con daños. */
const unidad = (area) => (area.length === 6 ? 'años' : 'lugares');
export const queCuenta = (area) => `${unidad(area)} con daños${area.length === 6 ? '' : ' por año'}`;

/** Lo que se sabe del área mayor, cuando ahí el intervalo sí queda a un lado. ``area``: {nombre, razon, ic}. */
const mayorTexto = (a) => ` En ${a.nombre} hubo ${MORE[side(a.ic)]} lugares con daños que en las demás temporadas: ${ratioText(a.razon, a.ic)}.`;

/**
 * La razón de El Niño de un lugar: [valor, explicación]. Con seis temporadas con Niño, un distrito casi nunca llega a un
 * intervalo claro, y sin daños en uno de los dos grupos ni siquiera hay razón (San Pedro de Lloc, con daños en 4 de 6
 * temporadas con Niño y en ninguna de las otras 39, salía «sin datos suficientes»): ahí van los conteos, con su periodo, y el
 * área mayor donde sí se sabe. «Sin diferencia clara» se leía como «aquí El Niño no cambia nada» en Piura, Trujillo,
 * Chiclayo y Tumbes.
 * conteo: [con Niño con daños, con Niño, las demás con daños, las demás]; mayores: áreas de la más chica a la más grande;
 * periodo: [primera temporada, última]. Siempre con todos los peligros y todas las temporadas: con un filtro, seis temporadas
 * con Niño no alcanzan para decir nada de un distrito, y la frase quedaba falsa de una forma distinta con cada uno.
 * que: «lugares» o, en un distrito, «años».
 */
export function ninoTarjeta(razon, ic, conteo, mayores, periodo, que = 'lugares') {
  const s = razon ? side(ic) : 0;
  if (s) return [`${s > 0 ? 'Más' : 'Menos'} ${que} con daños`, `que en las demás temporadas: ${ratioText(razon, ic)}`];
  const area = mayores.find((a) => side(a.ic)), hits = conteo[0] + conteo[2];
  if (!hits && !area) return ['—', 'sin datos suficientes'];
  const more = area ? mayorTexto(area) : ' No quiere decir que El Niño no influya aquí.';
  const span = `las temporadas ${periodo[0]} a ${periodo[1]} (de julio a junio)`; // enero de 1970 es de la temporada 1969
  if (!hits) return ['Faltan datos para saberlo', `DesInventar no registra daños aquí en ${span}, y puede faltar alguno.${more}`];
  return ['Faltan años para saberlo', `En ${span}, DesInventar registra daños en ${conteo[0]} de ${conteo[1]} con El Niño y en ${conteo[2]} de ${conteo[3]} de las demás.${more}`];
}

/** ``ninoTarjeta`` de un área del catálogo (``D``), con la razón de su provincia y su departamento, donde hay más registros y
 * a menudo sí se sabe. */
export function ninoCard(D, area, years) {
  const at = (code) => D.recs.filter((r) => r.u.startsWith(code));
  const ratio = (code) => { const st = M.summarize(at(code), years, D.nino, D.great, D.hom, code.length); return { razon: st.razonNino, ic: st.razonNinoIC }; };
  const own = ratio(area), N = D.sum.nombres;
  const larger = [[4, 'la provincia', N.provincia], [2, 'el departamento', N.departamento]].filter(([n]) => n < area.length)
    .map(([n, what, names]) => { const code = area.slice(0, n); return { nombre: `${what} de ${names[code] || code}`, ...ratio(code) }; });
  return ninoTarjeta(own.razon, own.ic, M.seasonCounts(at(area), years, D.nino, D.hom), larger, [years[0], years.at(-1)], unidad(area));
}

/** Lo mismo como parte de un párrafo (la ficha de Memoria), cuando la razón del lugar no alcanza para decir más o menos. */
export function ninoFrase(D, area, years) {
  const [title, note] = ninoCard(D, area, years);
  return title.startsWith('Faltan') ? `¿Hay más daños aquí con El Niño costero? ${title}. ${note}` : '';
}

/** «Vientos fuertes» → «vientos fuertes»: una etiqueta dentro de una frase. */
export const lowerFirst = (t) => t.slice(0, 1).toLowerCase() + t.slice(1);

/** Por qué un área no tiene razón de El Niño. En 828 distritos hay daños, pero solo en uno de los dos grupos de temporadas, y
 * «No aplica o datos insuficientes» contradecía los conteos de la misma ficha. ``filtrado``: con un filtro puede faltar por otra
 * causa (desde 1998 no hay ninguna temporada con El Niño costero que comparar), y no se dice una que puede ser falsa. */
export function sinRazon(st, filtrado = false) {
  return st.aniosConEvento && !filtrado ? 'Sin razón: solo hay daños en uno de los dos grupos de temporadas' : 'No aplica o datos insuficientes';
}

const pct = (v) => `${num(v * 100, 0)} %`;

/** Intervalo de una probabilidad: «entre 34 % y 71 %», o «más del 99 %» (no «entre 100 % y 100 %»). */
export function rangoPct(ic) {
  if (typeof ic?.[0] !== 'number' || typeof ic[1] !== 'number') return '—';
  return ic[0] >= 0.995 ? 'más del 99 %' : `entre ${pct(ic[0])} y ${pct(ic[1])}`;
}

/** Los tramos de ``validacion.calibration`` (Python): de menor a mayor, con su tope. */
const TRAMOS = [[1e-9, '0 %'], [0.2, 'hasta 20 %'], [0.4, '20-40 %'], [0.6, '40-60 %'], [0.8, '60-80 %'], [Infinity, '80 % o más']];
export const tramo = (p) => TRAMOS.find(([top]) => p < top)[1];

/** Cuánto acertó la «probabilidad en 5 años» cuando se probó con años que el cálculo no vio (validacion.calibracion). ``p``: la
 * del lugar ``area``, para citar lo que pasó donde daba lo mismo: el método exagera arriba, pero abajo se queda corto (donde
 * daba 0 % hubo daños el 17 % de las veces). En una provincia o un departamento no se cita: la prueba se hizo por distrito. */
export function prob5Prueba(v, area, p) {
  const c = v?.calibracion;
  if (!c?.cruda?.confiabilidad) return '';
  const base = `Al probarla con ${c.bloques[0][0]}-${c.bloques.at(-1)[1]} en ${c.distritos.toLocaleString('es')} distritos, mejoró poco sobre decir siempre la tasa media (habilidad de Brier: ${num(c.cruda.habilidad, 2)}; 1 sería perfecto)`;
  if (area.length < 6) return `${base}; en provincias y departamentos no se ha probado.`;
  const own = c.cruda.confiabilidad.find((b) => b.rango === tramo(p));
  const here = p >= 0.995 ? 'más del 99 %' : pct(p);
  return own ? `${base}, y donde daba ${own.rango} (aquí da ${here}, sin contar el intervalo), hubo daños en el ${pct(own.observada)} de ${own.n.toLocaleString('es')} casos (un distrito en un periodo de 5 años).` : `${base}.`;
}

/** Lo que el observatorio agrega al final de la descripción: una cifra corregida o de un área mayor, lo que cuenta otro
 * reporte del COEN, y que uno no se pudo leer o no dice cuánto. Un punto entre dos cifras («0.13») no termina la frase. */
const OWN_NOTES = new RegExp('\\[(?:Conciliación|Revisión) del observatorio[^\\]]*\\]|(?:Otro reporte del COEN|También da otras cifras'
  + '|Además, nuestro programa no pudo leer|Un reporte del COEN dice que hubo daños).*?\\.(?= |$)', 'g');
const cut = (text, n) => (text.length > n ? `${text.slice(0, n)}…` : text);

/** La descripción para una ficha: ``texto``, el relato hasta 420 caracteres, y ``notas``, las del observatorio que quedarían
 * fuera del corte, cada una hasta 420. Con 260, la de Carapo (1997) perdía que ninguna otra fuente cuenta esos fallecidos. Celendín, octubre de 2026: la ficha decía 350 km de vías, y que son 0,35 solo se leía en el CSV. */
export function resumen(desc) {
  const notas = [...desc.matchAll(OWN_NOTES)].filter((m) => m.index + m[0].length > 420).map((m) => m[0]);
  const texto = notas.reduce((t, n) => t.replace(n, ''), desc).replace(/\s+/g, ' ').trim();
  return { texto: cut(texto, 420), notas: notas.map((n) => cut(n.replace(/^\[|\]$/g, ''), 420)) };
}
