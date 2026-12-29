// Las subpestañas públicas del tablero, en el orden en que salen. Para agregar una, sume una línea aquí y su módulo en
// publico/: nada más cambia. Cómo se escribe el módulo, en docs/tablero/subpestanas.md.
//
//   { id: 'ejemplo', nombre: 'Ejemplo', carga: () => import('./publico/ejemplo.js'), estilo: 'ejemplo.css' },

export const SUBPESTANAS = [
  { id: 'tormentas', nombre: 'Tormentas', carga: () => import('./publico/tormentas.js'), estilo: 'tormentas.css' },
  { id: 'dengue', nombre: 'Dengue por distrito', carga: () => import('./publico/dengue.js'), estilo: 'dengue.css' },
  { id: 'agua', nombre: 'Agua', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'vias', nombre: 'Vías', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'combustible', nombre: 'Combustible', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'medicinas', nombre: 'Medicinas', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'precios', nombre: 'Precios', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
  { id: 'protestas', nombre: 'Protestas', carga: () => import('./publico/temas.js'), estilo: 'temas.css' },
];
