# Alimentos y combustibles: a qué departamento mirar primero

Página pública `#/publico/alimentos`. Junta cinco temas por departamento y dice dónde coinciden. En el menú va entre «Cómo amaneció» y
«Lo que viene». **Los niveles son criterio del equipo, no de una institución**, y los umbrales están por revisar con los expertos.

## Los niveles

| Tema | 1, Vigilar | 2, Alto | 3, Muy alto |
|---|---|---|---|
| Vías de acceso | Alguna entrada propia cerrada, o todas restringidas | Cerrada la mitad o más | Cerradas todas |
| Precio de los alimentos | Los precios de todo el consumo suben en un año 2 puntos más que en el país | 4 puntos más | |
| Combustible | Rige la emergencia nacional | Además hay una para ese departamento | |
| Producción agrícola | Una o dos caídas graves de un alimento básico | Tres o más | |
| Cultivos por clima | Algún cultivo con 30 % de su área en riesgo alto o muy alto | 30 % en muy alto | |

* **Entrada:** una ruta nacional que cruza el límite del departamento. No se mira si se llega a Lima. Cuenta como cerrada si hay un corte
  entre las capitales de las dos provincias que une. Una vía departamental o una trocha puede seguir abierta. El MTC cuenta tramos y esta
  página, entradas: son cifras distintas.
* **«Aislado» no se dice.** Si queda una vía, por menor que sea, el lugar no está aislado: tiene «muy alta probabilidad de aislamiento». La
  página lo deduce de sus entradas, dice que es un cálculo del equipo y nombra la vía que queda. La declaración del Gobierno sobre Tumbes va
  aparte, con su fecha y su enlace. De Arequipa solo se cuentan las entradas.
* **Precio:** es el alza de precios de todo el consumo en la ciudad que le toca, la misma que lee `ext_inei.py`. Se agrega 1 si la inseguridad alimentaria pasa de 28,6 %, sin pasar de 2. La canasta es una estimación: la línea de pobreza de
  2025, por el alza de precios de la ciudad que le toca, para cuatro personas. Lima junta la capital y sus provincias según su población: S/ 2370;
  la capital sola da S/ 2420. La inseguridad alimentaria de cada departamento se leyó de un gráfico del INEI, y su nota de prensa confirma siete.
* **Caída grave:** un alimento básico que cae 10 % o más de enero a setiembre frente al año anterior, pierde 2 000 toneladas o más, pesa en el
  país o en su departamento y suma 5 puntos o más.

  | Puntos | Caída | Toneladas perdidas | Peso antes de la caída |
  |---|---|---|---|
  | 1 | 10 % | 2 000 | 3 % del país o 5 % de los básicos del departamento |
  | 2 | 20 % | 10 000 | 10 % del país o 15 % del departamento |
  | 3 | 35 % | 50 000 | |

  El nivel mira cada producto y no el valor total: en Tacna el valor cae 54,5 % y ningún alimento básico cumple la regla.

## Las entradas cerradas al 30 de diciembre

Son 5 carreteras, contadas una vez, según el reporte del MTC de la mañana del 30 de diciembre de 2026. Cada una cierra una entrada en los dos
departamentos que une.

| Ruta | Une | Dónde está el corte | Emergencia del MTC |
|---|---|---|---|
| PE-1N | Piura y Tumbes | Puente Pariñas, Sullana a Máncora | VIALES-007168 |
| PE-1NI | Lambayeque y Cajamarca | Oyotún a La Florida | VIALES-007152 |
| PE-1SD | Tacna y Moquegua | Ite a Tacahuay | VIALES-007158 |
| PE-12A | Huánuco y San Martín | San Pedro de Chonta a Uchiza | VIALES-007017 |
| PE-5NA | Pasco y Huánuco | Pozuzo y Codo del Pozuzo | VIALES-007171 y 007172 |

* **PE-4B, Lambayeque y Piura: restringida.** El camino de Lambayeque a la ciudad de Huancabamba sigue por la PE-4B y termina en la PE-3N. El
  corte era en la PE-3N, de Hualapampa a Sondor (VIALES-007160): interrumpido el 29 y con un carril habilitado el 30.
* **PE-1S, Nazca y Caravelí: restringida.** El MTC da paso restringido en Chala (VIALES-007170). La primera versión la daba por cerrada con notas
  de prensa del 27 de diciembre. El corte de Atico a Ocoña (VIALES-006971) sigue, pero está dentro de Arequipa: va en «Lo último».

## La suma

Va de 0 a 11: 3 de las vías y 2 de cada uno de los otros. Los temas pesan casi igual porque no hay con qué justificar otra cosa.

* **Un tema sin dato no vale cero.** Sale de la suma y del máximo, y el lugar lleva un asterisco: Loreto, sin carretera al resto del país, se
  mide sobre 8. El orden y el tono del mapa usan la parte alcanzada, no la suma a secas.
* **Un tema atrasado tampoco se suma,** salvo las vías. Sigue a la vista, con «Atrasado» y su fecha.
* **Que un dato venza no quita una alerta de vías.** Un cierre sigue contando con su fecha y «sin confirmar» hasta que un reporte más nuevo diga
  otra cosa. Lo que figuraba sin cierre, en cambio, pasa a «sin dato».
* Lo que no tiene ninguna entrada nacional abierta va siempre primero.

## «Personalizar»

Declara tres secciones y la lista de temas, como pide [subpestanas.md](subpestanas.md): se ensanchan, se pliegan, se ordenan y se guardan solo
para esta página.

* **Quitar un tema lo saca de la lista, no del cálculo.** Sigue en el mapa, en la suma y en «Dónde está peor».
* **Solo «Muy alto» cuenta como rojo.** Un tema en ese nivel se ve aunque lo quiten, y uno que empeoró vuelve.
* **Plegada, cada sección dice lo suyo:** la cifra de cada tema, cuántos departamentos no tienen entrada nacional abierta o los tres peores. El
  color de la tira es el peor nivel de lo que mostraba.

## Los datos

`public/assets/tablero/alimentos/panorama.json` (`tablero-alimentos/1`) se armó el 30 de diciembre de 2026.

* **Las vías se renuevan solas.** Cada vez que se publica el sitio (23:37, 12:17 y al fusionar), `python/tools/alimentos_vias.py` lee la rama
  `data-vias-mtc` y pone el estado de cada entrada y la fecha del reporte. Si la tabla no llega, quedó a medias, es más vieja o sus totales
  no son los del resumen del MTC, la página sale con las vías que traía y su fecha.
* **Los otros temas y «Lo último» siguen siendo una foto,** preparada fuera de este repositorio. Todavía no hay un programa que los renueve.

Un tramo del MTC cuenta en una entrada si sus coordenadas caen sobre el camino por rutas nacionales entre las dos capitales
(`python/enso/tablero/datos/entradas_trazos.json`): a 500 m si la ruta coincide y a 100 m si no, porque el reporte a veces la escribe mal
(dio Chala en la PE-1N y es la PE-1S). Entre 300 m y 1 km el resultado del 30 de diciembre es el mismo. Donde una ruta cambia de número antes de llegar a la capital, el
camino sigue por la otra. Entre Mariscal Nieto y El Collao el mapa no une las dos capitales, y ahí cuenta toda la PE-36A de las dos provincias.

`alimentos-documento.js` la revisa antes de calcular. Si falta un departamento, una fecha o un estado conocido, la página dice cuál y no
muestra una lista incompleta. Un número que falta se lee «sin dato», nunca 0.

| Fuente | Vence a los |
|---|---|
| MTC, vías interrumpidas | 2 días |
| MINEM, normas de emergencia | 7 días |
| SENAMHI, riesgo agroclimático del mes | 10 días |
| INEI, precios de 26 ciudades | 36 días, como `ext_inei.py` |
| MIDAGRI, El Agro en Cifras | 125 días |
| INEI, línea de pobreza e inseguridad alimentaria de 2025 | 550 días |

Quedan fuera, a propósito: medicamentos, precios y establecimientos de venta de combustible, y toda simulación. Los precios de combustible
por provincia tienen su lugar en el detalle de Combustible, y esta página enlaza ahí.

## Archivos y pruebas

| Archivo | Qué hace |
|---|---|
| `publico/alimentos-documento.js` | Revisa el documento y el mapa antes de usarlos |
| `publico/alimentos-modelo.js` | Niveles, suma, vigencia y textos. Sin HTML |
| `publico/alimentos-vistas.js` | Dibuja |
| `publico/alimentos.js` | Pide el documento, atiende los toques y revisa cada hora qué se atrasó |
| `python/enso/tablero/entradas.py` | Ubica cada tramo del MTC en las entradas |
| `python/tools/alimentos_vias.py` | Pone al día las vías al publicar |
| `menu.js` | El menú de pantallas de las dos cabeceras |

    node --test python/tests/js/tablero-alimentos.test.mjs
    cd python && python -m pytest tests/test_tablero_publico_alimentos.py tests/test_tablero_alimentos_vias.py
