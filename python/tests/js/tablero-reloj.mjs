// Pone el servidor de pruebas a la hora de los fixtures: `RELOJ=2026-12-24T15:10:00Z node --import ./tablero-reloj.mjs …`.
// El reloj avanza normal desde ahí. Sin esto, un fixture de diciembre se vería «atrasado» según el día en que corra la prueba.
import http from 'node:http';

const Real = Date;
const corrido = Real.parse(process.env.RELOJ) - Real.now();
if (!Number.isFinite(corrido)) throw new Error('RELOJ debe ser una hora ISO');

globalThis.Date = class extends Real {
  constructor(...a) { super(...(a.length ? a : [Real.now() + corrido])); }
  static now() { return Real.now() + corrido; }
};

// Node escribe la cabecera Date con su propio reloj; la página la usa para saber qué hora es.
const { writeHead } = http.ServerResponse.prototype;
http.ServerResponse.prototype.writeHead = function conHora(...a) {
  this.setHeader('Date', new Date().toUTCString());
  return writeHead.apply(this, a);
};
