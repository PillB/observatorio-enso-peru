// Lo que la consola decide al enviar, sin pantalla: si un envío ya había llegado, si un choque es con otra persona, y qué
// valores conviene mirar dos veces antes de guardar.
import { camposEditables, TIPOS } from './tablero-campos.js';
import { distintos } from './tablero-pegar.js';
import { ahoraZ, cuando, diaLima, diaTexto, mostrar } from './tablero-piezas.js';

// --- La hora de un reenvío --------------------------------------------------------------------------------------------

/**
 * Si la respuesta se perdió, el dato pudo quedar guardado. Mientras nada cambie se repite con la hora del primer intento:
 * el servidor lo reconoce como el mismo envío y no lo toma por el de otra persona.
 *   arma(hora): las filas, con esa hora donde la persona no escribió otra
 */
export function reenvio() {
  let antes = null;
  return (arma, hora = ahoraZ()) => {
    const firma = JSON.stringify(arma('sin hora'));
    if (antes?.firma !== firma) antes = { firma, hora };
    return arma(antes.hora);
  };
}

// --- Con quién choca -----------------------------------------------------------------------------------------------------

const RELOJ_MS = 5 * 60e3; // lo que el servidor le perdona a un reloj adelantado: guarda con su hora y no con la enviada

/**
 * Con quién choca una fila que el servidor no guardó.
 *   'guardado'  lo guardado es este mismo envío: la respuesta se había perdido
 *   'corrige'   lo guardado es un envío propio cuya respuesta se perdió, y esto lo corrige; o ya no hay nada guardado
 *   'existe'    se quiso agregar algo que ya está
 *   'ajeno'     otra persona guardó mientras tanto
 */
export function queChoca(tipo, vigente, { registro, expectedRev, nuevo = false }, { usuario, perdidos = [] }) {
  if (!vigente) return 'corrige';
  const mio = (r) => vigente.autor === usuario && vigente.rev === expectedRev + 1
    && Math.abs(Date.parse(vigente.corte) - Date.parse(r.corte)) <= RELOJ_MS && distintos(tipo, vigente, r).length === 0;
  if (mio(registro)) return 'guardado';
  if (perdidos.some(mio)) return 'corrige';
  return nuevo ? 'existe' : 'ajeno';
}

// --- Llenar juntas las que vencieron ------------------------------------------------------------------------------------

/** El dato que resume un tipo: abierta o cerrada, con daño o sin él. */
export const principal = (tipo) => TIPOS[tipo].campos.find((c) => c.tipo === 'opcion');

/** El último valor más repetido entre `destinos`. Con un empate, el primero. */
export function habitual(tipo, destinos) {
  const c = principal(tipo), veces = new Map();
  for (const { r } of destinos) if (r) veces.set(r[c.id], (veces.get(r[c.id]) || 0) + 1);
  return [...veces].reduce((mejor, x) => (x[1] > mejor[1] ? x : mejor), [null, 0])[0];
}

/** Al llenar varias juntas, la que cambia de estado se nombra: abrir una agencia cerrada no puede pasar sin verse. */
export function cambioEnGrupo(tipo, antes, r) {
  const c = principal(tipo);
  return antes && antes[c.id] !== r[c.id] ? [{ campo: c.id, mensaje: `La última vez decía «${mostrar(c, antes[c.id])}» y ahora «${mostrar(c, r[c.id])}».` }] : [];
}

// --- Valores raros que igual se pueden guardar ---------------------------------------------------------------------------

const DIA_MS = 24 * 3600e3;
const MUCHOS_CLIENTES = 10000; // provisional: solo si la sede no tiene en el catálogo cuántos atiende en un día
const mira = (campo, mensaje) => ({ campo, mensaje });

/** Una fecha que ya pasó, o que queda a más de un año: casi siempre es el año mal elegido. */
function fechaRara(campo, etiqueta, dia, desde, mostrada = diaTexto(dia)) {
  if (dia < desde) return [mira(campo, `${etiqueta}: ${mostrada} ya pasó.`)];
  return Date.parse(dia) - Date.parse(desde) > 366 * DIA_MS ? [mira(campo, `${etiqueta}: ${mostrada} es dentro de más de un año.`)] : [];
}

function clientesRaros(r, sedes) {
  const n = r.clientesImpactados;
  if (!n) return [];
  const alDia = sedes.find((s) => s.id === r.sede)?.clientesDia ?? null;
  const avisos = r.estado === 'abierta' ? [mira('clientesImpactados', `Dice «Abierta» y también ${n} clientes sin atender. Si atiende a medias, elija «Atiende con restricciones».`)] : [];
  if (alDia !== null && n > alDia) avisos.push(mira('clientesImpactados', `${n} clientes sin atender: en el catálogo esta sede atiende ${alDia} en un día normal.`));
  if (alDia === null && n > MUCHOS_CLIENTES) avisos.push(mira('clientesImpactados', `${n} clientes sin atender son muchos para una sede.`));
  return avisos;
}

function reaperturaRara(r, ahora) {
  if (!r.reaperturaEstimada) return [];
  const pasada = r.reaperturaEstimada < ahora; // el mismo día, la hora decide
  const cuandoEs = cuando(r.reaperturaEstimada, ahora);
  return pasada ? [mira('reaperturaEstimada', `Reapertura estimada: ${cuandoEs} ya pasó.`)]
    : fechaRara('reaperturaEstimada', 'Reapertura estimada', diaLima(r.reaperturaEstimada), diaLima(ahora), cuandoEs);
}

function danoRaro(r, ahora) {
  const avisos = [];
  if (r.dano === 'sin_dano' && r.sistemas.length) avisos.push(mira('dano', 'Dice «Sin daño» y también hay sistemas afectados.'));
  if (r.dano === 'sin_dano' && ['sin_iniciar', 'en_curso'].includes(r.avance)) avisos.push(mira('avance', 'Dice «Sin daño» y también que hay una reparación.'));
  return r.terminoEstimado && r.avance !== 'terminado' ? [...avisos, ...fechaRara('terminoEstimado', 'Término estimado', r.terminoEstimado, diaLima(ahora))] : avisos;
}

const RAROS = {
  continuidad: (r, { sedes, ahora }) => [...reaperturaRara(r, ahora), ...clientesRaros(r, sedes)],
  infraestructura: (r, { ahora }) => danoRaro(r, ahora),
  inspeccion: (r) => (r.vence ? fechaRara('vence', 'Vence', r.vence, r.fecha) : []),
  registro_externo: (r, { ahora }) => fechaRara('vigenteHasta', 'Vigente hasta', diaLima(r.vigenteHasta), diaLima(ahora), cuando(r.vigenteHasta, ahora)),
  sede: (r) => (r.clientesDia > MUCHOS_CLIENTES ? [mira('clientesDia', `${r.clientesDia} clientes por día son muchos para una sede.`)] : []),
};

const ABIERTO_MS = 3600e3; // provisional: un formulario abierto más que esto pudo llenarse con lo de antes

/** La hora del dato: de hace mucho, de antes de lo que ya está guardado, o puesta sola en un formulario que quedó abierto. */
function horaRara({ corte }, { ahora, antes, abrio }) {
  const van = Date.parse(ahora) - Date.parse(corte);
  return [
    van > 7 * DIA_MS && `Hora del dato: ${cuando(corte, ahora)}, hace más de una semana.`,
    antes && Date.parse(antes) - Date.parse(corte) > RELOJ_MS
      && `Ya hay un dato más nuevo, de ${cuando(antes, ahora)}. El suyo es de ${cuando(corte, ahora)}: quedará solo en el historial y no cambia lo que se ve.`,
    corte === ahora && Date.parse(ahora) - Date.parse(abrio) > ABIERTO_MS
      && `Abrió este formulario ${cuando(abrio, ahora)} y se guardará con la hora de ahora. Si lo que escribió se supo antes, cambie la hora del dato.`,
  ].filter(Boolean).map((mensaje) => mira('corte', mensaje));
}

/**
 * Lo raro de un registro que ya pasó las reglas: se enseña una vez y la persona decide. No es una falla.
 *   antes: la hora del dato guardado, si había; abrio: cuándo se abrió el formulario
 */
export function avisosDe(tipo, r, { sedes = [], ahora = ahoraZ(), antes = null, abrio = ahora } = {}) {
  return [...(RAROS[tipo] || (() => []))(r, { sedes, ahora }), ...horaRara(r, { ahora, antes, abrio })];
}

/** Lo que se agrega a «Guardado» cuando `n` de `total` no cambiaron lo que se ve. */
export function enHistorial(n, total) {
  if (!n) return '';
  return total === 1 ? ' Quedó solo en el historial: ya había un dato más nuevo, y ese es el que se ve.'
    : ` ${n} de ${total} ${n === 1 ? 'quedó' : 'quedaron'} solo en el historial: ya había un dato más nuevo, y ese es el que se ve.`;
}

// --- Historial ------------------------------------------------------------------------------------------------------------

/** Qué cambió de una revisión a la siguiente, como se lee: «menos de 5» y «no se sabe» no son lo mismo. */
export const cambiosEntre = (tipo, antes, despues) => camposEditables(tipo).filter((c) => !c.automatico && c.id !== 'corte')
  .map((c) => ({ etiqueta: c.etiqueta, antes: mostrar(c, antes[c.id], antes), despues: mostrar(c, despues[c.id], despues) }))
  .filter((x) => x.antes !== x.despues);
