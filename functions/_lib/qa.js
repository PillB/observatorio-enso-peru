// API de los reportes de problemas, bajo /api/qa/ (docs/qa-reportes.md). Corre como Pages Function con su base D1 (QA_DB). No tiene
// cuentas propias: usa la sesión del tablero y los papeles `probador` y `supervisor` (tablero-permisos.js).
//
//   GET  estado                          pública: si recibe reportes, y con qué cuenta entró quien pregunta
//   POST reportes                        un reporte, sin imágenes. Con la cuenta que nombra X-Tablero-Usuario, si prueba o clasifica; sin él, si está abierto al público
//   POST reportes/<n>/imagenes/<i>       una captura en crudo, de quien envió el reporte con su cuenta
//   GET  reportes?estado=&q=&desde=&cola=     GET reportes/<n>, GET reportes/<n>/imagenes/<i>: lo que esa cuenta puede ver
//   POST reportes/<n>/prueba             volver a probar uno que está «por probar»
//   GET  conteos, GET descargar?forma=   descargar, solo quien clasifica
//   POST reportes/<n>/estado, /nota, /borra   solo quien clasifica
//
// Configuración: QA_DB; QA_SECRETO, de 32 caracteres o más, para los topes; QA_AVISOS, las direcciones que reciben los correos;
// QA_PUBLICO = «si» abre los reportes sin cuenta. Sin QA_DB o QA_SECRETO todo esto está apagado, y el sitio no cambia.
// Ningún error repite lo que se envió. En los registros de Cloudflare queda la clase del error, nunca su texto.

import { anotar, borrarTexto, cambiarEstado } from './qa-cambios.js';
import { abiertoAlPublico, configurado, crearTablas, esSupervisor, puedeEntrar } from './qa-base.js';
import { conteos, descargar, listar, ver, verImagen } from './qa-lista.js';
import { probar } from './qa-pruebas.js';
import { recibir, recibirImagen } from './qa-recibe.js';
import { checkWrite, clientIp, fail, json, noTable, otherOrigin, readJson } from './sesion.js';
import { exigirAccess } from './tablero-access.js';
import { esDeOtroDespliegue, otraCuenta, sesionDelTablero } from './tablero.js';

const MAX_CUERPO = 48 * 1024; // los cuatro textos al máximo, con letras de tres bytes

const apagado = () => fail(503, 'Los reportes todavía no están activos en este sitio.');

/** Pública y sin parámetros. La cuenta sale solo si sirve para esto: a otra cuenta del tablero no se le ofrece nada. */
async function estado({ env, session }) {
  const s = session && puedeEntrar(session) ? { usuario: session.username, clasifica: esSupervisor(session), administra: session.roles.includes('admin'), capturas: true } : null;
  return json({ activo: configurado(env), publico: abiertoAlPublico(env), cuenta: s });
}

/** Quien entró con una cuenta que no es de esto reporta como cualquiera: su usuario no se guarda. */
async function enviar(c) {
  const conCuenta = c.session && puedeEntrar(c.session) ? c.session : null;
  // La página creía tener sesión: si venció, no se envía como del público sin que la persona lo sepa.
  if (!conCuenta && c.request.headers.get('X-Tablero-Usuario')) return fail(401, 'Su sesión venció. El reporte sigue en este navegador: entre otra vez y envíelo.');
  if (!conCuenta && !abiertoAlPublico(c.env)) return fail(401, 'Para enviar reportes hace falta una cuenta.');
  return recibir({ ...c, session: conCuenta });
}

const conCuenta = (f) => (c, ...n) => {
  if (!c.session) return fail(401, 'Inicie sesión.');
  return puedeEntrar(c.session) ? f(c, ...n) : fail(403, 'Su cuenta no incluye los reportes de problemas. Pídalo a quien administra el tablero.');
};
const clasifica = (f) => conCuenta((c, ...n) => (esSupervisor(c.session) ? f(c, ...n) : fail(403, 'Solo quien supervisa los reportes puede hacer esto.')));

/** Ruta → método → función. `crudo`: el cuerpo no es JSON. */
const RUTAS = [
  [/^estado$/, { GET: estado }],
  [/^reportes$/, { GET: conCuenta(listar), POST: enviar }],
  [/^reportes\/(\d{1,9})$/, { GET: conCuenta(ver) }],
  [/^reportes\/(\d{1,9})\/imagenes\/(\d)$/, { GET: conCuenta(verImagen), POST: conCuenta(recibirImagen), crudo: true }],
  [/^reportes\/(\d{1,9})\/prueba$/, { POST: conCuenta(probar) }],
  [/^reportes\/(\d{1,9})\/estado$/, { POST: clasifica(cambiarEstado) }],
  [/^reportes\/(\d{1,9})\/nota$/, { POST: clasifica(anotar) }],
  [/^reportes\/(\d{1,9})\/borra$/, { POST: clasifica(borrarTexto) }],
  [/^conteos$/, { GET: conCuenta(conteos) }],
  [/^descargar$/, { GET: clasifica(descargar) }],
];

/** La respuesta que impide seguir, o el cuerpo ya leído. */
async function loEnviado(request, url, crudo) {
  if (request.method !== 'POST') return {};
  const no = crudo ? otherOrigin(request, url) : checkWrite(request, url);
  return no ? { no } : { body: crudo ? null : await readJson(request, MAX_CUERPO) };
}

/** Un reporte lleva la cuenta solo si la página la nombra. Si no, la persona lo envía como del público, y alguien pudo entrar en otra pestaña. */
const comoPublico = (request, ruta) => ruta === 'reportes' && request.method === 'POST' && !request.headers.has('X-Tablero-Usuario');

async function quien(request, env, ruta) {
  const session = comoPublico(request, ruta) ? null : await sesionDelTablero(request, env);
  return { session, cambio: session ? otraCuenta(request, session) : null };
}

/** Lo que se sabe sin mirar la base: si la ruta existe, si es la dirección del sitio y si esto está encendido. */
function antesDeEntrar(request, env, url, ruta, metodos) {
  if (!metodos) return fail(404, 'No existe.');
  if (!Object.hasOwn(metodos, request.method)) return fail(405, 'Método no permitido.', { Allow: Object.keys(metodos).filter((m) => m !== 'crudo').join(', ') });
  if (esDeOtroDespliegue(url)) return fail(403, `Esta es la dirección de un despliegue. Use la del sitio: ${url.hostname.replace(/^[^.]+\./, '')}`);
  if (!configurado(env)) return ruta === 'estado' ? json({ activo: false, publico: false, cuenta: null }) : apagado();
  return null;
}

async function atender(request, env, url, ruta) {
  const [forma, metodos] = RUTAS.find(([re]) => re.test(ruta)) || [];
  const corta = antesDeEntrar(request, env, url, ruta, metodos);
  if (corta) return corta;
  const { session, cambio } = await quien(request, env, ruta);
  // Con cuenta rige lo mismo que en el tablero. Lo del público no puede pasar por Access: ahí nadie entra sin pase.
  const no = cambio || (session && ruta !== 'estado' ? await exigirAccess(request, env) : null);
  if (no) return no;
  const { no: mal, body } = await loEnviado(request, url, metodos.crudo);
  if (mal) return mal;
  const c = { request, env, url, db: env.QA_DB, session, ip: clientIp(request), body };
  return metodos[request.method](c, ...forma.exec(ruta).slice(1).map(Number));
}

/** La primera vez no hay tablas: se crean y se repite. El cuerpo se lee una sola vez, así que se repite con una copia. */
async function conTablas(request, env, url, ruta) {
  const copia = request.clone();
  try {
    return await atender(request, env, url, ruta);
  } catch (e) {
    if (!noTable(e)) throw e;
    await crearTablas(env.QA_DB);
    return atender(copia, env, url, ruta);
  }
}

const DE_ESTADO = { 400: 'JSON inválido.', 413: 'Solicitud demasiado grande.' };

export async function handle(request, env) {
  const url = new URL(request.url);
  const ruta = url.pathname.replace(/^\/api\/qa\/?/, '').replace(/\/$/, '');
  try {
    return await conTablas(request, env, url, ruta);
  } catch (e) {
    if (DE_ESTADO[e?.status]) return fail(e.status, DE_ESTADO[e.status]);
    console.error('qa', String(e?.name || 'Error'));
    return fail(503, 'La base de reportes no responde. Lo que escribió sigue en este navegador: vuelva a intentarlo en un minuto.');
  }
}
