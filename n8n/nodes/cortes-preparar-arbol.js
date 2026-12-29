// El CSV y el estado de la corrida, juntos, sobre el árbol que se leyó al empezar. El estado va siempre, aunque el CSV no
// cambie: n8n no guarda las corridas que terminan bien.
const { cambio, csv, resumen } = $('Armar CSV').first().json;
const cfg = $('Configuración').first().json;
const estado = { formato: 'cortes-agua-estado/1', corrida: new Date().toISOString(), csv_cambio: cambio, ...resumen };
const archivo = (path, content) => ({ path, mode: '100644', type: 'blob', content });
const tree = [...(cambio ? [archivo(cfg.archivo, csv)] : []), archivo(cfg.archivo_estado, `${JSON.stringify(estado, null, 2)}\n`)];
return [{ json: { estado, cuerpo: { base_tree: $('Elegir fichas').first().json.arbol, tree } } }];
