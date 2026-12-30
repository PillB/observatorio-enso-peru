# Alimentos y combustibles: a qué departamento mirar primero

Página pública `#/publico/alimentos`. Junta cinco temas por departamento y dice dónde coinciden. En el menú va entre «Cómo amaneció» y
«Lo que viene». **Los niveles son criterio del equipo, no de una institución**, y los umbrales están por revisar con los expertos.

## Los niveles

| Tema | 1, Vigilar | 2, Alto | 3, Aislado |
|---|---|---|---|
| Vías de acceso | Alguna entrada propia cerrada | La mitad o más | Ninguna carretera lo une a otro departamento |
| Precio de los alimentos | La canasta sube en un año 2 puntos más que la del país | 4 puntos más | |
| Combustible | Rige la emergencia nacional | Además hay una para ese departamento | |
| Producción agrícola | Una o dos caídas graves de un alimento básico | Tres o más | |
| Cultivos por clima | Algún cultivo con 30 % de su área en riesgo alto o muy alto | 30 % en muy alto | |

* **Entrada:** una ruta nacional que cruza el límite del departamento. No se mira si se llega a Lima. Cuenta como cerrada si hay un corte
  entre las capitales de las dos provincias que une. Una vía departamental o una trocha puede seguir abierta.
* **Precio:** se agrega 1 si la inseguridad alimentaria pasa de 28,6 %, sin pasar de 2. La canasta es una estimación: la línea de pobreza de
  2025, por el alza de precios de la ciudad que le toca, para cuatro personas.
* **Caída grave:** 10 % y 500 toneladas o más frente al año anterior, con puntos por la caída, las toneladas y su peso en el país.

## La suma

Va de 0 a 11: 3 de las vías y 2 de cada uno de los otros. Los temas pesan casi igual porque no hay con qué justificar otra cosa.

* **Un tema sin dato no vale cero.** Sale de la suma y del máximo, y el lugar lleva un asterisco: Loreto, sin carretera al resto del país, se
  mide sobre 8. El orden y el tono del mapa usan la parte alcanzada, no la suma a secas.
* **Un tema atrasado tampoco se suma.** Sigue a la vista, con «Atrasado» y su fecha.
* Lo que ya está aislado va siempre primero.

## Los datos

`public/assets/tablero/alimentos/panorama.json` (`tablero-alimentos/1`) es **una foto del 30 de diciembre de 2026**. Se preparó fuera de este
repositorio, y todavía no hay un programa que la renueve.

| Fuente | Vence a los |
|---|---|
| MTC, vías interrumpidas | 2 días |
| MINEM, normas de emergencia | 7 días |
| SENAMHI, riesgo agroclimático del mes | 10 días |
| INEI, precios de 26 ciudades | 75 días |
| MIDAGRI, El Agro en Cifras | 125 días |
| INEI, línea de pobreza e inseguridad alimentaria de 2025 | 550 días |

Quedan fuera, a propósito: medicamentos, precios y establecimientos de venta de combustible, y toda simulación. Los precios de combustible
por provincia tienen su lugar en el detalle de Combustible, y esta página enlaza ahí.

## Archivos y pruebas

| Archivo | Qué hace |
|---|---|
| `publico/alimentos-modelo.js` | Niveles, suma, vigencia y textos. Sin HTML |
| `publico/alimentos-vistas.js` | Dibuja |
| `publico/alimentos.js` | Pide el documento, atiende los toques y revisa cada hora qué se atrasó |
| `menu.js` | El menú de pantallas de las dos cabeceras |

    node --test python/tests/js/tablero-alimentos.test.mjs
    cd python && python -m pytest tests/test_tablero_publico_alimentos.py
