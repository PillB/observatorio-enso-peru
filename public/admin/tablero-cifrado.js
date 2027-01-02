// El cifrado de los indicadores, para quien administra: crear la llave, comprobar la copia guardada y cifrar lo que ya estaba.
//
// La llave nace aquí, en el navegador, y solo se copia a mano: no viaja al servidor del Tablero. De la copia que se pega para comprobarla solo sale su huella.
import { bytesDeLlave, huellaDe, nuevaLlave } from './tablero-llave.js';
import { api, h, pon } from './tablero-piezas.js';

const PANEL = 'https://dash.cloudflare.com/?to=/:account/pages/view/enso-peru/settings/production';
const boton = (texto, onclick, clase = '') => h('button', { type: 'button', class: `btn ${clase}`, onclick }, texto);
const vs = (n) => `${n} ${n === 1 ? 'valor' : 'valores'}`;

/** La parte de la consola que lo muestra. Llega después que lo demás: si falla, los indicadores se siguen cargando. */
export function cuadroCifrado(cx, alEmpezar) {
  const titulo = h('summary', {}, 'Cifrado'), cuerpo = h('div', { 'aria-live': 'polite' }, 'Cargando…');
  const caja = h('details', { class: 'ti-varios', id: 'ti-cifrado' }, titulo, cuerpo);
  const dibuja = (e) => { pon(titulo, `Cifrado: ${resumen(e)}`); pon(cuerpo, estado(e, { cx, dibuja, alEmpezar }), e.llave && viaje(e.canal), conexiones(e.conexiones)); caja.open = Boolean(caja.open || e.problema || e.faltan.length); };
  api('cifrado').then(dibuja).catch((e) => pon(cuerpo, h('p', { class: 'gc-error' }, `No se pudo saber cómo va el cifrado. ${e.message}`)));
  return caja;
}

function resumen({ problema, faltan, danados, llave, sinCifrar, conOtra }) {
  if (problema || faltan.length || danados) return 'hay un problema';
  if (!llave) return 'falta crear la llave';
  return sinCifrar + conOtra ? `faltan ${vs(sinCifrar + conOtra)}` : 'todo cifrado';
}

function estado(e, mas) {
  if (e.problema) return h('p', { class: 'gc-error' }, e.problema, ' Corrija el secreto en ', enlace(), ' con la copia guardada.');
  if (e.faltan.length) return [h('p', { class: 'gc-error' }, `Hay valores cifrados con una llave que ya no está en Cloudflare (huella ${e.faltan.join(', ')}). No se pueden leer ni guardar otros hasta reponerla.`),
    h('p', {}, 'Busque la copia guardada y agréguela en ', enlace(), ', en TABLERO_CIFRADO. Si ya hay otra llave, deje las dos separadas por un espacio: la primera es la que cifra.'), comprueba(e, mas, e.faltan), empezar(e, mas)];
  return [e.danados > 0 && h('p', { class: 'gc-error' }, `${vs(e.danados)} en la base ${e.danados === 1 ? 'está dañado' : 'están dañados'}. Se recuperan de un respaldo.`), empezar(e, mas), e.llave ? conLlave(e, mas) : sinLlave(mas)];
}

const enlace = () => h('a', { href: PANEL, target: '_blank', rel: 'noopener noreferrer' }, 'Cloudflare');

// --- Crear la llave --------------------------------------------------------------------------------------------------

function sinLlave({ cx }) {
  const sitio = h('div', {});
  const crea = () => {
    cx.toca(); // con la llave a la vista, salir pregunta antes
    const campo = h('input', { id: 'ti-llave', type: 'text', readonly: true, autocomplete: 'off', spellcheck: 'false', value: nuevaLlave(), 'aria-describedby': 'ti-llave-a' }), dice = h('span', { role: 'status' });
    const copia = () => navigator.clipboard.writeText(campo.value).then(() => pon(dice, ' Copiada.')).catch(() => { campo.select(); pon(dice, ' Cópiela a mano: ya está seleccionada.'); });
    pon(sitio, h('label', { class: 'tc-etiqueta', for: 'ti-llave' }, 'La llave'), campo, h('div', { class: 'gc-actions' }, boton('Copiar', copia, 'btn-small'), dice),
      h('p', { id: 'ti-llave-a' }, h('strong', {}, 'Se muestra una sola vez.'), ' Si se pierden sus dos copias, los indicadores cifrados no se pueden recuperar.'),
      h('ol', {}, h('li', {}, 'Guárdela en el gestor de contraseñas de la empresa, donde la encuentre otra persona si usted no está.'),
        h('li', {}, 'En ', enlace(), ', en Variables and Secrets de Production, agregue un secreto con el nombre TABLERO_CIFRADO y pegue la llave como valor.'),
        h('li', {}, 'Empieza a valer con la próxima publicación del sitio. Después, vuelva aquí para comprobar su copia y cifrar lo que ya estaba.')));
    campo.select();
  };
  return [h('p', {}, 'Los indicadores se guardan sin cifrar. Para cifrarlos hace falta una llave que solo tenga la empresa.'), boton('Crear la llave', crea), sitio];
}

// --- Comprobar la copia y cifrar -------------------------------------------------------------------------------------

function conLlave(e, mas) {
  const faltan = e.sinCifrar + e.conOtra;
  return [h('p', {}, faltan ? `Lo nuevo ya se guarda cifrado. De antes, faltan ${vs(faltan)} de ${e.total}.` : `${e.total ? `Están cifrados los ${vs(e.total)} guardados` : 'Lo que se guarde irá cifrado'}. Huella de la llave: ${e.llave}.`), comprueba(e, mas, [e.llave])];
}

/** Pegar la copia, comparar su huella aquí mismo y, si es la de ahora y falta algo, cifrarlo. */
function comprueba(e, { cx, dibuja }, esperadas) {
  const campo = h('input', { id: 'ti-copia', type: 'password', autocomplete: 'off', spellcheck: 'false' }), dice = h('p', { role: 'status' });
  const falta = !e.faltan.length && e.sinCifrar + e.conOtra > 0, manda = h('button', { type: 'submit', class: 'btn' }, falta ? 'Comprobar la copia y cifrar' : 'Comprobar la copia');
  async function envia(ev) {
    ev.preventDefault();
    const bytes = bytesDeLlave(campo.value);
    if (!bytes) { pon(dice, 'Eso no es una llave entera. Empieza con «tablero1_» y tiene 52 caracteres.'); return; }
    const huella = await huellaDe(bytes);
    if (!esperadas.includes(huella)) { pon(dice, `Es otra llave: su huella es ${huella}, y se esperaba ${esperadas.join(' o ')}.`); return; }
    campo.value = '';
    if (!falta) { pon(dice, 'La copia sirve.'); return; }
    manda.disabled = true;
    try {
      dibuja(await cifraTodo(huella, (queda) => pon(dice, `Cifrando. Faltan ${queda}…`)));
      cx.di('Los indicadores guardados ya están cifrados.');
    } catch (x) {
      cx.falla(x, (texto) => pon(dice, `${texto} Lo que ya se cifró queda cifrado: puede volver a intentarlo.`));
      manda.disabled = false;
    }
  }
  return h('form', { onsubmit: envia }, h('label', { class: 'tc-etiqueta', for: 'ti-copia' }, 'Pegue la copia guardada de la llave'),
    h('p', { class: 'tc-ayuda' }, 'Se comprueba en esta computadora: no se envía.'), campo, dice, h('div', { class: 'tc-pie' }, manda));
}

// --- Empezar de nuevo ------------------------------------------------------------------------------------------------

/** Cuando ya no hay ninguna copia de la llave. Con la nueva puesta, aparta lo que no se puede leer y deja guardar otra vez. */
function empezar(e, { cx, alEmpezar }) {
  if (!e.ilegibles) return null;
  const titulo = h('summary', {}, 'La llave se perdió del todo: empezar de nuevo');
  const que = h('p', {}, `Aparta lo que no se puede leer (${vs(e.ilegibles)}) y deja escribir otra vez. No lo borra: si la llave aparece, se recupera de un respaldo. Antes, busque bien la llave.`);
  if (!e.llave) return h('details', { id: 'ti-empezar' }, titulo, que, h('p', {}, 'Primero hace falta una llave nueva.'), sinLlave({ cx }).slice(1));
  const campo = h('input', { id: 'ti-nueva', type: 'password', autocomplete: 'off', spellcheck: 'false' }), escrito = h('input', { id: 'ti-seguro', type: 'text', autocomplete: 'off' });
  const dice = h('p', { role: 'status' }), manda = h('button', { type: 'submit', class: 'btn' }, 'Empezar de nuevo');
  async function envia(ev) {
    ev.preventDefault();
    const bytes = bytesDeLlave(campo.value), huella = bytes && await huellaDe(bytes);
    if (huella !== e.llave) { pon(dice, `Esa no es la llave nueva que está en Cloudflare (huella ${e.llave}). No se cambió nada.`); return; }
    if (escrito.value.trim().toUpperCase() !== 'EMPEZAR') { pon(dice, 'Escriba EMPEZAR para confirmar. No se cambió nada.'); return; }
    manda.disabled = true;
    try {
      const r = await api('cifrado', { empezar: true, huella, faltan: e.faltan });
      await alEmpezar(`Listo: ${r.apartados === 1 ? 'se apartó un valor' : `se apartaron ${r.apartados} valores`}. Ahora escriba los indicadores otra vez, o péguelos en «Pegar varios a la vez» con su fecha.`);
    } catch (x) {
      cx.falla(x, (texto) => pon(dice, texto));
      manda.disabled = false;
    }
  }
  return h('details', { id: 'ti-empezar' }, titulo, que, h('form', { onsubmit: envia },
    h('label', { class: 'tc-etiqueta', for: 'ti-nueva' }, 'Pegue la copia guardada de la llave nueva'), h('p', { class: 'tc-ayuda' }, 'Se comprueba en esta computadora: no se envía.'), campo,
    h('label', { class: 'tc-etiqueta', for: 'ti-seguro' }, 'Escriba EMPEZAR'), escrito, dice, h('div', { class: 'tc-pie' }, manda)));
}

async function cifraTodo(huella, avance) {
  const antes = await api('cifrado');
  for (let queda = Infinity; ;) {
    const r = await api('cifrado', { huella }), falta = r.sinCifrar + r.conOtra;
    if (!falta) return { ...r, conexiones: antes.conexiones, canal: antes.canal };
    if (falta >= queda) throw Object.assign(new Error(`Siguen sin cifrar ${vs(falta)}.`), { status: 500 }); // sin avanzar, repetir no acaba nunca
    queda = falta;
    avance(queda);
  }
}

// --- Con qué conexión se entra ---------------------------------------------------------------------------------------

const viaje = (canal) => h('p', { id: 'ti-viaje' }, canal ? 'Entre este navegador y el sitio, las cifras y las contraseñas van con un cifrado propio: un proxy de la empresa que abra la conexión no las lee.'
  : 'Entre este navegador y el sitio, las cifras van solo con HTTPS: un proxy de la empresa que abra la conexión puede leerlas.');

const POSCUANTICO = 'X25519MLKEM768';
function conexiones(grupos) {
  const suma = (si) => grupos.filter(si).reduce((n, g) => n + g.n, 0), todos = suma(() => true), no = suma((g) => g.grupo !== POSCUANTICO);
  if (!todos) return null;
  return h('p', { class: 'muted', id: 'ti-conexiones' }, `Ingresos de los últimos 30 días: ${todos}. ${no ? `Sin conexión poscuántica comprobada: ${no} (${grupos.filter((g) => g.grupo !== POSCUANTICO).map((g) => `${g.grupo}: ${g.n}`).join(', ')}).` : 'Todos con conexión poscuántica.'}`);
}
