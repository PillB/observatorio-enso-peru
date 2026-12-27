// Preferencias de la presentación, nunca de los datos, permisos o reglas de gravedad.
import { FISICAS } from './afuera.js';
const CLAVE = 'enso-tablero-preferencias-v1';
const AVISO = 'No se pudieron guardar las preferencias; los cambios duran solo esta visita.';
const BASE = () => ({ v: 1, plegado: false, ocultos: [] });

function valido(x) {
  return x?.v === 1 && typeof x.plegado === 'boolean' && Array.isArray(x.ocultos)
    && x.ocultos.every((id) => typeof id === 'string' && /^[a-z][a-z0-9_-]{0,63}$/.test(id));
}

export function leerPreferencias(almacen) {
  try {
    const texto = almacen().getItem(CLAVE);
    if (texto === null) return { valor: BASE(), aviso: '' };
    const x = JSON.parse(texto);
    if (valido(x)) return { valor: { ...BASE(), plegado: x.plegado, ocultos: [...new Set(x.ocultos)] }, aviso: '' };
  } catch { /* Una preferencia ilegible no puede impedir ver el tablero. */ }
  return { valor: BASE(), aviso: 'No se pudieron leer las preferencias; se muestra la vista completa.' };
}

export function guardarPreferencias(almacen, valor) {
  try {
    almacen().setItem(CLAVE, JSON.stringify(valor));
    return '';
  } catch { return AVISO; }
}

// Los temas con una alerta naranja/roja o el último nivel conocido alto no se esconden.
// La segunda comprobación protege también una fuente que deja de llegar o un nivel propio.
function prioridadActual(fila) {
  // #293 introduce grupo: crisis/riesgo/calma. Un grupo futuro no reconocido tampoco se oculta.
  const grupoProtegido = fila.grupo && !['riesgo', 'calma'].includes(fila.grupo);
  return Boolean(grupoProtegido) || ['r2', 'r3'].includes(fila.chip) || fila.lista.some((i) => i.rango >= 2);
}

// Si un documento del mismo esquema omite una fuente, no hay evidencia de que haya mejorado.
// Conservamos la prioridad vista en esta visita, sin grabarla en disco ni cambiar el nivel actual.
export function recuerdaPrioridades(filas, anteriores) {
  return new Set([...anteriores, ...filas.filter(prioridadActual).map((f) => f.id)]);
}

const faltaFisica = (f) => FISICAS.includes(f.id) && (['sin_dato', 'atrasado'].includes(f.chip) || Boolean(f.falta));

export const temaProtegido = (fila, prioridades) => prioridadActual(fila) || Boolean(prioridades?.has(fila.id)) || faltaFisica(fila);

export const temaOculto = (fila, valor, prioridades) => valor.ocultos.includes(fila.id) && !temaProtegido(fila, prioridades);
