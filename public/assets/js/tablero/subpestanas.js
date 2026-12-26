// Las subpestañas públicas del tablero, en el orden en que salen. Para agregar una, sume una línea aquí y su módulo en
// publico/: nada más cambia. Cómo se escribe el módulo, en docs/tablero/subpestanas.md.
//
//   { id: 'ejemplo', nombre: 'Ejemplo', carga: () => import('./publico/ejemplo.js'), estilo: 'ejemplo.css' },

export const SUBPESTANAS = [
  { id: 'fen', nombre: 'Foto del 24 de diciembre', carga: () => import('./publico/fen.js'), estilo: 'fen.css' },
];
