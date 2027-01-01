// /data/alimentos/precios.json, periodos.json, generales.json y estado.json (ver ../../_lib/alimentos-datos.js).
import { sirve } from '../../_lib/alimentos-datos.js';

export const onRequest = ({ request, env, params }) => sirve(request, env, params.archivo);
