# La máquina completa: cómo se unen los eslabones y cómo se prueba

Escrito el 1 de enero de 2027, **antes** de que exista el resultado de la lluvia. Falta el visto bueno de quien valida. Nada de aquí está construido todavía.

**En corto.** Del clima al puesto se hace **un solo empalme**: lo que la lluvia mueve el precio mayorista, medido de frente, por lo que el puesto traslada. Las toneladas se muestran, pero no se multiplican. El resultado lleva la palabra del eslabón más débil, hoy `asociacion`. Se publica solo si, mirando campañas que no vio, falla al menos 5 % menos que decir «nada cambia». Dos problemas juntos **no** se dibujan como acelerador.

## 1. Cómo se unen

El cambio en el puesto a las *h* semanas es la suma, semana por semana, de lo que cambió el mayorista por lo que el puesto traslada en el tiempo que queda. Todo en soles por kilo. Es la cuenta de [Dufour y Wang 2026](https://arxiv.org/pdf/2509.05284): cuánto mueve el golpe al intermediario, por cuánto pasa de él al resultado.

Se probaron cuatro formas con precios y toneladas verdaderos de 2020 a 2025, lluvia de **otras** campañas y un efecto inventado: con toda la oferta bajo lluvia, 30 % menos toneladas dos semanas y S/ 18 más en el puesto por cada S/ 100 que vale el alimento al por mayor. Así se conoce la respuesta. Son 240 sorteos.

| Forma | Error típico, en S/ (la verdad es 18) | Si un supuesto falla | Queda |
|---|---|---|---|
| Medir de frente: lluvia y puesto | 19 | 19: no supone nada en medio | **Al lado**, como control |
| **Un empalme:** lluvia y mayorista, por el traslado al puesto | **10** | 10 a 14 | **La cifra** |
| Dos empalmes: lluvia y toneladas, toneladas y mayorista, traslado | 4 | 6 a 12, y su rango de 95 % contiene la verdad entre 8 y 70 de cada 100 veces | Solo dibujo |
| Un sistema conjunto (VAR con la lluvia afuera) | 16; 22 si se le ponen pocos rezagos de lluvia | No se aprovecha el traslado, que es lo que mejor se conoce | No |

* **La cadena larga es la trampa:** da el rango más angosto y es la que más engaña. De toneladas a precio hay una asociación simple, y el precio alto también atrae camiones.
* **Un modelo de estados con todo junto** tampoco: un módulo mal planteado contamina a los demás ([Frazier y Nott 2023](https://arxiv.org/pdf/2202.09968)). Con 11 episodios no se vería cuál falla.
* **El rango** se saca volviendo a estimar los dos eslabones en cada sorteo de campañas. Ningún rango incluye que un supuesto sea falso, y hay que escribirlo al lado.

**Cuando un eslabón es efecto y otro asociación.** El total solo es un efecto si se cumplen tres cosas ([Athey y otros](https://www.arxiv.org/pdf/1603.09326)): el primer eslabón es causal, la lluvia no llega al puesto por otro lado, y el puesto traslada un alza por lluvia igual que cualquier otra. Sin eso, hasta el signo puede salir al revés ([Pearl 2013](https://escholarship.org/uc/item/4rv3f37v.pdf)).
Las dos últimas pueden fallar: en el tipo de cambio, el traslado a los precios depende de qué lo movió ([Forbes y otros 2015](https://www.bankofengland.co.uk/-/media/boe/files/external-mpc-discussion-paper/2015/the-shocks-matter-improving-our-estimates-of-exchange.pdf)), y en las inundaciones de Pakistán de 2022 el consumidor subió **más rápido** que el mayorista ([Asad y otros 2026](https://www.aeaweb.org/conference/2026/program/paper/A94Sh669)). Con nuestros datos solo veríamos esa diferencia si llegara a S/ 1,10 por cada S/ 1, tanto como el traslado entero.

**Cómo se llama.** Una conclusión de varios pasos es tan firme como su eslabón menos seguro ([IPCC 2013, cap. 10](https://www.ipcc.ch/site/assets/uploads/2018/02/WG1AR5_Chapter10_FINAL.pdf)).

* Cada tubo lleva su propia palabra. El total, la más débil: «Cuando llueve así, en el puesto **suele** costar S/ X más».
* Nunca «la lluvia sube el precio en el puesto», salvo que lo medido de frente pase por sí solo las ocho condiciones de [validacion.md](validacion.md).
* Un eslabón `sin-dato` corta la cadena: ahí termina el dibujo y no hay total.

## 2. Cómo se prueba, y cuándo se bota

**Dos pruebas que parecen buenas y no sirven**

1. **«La cadena da lo mismo que medir de frente», si el precio por tonelada se saca con la misma lluvia.** Sale siempre igual, por álgebra. Con puro ruido da 0,0229884 por los dos lados. Solo vale si cada lado usa otros años, otra causa u otra fuente.
2. **Marzo de 2023 solo.** Hasta 2022 hay cuatro episodios de papa, uno de cebolla, uno de zanahoria y **ninguno de limón**, y en marzo de 2023 lo golpeado fue el limón. La máquina tendría que contestar «no se sabe», y eso sería lo correcto. Además, un caso no distingue: una banda de 80 % acierta 80 de cada 100 veces si el efecto existe, y entre 70 y 76 si es inventado (subidas de 5 a 10 %).

**La que sí distingue: mirar atrás en todas las campañas.** Se saca una campaña entera, se estiman los dos eslabones con las otras y se predice cada episodio de la que falta, con la lluvia que de verdad cayó ([Clark y McCracken 2014](https://webarchive.ucr.edu/economics.ucr.edu/wp-content/uploads/2019/10/conditforecasts_ALL_WPversion_Sept2014.pdf)). Compite contra «nada cambia» y contra medir de frente.

| De cada 100 veces, cuántas falla al menos 5 % menos que «nada cambia» | Máquina correcta | El puesto traslada la mitad | La lluvia no hace nada |
|---|---|---|---|
| En el mayorista | 68 | 68 | 0 |
| En el puesto, con un empalme | 50 | 10 | 2 |
| **En los dos a la vez (la regla)** | **46** | **10** | **0** |
| En el puesto, medido de frente | 18 | 0 | 0 |

96 sorteos: cada cifra puede moverse unos 10 puntos.

**Reglas, puestas antes de correrla.** La corre una vez quien valida.

* **Se publica el total** si en el mayorista **y** en el puesto falla al menos 5 % menos que «nada cambia», y ningún eslabón cambia de signo al sacar una campaña.
* **No se publica** si no llega. Se ven los tubos, cada uno con su número, y el texto «no se probó que la suma acierte».
* **Se bota** si en cualquiera de los dos falla 5 % más que «nada cambia», o si su diferencia con lo medido de frente deja fuera el cero. No se reintenta hasta tener otra campaña.
* **Lo que cuesta:** una máquina correcta queda sin publicar 54 de cada 100 veces; de esas 54, 26 se botan. Se acepta porque de las inventadas no pasó ninguna y se botan 74.
* La diferencia con lo medido de frente se publica siempre, pero **coincidir no prueba nada**: solo descubre entre 4 y 16 de cada 100 máquinas malas. Haría falta un error de 43 donde el efecto es 18.
* **Fuera de la lluvia ya vista no contesta.** Desde el 4 de enero de 2027, lo que diga cada lunes se guarda sellado.

**Una comprobación de afuera que ya existe.** El Banco Central, con hasta 41 variedades de Lima, encontró que de S/ 1 de alza mayorista pasa S/ 0,50 la misma semana y S/ 1 a las cuatro ([Gestión, 27 de diciembre de 2026](https://gestion.pe/economia/precios-al-alza-asi-demora-en-pasar-de-los-mayoristas-al-bolsillo-de-los-hogares-noticia/); el informe original no se pudo abrir). Lo nuestro: 0,80 y, a las tres semanas, 1,06. Coincide en cuánto, no en qué tan rápido.

## 3. ¿Dos problemas juntos pesan más que su suma?

**No se puede saber, y no se dibuja.** Se miró solo el calendario de bloqueos y de lluvias, y se midió el extra más chico que se vería con los bloqueos de otras campañas.

| Juntos | Extra más chico visible | Casos que de verdad pesan (se piden 8) | Por qué no |
|---|---|---|---|
| Vía bloqueada y alimento que se malogra | 12 % de una semana normal | 3,8 | Los paros de noviembre de 2022 a febrero de 2023 son 47 % de la información |
| Vía bloqueada y origen sin desvío | 22 % | 3,9 | Solo 4 semanas con bloqueo en los de sin desvío y no en los otros |
| Lluvia dañina y bloqueo en el mismo origen de papa | No se calculó | 3 episodios | No hay con qué |

El tamaño no es el problema: un bloqueo solo se ve desde 13 %. Falta **repetición**. En China, para ver que lo que se malogra sufre más donde hay menos conexión, usaron 6,7 millones de precios de 234 mercados ([Zhao 2026](https://mpra.ub.uni-muenchen.de/128712/1/MPRA_paper_128712.pdf)). Aquí hay un mercado.

**Qué se dibuja:** tubos que se juntan y **suman**, con la frase «No se sabe si juntos pesan más». Dos alzas de 10 % dan 21 %: eso es multiplicar, no acelerar. Toda esta emergencia contará como un caso.

## 4. Por qué un especialista lo rechazaría

| Diría | Respuesta |
|---|---|
| «Usa solo lo medido de frente: no supone nada» | Se equivoca el doble y casi nunca podría probarse (18 de 100). Va al lado, siempre |
| «En un desastre el puesto no espera al mayorista» | **Tiene razón**, y no lo podemos medir. Por eso el total no pasa de `asociacion` y calla fuera de lo ya visto, que es donde estamos hoy |
| «Promedia los dos caminos según su error» ([Chen y otros 2026](https://arxiv.org/pdf/2605.05456)) | Es la mejora que sigue. Hoy los pesos se sacarían de los mismos 11 episodios |

**Lo que no se sabe.** El efecto inventado es de un solo tamaño; con uno más chico todo se ve menos. Los bloqueos de la Defensoría no dicen cuánto duraron. Al armar las pruebas se vio la asociación simple entre toneladas y precio verdaderos; la lluvia verdadera no se cruzó con nada. Los programas pasan a quien construye, que los repite antes de empezar.
