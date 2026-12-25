// Abre la consola del tablero en el navegador de mentira (dom-falso.mjs) contra la API de verdad, con sedes DEMO.
import { handle } from '../../../functions/_lib/tablero.js';
import { boton, campo, escribe, hasta, pagina } from './dom-falso.mjs';
import { ORIGEN, conSedes, entorno, entrar, pedir } from './tablero_ayuda.mjs';

const HTML = new URL('../../../public/admin/tablero.html', import.meta.url);
const GEO = { departments: { 14: 'Lambayeque', 15: 'Lima', 20: 'Piura', 24: 'Tumbes' }, provinces: { 1401: 'Chiclayo', 1501: 'Lima', 2001: 'Piura', 2006: 'Sullana' }, districts: { 140101: 'Chiclayo', 150118: 'Lurigancho', 200101: 'Piura', 200601: 'Sullana' } };

/** Las cookies del navegador: una sola sesión para todas las pestañas. */
export const tarro = () => ({ cookie: '' });

function cliente(env, jarra) {
  return async (ruta, init) => {
    if (ruta.pathname.endsWith('/ubigeo.json')) return new Response(JSON.stringify(GEO));
    if (!ruta.pathname.includes('/api/tablero/')) return new Response('{}', { status: 404 });
    const headers = { ...(init.headers || {}), Origin: ORIGEN, 'CF-Connecting-IP': '203.0.113.9', Cookie: jarra.cookie };
    const r = await handle(new Request(ORIGEN + ruta.pathname.slice(ruta.pathname.indexOf('/api/')) + ruta.search, { method: init.method, headers, body: init.body }), env);
    const puesta = r.headers.get('Set-Cookie');
    if (puesta) jarra.cookie = puesta.split(';')[0];
    return r;
  };
}

let veces = 0;
/** Carga la página como al abrir o recargar la pestaña: el módulo principal empieza de nuevo. */
export async function carga(env, { jarra = tarro(), guardado, hash = '' } = {}) {
  const p = pagina(HTML, { direccion: `${ORIGEN}/admin/tablero.html`, atiende: cliente(env, jarra), guardado });
  if (hash) p.historial.replaceState(null, '', hash);
  veces += 1;
  await import(`../../../public/admin/tablero.js?${veces}`);
  return { ...p, jarra };
}

export async function ingresa(usuario) {
  await hasta(() => !document.getElementById('t-ingreso').hidden, 'el ingreso');
  document.getElementById('t-usuario').value = usuario;
  document.getElementById('t-clave').value = 'clave-1';
  document.getElementById('t-ingreso-form').requestSubmit();
  await hasta(() => !document.getElementById('t-app').hidden && document.getElementById('t-vista').querySelector('h1'), `entrar como ${usuario}`);
}

/** La consola abierta con `usuario` sobre las tres sedes del ejemplo. */
export async function consola(usuario, otras = {}) {
  const env = await entorno(otras);
  await conSedes(env);
  const p = await carga(env);
  await ingresa(usuario);
  return { env, ...p };
}

export const fila = (id) => document.querySelector(`[data-id="${id}"]`);
export const abreFila = async (id, accion) => { boton(accion, await hasta(() => fila(id), `la fila ${id}`)).click(); await hasta(() => document.querySelector('.tc-campos'), 'el formulario'); };
export const marca = (etiqueta) => campo(etiqueta).click();
export const llena = (etiqueta, texto) => escribe(campo(etiqueta), texto);

/** Pasan `minutos` para la página y para el servidor. Devuelve cómo volver a la hora de verdad. */
export function pasan(minutos) {
  const Real = globalThis.Date, mas = minutos * 60e3;
  globalThis.Date = class extends Real {
    constructor(...a) { super(...(a.length ? a : [Real.now() + mas])); }
    static now() { return Real.now() + mas; }
  };
  return () => { globalThis.Date = Real; };
}

/** El servidor guarda la hora `minutos` antes de la enviada: es lo que hace con un equipo de reloj adelantado. */
export function relojAdelantado(minutos) {
  const real = globalThis.fetch;
  const atrasa = (s) => s.replace(/"corte":"([^"]+)"/g, (_, h) => `"corte":"${new Date(Date.parse(h) - minutos * 60e3).toISOString().replace(/\.\d{3}Z$/, 'Z')}"`);
  globalThis.fetch = (u, init = {}) => real(u, init.body ? { ...init, body: atrasa(init.body) } : init);
  return () => { globalThis.fetch = real; };
}

/** Lo guardado de verdad, por la API y con otra sesión. */
export async function guardados(env, tipo, usuario) {
  const r = await pedir(env, `registros?tipo=${tipo}`, { cookie: await entrar(env, usuario) });
  return (await r.json()).registros;
}
