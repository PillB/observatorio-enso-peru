// Una línea por pedido, lista para copiar en el PR 234. Que responda 200 no basta: una página de bloqueo también puede hacerlo.
// Por eso cada fuente tiene su seña, algo que solo está en la respuesta buena.
const SENAS = [
  ['Sunass, cortes de agua', 'Sunass', /id="dataTables-Interrupcion"/],
  ['MTC, página de reportes', 'Página del MTC', /https:\/\/cdn\.www\.gob\.pe\/[^"\s]+\.xlsx/],
  ['MTC, un Excel', 'Excel del MTC', /^PK/],
  ['Osinergmin, cortes de luz', 'Osinergmin', /"Reg_cod"/],
];

function motivo(r) {
  const e = r.error || {};
  const dice = String(e.message || e.description || e.code || (typeof e === 'string' ? e : '')).slice(0, 120);
  return `sin respuesta${dice ? ` (${dice})` : ''}`;
}

function linea([fuente, nodo, sena]) {
  const r = $(nodo).first().json;
  if (!r.statusCode) return `${fuente}: NO SIRVE, ${motivo(r)}`;
  const texto = String(r.data ?? r.body ?? '');
  const sirve = r.statusCode === 200 && sena.test(texto);
  return `${fuente}: ${sirve ? 'SIRVE' : 'NO SIRVE'}, HTTP ${r.statusCode}${r.statusCode === 200 && !sirve ? ', pero no trae los datos esperados' : ''}`;
}

return [{ json: { copiar: SENAS.map(linea).join('\n') } }];
