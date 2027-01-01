// /data/cadenas/*.json: lo último que armó cadenas-datos.yml (ver datos-de-rama.js). Guía: docs/tablero/cadenas/operacion.md.
import { deRama } from './datos-de-rama.js';

export const ARCHIVOS = { 'cadenas.json': 'tablero-cadenas/1', 'estado.json': 'tablero-cadenas-estado/1' };
export const sirve = deRama({ rama: 'data-cadenas', copia: '/assets/tablero/cadenas/', archivos: ARCHIVOS });
