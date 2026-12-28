const { estado } = $('Preparar estado').first().json;
const { statusCode, body } = $input.first().json;
if (![200, 201].includes(statusCode)) throw new Error(`GitHub respondió ${statusCode} al guardar el estado de la corrida: ${body && body.message}`);
return [{ json: estado }];
