// Lo escrito y sin guardar no se pierde sin preguntar: ni al cambiar de pestaña, ni con «Atrás», ni al recargar.
//
// Un formulario abierto es una entrada del historial, así que «Atrás» vuelve a la lista y no se va de la consola.
// En el navegador no queda nada de lo escrito: solo se sabe si algo cambió.

const DENTRO = { dentro: true };

/**
 *   ventana: la del navegador
 *   pregunta(): promesa de sí o no a «Tiene cambios sin guardar. ¿Salir igual?»
 *   direccion(): deja en la barra la pestaña que se ve
 */
export function guardia({ ventana, pregunta, direccion }) {
  const historia = ventana.history;
  historia.scrollRestoration = 'manual'; // al volver, la vista nueva empieza arriba y no donde quedó la anterior
  let cambiado = false, vuelve = null, volviendo = false;

  const avisa = (ev) => { ev.preventDefault(); ev.returnValue = true; };

  /** El aviso de recargar se pone solo cuando hace falta: con él puesto, el navegador no guarda la página para volver rápido. */
  function marca(si) {
    cambiado = si;
    if (si) ventana.addEventListener('beforeunload', avisa);
    else ventana.removeEventListener('beforeunload', avisa);
  }

  function alMoverse() {
    if (volviendo) { volviendo = false; direccion(); return; }
    if (vuelve) {
      // Se queda en el formulario hasta saber si puede irse: salir de él es lo mismo que «Volver sin guardar».
      historia.pushState(DENTRO, '');
      vuelve();
      return;
    }
    if (historia.state?.dentro) historia.back(); // «Adelante» hacia un formulario que ya se cerró
  }
  ventana.addEventListener('popstate', alMoverse);

  return {
    toca: () => marca(true),
    limpia: () => marca(false),
    cambiado: () => cambiado,
    /** ¿Se puede dejar lo que está abierto? */
    deja: async () => !cambiado || pregunta(),
    /** Se dibujó otra vista. `alVolver`: cómo se vuelve de ella a la lista; sin él, es una lista. */
    muestra(alVolver = null) {
      marca(false);
      if (alVolver && !vuelve) historia.pushState(DENTRO, '');
      if (!alVolver && vuelve) { volviendo = true; historia.back(); }
      vuelve = alVolver;
    },
  };
}
