# «Cómo se conecta»: cómo se adaptan los agricultores y las empresas

Ocho hechos que otros publicaron, en tres grupos: lo que ya hacen, lo que cuesta cambiar y lo que pasó otras veces. Son hechos y no consejos. Qué trae cada uno, la regla K27 y los cuidados están en
[contrato.md](../tablero/cadenas/contrato.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: presentar lo que alguien espera como si ya hubiera pasado, y una parte vencida que detenía la página | `test_como_se_adaptan_pasa_la_revision_con_la_cadena_y_sin_ella` |
| R1 | Hecho quiere decir: cada frase dice quién lo hace y quién lo publicó, sus números son los de al lado, y se va sola cuando vence | `cadenas-documento.test.mjs`, «cómo se adaptan: cada hecho dice quién…» |
| R2 | Se leyeron las fuentes de los 12 hechos candidatos. Cuatro quedaron fuera: uno era la propuesta de un solo agricultor, otro un estudio con datos de hace años | Sin prueba: es lectura, y las citas van en la parte |
| R3 | Lo que pensaban sembrar no es lo sembrado: la papa iba a subir 3,7 % y la cifra oficial bajó 20 %. Van en el mismo hecho | «cómo se adaptan: son hechos y no consejos…» |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | La regla K27 en la página, `adaptacion.py` en el publicador y la parte sin firma: no sale hasta que la validación la revise | `test_sin_firma_no_sale` |
| R6 | 70 cambios malos a propósito en la regla y 9 en el publicador. Cinco vivían al principio: cuatro pedían una prueba más, y el quinto era una rama que sobraba y se quitó. No vive ninguno | `cadenas-documento.test.mjs`, `test_cadenas_adaptacion` |
| R7 | Si la parte no pasa la revisión, la ronda la deja fuera y el resto sale. Si no queda nada de lo que hacen ahora, se calla entera: el 1 de abril | `test_sin_nada_de_ahora_no_sale_lo_que_cuesta_ni_lo_de_otras_veces` |
| R8 | Falta la firma de la validación y el dibujo. Cuando salga lo sembrado hasta noviembre, el hecho de la papa se cambia | Sin prueba: lo hace una persona |

### Decision red team

1. **Se lee como un consejo, y a cada campo le conviene otra cosa.** `Fixed:` K27 rechaza «conviene», «debe», «hay que», «recomienda» y parecidas.
2. **Una intención de mayo se lee como lo que pasó.** `Fixed:` la frase tiene que decir «pensaban sembrar», y «sembraron» no pasa en ninguna.
3. **Parece que el arroz baja solo por El Niño.** `Fixed:` la frase dice que también pesaban el precio y el crédito, que es lo que responde la misma encuesta.
4. **Lo que hacen las empresas lo cuenta su gremio, que es parte interesada.** `Accepted:` cada frase empieza por «Según» y dice quién.
5. **El plan de 1998 parece la causa de que saliera más maíz.** `Accepted:` van en dos frases, sin «por eso», y el cuidado está en el contrato.
6. **Si la cadena se calla, estos hechos hablarían de cajas que no están.** `Fixed:` pierden su caja y siguen valiendo (`test_un_hecho_cuya_caja_ya_no_esta_se_queda_sin_lugar_y_sigue_valiendo`).
7. **Nadie publicó cuántas hectáreas ya cambiaron las empresas.** `Gap:` esos hechos van sin cifra.
8. **Las fuentes no anuncian cuándo actualizan.** `Trade-off T1:` todo se retira el 31 de marzo, al terminar el verano. Preferimos callar antes que dejar algo viejo.
