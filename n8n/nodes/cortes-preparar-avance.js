// Sin forzar: si otra corrida movió la rama desde que se leyó, GitHub lo rechaza y no se pierde lo que publicó.
const { statusCode, body } = $input.first().json;
if (statusCode !== 201) throw new Error(`GitHub respondió ${statusCode} al crear el commit; no se publicó nada: ${body && body.message}`);
return [{ json: { sha: body.sha, force: false } }];
