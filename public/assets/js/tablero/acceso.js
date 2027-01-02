// Qué pantallas ve cada cuenta y si incluye lo interno. Lo decide el servidor (functions/_lib/tablero-permisos.js), que no envía lo demás:
// aquí solo se evita mostrar puertas que no abren. Manda sobre la vista personal: ninguna preferencia guardada devuelve una sección.
/** Cada pantalla por su número en la página: su id de permiso, su dirección y su nombre. */
export const PANTALLAS = {
  1: { id: 'amanecio', href: '#/', nombre: 'Cómo amaneció' },
  2: { id: 'viene', href: '#/viene', nombre: 'Lo que viene' },
  3: { id: 'detalle', href: '#/detalle', nombre: 'Detalle' },
  4: { id: 'indicadores', href: '#/indicadores', nombre: 'Indicadores' },
};
const NUMEROS = Object.keys(PANTALLAS).map(Number);

/** Un servidor que no dice qué incluye la cuenta es el de antes: ahí quien entra ve todo. */
export const TODO = { pantallas: NUMEROS.map((n) => PANTALLAS[n].id), interno: true };

export const incluye = (acceso, n) => acceso.pantallas.includes(PANTALLAS[n].id);
export const lasQueVe = (acceso) => NUMEROS.filter((n) => incluye(acceso, n));

/** La pantalla que se muestra: la que pide la dirección o, si la cuenta no la incluye, la primera que sí. */
export const laQueToca = (acceso, pedida) => (incluye(acceso, pedida) ? pedida : lasQueVe(acceso)[0] ?? pedida);

/** Lo que se dice al llegar por una dirección que no le toca. Entrar sin pedir ninguna no es pedir la primera. */
export function porQueOtra(acceso, pedida, hash) {
  if (incluye(acceso, pedida) || ['', '#', '#/'].includes(hash)) return [];
  return [`Su cuenta no incluye «${PANTALLAS[pedida].nombre}»: se muestra «${PANTALLAS[laQueToca(acceso, pedida)].nombre}». Si la necesita, pídala a quien administra el tablero.`];
}

/** Una dirección mal copiada o de una pantalla que ya no está: se dice, porque abre otra. ``temas``: los de «Detalle». */
export function noExiste(hash, temas, cual) {
  const [, id, tema] = /^#\/([^/]*)(?:\/(.*))?$/.exec(hash) || (['', '#'].includes(hash) ? ['', '', undefined] : ['', null]);
  const hay = Object.values(PANTALLAS).some((p) => p.href === `#/${id}`) && (tema === undefined || (id === 'detalle' && temas.has(tema)));
  return hay ? [] : [`Esa dirección no existe en el tablero: se muestra «${PANTALLAS[cual].nombre}».`];
}

/** Los documentos que le tocan. Lo que ya no le toca se borra de la memoria en el momento, aunque el anterior siguiera vigente. */
export const suyos = (docs, acceso) => ({ ...docs, interno: acceso.interno ? docs.interno : null, indicadores: acceso.interno ? docs.indicadores : null, prospectiva: incluye(acceso, 2) ? docs.prospectiva : null });

/** ¿Se le quitó algo que podía estar mirando? Una ventana abierta es una copia: no cambia sola con la consulta siguiente. */
export const seQuita = (antes, ahora) => (antes.interno && !ahora.interno) || antes.pantallas.some((p) => !ahora.pantallas.includes(p));

/** Los bloques internos de los que llegan datos: solo «Lo que viene» recibe menos. Los otros se leerían como que nadie reportó. */
const DE_VIENE = ['continuidad', 'infraestructura'];
export const susBloques = (bloques, acceso) => (bloques && lasQueVe(acceso).join() === '2' ? bloques.filter((b) => DE_VIENE.includes(b.id)) : bloques);

const ENLACE = /<a\b[^>]*\bhref="#\/(viene|detalle|indicadores|)(?:\/[^"]*)?"[^>]*>(.*?)<\/a>/gs;
const NUMERO = { '': 1, viene: 2, detalle: 3, indicadores: 4 };
/** Un enlace a una pantalla que la cuenta no incluye queda como texto. */
export const sinEnlaces = (texto, acceso) => texto.replace(ENLACE, (todo, a, adentro) => (incluye(acceso, NUMERO[a]) ? todo : `<span>${adentro}</span>`));

/** A dónde sigue el modo sala: entre las dos pantallas para ver de lejos, las que la cuenta incluya. Null si no hay a dónde. */
export function siguiente(acceso, n) {
  const van = [1, 2].filter((x) => incluye(acceso, x) && x !== n);
  return van.length ? PANTALLAS[van[0]].href : null;
}
