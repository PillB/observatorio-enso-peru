// El mundo del flujo de vías del MTC, falso: las dos páginas con sus Excel, el modelo y GitHub (github-falso-vias.mjs).
// Los Excel son sintéticos, con las hojas y los títulos de los reales y una columna de personal inventada.
import { createServer } from 'node:http';
import { crc32 } from 'node:zlib';
import { githubFalso } from './github-falso-vias.mjs';

// ---- Excel mínimo: un zip sin comprimir con dos hojas ----
const u16 = (n) => { const b = Buffer.alloc(2); b.writeUInt16LE(n); return b; };
const u32 = (n) => { const b = Buffer.alloc(4); b.writeUInt32LE(n); return b; };
function zip(archivos) {
  const [cuerpo, indice] = [[], []];
  let lugar = 0;
  for (const [nombre, texto] of archivos) {
    const [n, d] = [Buffer.from(nombre), Buffer.from(texto)];
    const datos = Buffer.concat([u16(20), u16(0), u16(0), u32(0), u32(crc32(d)), u32(d.length), u32(d.length), u16(n.length), u16(0)]);
    const local = Buffer.concat([Buffer.from('PK\x03\x04'), datos, n, d]);
    indice.push(Buffer.concat([Buffer.from('PK\x01\x02'), u16(20), datos, u16(0), u16(0), u16(0), u32(0), u32(lugar), n]));
    cuerpo.push(local);
    lugar += local.length;
  }
  const fin = Buffer.concat(indice);
  return Buffer.concat([...cuerpo, fin, Buffer.from('PK\x05\x06'), u16(0), u16(0), u16(archivos.length), u16(archivos.length), u32(fin.length), u32(lugar), u16(0)]);
}
const xml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const celda = (v, f, c) => (v == null ? '' : typeof v === 'number' ? `<c r="${String.fromCharCode(65 + c)}${f + 1}"><v>${v}</v></c>`
  : `<c r="${String.fromCharCode(65 + c)}${f + 1}" t="inlineStr"><is><t xml:space="preserve">${xml(v)}</t></is></c>`);
const X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
const OOXML = 'http://schemas.openxmlformats.org';
function libro(hojas) {
  const partes = Object.entries(hojas);
  const hoja = (filas) => `${X}<worksheet xmlns="${OOXML}/spreadsheetml/2006/main"><sheetData>${filas.map((fila, f) => `<row r="${f + 1}">${fila.map((v, c) => celda(v, f, c)).join('')}</row>`).join('')}</sheetData></worksheet>`;
  const relacion = (id, tipo, destino) => `<Relationship Id="${id}" Type="${OOXML}/officeDocument/2006/relationships/${tipo}" Target="${destino}"/>`;
  const relaciones = (x) => `${X}<Relationships xmlns="${OOXML}/package/2006/relationships">${x}</Relationships>`;
  const tipo = 'application/vnd.openxmlformats-officedocument.spreadsheetml';
  return zip([
    ['[Content_Types].xml', `${X}<Types xmlns="${OOXML}/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="${tipo}.sheet.main+xml"/>${partes.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="${tipo}.worksheet+xml"/>`).join('')}</Types>`],
    ['_rels/.rels', relaciones(relacion('rId1', 'officeDocument', 'xl/workbook.xml'))],
    ['xl/workbook.xml', `${X}<workbook xmlns="${OOXML}/spreadsheetml/2006/main" xmlns:r="${OOXML}/officeDocument/2006/relationships"><sheets>${partes.map(([n], i) => `<sheet name="${n}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join('')}</sheets></workbook>`],
    ['xl/_rels/workbook.xml.rels', relaciones(partes.map((_, i) => relacion(`rId${i + 1}`, 'worksheet', `worksheets/sheet${i + 1}.xml`)).join(''))],
    ...partes.map(([, filas], i) => [`xl/worksheets/sheet${i + 1}.xml`, hoja(filas)]),
  ]);
}

const TITULOS = ['N°', 'VER MAPA', 'FECHA DEL EVENTO', 'DEPARTAMENTO\nPROVINCIA  /  DISTRITO', 'AFECTACIÓN', 'ESTADO', 'METRAJE', 'EVENTO - OCURRENCIA / ACCIONES',
  'MAQUINARIA\n(Cantidad/tipo)', 'ADMINISTRACIÓN / RESPONSABLE', 'VER FOTO / VIDEO', 'LATITUD', 'LONGITUD', 'RM MTC', 'DEE'];
export const PERSONAL = 'PVN\nIng. Juana Prueba\nprueba@example.com\n999 888 777';
/** `tramos`: [código, estado, sector, novedad]. Los totales de «Resumen» salen de ellos, salvo que la lista traiga otros en `totales`. */
export function excel(reporte, tramos) {
  const [a, m, d] = reporte.slice(0, 10).split('-');
  const totales = tramos.totales ?? ['INTERRUMPIDO', 'RESTRINGIDO'].map((e) => tramos.filter((t) => t[1] === e).length);
  const fila = ([codigo, estado, sector, novedad], i) => [i + 1, codigo, '2026-12-20', 'Lima\nHuarochirí / San Mateo', `Red Vial Nacional: PE-22,\nTramo: Uno - Dos,\nSector: ${sector}`, `TRÁNSITO ${estado}`, 100,
    `Precipitaciones pluviales - Huaico\nSe produjo un huaico.\n\n${d}.${m}.${a.slice(2)} ${novedad}`, 'Maquinaria', PERSONAL, null, -11.759, -76.2995, null, null];
  return libro({ Resumen: [[null, 'Fecha', `${d}/${m}/${a}`], [null, 'Vías terrestres', ...totales]],
    Transportes: [[null, null, 'Reporte de Emergencias del Sector Transportes'], [null, 'Fecha', `${d}/${m}/${a}`], TITULOS, ...tramos.map(fila)] });
}

// ---- Servidor ----
const parte = (x) => ({ candidates: [{ content: { role: 'model', parts: [x] }, finishReason: 'STOP', index: 0 }], usageMetadata: { promptTokenCount: 1, candidatesTokenCount: 1, totalTokenCount: 2 } });
/** El modelo dice que se pasa por todos, con una cita real; en lo interrumpido eso contradice al MTC y despierta al agente, que usa su herramienta. */
function modelo(cuerpo) {
  const pedido = JSON.stringify(cuerpo.contents);
  const tramos = [...new Set([...pedido.matchAll(/codigo\\+":\\+"([\w.-]+)/g)].map((m) => m[1]))];
  const agente = (cuerpo.tools || []).length > 0;
  if (agente && !pedido.includes('functionResponse')) return parte({ functionCall: { name: 'leer_tramo', args: { codigo: tramos[0] } }, thoughtSignature: 'ZmlybWE=' });
  return parte({ text: JSON.stringify(tramos.map((codigo) => ({ codigo, paso: agente ? 'parcial' : 'libre', evidencia: 'se pasa por un carril' }))) });
}

/** `mundo.reportes` dice qué hay publicado: { '2026-12-26 dia': [tramos] }. */
export async function levantar() {
  const mundo = { reportes: {}, pedidosMtc: [], alModelo: [], github: githubFalso() };
  const nombre = (r) => { const [a, m, d] = r.slice(0, 10).split('-'); return `28-reporte-del-coe-mtc-${d}-${m}-${a.slice(2)}-${r.endsWith('dia') ? 'manana' : 'noche'}.xlsx`; };
  const mtc = (ruta) => {
    mundo.pedidosMtc.push(ruta);
    const turno = ruta.includes('2826745') ? 'dia' : 'noche';
    if (ruta.startsWith('/mtc/pagina/')) return [200, Buffer.from(Object.keys(mundo.reportes).filter((r) => r.endsWith(turno)).map((r) => `<a href="https://cdn.www.gob.pe/uploads/document/file/1/${nombre(r)}?v=1">x</a>`).join(''))];
    const reporte = Object.keys(mundo.reportes).find((r) => ruta.endsWith(nombre(r)));
    return reporte ? [200, excel(reporte, mundo.reportes[reporte])] : [404, {}];
  };
  const atender = (metodo, url, cuerpo) => {
    if (url.pathname.includes('/models/')) { mundo.alModelo.push(JSON.stringify(cuerpo)); return [200, modelo(cuerpo)]; }
    return url.pathname.startsWith('/mtc/') ? mtc(url.pathname) : mundo.github.atender(metodo, url, cuerpo);
  };
  const servidor = createServer(async (req, res) => {
    const partes = []; for await (const p of req) partes.push(p);
    const url = new URL(req.url, 'http://x');
    const [codigo, r] = atender(req.method, url, partes.length ? JSON.parse(Buffer.concat(partes)) : null);
    const cuerpo = Buffer.isBuffer(r) ? r : Buffer.from(JSON.stringify(r));
    const sse = url.searchParams.get('alt') === 'sse';
    res.writeHead(codigo, { 'content-type': sse ? 'text/event-stream' : Buffer.isBuffer(r) ? 'text/plain; charset=utf-8' : 'application/json' });
    res.end(sse ? `data: ${cuerpo}\n\n` : cuerpo);
  });
  await new Promise((ok) => { servidor.listen(0, '127.0.0.1', ok); });
  return { mundo, servidor, local: `http://127.0.0.1:${servidor.address().port}` };
}
