const { statusCode, body } = $input.first().json;
if (statusCode !== 201) throw new Error(`GitHub respondió ${statusCode} al preparar los archivos; no se publicó nada: ${body && body.message}`);
return [{ json: { message: $('Armar CSV').first().json.mensaje, tree: body.sha, parents: [$('Elegir fichas').first().json.commit] } }];
