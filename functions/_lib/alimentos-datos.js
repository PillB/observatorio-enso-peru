// /data/alimentos/*.json: lo último que leyó el trabajo `alimentos` de tablero.yml, cada 15 minutos (ver datos-de-rama.js).
// Guía: docs/tablero/alimentos-periodos.md.
import { deRama } from './datos-de-rama.js';

export const ARCHIVOS = { 'precios.json': 'tablero-alimentos/3', 'periodos.json': 'tablero-alimentos-periodos/1', 'generales.json': 'tablero-alimentos-generales/1', 'estado.json': 'tablero-alimentos-estado/1' };
/** precios.json llega a la rama cuando su lector exista: que falte no es una falla. */
export const sirve = deRama({ rama: 'data-alimentos', copia: '/assets/tablero/alimentos/', archivos: ARCHIVOS });
