// Lo leído ya está publicado. Si algo faltó, la corrida termina en error para que avise el «Error workflow».
const { statusCode, body } = $input.first().json;
if (![200, 201].includes(statusCode)) throw new Error(`GitHub respondió ${statusCode} al publicar; la rama quedó como estaba. Si otra corrida publicó mientras tanto, vuelve a correr: ${body && body.message}`);
const { estado } = $('Armar tablas').first().json;
if (estado.fallas.length) throw new Error(`Se publicó lo que se pudo leer (${body.object.sha}). Falta: ${estado.fallas.join(' · ')}`);
return [{ json: { ...estado, commit: body.object.sha } }];
