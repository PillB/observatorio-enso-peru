# «Cómo se conecta»: qué trae su documento y qué no puede decir

Una pantalla nueva del Tablero, en construcción, que muestra cómo se empujan la lluvia, las vías, el combustible, las cosechas, lo que llega a Lima y los
precios. Esta página fija el documento que une los modelos con la pantalla, `tablero-cadenas/1`. Lo revisa
`public/assets/js/tablero/cadenas/documento.js`: la misma revisión para la página, las pruebas y quien publica.

## Dos preguntas que no se mezclan

* **¿Qué va a pasar?** Un pronóstico. Vale por cuánto acierta en semanas que nunca vio.
* **¿Cuánto mueve una cosa a otra?** Un efecto. Vale por cómo se separó de otras causas.

Lo que más ayuda a pronosticar no es por eso una causa ([Mullainathan y Spiess, 2017](https://www.aeaweb.org/articles?id=10.1257/jep.31.2.87)). Por eso van en listas
distintas del documento, y los aportes explican un cambio **que ya pasó**, nunca el pronóstico.

## Las listas

| Lista | Qué es |
|---|---|
| `nodos` | Cada cosa que se mide: valor de hoy con su fecha, lo usual y cómo se calculó, su historia, su fuente y a los cuántos días vence |
| `enlaces` | Qué se sabe del vínculo entre dos nodos, con su signo, su tamaño con rangos de 80 y 95 %, cuánto tarda y sus pruebas |
| `juntos` | Pares que podrían potenciarse: cuánto más pesan juntos que por separado |
| `aportes` | De un cambio que ya pasó, cuánto puso cada causa probada y cuánto queda sin explicar. Si dos se potencian, su extra es una parte más, con `de` y `con` |
| `pronosticos` | Las semanas que vienen, con rangos, la referencia simple y cuánto acertó en la prueba |
| `respuestas` | Para «qué pasaría si»: la curva por semana en cinco niveles o más |

## Qué se sabe de cada vínculo

| `evidencia` | Qué pide | Qué puede decir su frase |
|---|---|---|
| `efecto` | 8 episodios separados o más, pasar todas sus pruebas y la firma de quien lo revisó aparte | «sube», «baja», «empuja» |
| `asociacion` | 4 episodios o más y una cifra con sus rangos | «suele ir con». Un verbo de causa detiene el dibujo |
| `estudio` | La cita y su enlace | «según…» |
| `sin-dato` | Nada, y no trae cifra | Que no se puede medir todavía |

## Las reglas

| Regla | Qué detiene |
|---|---|
| K1 | Otro esquema, una lista que falta, o un documento que no dice si sus cifras son de ejemplo |
| K2 | Un hueco sin motivo, una fecha que no existe, una serie desordenada o con días posteriores a los datos |
| K3 | Un vínculo que dice más de lo que probó, o une algo que no está |
| K4 | Rangos en desorden, o un signo que su cifra contradice |
| K5 | Una frase de causa sobre algo que solo va junto, o un estudio que no se dice |
| K6 | Aportes que no suman el cambio, o de una causa no probada hacia ese mismo nodo |
| K7 | Un pronóstico dado por publicable sin haber ganado su lugar ([abajo](#cuándo-se-publica-un-pronóstico)) o sin firma |
| K8 | Un «qué pasaría» de un vínculo no probado ni publicado, o con valores que nunca se vieron |
| K9 | «Se potencian» cuando el rango incluye el cero o con menos de 8 episodios, y también callarlo cuando es claro |

## Cuándo se publica un pronóstico

Los cortes se fijaron el 31 de diciembre de 2026, **antes de probar ningún modelo**. Los modelos se eligen con las semanas de 2022 y 2023 y se examinan una sola
vez, por alguien que no los hizo, con las de 2024 a 2026.

| Clase | Qué pide |
|---|---|
| `modelo` | En el examen de todos los alimentos juntos: 100 fechas o más, 5 % menos de error que la mejor referencia simple, con un rango de 95 % que deja fuera el cero, y una banda de 80 % que contiene de 75 a 85 de cada 100 valores. En ese alimento: menos error, y de 70 a 90. En semanas de crisis: 65 o más |
| `simple` | Repetir el último precio, u otra regla de una línea. No promete mejora: pide que su margen sea cierto. Va cuando ningún modelo le gana |

**Por qué 100 fechas.** Con 26, una banda perfecta de 80 % cae entre 75 y 85 solo 54 de cada 100 veces; con 156, 89 (cuenta binomial, con semanas independientes: en la
práctica es menos). Un examen corto rechaza lo bueno y deja pasar lo malo.

## Lo que se paga

* La regla de los verbos (K5) mira palabras, no el sentido: una frase de causa escrita con otras palabras pasa. Las frases las revisa además una persona o un agente aparte.
* Un vínculo probado solo hacia un nodo no aporta a otro, aunque esté más adelante en la cadena. La parte sin explicar sale más grande; se prefiere a sumar un camino que nadie midió.
* Un «qué pasaría» no pasa de lo ya visto. Si esta temporada supera lo visto desde 2019, la pantalla dirá que no lo sabe.

### Decision red team

1. **Una segunda revisión en Python daría dos reglas que se separan.** `Fixed:` quien publica llama a la misma de la página (`cadenas-documento.test.mjs`).
2. **Un pronóstico bueno en promedio puede fallar justo en las semanas malas.** `Fixed:` esas semanas llevan su propia cobertura y en cuántos episodios se vio (`cadenas-documento.test.mjs`).
3. **Con 100 fechas seguidas, las semanas vecinas repiten información.** `Gap:` el rango de la mejora viene de remuestrear bloques de ocho semanas o más; el documento no lo declara y se confía en la firma.
4. **Un efecto con rango que incluye el cero podría dibujarse como flecha fuerte.** `Gap:` queda para la pantalla: tiene que verse como «no se distingue de cero».
5. **Un vínculo real y sin datos desaparecería.** `Fixed:` `sin-dato` existe para dibujarlo sin cifra (`cadenas-documento.test.mjs`).
