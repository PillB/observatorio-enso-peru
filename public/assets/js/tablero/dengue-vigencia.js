// Si el documento del dengue todavía sirve para decidir hoy. Vive fuera de ./publico/ porque también lo usa la ventana del tablero: si dependiera de una subpestaña, una rota no dejaría abrir la página.
import { DIA, diaLima, fechaCorta } from './tiempo.js';

/** Días sin un corte nuevo desde los que la lista deja de servir para decidir. */
const VIEJA = 10;

export const tramo = (p) => `del ${fechaCorta(p.desde)} al ${fechaCorta(p.hasta)}`;

const dias = (desde, hasta) => Math.round((Date.parse(hasta) - Date.parse(desde)) / DIA);

/** Por qué la lista ya no sirve para decidir hoy, o null si sirve. */
export function caduca(doc, ahora) {
  const hoy = diaLima(ahora), n = dias(doc.corte, hoy);
  if (hoy > doc.periodo.hasta) return `Esta lista era para las semanas ${tramo(doc.periodo)}, que ya pasaron.`;
  return n > VIEJA ? `Los casos son del ${fechaCorta(doc.corte)}, hace ${n} días: la lista no se ha podido actualizar.` : null;
}
