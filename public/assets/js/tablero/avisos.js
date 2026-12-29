// Lo que falla ahora mismo y qué sigue valiendo. Nunca reemplaza la pantalla: va encima. Funciones puras.
import { HORAS_SIN_ROBOT } from './modelo2.js';
import { esDe, hace, horasDesde } from './tiempo.js';

const SIN_SESION = { vencida: 'La sesión venció: se ocultó lo interno.', permiso: 'Su cuenta ya no ve el tablero: se ocultó lo interno.' };
const NOMBRE = { externo: 'los indicadores externos', interno: 'los datos internos', prospectiva: 'la proyección' };

/** Desde cuándo no llega nada, si ya pasó una hora: con menos, alcanza la hora de lo que se ve. */
function sinNuevo(vista, t) {
  const horas = vista ? (t - vista) / 3600e3 : 0;
  return horas >= 1 ? ` No llega nada nuevo desde ${hace(horas)}.` : '';
}

/** ``e``: el estado del consultor; ``docs``: lo que se ve; ``t``: la hora. */
export function avisos(e, docs, t) {
  const lista = [], viejo = sinNuevo(e.vista, t);
  const ultimo = e.vista ? ` Lo que ve es ${esDe(new Date(e.vista).toISOString(), t)}.${viejo}` : '';
  if (e.fallo) lista.push(`${e.fallo}.${ultimo} Se vuelve a intentar cada minuto.`);
  if (!e.sesion) lista.push(`${SIN_SESION[e.porque] || SIN_SESION.vencida} El frente externo sigue a la vista con su hora.${viejo}`);
  for (const r of e.raros) lista.push(`Llegó una versión nueva de ${NOMBRE[r]} que esta página no sabe leer: queda la anterior. Recargue la página.`);
  const x = docs.externo, p = docs.prospectiva;
  if (x && horasDesde(x.generadoEn, t) > 3) lista.push(`Los indicadores externos no se actualizan desde ${hace(horasDesde(x.generadoEn, t))}.`);
  if (p && horasDesde(p.generadoEn, t) > HORAS_SIN_ROBOT) lista.push(`La proyección es de ${hace(horasDesde(p.generadoEn, t))}: los días que ya pasaron no se muestran.`);
  return lista;
}
