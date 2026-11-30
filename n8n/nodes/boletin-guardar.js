// Después de que Gmail contestó por cada correo: anota lo enviado en los datos estáticos del flujo. n8n los guarda
// solo en las ejecuciones activadas por el disparador (no en «Execute workflow» a mano), así que una prueba a mano no
// impide el envío real de la hora siguiente.
//
// Bandeja de salida (lib/boletin.js, ``settle``): «Enviar por Gmail» sigue con los demás aunque uno falle
// (onError: continueRegularOutput) y deja {error} en su salida. Si todo salió, los punteros avanzan. Si algo falló, se
// anotan los que salieron, y la hora siguiente solo se reintentan los que faltan (antes se reenviaban todos: quien ya
// lo había recibido lo recibía otra vez cada hora). Este nodo no falla nunca: un nodo Code que lanza un error pierde
// lo que escribió en los datos estáticos (medido con n8n 2.44.4, que corre el código en un «task runner»). El error,
// para que avise el «Error workflow», lo lanza el nodo siguiente, «Avisar fallas»; lo que este guardó queda guardado.
const sent = $('Decidir envío').first().json;
const items = $('Repartir correos').all();
const outs = $('Enviar por Gmail').all();
const results = items.map((it, i) => {
  const o = outs.find((x) => (x.pairedItem && typeof x.pairedItem === 'object' ? x.pairedItem.item : -1) === i) || outs[i];
  const err = !o ? 'sin respuesta de Gmail' : o.json && o.json.error ? (o.json.error.message || o.json.error) : '';
  return { id: it.json.id, to: it.json.kind === 'lista' ? 'lista fija' : it.json.kind, ok: !err, error: err ? String(err) : '' };
});
const st = $getWorkflowStaticData('global');
const r = settle(st, { edition: sent.edition, editionAt: sent.editionAt, digest: sent.digest, digestDay: sent.digestDay, mainSent: sent.mainSent, dailySent: sent.dailySent, weeklySent: sent.weeklySent, digestChecked: sent.digestChecked, digestWeek: sent.digestWeek, welcomed: sent.welcomed, at: Date.now() }, results);
for (const k of Object.keys(st)) if (!(k in r.state)) delete st[k];
Object.assign(st, r.state);
const fallas = r.failed.length;
const what = r.failed.slice(0, 5).map((f) => `${f.to} (${f.id.replace(/:[^:]+:/, ':…:')}): ${f.error.slice(0, 160)}`).join(' | ');
const then = r.gaveUp.length ? `Se dieron por perdidos tras ${MAX_TRIES} revisiones; los punteros avanzaron.` : `Salieron ${results.length - fallas}; la hora siguiente se reintentan solo los que faltan.`;
const aviso = fallas ? `Boletín N° ${sent.edition}: ${fallas} de ${results.length} correos no salieron. ${then} ${what}` : '';
return [{ json: { resultado: fallas ? aviso : `Enviado: ${sent.kind}, edición N° ${sent.edition}`, correos: results.length, fallas, aviso, asunto: sent.subject, estado: r.state } }];
