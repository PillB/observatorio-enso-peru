// Flujo de una sola vez: ¿le responden a este n8n las tres fuentes de los flujos en revisión (agua, vías y luz)? No usa credenciales,
// no escribe nada y no tiene horario. Lo construye y comprueba build.mjs, como a los demás.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { NOMBRE } from './nombre.mjs';

function nodo(name, tipo, typeVersion, position, parameters, extra = {}) {
  const h = createHash('sha256').update(`probar:${tipo}:${name}`).digest('hex');
  const id = `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`;
  return { parameters, id, name, type: `n8n-nodes-base.${tipo}`, typeVersion, position, ...extra };
}

// Un solo pedido a cada una, sin reintentos. Si una falla, las demás se prueban igual.
const pedir = (name, x, parameters) => nodo(name, 'httpRequest', 4.2, [x, 0], {
  ...parameters,
  sendHeaders: true, headerParameters: { parameters: [{ name: 'User-Agent', value: NOMBRE }] },
  options: { timeout: 120000, response: { response: { fullResponse: true, neverError: true, responseFormat: 'text' } } },
}, { onError: 'continueRegularOutput' });

const dia = (menos) => `={{ $now.setZone('America/Lima').minus({ days: ${menos} }).toFormat('dd/MM/yyyy') }}`;
const SUNASS = Object.entries({
  pagina: '1', limite: '5', txtFilter: '', odBusqueda: '-1', epsBusqueda: '-1', sedeBusqueda: '-1', estadoBusqueda: '-1',
  tipoInterrupcionBusqueda: '-1', tipoServicioBusqueda: '1', fechaRegistroDesde: '', fechaRegistroHasta: '',
  fechaInicioDesde: dia(3), fechaInicioHasta: dia(0),
}).map(([name, value]) => ({ name, value }));
const EXCEL = "={{ (String($json.data ?? $json.body ?? '').match(/https:\\/\\/cdn\\.www\\.gob\\.pe\\/[^\"\\s]+\\.xlsx/) || [''])[0] }}";

const NOTA = `## Probar las fuentes (una sola vez)
1. Pulsar **Execute workflow** y esperar: hace un solo pedido a cada fuente, uno tras otro.
2. Abrir **Resultado** y copiar sus cuatro líneas en el comentario del PR 234, también las que dicen NO SIRVE.
3. No activarlo ni ponerle horario. Después se puede borrar.

Si una fuente no responde o bloquea, no se busca otro camino: ese flujo correrá en el equipo del Perú.`;

const cadena = [
  nodo('Ejecutar a mano', 'manualTrigger', 1, [0, 0], {}),
  pedir('Sunass', 220, {
    method: 'POST', url: 'https://aplicaciones.sunass.gob.pe/Interrupciones/buscarInterrupcion.html',
    sendBody: true, contentType: 'form-urlencoded', bodyParameters: { parameters: SUNASS },
  }),
  pedir('Página del MTC', 440, { url: 'https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos' }),
  pedir('Excel del MTC', 660, { url: EXCEL }),
  pedir('Osinergmin', 880, {
    method: 'POST', url: 'https://gisem.osinergmin.gob.pe/InterrupcionesxSE/ServicioVisorInterrupciones.asmx/ConsultaAlerta',
    sendBody: true, specifyBody: 'json', jsonBody: JSON.stringify({ numRegistros: 30, pIDEmpresa: '000' }),
  }),
  nodo('Resultado', 'code', 2, [1100, 0], { jsCode: readFileSync(new URL('nodes/probar-fuentes.js', import.meta.url), 'utf8') }),
];

export const probarFuentes = {
  id: 'EnsoProbarFuent1', name: 'ENSO · Probar fuentes (una sola vez, no activar)',
  nodes: [nodo('Instrucciones', 'stickyNote', 1, [0, -340], { content: NOTA, height: 280, width: 620 }), ...cadena],
  connections: Object.fromEntries(cadena.slice(0, -1).map((n, i) => [n.name, { main: [[{ node: cadena[i + 1].name, type: 'main', index: 0 }]] }])),
  active: false, pinData: {}, settings: { executionOrder: 'v1', timezone: 'America/Lima', executionTimeout: 600 }, tags: [],
};
