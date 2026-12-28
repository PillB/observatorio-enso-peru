// Los pronósticos propios que se resumen en una línea de «Lo que viene», en el orden en que salen. Para agregar uno, sume
// una línea aquí y su módulo. Caben dos: una tercera desborda la pantalla y se acuerda antes qué sale. Cómo se escribe, en docs/tablero/subpestanas.md, «Una línea en Lo que viene».
//
//   { id: 'ejemplo', titulo: 'Ejemplo, 4 semanas', documento: 'ejemplo/resumen.json', minutos: 60, carga: () => import('./publico/ejemplo-tarjeta.js') },

export const TARJETAS = [
  { id: 'tormentas', titulo: 'Próximas 6 horas', documento: '/api/tablero/tormentas', minutos: 10, carga: () => import('./publico/tormentas-tarjeta.js') },
  { id: 'dengue', titulo: 'Dengue, próx. 4 semanas', documento: 'dengue/resumen.json', minutos: 60, carga: () => import('./publico/dengue-tarjeta.js') },
];
