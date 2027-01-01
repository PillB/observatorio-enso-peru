// Lo que se cuenta solo: pide cuadros mientras haya algo que mover y se acaba si la persona toca otra cosa. Sirve a las vistas que pasan de una fecha a otra.

/** ``pone(ms)``: deja en ``e`` cómo va a los ``ms`` de empezar, y dice si sigue. ``pinta``: vuelve a escribir la página. ``reloj``: pide el cuadro que sigue. */
export function cuenta(e, pone, pinta, reloj = requestAnimationFrame) {
  let desde = null;
  const turno = Object.freeze({}), cuadro = (hora) => {
    if (e.turno !== turno || !e.caja.isConnected) return;
    desde ??= hora;
    const sigue = pone(hora - desde);
    pinta();
    if (sigue) reloj(cuadro);
  };
  e.turno = turno;
  pone(0);
  pinta();
  reloj(cuadro);
}
export const para = (e) => { e.turno = null; };
