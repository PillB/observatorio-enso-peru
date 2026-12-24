// Modo sala: la pantalla de un televisor que nadie toca. Cambia de pantalla cada 30 s, se puede pausar, y avisa 15 minutos
// antes de que venza la sesión para que alguien ingrese de nuevo antes de la reunión.

export const CADA_PANTALLA = 30e3;
export const AVISO_ANTES = 15 * 60e3;

export function sala({ redibuja, expira, pantalla, loc = location, doc = document, reloj = globalThis }) {
  let activo = false, pausado = false, turno = null;

  function gira() {
    if (pausado || doc.querySelector('dialog[open]')) return;
    loc.hash = pantalla() === 1 ? '#/viene' : '#/';
  }

  function cambia() {
    activo = !activo;
    pausado = false;
    doc.documentElement.classList.toggle('tb-sala', activo);
    reloj.clearInterval(turno);
    turno = activo ? reloj.setInterval(gira, CADA_PANTALLA) : null;
    if (activo) doc.documentElement.requestFullscreen?.()?.catch(() => {}); // sin permiso, sigue en la ventana
    else if (doc.fullscreenElement) doc.exitFullscreen();
    redibuja();
  }

  /** Lo que hay que saber antes de que se apague: minutos que quedan de sesión. */
  function avisos(ahora) {
    const quedan = (expira() ?? Infinity) - ahora;
    if (quedan <= 0 || quedan > AVISO_ANTES) return [];
    return [`La sesión vence en ${Math.ceil(quedan / 60e3)} min. Salga e ingrese de nuevo para no perder los datos internos.`];
  }

  return { activo: () => activo, pausado: () => pausado, cambia, avisos, pausa() { pausado = !pausado; redibuja(); } };
}
