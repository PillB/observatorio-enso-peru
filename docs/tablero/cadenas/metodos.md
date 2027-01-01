# Métodos: qué mueve lo que llega a Lima, y cómo se uniría la máquina completa

**Dónde estamos, 1 de enero de 2027.** Las secciones 1 a 4 se escribieron antes de abrir el resultado de la lluvia. Salió «no se ve» ([efectos-resultados.md](efectos-resultados.md)): **no hay nada que unir y la máquina no se corre.** Su prueba queda firmada por quien valida, con dos cambios que ya están aquí. La pregunta que sigue abierta es la de la [sección 5](#5-qué-mueve-lo-que-llega-a-lima).

**En corto.** Del clima al puesto se hace **un solo empalme**: lo que la lluvia mueve el precio mayorista, medido de frente, por lo que el puesto traslada. Se une alimento por alimento y después se promedia, porque el limón traslada tres veces lo que la cebolla. Las toneladas se muestran, pero no se multiplican. El resultado lleva la palabra del eslabón más débil, hoy `asociacion`. Se publica solo si, mirando campañas que no vio, falla al menos 5 % menos que decir «nada cambia». Dos problemas juntos **no** se dibujan como acelerador.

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
* **No se publica** si no llega. Se ven los tubos, cada uno con su número, y el texto «no se probó que la suma acierte». No se reintenta hasta tener otra campaña. Había además una regla para «botarla»: se quitó, porque botaba de 15 a 46 de cada 100 correctas y en la pantalla no cambiaba nada.
* **Lo que cuesta:** una máquina correcta queda sin publicar 54 de cada 100 veces. Si cada alimento traslada distinto, 73; si el efecto es la mitad, 92.
* **Pasar dice que acierta, no por dónde va el efecto.** Si el puesto se adelanta al mayorista la máquina está mal, y pasa 56 de cada 100 veces (Validación, 48 sorteos). Por eso su palabra nunca sube de `asociacion`.
* **No se cambian los alimentos después de ver.** Con doce en vez de cinco y una regla algo más dura, una correcta pasaría 85 de cada 100 veces y una a medias, 22; pero la lluvia ya se abrió con cinco. Queda para una pregunta nueva, con la campaña de 2026-27.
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

El tamaño no es el problema: con 24 alimentos, un bloqueo solo se ve desde 13 %. Falta **repetición**. En China, para ver que lo que se malogra sufre más donde hay menos conexión, usaron 6,7 millones de precios de 234 mercados ([Zhao 2026](https://mpra.ub.uni-muenchen.de/128712/1/MPRA_paper_128712.pdf)). Aquí hay un mercado.

**Qué se dibuja:** tubos que se juntan y **suman**, con la frase «No se sabe si juntos pesan más». Dos alzas de 10 % dan 21 %: eso es multiplicar, no acelerar. Toda esta emergencia contará como un caso.

## 4. Por qué un especialista lo rechazaría

| Diría | Respuesta |
|---|---|
| «Usa solo lo medido de frente: no supone nada» | Se equivoca el doble y casi nunca podría probarse (18 de 100). Va al lado, siempre |
| «En un desastre el puesto no espera al mayorista» | **Tiene razón**, y no lo podemos medir. Por eso el total no pasa de `asociacion` y calla fuera de lo ya visto, que es donde estamos hoy |
| «Promedia los dos caminos según su error» ([Chen y otros 2026](https://arxiv.org/pdf/2605.05456)) | Es la mejora que sigue. Hoy los pesos se sacarían de los mismos 11 episodios |

**Lo que no se sabe.** El efecto inventado es de un solo tamaño; con uno más chico todo se ve menos. Los bloqueos de la Defensoría no dicen cuánto duraron. Al armar las pruebas se vio la asociación simple entre toneladas y precio verdaderos; la lluvia verdadera no se cruzó con nada. Los programas pasan a quien construye, que los repite antes de empezar.

## 5. ¿Qué mueve lo que llega a Lima?

Pregunta nueva, con las definiciones escritas antes de contar. **Ninguna causa se cruzó con lo que llegó en sus fechas.** El ruido sale de poner sobre las toneladas verdaderas las causas de **otras** campañas: el tamaño de la tabla es el que se vería 8 de cada 10 veces, con una sola prueba. «Pesan como» dice cuántos casos iguales darían la misma información. Es de 2019 a 2025: de 2018 el SIEA solo tiene promedios por mes, y 2026 no se leyó.

**Primero, qué se mueve.** En una semana cualquiera, lo que llega de cada uno de los cinco alimentos se aparta entre 11 y 15 % de lo normal.

* De lo que cambia de una semana a otra, **cerca de la cuarta parte es común a todos** (27 % con cinco alimentos, 21 % con doce). Ese es el techo de lo que pueden explicar un feriado o un paro nacional.
* **Lo de un origen es casi todo suyo.** Lo que manda un departamento se mueve 40 % de una semana a otra, y los demás no lo acompañan. En tomate y zanahoria, cuando uno manda menos, otro manda más; en papa, cebolla y limón casi no se ve ese reemplazo. El origen lo declara el transportista: parte de eso puede ser un papel mal llenado.

| Causa | Casos separados 2019-2025 | Desde cuánto se vería | Qué se espera | ¿Ya se miró? |
|---|---|---|---|---|
| **Feriados** (la agrego yo) | 58; con 4 semanas libres en medio, 33 | **3,5 % de lo que llega a Lima.** Un solo feriado, 7 casos: 8 % | Un día de mercado de seis es 17 %, si no se recupera | No. Se sabe que los pronósticos de toneladas fallan en fin de año |
| **Escasez que se arrastra:** una semana con 15 % menos que las 8 anteriores, sin feriados | 63 caídas en los cinco, de 5 a 22 por alimento; 28 separadas, que pesan como 15 | **4,5 % de lo normal en las dos semanas siguientes.** La caída del medio es de 19 %: se distingue si queda la cuarta parte o más | Que siga a medias | En parte: el mejor pronóstico simple de toneladas vive de eso |
| Bloqueos por protesta | 15; pesan como 5,5, porque el paro de noviembre de 2022 a febrero de 2023 pone 9 de las 26 semanas | 23 % de lo que manda ese origen | En Cali, mayo de 2021, un mercado recibió 86 % menos que en abril y otro 26 %; en toda Colombia, 12 % ([DANE](https://www.dane.gov.co/files/investigaciones/agropecuario/bol_abas_may21.pdf)) | **Sí, mientras se escribía esta página:** 12 % menos, entre 35 menos y 11 más. «No se ve» |
| Precio en el origen contra el de Lima | 23 por origen, en el del medio | 1,6 % por cada 10 % de diferencia | No se sabe | No |
| Siembra de 3 a 5 meses antes | 78 por alimento y campaña, con 20 % más o menos (doce alimentos) | 1,1 % por cada 10 % menos | 10 %, si llegara en proporción | **Sí, hasta 2023: 0,05 sobre 1** ([cultivos.md](cultivos.md)) |
| Cosecha corrida de mes | 72, igual | 0,7 % por cada 10 % | Lo mismo | **Sí: 0,03** |
| Calor de noche en la costa | 6, y pesan 3 campañas | Papa de la región Lima: 22 % por cada °C | 7 %, entre 4 y 13 (estudios) | En parte: setiembre, octubre y diciembre de 2026 |

### Las dos primeras

**1. Feriados.** Es la que más casos tiene, su fecha no depende del mercado y el efecto que se vería es chico. Y hace falta ahora: la Panamericana Sur se cortó en la semana de Navidad, y **hoy no podemos decir cuánto de lo que llegó de menos es por la vía y cuánto por el feriado**.

* **Pregunta principal, una sola:** cuánto menos llega de los cinco alimentos la semana de un feriado que cae de lunes a sábado. Al lado, cuánto más llega la anterior y la siguiente.
* **Lo que no debe moverse:** la misma fecha en los años en que todavía no era feriado. Hay tres para eso: 9 de diciembre, desde 2022 ([ley 31381](https://elperuano.pe/noticia/136504-normas-legales-oficializan-el-9-de-diciembre-como-feriado-nacional)); 6 de agosto, desde 2022 ([ley 31530](https://elperuano.pe/noticia/173461-declaran-el-6-de-agosto-feriado-en-conmemoracion-de-la-batalla-de-junin)); y 7 de junio, desde 2024 ([ley 31788](https://leyes.congreso.gob.pe/Documentos/2021_2026/ADLP/Texto_Consolidado/31788-TXM.pdf)).
* **Lo normal se calcula sin las semanas de feriado.** En un mes con feriado son 3 de cada 10: si se quedan, se comen cerca de un tercio del efecto.
* **La prueba que queda cerrada:** los 7 grupos de feriados de 2026, una sola vez, por quien valida.

**2. Cuánto dura una escasez.** No dice qué la trajo, y por eso no pasa de `asociacion`. Pero es lo que más falta para decidir: «esta semana llegó 20 % menos, ¿la otra también?».

* **Pregunta principal, una sola:** de una caída de 15 % o más, cuánto falta todavía, en promedio, en las dos semanas siguientes. Cada alimento contra los otros cuatro en la misma semana.
* **Va después de los feriados**, porque una caída de feriado quizá se recupere sola y las otras no. Mezcladas, la respuesta no sirve para ninguna. Aquí ya se quitaron, junto con la cuarentena de 2020.
* **La trampa, probada antes:** comparar con las 8 semanas previas puede inventar un arrastre. En un mundo inventado donde cada semana es puro azar sale −0,3 %, que es casi cero.
* **Lo que no debe moverse:** un alimento después de la caída de **otro** que viene de lugares distintos: la papa tras una caída del limón. Mirar las semanas de antes no sirve: la caída se define contra ellas.

**Los bloqueos eran mi segunda opción.** Efectos los abrió antes de que terminara esta página, y salió lo que la tabla hacía temer: el rango no alcanza. Dos cosas que solo valen como comprobación al lado, porque ya se vio el resultado: sin la cuarentena se vería desde 17 %, y solo 3 casos tienen 5 días o más de bloqueo en la semana. Del cierre largo, que es el que preocupa, no hay repetición.

### Por qué no las otras

| Causa | Por qué un especialista la dejaría para después |
|---|---|
| Precio en el origen | **No es una causa, es una reacción.** En un mundo inventado donde el precio solo responde a lo que llegó, la cuenta «encuentra» entre −4,1 y +1,7 % por cada 10 %, y la verdad es cero |
| Siembra y cosecha | Casos sobran; lo que falla es el dato. El boletín dice lo que informó cada oficina, y ya se vio que no acompaña a lo que llega |
| Calor | Haría falta un efecto tres veces mayor que el de los estudios. No se intenta con llegadas; queda el rendimiento por campaña (E10) |

**Por qué rechazaría mi elección.** «Ninguna de las dos es una causa que se pueda evitar.» Cierto: las que lo son, lluvia y cierres, ya se midieron y no se ven. «Que en feriado llegue menos ya lo sabe cualquiera.» Cierto, pero no **cuánto** ni si se recupera, y sin esa cifra cada fin de año parecerá una emergencia. «Con el mes descontado, Navidad siempre cae igual.» También cierto: por eso cuentan más Semana Santa, que va del 28 de marzo al 18 de abril, los feriados nuevos y los que caen en domingo, que no se cuentan.

**Si las dos salen «no se ve»**, la respuesta para la pantalla es la de arriba: lo que llega a Lima se mueve sobre todo porque cada origen sube y baja por su cuenta, y eso no tiene una causa que hoy se pueda medir.

**Lo que se paga.** Con dos preguntas a la vez, lo que se vería sube cerca de 10 %. Los tamaños valen para un efecto igual en todos los casos. Y 2026 no está del todo cerrado para la escasez: quien valida ya lo usó para juzgar pronósticos de toneladas.
