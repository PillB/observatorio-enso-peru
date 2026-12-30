// Lo que falla ahora mismo y qué sigue valiendo. Nunca reemplaza la pantalla: va encima. Funciones puras.
import { HORAS_SIN_ROBOT } from './modelo2.js';
import { esDe, hace, horasDesde } from './tiempo.js';

/** Sin sesión la página no pide nada: que las cifras envejezcan no es una falla de las fuentes, y se dice qué hacer. */
const SIN_SESION = {
  vencida: 'La sesión venció: esta página dejó de recibir datos y se ocultó lo interno. Presione «Ingresar» para ver lo de ahora.',
  permiso: 'Su cuenta ya no ve el tablero: esta página dejó de recibir datos y se ocultó lo interno.',
};
const NOMBRE = { externo: 'los indicadores externos', interno: 'los datos internos', prospectiva: 'la proyección' };

/** Desde cuándo no llega nada, si ya pasó una hora: con menos, alcanza la hora de lo que se ve. */
function sinNuevo(vista, t) {
  const horas = vista ? (t - vista) / 3600e3 : 0;
  return horas >= 1 ? ` No llega nada nuevo desde ${hace(horas)}.` : '';
}

/** A qué hora se juzga si un robot se detuvo: con la sesión vencida, cuando llegó lo último. Lo que pasó después no lo sabe esta página, y
 * culpar al robot mandaba a buscar una falla donde no la había. */
const seJuzga = (e, t) => (e.sesion || !e.vista ? t : Math.min(e.vista, t));

/** ``e``: el estado del consultor; ``docs``: lo que se ve; ``t``: la hora. */
export function avisos(e, docs, t) {
  const lista = [], viejo = sinNuevo(e.vista, t);
  const ultimo = e.vista ? ` Lo que ve es ${esDe(new Date(e.vista).toISOString(), t)}.${viejo}` : '';
  if (e.fallo) lista.push(`${e.fallo}.${ultimo} Se vuelve a intentar cada minuto.`);
  if (!e.sesion) lista.push(`${SIN_SESION[e.porque] || SIN_SESION.vencida} El frente externo sigue a la vista con su hora.${viejo}`);
  for (const r of e.raros) lista.push(`Llegó una versión nueva de ${NOMBRE[r]} que esta página no sabe leer: queda la anterior. Recargue la página.`);
  const x = docs.externo, p = docs.prospectiva, corte = seJuzga(e, t);
  if (x && horasDesde(x.generadoEn, corte) > 3) lista.push(`Los indicadores externos no se actualizan desde ${hace(horasDesde(x.generadoEn, t))}.`);
  if (p && horasDesde(p.generadoEn, corte) > HORAS_SIN_ROBOT) lista.push(`La proyección es de ${hace(horasDesde(p.generadoEn, t))}: los días que ya pasaron no se muestran.`);
  return lista;
}
