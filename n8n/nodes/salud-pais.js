// Lee las tablas nacionales de las dos salas y reparte un ítem por enfermedad y departamento. Si falla, lo publicado se queda como está.
const cfg = $('Configuración').first().json;
const publicado = leerPublicado($('Leer rama').first().json, $('Leer lista de archivos').first().json, { [ESTADO]: $('Leer estado').first().json });
const previo = publicado.textos[ESTADO] ? JSON.parse(publicado.textos[ESTADO]).cdc : null;
const helpers = this.helpers;
const http = conLimite(async (method, url, body) => {
  const r = await helpers.httpRequest({ method, url, ...(body === undefined ? {} : { body }), headers: { 'User-Agent': cfg.agente, 'Content-Type': 'text/plain;charset=UTF-8' },
    encoding: 'text', json: false, returnFullResponse: true, ignoreHttpStatusErrors: true, timeout: 60000 });
  return { estado: r.statusCode, texto: String(r.body ?? '') };
}, Date.now() + 220000);
const pedir = (url, cuerpo) => http('POST', url, cuerpo);
async function leer() {
  const cortes = {};
  for (const e of Object.keys(MEDIDAS_DE)) {
    const r = await http('GET', `${cfg.sala}?enf=${e}`);
    if (r.estado !== 200) throw new Error(`la sala de ${e} respondió HTTP ${r.estado}`);
    cortes[e] = corteDe(r.texto);
  }
  if (yaPublicado(previo, cortes)) return { omitido: true, paises: [] };
  const paises = [];
  for (const [e, corte] of Object.entries(cortes)) paises.push(await leerPais(pedir, e, corte));
  comprobarRetroceso(previo, paises);
  return { paises };
}
let pais;
try { pais = await leer(); } catch (e) { pais = { error: e.message, paises: [] }; }
const hasta = Date.now() + 40 * 60000;
const departamentos = pais.paises.flatMap((p) => p.departamento.filter((d) => d.departamento !== 'NACIONAL').map((fila) => ({
  tipo: 'departamento', enfermedad: p.enfermedad, corte: p.corte, hasta, fila, provincias: p.provincia.filter((x) => x.departamento === fila.departamento) })));
return [{ json: { tipo: 'pais', ...pais } }, ...departamentos.map((json) => ({ json }))];
