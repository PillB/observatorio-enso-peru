// Los dos documentos con el porqué de cada corte, para quien los revisa. El Tablero dice desde cuánto es bajo, medio o alto; con qué se decidió, y qué falta aprobar, va aquí.
const AVISO = '<!-- Lo escribe genera.mjs: no se cambia a mano. -->';
const parrafos = (l) => `${l.join('\n\n')}\n`;

/** ``van``: [[id, umbral]], con ``pieNivel`` y ``pieCambio``. */
export function sustentoMd(van) {
  return parrafos(['# Con qué se decidió cada umbral', AVISO,
    '**Son propuestas: el equipo todavía no las aprueba.** El Tablero muestra los cortes en la ventana de cada número, sin este sustento. Qué se propone se escribe en `propuestas.mjs`; cómo se calcula está en `README.md`.',
    ...van.flatMap(([id, u]) => [`## ${u.nombre}`, `\`${id}\``, `**Nivel.** ${u.pieNivel}`, `**Cambio.** ${u.pieCambio}`])]);
}

const titulo = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const ESTADO = { propuesta: 'Propuesta: falta que el equipo lo apruebe.', acordado: 'Acordado por el equipo.' };
const PERIODOS = { hoy: 'Hoy', semana: 'Una semana', mes: 'Un mes', temporada: 'Desde noviembre' };
/** Los renglones de un corte. Uno que solo conserva el de hoy no se repite. */
function delCorte(c, m, cuando, enPalabras) {
  const dice = (reglas) => reglas.map((r) => enPalabras(r, m)).join('; o bien ');
  return [`**${cuando}.** ${ESTADO[c.estado]}`,
    [['Rojo', c.rojo], ['Ámbar', c.ambar], ['Mejora', c.mejora || []]].filter(([, r]) => r.length).map(([que, r]) => `- ${que}: ${dice(r)}.`).join('\n'),
    `${c.porque}${c.ojo ? ` Ojo: ${c.ojo}` : ''}`];
}
export async function semaforoMd(dir) {
  const [{ CORTES }, periodo, { cortesDe: enPalabras }, { medidaDe }] = await Promise.all(['cortes-gravedad.js', 'cortes-periodo.js', 'gravedad.js', 'medidas.js'].map((f) => import(`${dir}${f}`)));
  const van = Object.keys(PERIODOS).flatMap((p) => periodo.cortesDe(p).filter((c) => !c.deHoy).map((c) => [p, c])), son = [...new Set(van.map(([, c]) => c.medida))];
  return parrafos(['# Con qué se decidió cada color del semáforo', AVISO,
    'Los cortes están en `public/assets/js/tablero/cortes-gravedad.js` y `cortes-periodo.js`. El Tablero dice que son un criterio del equipo y no un aviso oficial; el porqué, y cuáles faltan aprobar, va aquí.',
    ...son.flatMap((id) => [`## ${titulo(medidaDe(id).que)}`, `\`${id}\``, ...van.filter(([, c]) => c.medida === id).flatMap(([p, c]) => delCorte(c, medidaDe(id), PERIODOS[p], enPalabras))])]);
}
