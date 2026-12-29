const { statusCode, body } = $input.first().json;
if (statusCode !== 201) throw new Error(`GitHub respondió ${statusCode} al preparar los archivos; no se publicó nada: ${body && body.message}`);
const { mensaje, parents } = $('Armar tablas').first().json;
return [{ json: { message: mensaje, tree: body.sha, parents } }];
