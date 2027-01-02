// Las subpestañas públicas del tablero, en el orden en que salen. Para agregar una, sume una línea aquí y su módulo en
// publico/: nada más cambia. Cómo se escribe el módulo, en docs/tablero/subpestanas.md.
//
//   { id: 'ejemplo', nombre: 'Ejemplo', carga: () => import('./publico/ejemplo.js'), estilo: 'ejemplo.css' },
//
// Con ``pantalla`` además tiene «Personalizar», con lo suyo guardado aparte: secciones de izquierda a derecha, con su ancho normal y su mínimo en partes de 100.
// ``periodo``, si lo trae, pone los cuatro botones de periodo y dice cuál va primero: el módulo lo recibe al dibujar.
//   pantalla: { secciones: [{ id: 'ej-temas', nombre: 'Temas', normal: 45, minimo: 30 }, …], listas: [{ id: 'temas', nombre: 'Los temas' }] },

// ``antesDe``: además va en el menú de pantallas, a la izquierda de la que lleva ese número (acceso.js); se usa si su tema
// se mira todos los días. Hoy son dos, y ese menú cabe en una línea a 1366 px; otro pide cambiarlo.
//
// ``desde``: no sale en ningún menú; se abre desde esa otra, y el menú que lleva es el de ella.

export const SUBPESTANAS = [
  { id: 'tormentas', nombre: 'Tormentas', carga: () => import('./publico/tormentas.js'), estilo: 'tormentas.css' },
  { id: 'dengue', nombre: 'Dengue por distrito', carga: () => import('./publico/dengue.js'), estilo: 'dengue.css' },
  { id: 'agua', nombre: 'Agua', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'vias', nombre: 'Vías', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'combustible', nombre: 'Combustible', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'medicinas', nombre: 'Medicinas', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'precios', nombre: 'Precios', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'protestas', nombre: 'Protestas', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'alimentos', nombre: 'Alimentos y cosechas', enMenu: 'Alimentos', carga: () => import('./publico/alimentos.js'), estilo: 'alimentos.css', antesDe: 2, pantalla: { periodo: 'mes',
    secciones: [{ id: 'ali-criticas', nombre: 'Variaciones críticas', normal: 33, minimo: 24 }, { id: 'ali-mapa', nombre: 'Mapa', normal: 34, minimo: 26 }, { id: 'ali-alimentos', nombre: 'Precio y abastecimiento, por alimento', normal: 33, minimo: 26 }],
    listas: [{ id: 'criticas', nombre: 'Las variaciones críticas' }] } },
  { id: 'combustibles', nombre: 'Combustibles', carga: () => import('./publico/combustibles.js'), estilo: 'combustibles.css', antesDe: 2, pantalla: { periodo: 'semana',
    secciones: [{ id: 'com-alzas', nombre: 'Mayor alza por combustible', normal: 33, minimo: 24 }, { id: 'com-mapa', nombre: 'Precio por departamento', normal: 34, minimo: 26 }, { id: 'com-evolucion', nombre: 'Evolución del precio', normal: 33, minimo: 26 }],
    listas: [{ id: 'tipos', nombre: 'Los combustibles' }] } },
  { id: 'cadenas', nombre: 'Ruta de los alimentos', desde: 'alimentos', carga: () => import('./cadenas/pantalla.js'), estilo: 'cadenas.css' },
  { id: 'camas', nombre: 'Camas de hospital', enMenu: 'Camas', carga: () => import('./publico/camas.js'), estilo: 'camas.css', antesDe: 2, pantalla: {
    secciones: [{ id: 'cam-zonas', nombre: 'Por zona', normal: 34, minimo: 26 }, { id: 'cam-mapa', nombre: 'Mapa', normal: 32, minimo: 24 }, { id: 'cam-deptos', nombre: 'Por departamento', normal: 34, minimo: 26 }],
    listas: [{ id: 'zonas', nombre: 'Las zonas' }] } },
];
