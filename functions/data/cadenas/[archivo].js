// /data/cadenas/cadenas.json y estado.json (ver ../../_lib/cadenas-datos.js).
import { sirve } from '../../_lib/cadenas-datos.js';

export const onRequest = ({ request, env, params }) => sirve(request, env, params.archivo);
