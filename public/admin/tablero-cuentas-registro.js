// Quién entró, desde dónde, y qué se hizo: los ingresos de una cuenta y el registro de todas.
import { EVENTOS, dichoDetalle, lugarDe, paisDe, veces } from './tablero-cuentas-dichos.js';
import { api, csvEntero, cuando, diaLima, guardaArchivo, h, pon, tabla } from './tablero-piezas.js';

const cabeza = (titulo, texto, vuelve) => h('div', { class: 'tc-cab' }, h('button', { type: 'button', class: 'btn btn-small', onclick: vuelve }, 'Volver a las cuentas'), h('h1', { tabindex: '-1' }, titulo), h('p', { class: 'muted' }, texto));
const NUEVO = { pais: (e) => `País nuevo: ${paisDe(e.pais)}`, equipo: () => 'Navegador nuevo' };

function resumenDe(ingresos, dias, hayMas) {
  const si = ingresos.filter((e) => e.evento === 'login'), no = ingresos.length - si.length;
  if (!ingresos.length) return `Nadie entró ni lo intentó con esta cuenta en ${dias} días.`;
  return `En ${dias} días: ${hayMas ? 'más de ' : ''}${veces(si.length, 'ingreso', 'ingresos')} en ${veces(new Set(si.map((e) => diaLima(e.en))).size, 'día distinto', 'días distintos')} y ${veces(no, 'intento que no entró', 'intentos que no entraron')}.`;
}

export async function vistaIngresos(raiz, cx, usuario, vuelve) {
  const { ingresos, dias, hayMas } = await api(`cuentas/ingresos?usuario=${encodeURIComponent(usuario)}`);
  const fila = (e) => [h('th', { scope: 'row' }, cuando(e.en)), h('td', {}, EVENTOS[e.evento], e.nuevo.map((x) => h('p', {}, h('span', { class: 'tc-chip tc-chip-falta' }, NUEVO[x](e))))),
    h('td', {}, lugarDe(e), e.red && h('p', { class: 'gc-meta' }, e.red)), h('td', {}, e.equipo || 'No se sabe'), h('td', {}, e.ip || 'No se sabe')];
  cx.muestra(vuelve);
  pon(raiz, cabeza(`Ingresos de ${usuario}`, resumenDe(ingresos, dias, hayMas), vuelve),
    h('p', { class: 'tc-ayuda' }, `La ciudad es aproximada: con datos del celular o una red privada puede salir otra. Se borra a los ${dias} días, junto con la IP y el navegador.`),
    ingresos.length > 0 && tabla(['Cuándo', 'Qué pasó', 'Desde dónde', 'Con qué', 'IP'], ingresos.map(fila)));
  raiz.querySelector('h1').focus();
}

export async function vistaRegistro(raiz, cx, usuarios, vuelve) {
  const filtro = { usuario: '', evento: '' };
  const consulta = (extra = {}) => new URLSearchParams(Object.entries({ ...filtro, ...extra }).filter(([, v]) => v)).toString();
  const primera = await api('cuentas/registro');
  const caja = h('div'), alerta = h('p', { role: 'alert', class: 'gc-error' }), cuantos = h('p', { class: 'muted', role: 'status' });
  const mas = h('button', { type: 'button', class: 'btn', onclick: () => pide(true) }, 'Ver más antiguos');
  const baja = h('button', { type: 'button', class: 'btn', onclick: () => descarga() }, 'Descargar CSV');
  const bajada = h('p', { class: 'muted', role: 'status' });
  let filas = [], bajando = false;

  function dibuja({ eventos, hayMas }, agrega) {
    const desde = agrega ? filas.length : 0;
    filas = agrega ? [...filas, ...eventos] : eventos;
    pon(caja, filas.length ? tabla(['Cuándo', 'Quién', 'Qué', 'Detalle', 'IP'], filas.map((e) => [h('th', { scope: 'row', tabindex: '-1' }, cuando(e.en)), h('td', {}, e.usuario || 'Usuario que no existe'),
      h('td', {}, EVENTOS[e.evento] || e.evento), h('td', {}, dichoDetalle(e)), h('td', {}, e.ip || 'Borrada')])) : h('p', {}, 'No hay nada con ese filtro.'));
    mas.hidden = !hayMas;
    cuantos.textContent = `${veces(filas.length, 'fila', 'filas')}${hayMas ? ', y hay más' : ''}`;
    if (agrega) caja.querySelectorAll('tbody th')[desde]?.focus();
  }
  async function pide(agrega) {
    pon(alerta);
    pon(bajada);
    try {
      dibuja(await api(`cuentas/registro?${consulta(agrega ? { antes: filas.at(-1).id } : {})}`), agrega);
    } catch (e) {
      falla(e);
    }
  }
  /** El registro entero con el filtro puesto, no solo las filas que se ven. */
  async function descarga() {
    if (bajando) return;
    ocupa(true);
    const nombre = `${['tablero-registro', filtro.usuario, filtro.evento].filter(Boolean).join('-')}.csv`; // el filtro puede cambiar mientras baja
    pon(alerta);
    pon(bajada, 'Preparando el archivo…');
    try {
      const todo = await csvEntero(`cuentas/exportar?que=registro&${consulta()}`, (n) => pon(bajada, `Preparando el archivo: van ${n} filas…`));
      guardaArchivo(nombre, todo.csv, 'text/csv;charset=utf-8');
      pon(bajada, `Se descargó ${nombre}, completo: ${veces(todo.filas, 'fila', 'filas')}.`);
    } catch (e) {
      pon(bajada);
      falla(e, 'No se descargó nada. ');
    } finally {
      ocupa(false);
    }
  }
  function ocupa(si) { bajando = si; baja.setAttribute('aria-disabled', si); } // sigue con el foco: por eso no `disabled`
  function falla(e, antes = '') {
    if (e.status === 401) cx.sinSesion();
    else pon(alerta, antes, e.message);
  }
  const elige = (que, titulo, opciones) => h('label', { class: 'tc-buscar' }, titulo, h('select', { onchange: (ev) => { filtro[que] = ev.target.value; pide(false); } }, opciones.map(([v, t]) => h('option', { value: v }, t))));
  cx.muestra(vuelve);
  pon(raiz, cabeza('Registro de uso', 'Ingresos, intentos, consultas, cambios y descargas. La IP se borra a los 30 días; lo demás queda.', vuelve),
    h('div', { class: 'tc-barra' }, elige('usuario', 'De quién', [['', 'Todas las cuentas'], ...usuarios.map((u) => [u, u])]), elige('evento', 'Qué', [['', 'Todo'], ...Object.entries(EVENTOS)]), baja), alerta, bajada, cuantos, caja, mas);
  dibuja(primera, false);
  raiz.querySelector('h1').focus();
}
