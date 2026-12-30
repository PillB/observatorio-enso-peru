// Una página que quedó abierta y cuya sesión venció se recupera sola. Sin esto dejaba de pedir datos para siempre: lo de afuera
// envejecía a la vista y a las 24 horas cinco números grandes decían «s/d» con el tablero funcionando. Ingresar en otra pestaña no la
// despertaba, y seguía corriendo el programa del día en que se abrió.
//
// Solo pregunta quién hay (``me``), sin datos, y solo mientras alguien mira. Un cierre de sesión a propósito o un permiso retirado no
// se deshacen: ahí no pregunta nada.
export const CADA_CUANTO = 5 * 60e3;
/** Al volver a mirar la pestaña se pregunta en el momento, pero no dos veces seguidas. */
export const SEGUIDAS = 20e3;
/** Una página de más de una hora se vuelve a cargar al regresar: así trae el programa publicado mientras estuvo quieta. */
export const VIEJA = 3600e3;

/**
 *   pide() → el perfil, o null si no hay sesión; falla si el servidor no responde
 *   sobra() → alguien ingresó o está ingresando: lo que se preguntó ya no vale
 *   entra(perfil), recarga(); conserva() → true donde recargar perdería algo: la pantalla completa, que el navegador da solo a quien toca algo
 */
export function regreso({ pide, sobra, entra, recarga, visible, conserva = () => false, ahora = Date.now, reloj = globalThis }) {
  const nacio = ahora();
  let turno = null, enCurso = false, ultimo = -Infinity;

  const vieja = () => ahora() - nacio >= VIEJA && !conserva();
  /** Con la sesión abierta otra vez: la página nueva si esta es vieja; si no, los datos. */
  const vuelve = (perfil) => (vieja() ? recarga() : entra(perfil));

  async function pregunta() {
    if (turno === null || enCurso || !visible() || ahora() - ultimo < SEGUIDAS) return;
    enCurso = true;
    ultimo = ahora();
    const perfil = await pide().catch(() => null); // sin red: se pregunta en la vuelta siguiente
    enCurso = false;
    if (perfil && turno !== null && !sobra()) await vuelve(perfil);
  }

  function para() {
    reloj.clearInterval(turno);
    turno = null;
  }
  /** Con cada cambio de estado: pregunta mientras la sesión esté vencida, y solo entonces. */
  function sigue({ sesion, porque }) {
    if (sesion || porque !== 'vencida') { para(); return; }
    if (turno !== null) return;
    turno = reloj.setInterval(pregunta, CADA_CUANTO);
    pregunta(); // en otra pestaña pudo empezar una sesión nueva antes de que esta venciera: se nota en el momento
  }
  return { sigue, pregunta, vuelve };
}
