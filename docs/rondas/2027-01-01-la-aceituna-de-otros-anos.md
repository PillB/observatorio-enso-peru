# «El Niño en 2027»: la aceituna después de un invierno cálido

Una frase de lo que pasó otras veces, firmada por la validación, que no tenía lugar en el documento. Qué trae, la regla K29 y los cuidados están en [contrato.md](../tablero/cadenas/contrato.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: una frase firmada cuyas cifras no iban al lado, y una parte vencida que detenía la página | `test_la_aceituna_de_otros_anos_pasa_la_revision` |
| R1 | Hecho quiere decir: la frase lleva sus tres cosechas, con cuánto hubo de cada 100 de lo usual y cuánto más caliente estuvo el mar, y sale igual si se arma otra vez con ellas | `cadenas-documento.test.mjs`, «la aceituna después de un invierno cálido…» |
| R2 | Las tres cosechas se leyeron otra vez en la edición de diciembre de 2026 de la FAO, y los cuatro inviernos, en el índice del IGP. Todo igual en la cuenta aparte de la validación, que firmó sin cambios: 36, 44 y 13 de cada 100, y 3,6 en 2026, como en 1997 | Sin prueba: es lectura, y las citas van en la parte |
| R3 | No cabe en `siembra`, que lleva la lluvia, el calor y el precio de la papa y nada más (K26): va en su propia lista | La de R1 |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `reglas-aceituna.js`, con la frase escrita una sola vez (K29). En el publicador se va sola el 1 de diciembre | `test_sale_hasta_que_se_sabe_la_cosecha_de_2027` |
| R6 | 33 cambios malos a propósito, en la regla y en el publicador. No vive ninguno | `cadenas-documento.test.mjs`, `test_cadenas_aceituna` |
| R7 | Si no pasa la revisión, la ronda deja esa parte fuera y el resto sale | `test_la_firma_vale_solo_para_el_texto_que_se_firmo` |
| R6 | Otra vez, con la frase nueva: 36 cambios malos a propósito y no vive ninguno | Los mismos |
| R8 | Falta el dibujo, en «¿Qué pasó en otros años?» | Sin prueba: lo hacen otros |

### Decision red team

1. **Se lee como lo que va a pasar en 2027.** `Fixed:` la frase sale de una plantilla que solo habla de cosechas que ya pasaron, y un año que no llegó no entra. El pronóstico sigue sellado y fuera de la pantalla.
2. **Alguien corrige una cosecha y olvida la frase, o al revés.** `Fixed:` la frase tiene que ser la que sale de los casos, palabra por palabra.
3. **Los casos pueden estar mal y la frase salir bien.** `Fixed:` la huella de lo que se firmó está en `test_cadenas_aceituna.py`.
4. **Tres casos son pocos.** `Accepted:` la frase los nombra uno por uno, y por eso se ve que son tres. Con inviernos menos cálidos no pasó lo mismo, y la frase no dice que pase.
5. **La frase queda vieja cuando se sepa la cosecha de 2027.** `Fixed:` se va al acabar el 30 de noviembre, el día en que sale esa cifra.
6. **Cambiar una palabra pide tocar el código y la parte.** `Trade-off T1:` son dos lugares, pero así la frase no puede cambiar sin que alguien la vuelva a leer.
7. **«Desde 1950» ya no es cierto.** Contando el invierno de 2026, el de 2023 es el cuarto, no el tercero. `Fixed:` la frase cuenta hasta el invierno anterior al de ahora («de 1950 a 2025»), y el año sale del mismo `ahora` de la parte.
8. **El invierno de ahora también podría estar en la cuenta, y entonces el tope de la frase sería falso.** `Fixed:` K29 rechaza una cosecha posterior al invierno de ahora, porque sale de ese mismo invierno o de uno que vino después.
