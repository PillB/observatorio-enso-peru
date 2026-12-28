// Deja escrito cómo terminó la corrida, aunque el CSV no cambie: n8n no guarda las que terminan bien.
const { cambio, resumen } = $('Armar CSV').first().json;
const cfg = $('Configuración').first().json;
const plan = $('Elegir fichas').first().json;
const publicado = cambio ? $('Publicar en GitHub').first().json : null;
if (publicado && ![200, 201].includes(publicado.statusCode)) {
  const { statusCode, body } = publicado;
  throw new Error(`GitHub respondió ${statusCode} al publicar: ${statusCode === 409 ? 'otra corrida publicó mientras tanto; vuelve a correr' : (body && body.message)}`);
}
const estado = { formato: 'cortes-agua-estado/1', corrida: new Date().toISOString(), commit: publicado ? publicado.body.commit.html_url : null, ...resumen };
const cuerpo = { message: `estado: ${resumen.resultado}, ${resumen.sin_ficha.length} de ${resumen.fichas_pedidas} fichas sin leer`, branch: cfg.rama,
  content: Buffer.from(`${JSON.stringify(estado, null, 2)}\n`, 'utf8').toString('base64'), ...(plan.sha_estado ? { sha: plan.sha_estado } : {}) };
return [{ json: { estado, cuerpo } }];
