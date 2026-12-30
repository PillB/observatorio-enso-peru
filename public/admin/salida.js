// «Salir» de las consolas. Los datos se tapan al instante, pero «Salió» se dice solo cuando el servidor lo confirma: la
// sesión es una cookie que la página no puede borrar, y si el pedido falla sigue abierta para quien use el equipo después.
//
// Mientras no se confirme queda una marca en el navegador (solo «hay una salida pendiente», sin cuenta ni datos). Con ella,
// al recargar se cierra la sesión en vez de entrar con ella. Cada sesión del sitio tiene su marca: `tablero` y `lugares`.

const ESPERA = 8e3;
/** «Nada queda en este equipo» solo lo puede decir la consola del tablero, que vacía la página: en las otras se pudo bajar un PDF. */
const CERRADA = { tablero: 'Sesión cerrada. Nada de lo que cargó queda en este equipo.', lugares: 'Sesión cerrada.' };
const NO_CERRO = 'No se pudo cerrar la sesión en el servidor. Sus datos ya no se ven, pero quien use este equipo podría volver a entrar. No lo deje hasta cerrarla. ';

/** El servidor no cierra la sesión de otra cuenta que entró en este navegador: decir «cerrada» a secas la dejaría abierta sin que nadie lo sepa. */
const DE_OTRA = 'Su sesión está cerrada, pero en este navegador sigue abierta la de otra cuenta. Si nadie más la usa, recargue la página y ciérrela.';

/** El almacén puede estar bloqueado en el navegador: la salida funciona igual, sin el recuerdo al recargar. */
function almacen(f) {
  try { return f(localStorage); } catch { return null; }
}

/** El campo donde alguien ya escribe para entrar. Una respuesta que llega tarde no le quita el foco: pasaría a escribir su
 * contraseña en el campo del usuario, a la vista. */
function escribiendo() {
  const el = document.activeElement;
  return el?.matches?.('input') && (el.value || el.type === 'password') ? el : null;
}

/**
 *   sesion: «tablero» o «lugares»
 *   pide(signal): el pedido de salida; falla con `status` si el servidor dice que no
 *   tapa(texto): quita los datos de la página, muestra el ingreso con ese texto y devuelve el elemento donde quedó
 */
export function salida({ sesion, pide, tapa }) {
  const marca = `salida-pendiente-${sesion}`;
  let enCurso = null;

  /** Dice en qué va la salida. Devuelve dónde quedó y si alguien ya estaba escribiendo. */
  function dice(texto) {
    const foco = escribiendo(), donde = tapa(texto);
    foco?.focus();
    return { donde, libre: !foco };
  }

  /** Qué decir si quedó cerrada, o '' si no se sabe. Un 401 también lo es: ya no había sesión. */
  async function cierra(control) {
    const reloj = setTimeout(() => control.abort(), ESPERA);
    try {
      await pide(control.signal);
      return CERRADA[sesion];
    } catch (e) {
      if (e.status !== 401) return '';
      return e.data?.otraCuenta ? DE_OTRA : CERRADA[sesion];
    } finally {
      clearTimeout(reloj);
    }
  }

  async function sale() {
    enCurso?.abort();
    const control = enCurso = new AbortController();
    almacen((a) => a.setItem(marca, '1'));
    dice('Cerrando la sesión…');
    const cerrada = await cierra(control);
    if (enCurso !== control) return; // entró alguien, o se volvió a pedir
    enCurso = null;
    if (cerrada) {
      almacen((a) => a.removeItem(marca));
      dice(cerrada);
      return;
    }
    const boton = document.createElement('button');
    boton.type = 'button';
    boton.className = 'btn';
    boton.textContent = 'Cerrar la sesión otra vez';
    boton.addEventListener('click', sale);
    const { donde, libre } = dice(NO_CERRO);
    boton.setAttribute('aria-describedby', donde.id);
    donde.append(boton);
    if (libre) boton.focus();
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
