// Lo que se puede decir de una comparación, según su intervalo (Memoria de desastres y Mi zona). Estas frases iban
// escritas a mano y afirmaban más que los datos que tenían al lado: «el efecto se repitió en 2016-2025» con un intervalo
// que incluye 1, o «Unas 7 veces más» con uno de 0,4 a 104. Aquí salen de resumen.json → validacion y de los
// indicadores, así que si cambian los datos cambia la frase. Sin DOM: se prueba con node.

const num = (v, d) => v.toLocaleString('es', { minimumFractionDigits: d, maximumFractionDigits: d });
const range = ([lo, hi], d) => `${num(lo, d)}–${num(hi, d)}`;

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

/** ¿Se repitió el efecto de El Niño en las temporadas de prueba, donde antes fue claro? Sigue a «En esos departamentos». */
export function ninoReplica(v) {
  const g = v?.nino?.departamento?.grupos?.find((x) => x.clase === 'mayor');
  if (!g || typeof g.rrPruebaIC?.[0] !== 'number') return '';
  const cifra = `${num(g.rrPrueba, 2)} veces los lugares con daños de las demás temporadas; IC 95 %: ${range(g.rrPruebaIC, 2)}`;
  const period = `${v.prueba[0]}-${v.prueba[1]}`, n = v.aniosNinoPrueba.length;
  const s = side(g.rrPruebaIC);
  if (s > 0) return `el efecto se repitió en ${period} (${cifra})`;
  if (s < 0) return `en ${period} ocurrió lo contrario (${cifra})`;
  return `los datos de ${period}, con ${n} temporadas con Niño, no alcanzan para confirmar que el efecto se repitió (${cifra}, que incluye 1: ninguna diferencia)`;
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

const VERDICTS = [[1, 'mejor que la frecuencia histórica'], [0, 'sin diferencia clara con ella'], [-1, 'peor que ella']];
const EMERGENCIES = { todas: 'todas las emergencias' };
const emergency = (r) => EMERGENCIES[r.emergencias] || `las emergencias ${r.emergencias}`;

/** ¿Anticipan los puntos del INGEMMET las emergencias mejor que la frecuencia histórica? Una frase con cada resultado. */
export function inventario(v) {
  const rows = v?.inventario?.pruebas || [];
  const parts = VERDICTS.map(([s, words]) => {
    const own = rows.filter((r) => r.diferencia !== null && side(r.diferenciaIC, 0) === s);
    return own.length ? `${words} para ${list(own.map((r) => `${emergency(r)} (AUC ${num(r.aucInventario, 2)} frente a ${num(r.aucFrecuencia, 2)})`))}` : '';
  }).filter(Boolean);
  return parts.length ? `Los puntos de peligro que el INGEMMET inventarió hasta ${v.inventario.hasta} ordenan los distritos ${parts.join('; ')}. 0,5 es azar.` : '';
}

/** Lectura de una fila de la tabla del inventario. */
export const inventarioLectura = (r) => ({ 1: 'Mejor el inventario', 0: 'Sin diferencia clara', '-1': 'Mejor la frecuencia' })[side(r.diferenciaIC, 0)];

/** La razón de El Niño de un lugar, en la tarjeta de Mi zona: [valor, explicación]. */
export function ninoTarjeta(razon, ic) {
  if (!razon) return ['—', 'sin datos suficientes'];
  const s = side(ic);
  if (!s) return ['Sin diferencia clara', 'con los años que hay no se puede decir si hay más o menos lugares con daños que en las demás temporadas'];
  const than = `que en las demás temporadas: ${num(razon, 1)} veces (IC 95 %: ${range(ic, 1)})`;
  return s > 0 ? ['Más lugares con daños', than] : ['Menos lugares con daños', than];
}
