// Lee la respuesta, la une con lo publicado y prepara en un solo árbol el CSV, si cambió, y el estado de la corrida.
const cfg = $('Configuración').first().json;
const { nueva, anterior, parents, base } = leerPublicado($('Leer rama').first().json, $('Leer CSV publicado').first().json);
const ahora = Date.now();
const previas = leerCsv(anterior);
const actuales = leerCortes($input.first().json, GEO, ahora);
const filas = unir(previas, actuales, ahora);
const csv = escribirCsv(filas);
const cambio = csv !== anterior;
const resumen = resumir(filas, previas, ahora);
const estado = { formato: 'cortes-luz-estado/1', corrida: new Date(ahora).toISOString(), resultado: cambio ? 'completo' : 'sin_novedades', csv_cambio: cambio, en_fuente: actuales.length, ...resumen };

const archivo = (path, content) => ({ path, mode: '100644', type: 'blob', content });
const tree = [archivo(cfg.archivo_estado, `${JSON.stringify(estado, null, 2)}\n`)];
if (cambio) tree.push(archivo(cfg.archivo, csv));
if (nueva) tree.push(archivo('README.md', LEEME));
const mensaje = cambio ? `datos: cortes de luz, ${resumen.nuevos} nuevos y ${resumen.actualizados} actualizados (${resumen.total} en total)` : 'estado: cortes de luz sin novedades';
return [{ json: { estado, mensaje, nueva, parents, cuerpo: { ...base, tree } } }];
