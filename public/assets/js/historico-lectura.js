// Lo que se puede decir de una comparación, según su intervalo (Memoria de desastres y Mi zona). Estas frases iban
// escritas a mano y afirmaban más que los datos que tenían al lado: «el efecto se repitió en 2016-2025» con un intervalo
// que incluye 1, o «Unas 7 veces más» con uno de 0,4 a 104. Aquí salen de resumen.json → validacion y de los
// indicadores, así que si cambian los datos cambia la frase. Sin DOM: se prueba con node.

/** Un número con ``d`` decimales fijos; lo que se redondea a cero se escribe «0,00» y no «-0,00» (``signDisplay:
 * 'negative'`` lo haría solo, pero no existe antes de Chrome 106 y Safari 15.4, y ahí caía toda la página). */
export const num = (v, d) => (Math.sign(v) * Math.round(Math.abs(v) * 10 ** d) / 10 ** d || 0).toLocaleString('es', { minimumFractionDigits: d, maximumFractionDigits: d });
const range = ([lo, hi], d) => `${num(lo, d)}–${num(hi, d)}`;
/** Un intervalo con un decimal, o con dos si un extremo se escribiría «1,0»: «1,0–2,3» no deja ver de qué lado queda. */
const ratioRange = (ic) => range(ic, ic.some((x) => num(x, 1) === '1,0') ? 2 : 1);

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

const ratioText = (razon, ic) => `${num(razon, 1)} veces (IC 95 %: ${ratioRange(ic)})`;
const MORE = { 1: 'más', '-1': 'menos' };

/** Lo que se sabe del área mayor, cuando ahí el intervalo sí queda a un lado. ``area``: {nombre, razon, ic}. */
const mayorTexto = (a) => ` En ${a.nombre} hubo ${MORE[side(a.ic)]} lugares con daños que en las demás temporadas: ${ratioText(a.razon, a.ic)}.`;

/**
 * La razón de El Niño de un lugar, en la tarjeta de Mi zona: [valor, explicación]. Con seis temporadas con Niño, un
 * distrito casi nunca llega a un intervalo claro: ahí van los conteos y el área mayor donde sí se sabe. «Sin diferencia
 * clara» se leía como «aquí El Niño no cambia nada» en Piura, Trujillo, Chiclayo y Tumbes.
 * conteo: [con Niño con daños, con Niño, las demás con daños, las demás]; mayores: áreas de la más chica a la más grande.
 */
export function ninoTarjeta(razon, ic, conteo = null, mayores = []) {
  if (!razon) return ['—', 'sin datos suficientes'];
  const s = side(ic);
  if (s) return [`${s > 0 ? 'Más' : 'Menos'} lugares con daños`, `que en las demás temporadas: ${ratioText(razon, ic)}`];
  const counts = conteo ? `Hubo daños en ${conteo[0]} de ${conteo[1]} temporadas con El Niño y en ${conteo[2]} de ${conteo[3]} de las demás.` : '';
  const area = mayores.find((a) => side(a.ic));
  return ['Faltan años para saberlo', `${counts}${area ? mayorTexto(area) : ' No quiere decir que El Niño no influya aquí.'}`.trim()];
}

const pct = (v) => `${num(v * 100, 0)} %`;

/** Intervalo de una probabilidad: «entre 34 % y 71 %», o «más del 99 %» (no «entre 100 % y 100 %»). */
export function rangoPct(ic) {
  if (typeof ic?.[0] !== 'number' || typeof ic[1] !== 'number') return '—';
  return ic[0] >= 0.995 ? 'más del 99 %' : `entre ${pct(ic[0])} y ${pct(ic[1])}`;
}

/** Cuánto acertó la «probabilidad en 5 años» cuando se probó con años que el cálculo no vio (validacion.calibracion). */
export function prob5Prueba(v) {
  const c = v?.calibracion, last = c?.cruda?.confiabilidad?.at(-1);
  if (!last) return '';
  return `Al probarla con ${c.bloques[0][0]}-${c.bloques.at(-1)[1]} en ${c.distritos.toLocaleString('es')} distritos, mejoró poco sobre decir siempre la tasa media (habilidad de Brier: ${num(c.cruda.habilidad, 2)}; 1 sería perfecto), y donde daba ${last.rango} hubo daños en el ${pct(last.observada)}.`;
}
