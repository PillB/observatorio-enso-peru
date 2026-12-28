const { statusCode, body } = $input.first().json;
if (statusCode !== 200) throw new Error(`GitHub respondió ${statusCode} al publicar; la rama quedó como estaba. Si otra corrida publicó mientras tanto, vuelve a correr: ${body && body.message}`);
return [{ json: { ...$('Preparar árbol').first().json.estado, commit: body.object.sha } }];
