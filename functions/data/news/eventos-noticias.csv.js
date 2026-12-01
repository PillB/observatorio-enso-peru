// /data/news/eventos-noticias.csv: el archivo entero, unido desde sus partes (ver ../../_lib/partes.js).
import { serve } from '../../_lib/partes.js';

export const onRequest = (context) => serve(context.request, context.env, 'eventos-noticias.csv', (p) => context.waitUntil(p));
