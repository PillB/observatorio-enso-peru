// Sin forzar: si otra corrida movió la rama desde que se leyó, GitHub lo rechaza y no se pierde lo que publicó.
const { statusCode, body } = $input.first().json;
if (statusCode !== 201) throw new Error(`GitHub respondió ${statusCode} al crear el commit; no se publicó nada: ${body && body.message}`);
const cfg = $('Configuración').first().json;
const refs = `${cfg.api}/repos/${cfg.repo}/git/refs`;
return [{ json: $('Armar tablas').first().json.nueva
  ? { method: 'POST', url: refs, body: { ref: `refs/heads/${cfg.rama}`, sha: body.sha } }
  : { method: 'PATCH', url: `${refs}/heads/${cfg.rama}`, body: { sha: body.sha, force: false } } }];
