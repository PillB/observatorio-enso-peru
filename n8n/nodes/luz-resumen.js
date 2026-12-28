const { statusCode, body } = $input.first().json;
if (![200, 201].includes(statusCode)) throw new Error(`GitHub respondió ${statusCode} al publicar; la rama quedó como estaba. Si otra corrida publicó mientras tanto, vuelve a correr: ${body && body.message}`);
return [{ json: { ...$('Armar tabla').first().json.estado, commit: body.object.sha } }];
