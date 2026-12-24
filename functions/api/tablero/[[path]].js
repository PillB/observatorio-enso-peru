// Ruta del tablero estratégico: todo /api/tablero/* (ver ../../_lib/tablero.js).
import { handle } from '../../_lib/tablero.js';

export const onRequest = (context) => handle(context.request, context.env);
