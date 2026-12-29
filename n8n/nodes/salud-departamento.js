// Un departamento por vuelta, con todas sus provincias. El ítem del país pasa sin cambios.
const cfg = $('Configuración').first().json;
const helpers = this.helpers;
const pedir = async (url, body) => {
  const r = await helpers.httpRequest({ method: 'POST', url, body, headers: { 'User-Agent': cfg.agente, 'Content-Type': 'text/plain;charset=UTF-8' },
    encoding: 'text', json: false, returnFullResponse: true, ignoreHttpStatusErrors: true, timeout: 60000 });
  return { estado: r.statusCode, texto: String(r.body ?? '') };
};
const salen = [];
for (const { json } of $input.all()) salen.push({ json: json.tipo === 'departamento' ? { tipo: 'leido', ...await leerDepartamento(pedir, json) } : json });
return salen;
