// Ruta de los reportes de problemas: todo /api/qa/* (ver ../../_lib/qa.js).
import { handle } from '../../_lib/qa.js';

export const onRequest = (context) => handle(context.request, context.env);
