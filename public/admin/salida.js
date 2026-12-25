// «Salir» de las consolas. Los datos se tapan al instante, pero «Salió» se dice solo cuando el servidor lo confirma: la
// sesión es una cookie que la página no puede borrar, y si el pedido falla sigue abierta para quien use el equipo después.
//
// Mientras no se confirme queda una marca en el navegador (solo «hay una salida pendiente», sin cuenta ni datos). Con ella,
// al recargar se cierra la sesión en vez de entrar con ella. Cada sesión del sitio tiene su marca: `tablero` y `lugares`.

const ESPERA = 8e3;
const NO_CERRO = 'No se pudo cerrar la sesión en el servidor. Sus datos ya no se ven, pero quien use este equipo podría volver a entrar. No lo deje hasta cerrarla. ';

/** El almacén puede estar bloqueado en el navegador: la salida funciona igual, sin el recuerdo al recargar. */
function almacen(f) {
  try { return f(localStorage); } catch { return null; }
}

/**
 *   sesion: «tablero» o «lugares»
 *   pide(signal): el pedido de salida; falla con `status` si el servidor dice que no
 *   tapa(texto): quita los datos de la página, muestra el ingreso con ese texto y devuelve el elemento donde quedó
 */
export function salida({ sesion, pide, tapa }) {
  const marca = `salida-pendiente-${sesion}`;
  let enCurso = null;

  /** ¿Quedó cerrada? Un 401 también lo es: ya no había sesión. */
  async function cierra(control) {
    const reloj = setTimeout(() => control.abort(), ESPERA);
    try {
      await pide(control.signal);
      return true;
    } catch (e) {
      return e.status === 401;
    } finally {
      clearTimeout(reloj);
    }
  }

  async function sale() {
    enCurso?.abort();
    const control = enCurso = new AbortController();
    almacen((a) => a.setItem(marca, '1'));
    tapa('Cerrando la sesión…');
    const cerrada = await cierra(control);
    if (enCurso !== control) return; // entró alguien, o se volvió a pedir
    enCurso = null;
    if (cerrada) {
      almacen((a) => a.removeItem(marca));
      tapa('Sesión cerrada. Nada de lo que cargó queda en este equipo.');
      return;
    }
    const boton = document.createElement('button');
    boton.type = 'button';
    boton.className = 'btn';
    boton.textContent = 'Cerrar la sesión otra vez';
    boton.addEventListener('click', sale);
    tapa(NO_CERRO).append(boton);
    boton.focus();
  }

  return {
    sale,
    pendiente: () => almacen((a) => a.getItem(marca)) === '1',
    /** Alguien ingresó: su sesión reemplaza a la anterior, y una salida que llegara tarde la cerraría. */
    entro() {
      enCurso?.abort();
      enCurso = null;
      almacen((a) => a.removeItem(marca));
    },
  };
}
